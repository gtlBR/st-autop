"""Base de autopeças SC -> PR carregada a partir da legislação (ver app/services/base_autopecas.py e docs/LEGISLACAO.md).

As NF-e daqui são FICTÍCIAS (helpers.make_nfe). Os percentuais vêm da base legal: MVA original 71,78% (Res. SEFA 571/2019,
art. 5º, II) e alíquota interna 19,5% (desde 13/03/2024); a conta esperada foi feita à mão, fora do motor.
"""
import io
import re
from datetime import date
from decimal import Decimal

from helpers import make_nfe

from app.models import LegalReference, TaxClassification, TaxParameter
from app.services.base_autopecas import BASE_CODIGO, ITENS, seed_base_autopecas


def _upload(client, auth, cid, files):
    data = {"files": [(io.BytesIO(b), n) for n, b in files]}
    return client.post(f"/api/companies/{cid}/import", data=data, headers=auth, content_type="multipart/form-data")


def test_base_carrega_uma_vez_com_fonte_e_pendente(app):
    n = seed_base_autopecas()
    assert n == sum(len(ncms) for _, _, ncms, _ in ITENS) and n > 140
    assert seed_base_autopecas() == 0  # idempotente: não duplica nem sobrescreve edições
    assert TaxClassification.query.count() == n
    assert LegalReference.query.filter_by(codigo=BASE_CODIGO).first() is not None
    ref571 = LegalReference.query.filter_by(codigo="RES-SEFA-571-2019").first()
    for c in TaxClassification.query:
        assert re.fullmatch(r"01\d{5}", c.cest), c.cest
        assert 4 <= len(c.ncm) <= 8 and c.ncm.isdigit()
        assert c.situacao == "PENDENTE" and "Conv. ICMS 142/2018" in c.observacoes
        (p,) = c.parameters
        assert (p.uf_origem, p.uf_destino, p.aliquota_interestadual) == (None, None, None)  # cadastro único por NCM
        assert p.mva_original == Decimal("0.7178") and p.aliquota_interna == Decimal("0.195")
        assert p.vigencia_inicio == date(2024, 3, 13) and p.vigencia_fim is None
        assert p.validado_juridicamente is False and p.legal_reference_id == ref571.id
        assert "571/2019" in p.fundamentacao and "art. 11" in p.fundamentacao
    pares = [(c.ncm, c.cest) for c in TaxClassification.query]
    assert len(pares) == len(set(pares))


def test_itens_fora_da_base():
    itens = {i for i, *_ in ITENS}
    assert "86.0" not in itens and "110.0" not in itens and "999.0" not in itens  # divergentes entre fontes / residual sem NCM
    assert {"45.1", "53.1", "62.1"} <= itens


def test_base_gera_simulacao_e_vira_definitiva_so_apos_validacao(app, client, auth, company):
    seed_base_autopecas()
    cid = company["id"]
    nfe = make_nfe(1, [dict(ncm="87083090", cest="0107500", xprod="PASTILHA DE FREIO")])  # CEST 01.075.00 = NCM 8708
    assert _upload(client, auth, cid, [("1.xml", nfe)]).status_code == 200
    client.post(f"/api/companies/{cid}/apuracao", json={}, headers=auth)
    it = client.get(f"/api/companies/{cid}/items", headers=auth).get_json()
    assert it["itens"][0]["status"] == "AMARELO" and not it["itens"][0]["definitivo"]
    # (1000 + 50 frete + 100 IPI) x (1 + 87,7843%) = 2.159,52; x 19,5% = 421,11; - ICMS 126,00 = 295,11
    assert it["totais"]["icms_st_calculado"] == 0 and it["totais"]["icms_st_preliminar"] == 295.11
    m = client.get(f"/api/companies/{cid}/items/{it['itens'][0]['item_id']}/memoria", headers=auth).get_json()["memoria"]
    assert m["mva_utilizada"] == "0.877843" and m["base_st"] == "2159.52" and m["aliquota_interestadual"] == "0.12"

    assert client.post("/api/tax/base-autopecas/validar", json={}, headers=auth).status_code == 400
    r = client.post("/api/tax/base-autopecas/validar", json={"confirmo": True}, headers=auth)
    assert r.status_code == 200 and r.get_json()["parametros_validados"] == TaxParameter.query.count()
    st = client.get("/api/tax/base-autopecas", headers=auth).get_json()
    assert st["carregada"] and st["confirmadas"] == st["linhas"] == st["parametros_validados"]
    client.post(f"/api/companies/{cid}/apuracao", json={}, headers=auth)
    it = client.get(f"/api/companies/{cid}/items", headers=auth).get_json()
    assert it["itens"][0]["status"] == "VERDE" and it["itens"][0]["definitivo"]
    assert it["totais"]["icms_st_calculado"] == 295.11


