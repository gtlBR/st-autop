"""Fase 5: preparação de guia (GR-PR/GNRE) e registro local. Valores são de TESTE TÉCNICO (não legislação)."""
from datetime import date

from app.routes.guias import vencimento_sugerido
from helpers import make_nfe
from test_api import upload
from test_fase4 import IT, cadastra


def _base(client, auth, company, validado=True, notas=None):
    cadastra(client, auth, validado=validado)
    cid = company["id"]
    upload(client, auth, cid, notas or [("a.xml", make_nfe(1, [IT])), ("b.xml", make_nfe(2, [IT], uf_emit="SP"))])
    client.post(f"/api/companies/{cid}/apuracao", json={}, headers=auth)
    return cid


def test_periodo_fechado_prepara_dados(client, auth, company):
    cid = _base(client, auth, company)
    p = client.get(f"/api/companies/{cid}/guias/periodos", headers=auth).get_json()
    assert len(p) == 1 and p[0]["competencia"] == "2026-03" and p[0]["pronto"] and p[0]["valor"] == 456.4
    assert p[0]["guias"] == [] and p[0]["total_registrado"] is None
    r = client.get(f"/api/companies/{cid}/guias/preparo?escopo=PERIODO&competencia=2026-03", headers=auth).get_json()
    assert r["pronto"] and r["valor"] == 456.4 and r["referencia"]["periodo"] == "03/2026"
    assert r["contribuinte"]["cnpj"] == "11.222.333/0001-81" and r["ie_faltando"]
    assert r["sugestoes"]["GNRE"]["codigo"] == "100048" and r["sugestoes"]["GR-PR"]["codigo"] == "101-5"
    assert r["portais"]["GR-PR"]["url"] == "https://emitirgrpr.sefa.pr.gov.br/arrecadacao/emitir/guiatela"
    assert r["portais"]["GNRE"]["url"].startswith("https://www.fazenda.pr.gov.br/Pagina/Emissao-da-guia-nacional")
    assert r["tipo_padrao"] == "GR-PR"


def test_previa_nao_fica_pronta_e_nao_registra(client, auth, company):
    cid = _base(client, auth, company, validado=False)
    r = client.get(f"/api/companies/{cid}/guias/preparo?escopo=PERIODO&competencia=2026-03", headers=auth).get_json()
    assert not r["pronto"] and "prévia" in r["motivo"] and "a validar" in r["motivo"] and r["previa"] == 456.4 and r["valor"] == 0
    x = client.post(f"/api/companies/{cid}/guias", json={"escopo": "PERIODO", "competencia": "2026-03", "tipo": "GR-PR",
                                                         "valor": 456.4, "data_emissao": "2026-04-01"}, headers=auth)
    assert x.status_code == 409


def test_operacao_traz_nf_e_valor_da_nota(client, auth, company):
    cid = _base(client, auth, company)
    nota = client.get(f"/api/companies/{cid}/apuracao/por-nota", headers=auth).get_json()[0]
    r = client.get(f"/api/companies/{cid}/guias/preparo?escopo=OPERACAO&invoice_id={nota['invoice_id']}", headers=auth).get_json()
    assert r["pronto"] and r["valor"] == 228.2 and r["referencia"]["nf_chave"] == nota["chave"]
    assert r["referencia"]["nf_numero"] == nota["numero"] and r["sugestoes"]["GNRE"]["codigo"] == "100099"
    assert nota["chave"] in r["informacoes_complementares"] and r["vencimento_sugerido"] == date.today().isoformat()


def test_registro_divergencia_e_exclusao(client, auth, company):
    cid = _base(client, auth, company)
    base = {"escopo": "PERIODO", "competencia": "2026-03", "tipo": "GNRE", "codigo_receita": "100048", "data_emissao": "2026-04-02",
            "vencimento": "2026-04-09", "numero": "123"}
    x = client.post(f"/api/companies/{cid}/guias", json={**base, "valor": 400}, headers=auth)
    assert x.status_code == 400 and "Confirme" in x.get_json()["error"]  # valor alterado sem confirmação
    x = client.post(f"/api/companies/{cid}/guias", json={**base, "valor": 400, "confirmar_valor_alterado": True}, headers=auth)
    assert x.status_code == 201 and x.get_json()["valor_alterado"] and x.get_json()["valor_calculado"] == 456.4
    p = client.get(f"/api/companies/{cid}/guias/periodos", headers=auth).get_json()[0]
    assert p["total_registrado"] == 400 and p["divergente"] and p["diferenca"] == -56.4
    pref = client.get(f"/api/companies/{cid}/guias/preparo?escopo=PERIODO&competencia=2026-03", headers=auth).get_json()
    assert pref["tipo_padrao"] == "GNRE" and pref["sugestoes"]["GNRE"]["ultimo"] == "100048"
    assert client.delete(f"/api/companies/{cid}/guias/{x.get_json()['id']}", headers=auth).status_code == 200
    p = client.get(f"/api/companies/{cid}/guias/periodos", headers=auth).get_json()[0]
    assert p["guias"] == [] and not p["divergente"]
    ok = client.post(f"/api/companies/{cid}/guias", json={**base, "valor": 456.4}, headers=auth)
    assert ok.status_code == 201 and not ok.get_json()["valor_alterado"]
    assert not client.get(f"/api/companies/{cid}/guias/periodos", headers=auth).get_json()[0]["divergente"]


def test_guia_por_operacao_some_com_a_nota(client, auth, company):
    cid = _base(client, auth, company)
    nota = client.get(f"/api/companies/{cid}/apuracao/por-nota", headers=auth).get_json()[0]
    x = client.post(f"/api/companies/{cid}/guias", json={"escopo": "OPERACAO", "invoice_id": nota["invoice_id"], "tipo": "GR-PR",
                                                         "valor": 228.2, "data_emissao": "2026-04-02"}, headers=auth)
    assert x.status_code == 201
    assert client.get(f"/api/companies/{cid}/guias", headers=auth).get_json()[str(nota["invoice_id"])]["total_registrado"] == 228.2
    client.delete(f"/api/companies/{cid}/invoices/{nota['invoice_id']}", headers=auth)
    assert client.get(f"/api/companies/{cid}/guias", headers=auth).get_json() == {}


def test_st_retido_nada_a_recolher(client, auth, company):
    it = dict(IT, csosn="500", vicmsstret="180.00", vbcstret="1900.00")
    cid = _base(client, auth, company, notas=[("r.xml", make_nfe(3, [it], crt="1"))])
    r = client.get(f"/api/companies/{cid}/guias/periodos", headers=auth).get_json()[0]
    assert not r["pronto"] and "Nada a recolher" in r["motivo"]


def test_vencimento_sugerido():
    assert vencimento_sugerido("PERIODO", "2026-03", hoje=date(2026, 3, 20))[0] == date(2026, 4, 9)
    assert vencimento_sugerido("PERIODO", "2026-12", hoje=date(2026, 12, 20))[0] == date(2027, 1, 9)
    d, txt = vencimento_sugerido("PERIODO", "2026-03", hoje=date(2026, 12, 17))
    assert d == date(2026, 12, 17) and "já passou" in txt
    assert "não é o prazo legal" in vencimento_sugerido("PERIODO", "2026-03", hoje=date(2026, 3, 1))[1].lower()
