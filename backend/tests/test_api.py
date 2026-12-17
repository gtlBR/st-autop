import io

import pandas as pd
from openpyxl import load_workbook

from conftest import register
from helpers import make_nfe, make_zip, DEST_CNPJ

CLS = {"ncm": "8708", "cest": "0100100", "descricao_legal": "Freios (TESTE)", "palavras_chave": "freio", "situacao": "CONFIRMADO"}
# VALORES DE TESTE TÉCNICO — NÃO SÃO PARÂMETROS LEGAIS
PAR = {"mva_original": 40, "aliquota_interna": 20, "vigencia_inicio": "2020-01-01", "fundamentacao": "TESTE TECNICO",
       "legal_reference": "RICMS-PR-7871-2017"}


def setup_tax(client, auth, validado=True):
    c = client.post("/api/tax/classifications", json=CLS, headers=auth).get_json()
    r = client.post(f"/api/tax/classifications/{c['id']}/parameters", json={**PAR, "validado_juridicamente": validado}, headers=auth)
    assert r.status_code == 201, r.data
    return c, r.get_json()


def upload(client, auth, cid, files):
    data = {"files": [(io.BytesIO(b), n) for n, b in files]}
    return client.post(f"/api/companies/{cid}/import", data=data, headers=auth, content_type="multipart/form-data")


def test_auth_e_rotas_protegidas(client):
    assert client.get("/api/companies").status_code == 401
    assert client.get("/api/companies", headers={"Authorization": "Bearer lixo"}).status_code == 401
    assert client.post("/api/auth/register", json={"email": "x@x.com", "name": "X", "password": "curta"}).status_code == 400
    auth = register(client)
    assert client.post("/api/auth/login", json={"email": "admin@teste.com", "password": "errada"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "admin@teste.com", "password": "senha-forte-123"}).status_code == 200
    assert client.get("/api/auth/me", headers=auth).get_json()["user"]["role"] == "admin"


def test_senha_com_hash(app, client):
    register(client)
    from app.models import User
    u = User.query.first()
    assert "senha-forte" not in u.password_hash and u.password_hash.startswith("pbkdf2:")


def test_sql_injection_no_login(client):
    register(client)
    r = client.post("/api/auth/login", json={"email": "' OR 1=1 --", "password": "x"})
    assert r.status_code == 401


def test_cnpj_invalido(client, auth):
    r = client.post("/api/companies", json={"cnpj": "11111111111111", "razao_social": "X Y"}, headers=auth)
    assert r.status_code == 400


def test_isolamento_entre_empresas(client, auth, company):
    other = register(client, "outro@teste.com")
    assert client.get(f"/api/companies/{company['id']}/items", headers=other).status_code == 404
    assert client.get(f"/api/companies/{company['id']}/dashboard", headers=other).status_code == 404
    assert client.get("/api/companies", headers=other).get_json() == []
    r = client.post("/api/companies", json={"cnpj": company["cnpj"], "razao_social": "Roubo SA"}, headers=other)
    assert r.status_code == 409


def test_analista_nao_edita_cadastro_tributario(client, auth):
    analyst = register(client, "analista@teste.com")
    assert client.post("/api/tax/classifications", json=CLS, headers=analyst).status_code == 403
    assert client.get("/api/tax/classifications", headers=analyst).status_code == 200


def test_fluxo_completo_importacao_apuracao_exportacao(client, auth, company):
    setup_tax(client, auth)
    cid = company["id"]
    z = make_zip({"1.xml": make_nfe(1), "2.xml": make_nfe(2, [dict(ncm="99999999", xprod="ITEM X", cest=None)]), "x.txt": b"a"})
    r = upload(client, auth, cid, [("lote.zip", z)])
    assert r.status_code == 200 and r.get_json()["resumo"]["OK"] == 2
    # duplicidade
    r2 = upload(client, auth, cid, [("1.xml", make_nfe(1))])
    assert r2.get_json()["resumo"]["DUPLICADO"] == 1
    # conferência
    inv = client.get(f"/api/companies/{cid}/invoices", headers=auth).get_json()
    assert len(inv) == 2
    det = client.get(f"/api/companies/{cid}/invoices/{inv[0]['id']}", headers=auth).get_json()
    assert det["itens"][0]["ncm"] in ("87083090", "99999999")
    # apuração
    a = client.post(f"/api/companies/{cid}/apuracao", json={}, headers=auth).get_json()
    assert a["itens_apurados"] == 2
    items = client.get(f"/api/companies/{cid}/items", headers=auth).get_json()
    by_ncm = {i["ncm"]: i for i in items["itens"]}
    ok, cinza = by_ncm["87083090"], by_ncm["99999999"]
    assert ok["status"] == "VERDE" and ok["icms_st"] == 228.2 and ok["definitivo"]
    assert cinza["status"] == "CINZA" and cinza["icms_st"] is None
    assert items["totais"]["icms_st_calculado"] == 228.2
    # memória
    m = client.get(f"/api/companies/{cid}/items/{ok['item_id']}/memoria", headers=auth).get_json()
    assert m["memoria"]["base_st"] == "1771.00" and any(o["codigo"] == "ST_SEM_RETENCAO" for o in m["ocorrencias"])
    # filtros / ordenação
    f = client.get(f"/api/companies/{cid}/items?status=CINZA", headers=auth).get_json()
    assert f["total"] == 1
    assert client.get(f"/api/companies/{cid}/items?ncm=8708&sort=valor_produto&dir=desc", headers=auth).get_json()["total"] == 1
    assert client.get(f"/api/companies/{cid}/items?q=freio", headers=auth).get_json()["total"] == 1
    # dashboard
    d = client.get(f"/api/companies/{cid}/dashboard", headers=auth).get_json()
    assert d["notas_importadas"] == 2 and d["icms_st_calculado"] == 228.2 and d["sem_enquadramento"] == 1
    assert d["st_por_fornecedor"][0]["valor"] == 228.2
    # exportação Excel
    x = client.get(f"/api/companies/{cid}/export/xlsx", headers=auth)
    assert x.status_code == 200
    wb = load_workbook(io.BytesIO(x.data))
    assert wb.sheetnames[:3] == ["ICMS-ST por nota", "Apuração", "Memória de cálculo"]
    assert 228.2 in [c.value for row in wb["ICMS-ST por nota"].iter_rows(min_row=5, max_row=6) for c in row]
    vals = [c.value for row in wb["Apuração"].iter_rows(min_row=5, max_row=6) for c in row]
    assert 228.2 in vals
    # PDF
    p = client.get(f"/api/companies/{cid}/export/pdf", headers=auth)
    assert p.status_code == 200 and p.data[:4] == b"%PDF"


