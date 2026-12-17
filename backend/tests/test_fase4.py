"""Fase 4: cadastro único por NCM/CEST, UFs só no cálculo, CSOSN 500, NCM faltante, situação honesta e empresa.
Percentuais aqui são VALORES DE TESTE TÉCNICO (não legislação)."""
import io
from datetime import date
from decimal import Decimal as D

from openpyxl import load_workbook

from app.extensions import db
from app.models import TaxClassification, TaxParameter
from app.tax_engine import ItemInput, calculate_item, classify_item
from helpers import make_nfe
from test_api import PAR, upload
from test_engine import item, param, rule

NCM_TESTE = {"ncm": "87082999", "cest": "0109000", "descricao_legal": "Outras partes de carroçarias (TESTE)",
             "situacao": "CONFIRMADO"}


def cadastra(client, auth, cls=NCM_TESTE, par=None, validado=True):
    c = client.post("/api/tax/classifications", json=cls, headers=auth)
    assert c.status_code == 201, c.data
    c = c.get_json()
    r = client.post(f"/api/tax/classifications/{c['id']}/parameters",
                    json={**PAR, **(par or {}), "validado_juridicamente": validado}, headers=auth)
    assert r.status_code == 201, r.data
    return c, r.get_json()


IT = dict(ncm="87082999", cest="0109000", xprod="PARACHOQUE (TESTE)", cst="00")


# 1) mesmo NCM, origens diferentes
def test_sp_e_sc_para_pr_usam_o_mesmo_cadastro(client, auth, company):
    cadastra(client, auth)
    cid = company["id"]
    upload(client, auth, cid, [("sc.xml", make_nfe(1, [IT], uf_emit="SC")), ("sp.xml", make_nfe(2, [IT], uf_emit="SP"))])
    client.post(f"/api/companies/{cid}/apuracao", json={}, headers=auth)
    itens = client.get(f"/api/companies/{cid}/items", headers=auth).get_json()["itens"]
    assert len(itens) == 2
    for i in itens:
        assert i["situacao"] == "CALCULADO" and i["icms_st"] == 228.2, i
        m = client.get(f"/api/companies/{cid}/items/{i['item_id']}/memoria", headers=auth).get_json()["memoria"]
        assert m["aliquota_interestadual"] == "0.12" and m["mva_tipo"] == "MVA_AJUSTADA"
        assert "[(1 + 0.4" in m["mva_formula"] and m["uf_destino"] == "PR"
    assert {client.get(f"/api/companies/{cid}/items/{i['item_id']}/memoria", headers=auth).get_json()["memoria"]["uf_origem"]
            for i in itens} == {"SC", "SP"}


def test_interestadual_e_mva_mudam_pelas_ufs_da_nota():
    r = [rule(ncm="87082999", cest="0109000", params=[param(uf_origem=None, uf_destino=None)])]
    base = dict(ncm="87082999", cest="0109000", descricao="FREIO")
    c7 = calculate_item(item(uf_origem="SP", uf_destino="BA", **base), classify_item(item(uf_origem="SP", uf_destino="BA", **base), r))
    c12 = calculate_item(item(uf_origem="SC", uf_destino="PR", **base), classify_item(item(uf_origem="SC", uf_destino="PR", **base), r))
    imp = item(uf_origem="SC", uf_destino="PR", origem="1", **base)
    c4 = calculate_item(imp, classify_item(imp, r))
    assert (c7["aliq_inter"], c12["aliq_inter"], c4["aliq_inter"]) == (D("0.07"), D("0.12"), D("0.04"))
    assert c7["mva"] > c12["mva"] > c4["mva"] or c4["mva"] > c12["mva"]  # cada alíquota gera uma MVA ajustada
    assert c12["mva"] == D("0.540000") and c4["mva"] == D("0.680000")
    interna = item(uf_origem="PR", uf_destino="PR", cfop="5102", **base)
    ci = calculate_item(interna, classify_item(interna, r))
    assert ci["mva"] == D("0.40") and ci["memoria"]["mva_tipo"] == "MVA_ORIGINAL" and ci["memoria"]["operacao_interna"]


def test_conflito_de_parametros_nao_escolhe_sozinho():
    r = [rule(params=[param(id=1, mva_original=D("0.40")), param(id=2, mva_original=D("0.50"))])]
    cls = classify_item(item(), r)
    assert cls["param"] is None and cls["classificacao"] == "PENDENTE" and cls.get("conflito_parametros")
    assert not calculate_item(item(), cls)["calculado"]