def test_cest_errado_calcula_pelo_ncm_com_aviso_e_data_sem_parametro_nao(app, client, auth, company):
    seed_base_autopecas()
    cid = company["id"]
    notas = [("1.xml", make_nfe(1, [dict(ncm="87083090", cest="0100100")])),               # CEST de catalisador em NCM 8708
             ("2.xml", make_nfe(2, [dict(ncm="87083090", cest="0107500")], dh="2024-01-10T10:00:00-03:00"))]  # antes de 13/03/2024
    _upload(client, auth, cid, notas)
    client.post(f"/api/companies/{cid}/apuracao", json={}, headers=auth)
    itens = {i["nf"]: i for i in client.get(f"/api/companies/{cid}/items", headers=auth).get_json()["itens"]}
    assert itens["1"]["icms_st"] == 295.11 and not itens["1"]["definitivo"]
    assert any(a["codigo"] == "NCM_CEST_DIVERGENTE" for a in itens["1"]["avisos"])
    assert itens["2"]["icms_st"] is None and not itens["2"]["definitivo"]


def test_csosn_202_calcula_por_nota_e_exclui(app, client, auth, company):
    seed_base_autopecas()
    cid = company["id"]
    simples = dict(ncm="87083090", cest="0107500", csosn="202", vbc="0.00", picms="0.00", vicms="0.00")
    notas = [("1.xml", make_nfe(1, [dict(ncm="87083090", cest="0107500")])),
             ("2.xml", make_nfe(2, [simples, {**simples, "cprod": "P2", "vprod": "500.00", "vfrete": "0.00", "vipi": "0.00"}]))]
    _upload(client, auth, cid, notas)
    client.post(f"/api/companies/{cid}/apuracao", json={}, headers=auth)
    itens = [i for i in client.get(f"/api/companies/{cid}/items", headers=auth).get_json()["itens"] if i["nf"] == "2"]
    assert len(itens) == 2 and all(i["cst"] == "202" and i["icms_st"] is not None for i in itens)
    assert all(any(a["codigo"] == "CST_INCOMPATIVEL" for a in i["avisos"]) for i in itens)
    # Simples: MVA original 71,78%, sem dedução (sem ICMS destacado)
    # item 1: 1150 x 1,7178 = 1975,47; x 19,5% = 385,22 | item 2: 500 x 1,7178 = 858,90; x 19,5% = 167,49
    por = {r["numero"]: r for r in client.get(f"/api/companies/{cid}/apuracao/por-nota", headers=auth).get_json()}
    assert por["2"]["icms_st_preliminar"] == 552.71 and por["2"]["itens_calculados"] == 2
    assert por["1"]["icms_st_preliminar"] == 295.11 and por["1"]["icms_st_total"] == 295.11
    inv = {i["numero"]: i for i in client.get(f"/api/companies/{cid}/invoices", headers=auth).get_json()}
    assert inv["2"]["icms_st_apurado"] == 552.71
    # excluir a nota 2 tira itens e cálculos; a nota pode ser enviada de novo
    r = client.delete(f"/api/companies/{cid}/invoices/{inv['2']['id']}", headers=auth)
    assert r.status_code == 200 and r.get_json()["numero"] == "2"
    assert {i["nf"] for i in client.get(f"/api/companies/{cid}/items", headers=auth).get_json()["itens"]} == {"1"}
    assert [r["numero"] for r in client.get(f"/api/companies/{cid}/apuracao/por-nota", headers=auth).get_json()] == ["1"]
    res = _upload(client, auth, cid, [notas[1]]).get_json()
    assert res["resumo"].get("OK") == 1
    x = client.get(f"/api/companies/{cid}/export/xlsx", headers=auth)
    assert x.status_code == 200


def test_analista_nao_valida_base(app, client, auth):
    from conftest import register
    seed_base_autopecas()
    analyst = register(client, "analista2@teste.com")
    assert client.post("/api/tax/base-autopecas/validar", json={"confirmo": True}, headers=analyst).status_code == 403


def test_editar_item_da_base_mantem_marca(client, auth):
    client.post("/api/tax/base-autopecas/carregar", json={}, headers=auth)
    c = client.get("/api/tax/classifications?ncm=8708", headers=auth).get_json()[0]
    r = client.put(f"/api/tax/classifications/{c['id']}", json={"observacoes": "minha nota", "cest": None, "situacao": "PENDENTE"}, headers=auth)
    assert r.status_code == 200
    assert r.get_json()["observacoes"].startswith("[Base legal v1]")
    base = client.get("/api/tax/base-autopecas", headers=auth).get_json()
    assert base["linhas"] == 154