def test_historico_nao_muda_com_novo_parametro(client, auth, company):
    cls, par = setup_tax(client, auth)
    cid = company["id"]
    upload(client, auth, cid, [("1.xml", make_nfe(1))])
    client.post(f"/api/companies/{cid}/apuracao", json={}, headers=auth)
    before = client.get(f"/api/companies/{cid}/items", headers=auth).get_json()["itens"][0]
    # altera alíquota interna → cálculo antigo permanece
    r = client.put(f"/api/tax/parameters/{par['id']}", json={**PAR, "aliquota_interna": 25, "validado_juridicamente": True}, headers=auth)
    assert r.status_code == 200 and r.get_json()["versao"] == 2
    same = client.get(f"/api/companies/{cid}/items", headers=auth).get_json()["itens"][0]
    assert same["icms_st"] == before["icms_st"] == 228.2
    client.post(f"/api/companies/{cid}/apuracao", json={}, headers=auth)
    new = client.get(f"/api/companies/{cid}/items", headers=auth).get_json()["itens"][0]
    assert new["icms_st"] != 228.2
    hist = client.get(f"/api/companies/{cid}/items/{new['item_id']}/memoria", headers=auth).get_json()["historico"]
    assert len(hist) == 2 and sum(h["vigente"] for h in hist) == 1
    h = client.get(f"/api/tax/parameters/{par['id']}/history", headers=auth).get_json()
    assert {x["acao"] for x in h} >= {"CREATE", "UPDATE_BEFORE", "UPDATE_AFTER"}


def test_nao_validado_e_preliminar_fora_do_total(client, auth, company):
    setup_tax(client, auth, validado=False)
    cid = company["id"]
    upload(client, auth, cid, [("1.xml", make_nfe(1))])
    client.post(f"/api/companies/{cid}/apuracao", json={}, headers=auth)
    it = client.get(f"/api/companies/{cid}/items", headers=auth).get_json()
    assert it["itens"][0]["status"] == "AMARELO" and it["totais"]["icms_st_calculado"] == 0
    assert it["totais"]["icms_st_preliminar"] == 228.2


def test_st_destacado_status_azul(client, auth, company):
    setup_tax(client, auth)
    cid = company["id"]
    upload(client, auth, cid, [("1.xml", make_nfe(1, [dict(vicmsst="228.20", vbcst="1771.00")]))])
    client.post(f"/api/companies/{cid}/apuracao", json={}, headers=auth)
    it = client.get(f"/api/companies/{cid}/items", headers=auth).get_json()["itens"][0]
    assert it["status"] == "AZUL" and it["icms_st"] is None and it["valores_do_xml"]
    # valor divergente → vermelho
    upload(client, auth, cid, [("2.xml", make_nfe(2, [dict(vicmsst="100.00", vbcst="1771.00")]))])
    client.post(f"/api/companies/{cid}/apuracao", json={}, headers=auth)
    st = {i["nf"]: i["status"] for i in client.get(f"/api/companies/{cid}/items", headers=auth).get_json()["itens"]}
    assert st["2"] == "VERMELHO"


def test_import_rejeita_destinatario_diferente_xml_invalido_e_extensao(client, auth, company):
    cid = company["id"]
    r = upload(client, auth, cid, [("a.xml", make_nfe(1, dest="45997418000153")), ("b.xml", b"<x>"), ("c.exe", b"MZ")]).get_json()
    assert r["resumo"]["ERRO"] == 3 and "diferente da empresa" in r["resultados"][0]["mensagem"]