# 2) CSOSN 500 com ST retido
def test_csosn_500_st_retido_reconhecido(client, auth, company):
    cadastra(client, auth)
    cid = company["id"]
    it500 = dict(IT, csosn="500", vicmsstret="57.34", vbcstret="294.05", pst="19.50", vicms="0.00", vbc="0.00", picms="0.00")
    upload(client, auth, cid, [("500.xml", make_nfe(5, [it500], crt="1"))])
    det = client.get(f"/api/companies/{cid}/invoices", headers=auth).get_json()[0]
    d = client.get(f"/api/companies/{cid}/invoices/{det['id']}", headers=auth).get_json()["itens"][0]
    assert d["v_icms_st"] == 57.34 and d["v_bc_icms_st"] == 294.05 and d["p_icms_st"] == 19.5
    client.post(f"/api/companies/{cid}/apuracao", json={}, headers=auth)
    tot = client.get(f"/api/companies/{cid}/items", headers=auth).get_json()
    i = tot["itens"][0]
    assert i["status"] == "AZUL" and i["situacao"] == "ST_RETIDO_ANTERIOR" and i["icms_st_destacado"] == 57.34
    assert i["icms_st"] is None and i["icms_st_destacado"] == 57.34 and i["base_st"] == 294.05 and "57,34" in i["situacao_texto"] and tot["totais"]["pendentes"] == 0
    # sem cadastro do NCM também é reconhecido como retido (não fica pendente)
    upload(client, auth, cid, [("500b.xml", make_nfe(6, [dict(it500, ncm="99999999", cest=None)], crt="1"))])
    client.post(f"/api/companies/{cid}/apuracao", json={}, headers=auth)
    st = {x["nf"]: x for x in client.get(f"/api/companies/{cid}/items", headers=auth).get_json()["itens"]}
    assert st["6"]["status"] == "AZUL" and st["6"]["situacao"] == "ST_RETIDO_ANTERIOR"


def test_csosn_202_sem_valor_nao_diz_calculado_quando_nao_calculou(client, auth, company):
    cid = company["id"]
    upload(client, auth, cid, [("202.xml", make_nfe(7, [dict(IT, csosn="202", vicms="0.00", vbc="0.00", picms="0.00")]))])
    client.post(f"/api/companies/{cid}/apuracao", json={}, headers=auth)
    i = client.get(f"/api/companies/{cid}/items", headers=auth).get_json()["itens"][0]
    assert i["situacao"] == "PENDENTE_SEM_CADASTRO" and i["icms_st"] is None
    msgs = " ".join(a["mensagem"] for a in i["avisos"])
    assert "O ICMS-ST foi calculado" not in msgs and "não foi calculado" in msgs


# 3) NCM fora da tabela → pendente → cadastro → recálculo sem reimportar
def test_ncm_faltante_cadastrar_e_recalcular(client, auth, company):
    cid = company["id"]
    itens = [dict(IT, xprod=f"PECA {k}") for k in range(15)]
    upload(client, auth, cid, [("a.xml", make_nfe(8, itens[:8])), ("b.xml", make_nfe(9, itens[8:]))])
    client.post(f"/api/companies/{cid}/apuracao", json={}, headers=auth)
    t = client.get(f"/api/companies/{cid}/items?size=100", headers=auth).get_json()["totais"]
    assert t["pendentes"] == 15 and t["pendentes_sem_cadastro"] == 15  # conta ITENS, não notas
    falt = client.get(f"/api/companies/{cid}/apuracao/ncm-faltantes", headers=auth).get_json()
    assert falt == [{"ncm": "87082999", "cest": "0109000", "situacao": "PENDENTE_SEM_CADASTRO", "descricao_exemplo": "PECA 0",
                     "itens": 15, "classificacao_id": None, "motivo": falt[0]["motivo"]}]
    cadastra(client, auth)
    r = client.post(f"/api/companies/{cid}/apuracao/pendentes", headers=auth).get_json()
    assert r["itens_apurados"] == 15
    t = client.get(f"/api/companies/{cid}/items?size=100", headers=auth).get_json()
    assert t["totais"]["pendentes"] == 0 and all(i["situacao"] == "CALCULADO" for i in t["itens"])
    assert client.get(f"/api/companies/{cid}/apuracao/ncm-faltantes", headers=auth).get_json() == []
    assert client.post(f"/api/companies/{cid}/apuracao/pendentes", headers=auth).get_json()["itens_apurados"] == 0


def test_ncm_cest_unico_no_cadastro(client, auth):
    cadastra(client, auth)
    r = client.post("/api/tax/classifications", json=NCM_TESTE, headers=auth)
    assert r.status_code == 409


