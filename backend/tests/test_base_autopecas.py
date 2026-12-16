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
        assert (p.uf_origem, p.uf_destino) == ("SC", "PR")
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


def test_cest_errado_e_data_sem_parametro_ficam_pendentes(app, client, auth, company):
    seed_base_autopecas()
    cid = company["id"]
    notas = [("1.xml", make_nfe(1, [dict(ncm="87083090", cest="0100100")])),               # CEST de catalisador em NCM 8708
             ("2.xml", make_nfe(2, [dict(ncm="87083090", cest="0107500")], dh="2024-01-10T10:00:00-03:00"))]  # antes de 13/03/2024
    _upload(client, auth, cid, notas)
    client.post(f"/api/companies/{cid}/apuracao", json={}, headers=auth)
    itens = client.get(f"/api/companies/{cid}/items", headers=auth).get_json()["itens"]
    assert len(itens) == 2
    for i in itens:
        assert not i["definitivo"] and i["icms_st"] is None


def test_analista_nao_valida_base(app, client, auth):
    from conftest import register
    seed_base_autopecas()
    analyst = register(client, "analista2@teste.com")
    assert client.post("/api/tax/base-autopecas/validar", json={"confirmo": True}, headers=analyst).status_code == 403