def test_import_zip_bomb_rejeitado(client, auth, company):
    z = make_zip({"b.xml": b"0" * (1900 * 1024)})
    r = upload(client, auth, company["id"], [("bomba.zip", z)]).get_json()
    assert r["resumo"]["ERRO"] == 1 and "ZIP rejeitado" in r["resultados"][0]["mensagem"]


def test_limite_de_upload(app, client, auth, company):
    app.config["MAX_CONTENT_LENGTH"] = 1000
    r = upload(client, auth, company["id"], [("a.xml", b"x" * 5000)])
    assert r.status_code == 413


def test_cabecalhos_de_seguranca(client):
    h = client.get("/api/health").headers
    assert h["X-Content-Type-Options"] == "nosniff" and h["X-Frame-Options"] == "DENY"


def test_cors_somente_origens_permitidas(client):
    ok = client.get("/api/health", headers={"Origin": "http://localhost:8080"})
    bad = client.get("/api/health", headers={"Origin": "http://evil.example"})
    assert ok.headers.get("Access-Control-Allow-Origin") == "http://localhost:8080"
    assert "Access-Control-Allow-Origin" not in bad.headers


def test_excel_nao_injeta_formula(client, auth, company):
    from app.reports.excel import _safe
    assert _safe("=HYPERLINK(1)") == "'=HYPERLINK(1)" and _safe("ok") == "ok"


def test_import_excel_enquadramento(client, auth):
    df = pd.DataFrame([{"NCM": "8708", "CEST": "0100100", "DESCRICAO_LEGAL": "Freios (TESTE)", "PALAVRAS_CHAVE": "freio", "SITUACAO": "CONFIRMADO",
                        "MVA_ORIGINAL_%": "40", "ALIQ_INTERNA_%": "20", "REFERENCIA_LEGAL": "RICMS-PR-7871-2017",
                        "VIGENCIA_INICIO": "01/01/2020", "VALIDADO_JURIDICAMENTE": "NAO"},
                       {"NCM": "ab", "VIGENCIA_INICIO": "01/01/2020"}])
    raw = io.BytesIO()
    df.to_excel(raw, index=False)
    content = raw.getvalue()
    b = io.BytesIO(content)
    r = client.post("/api/tax/import-excel", data={"file": (b, "t.xlsx")}, headers=auth, content_type="multipart/form-data").get_json()
    assert r["criados"] == 1 and len(r["erros"]) == 1 and r["erros"][0]["linha"] == 3
    lst = client.get("/api/tax/classifications", headers=auth).get_json()
    assert lst[0]["parametros"][0]["mva_original"] == 0.4 and lst[0]["parametros"][0]["validado_juridicamente"] is False
    # reimportação atualiza (versão sobe)
    r2 = client.post("/api/tax/import-excel", data={"file": (io.BytesIO(content), "t.xlsx")}, headers=auth, content_type="multipart/form-data").get_json()
    assert r2["atualizados"] == 1
    assert client.get("/api/tax/classifications", headers=auth).get_json()[0]["parametros"][0]["versao"] == 2


def test_validado_exige_referencia_legal(client, auth):
    c = client.post("/api/tax/classifications", json=CLS, headers=auth).get_json()
    r = client.post(f"/api/tax/classifications/{c['id']}/parameters",
                    json={"mva_original": 40, "aliquota_interna": 20, "vigencia_inicio": "2020-01-01", "validado_juridicamente": True}, headers=auth)
    assert r.status_code == 400


def test_template_excel_e_referencias_legais(client, auth):
    t = client.get("/api/tax/template.xlsx", headers=auth)
    assert t.status_code == 200 and load_workbook(io.BytesIO(t.data))["Enquadramento"]["A1"].value == "NCM"
    refs = client.get("/api/tax/legal-references", headers=auth).get_json()
    assert any(r["codigo"] == "DEC-PR-4380-2020" and r["status_verificacao"] == "CONFIRMADA" for r in refs)
    assert any(r["status_verificacao"] == "PENDENTE" for r in refs)


def test_cancelamento_por_evento(client, auth, company):
    cid = company["id"]
    from helpers import make_chave
    upload(client, auth, cid, [("1.xml", make_nfe(1))])
    ev = f"""<?xml version="1.0"?><procEventoNFe xmlns="http://www.portalfiscal.inf.br/nfe"><evento><infEvento><chNFe>{make_chave(1)}</chNFe><tpEvento>110111</tpEvento></infEvento></evento><retEvento><infEvento><cStat>135</cStat></infEvento></retEvento></procEventoNFe>""".encode()
    r = upload(client, auth, cid, [("ev.xml", ev)]).get_json()
    assert r["resumo"]["CANCELAMENTO"] == 1
    assert client.get(f"/api/companies/{cid}/invoices", headers=auth).get_json()[0]["cancelada"] is True
    assert client.get(f"/api/companies/{cid}/items", headers=auth).get_json()["total"] == 0