# 5) exportações com situação e aviso de pendência
def test_exportacao_avisa_pendentes(client, auth, company):
    cadastra(client, auth, validado=False)
    cid = company["id"]
    upload(client, auth, cid, [("1.xml", make_nfe(1, [IT, dict(IT, ncm="99999999", cest=None, xprod="X")]))])
    client.post(f"/api/companies/{cid}/apuracao", json={}, headers=auth)
    x = client.get(f"/api/companies/{cid}/export/xlsx", headers=auth)
    wb = load_workbook(io.BytesIO(x.data))
    aviso = wb["Apuração"]["A3"].value
    assert aviso.startswith("ATENÇÃO: TOTAL PRELIMINAR. 2 de 2 itens") and "1 sem cadastro" in aviso and "1 calculados só como prévia" in aviso
    assert wb["ICMS-ST por nota"]["A3"].value == aviso
    textos = [c.value for row in wb["Apuração"].iter_rows(min_row=5, max_row=6) for c in row if isinstance(c.value, str)]
    assert any("Pendente por falta de cadastro" in t for t in textos) and any("pendente por falta de validação" in t for t in textos)
    p = client.get(f"/api/companies/{cid}/export/pdf", headers=auth)
    assert p.status_code == 200 and p.data[:4] == b"%PDF"


# Migração SC→PR → por NCM
def test_migracao_unifica_iguais_e_lista_conflitos(app):
    from app.services.migracao_ncm import migrar_para_ncm
    v = dict(mva_original=D("0.7178"), aliquota_interna=D("0.195"), deducao_icms="MENOR_ENTRE_DESTACADO_E_LEGAL",
             vigencia_inicio=date(2020, 1, 1))
    a = TaxClassification(ncm="87082999", cest="0109000", situacao="PENDENTE")
    a.parameters += [TaxParameter(uf_origem="SC", uf_destino="PR", **v), TaxParameter(uf_origem="SP", uf_destino="PR", **v)]
    b = TaxClassification(ncm="73110000", cest="0101000", situacao="PENDENTE")
    b.parameters += [TaxParameter(uf_origem="SC", uf_destino="PR", **v),
                     TaxParameter(uf_origem="SP", uf_destino="PR", **{**v, "mva_original": D("0.50")}),]
    c = TaxClassification(ncm="84099190", cest="0107000", situacao="PENDENTE")
    c.parameters.append(TaxParameter(uf_origem="SC", uf_destino="PR", aliquota_interestadual=D("0.07"), **v))
    db.session.add_all([a, b, c])
    db.session.commit()
    rel = migrar_para_ncm(force=True)
    assert rel["parametros_antes"] == 5 and rel["parametros_depois"] == 4 and rel["duplicados_unificados"] == 1
    assert len(rel["conflitos"]) == 1 and rel["conflitos"][0]["ncm"] == "73110000"
    assert rel["interestaduais_removidas"][0]["ncm"] == "84099190"
    assert all(p.uf_origem is None and p.uf_destino is None and p.aliquota_interestadual is None for p in TaxParameter.query)
    assert all("Conflito" in (p.observacoes or "") for p in b.parameters)
    assert migrar_para_ncm() is None  # roda uma vez só


# 4) empresa
def test_empresa_com_dados_completos_e_edicao(client, auth):
    body = {"cnpj": "45.997.418/0001-53", "razao_social": "AUTOPECAS TESTE LTDA", "regime": "SIMPLES_NACIONAL", "uf": "pr",
            "nome_fantasia": "Teste", "inscricao_estadual": "1234567890", "cep": "80010-000", "telefone": "(41) 3333-4444",
            "email": "contato@exemplo.com", "municipio": "Curitiba", "logradouro": "Rua Teste", "numero": "10"}
    r = client.post("/api/companies", json=body, headers=auth)
    assert r.status_code == 201, r.data
    c = r.get_json()
    assert c["regime"] == "SIMPLES_NACIONAL" and c["uf"] == "PR" and c["cep"] == "80010000" and c["telefone"] == "4133334444"
    r = client.put(f"/api/companies/{c['id']}", json={**body, "regime": "MEI", "email": "x"}, headers=auth)
    assert r.status_code == 400 and "email" in r.get_json()["campos"]
    r = client.put(f"/api/companies/{c['id']}", json={**body, "regime": "LUCRO_PRESUMIDO", "uf": "SC"}, headers=auth)
    assert r.status_code == 200 and r.get_json()["regime"] == "LUCRO_PRESUMIDO" and r.get_json()["uf"] == "SC"
    r = client.post("/api/companies", json={**body, "cnpj": "45.997.418/0001-54"}, headers=auth)
    assert r.status_code == 400 and "cnpj" in r.get_json()["campos"]
