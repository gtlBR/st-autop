"""Testes do motor. ATENÇÃO: todos os percentuais abaixo são VALORES DE TESTE TÉCNICO, não parâmetros legais.
Os resultados esperados vêm de aritmética conferida à mão sobre a ESTRUTURA do cálculo; não validam legislação."""
from datetime import date
from decimal import Decimal as D

import pytest

from app.tax_engine import (ItemInput, ParamRule, Rule, aliquota_interestadual_legal, calculate_item, classify_item, mva_ajustada,
                            params_fingerprint, q2)


def param(**kw):
    base = dict(id=1, versao=1, uf_origem="SC", uf_destino="PR", mva_original=D("0.40"), mva_ajustada_fixa=None,
                aliquota_interna=D("0.20"), aliquota_interestadual=None, modalidade="DESTINATARIO_MVA_AJUSTADA",
                usa_mva_ajustada=True, ipi_integra_base=True, deducao_icms="MENOR_ENTRE_DESTACADO_E_LEGAL",
                fundamentacao="TESTE TECNICO", vigencia_inicio=date(2020, 1, 1), vigencia_fim=None, validado=True)
    base.update(kw)
    return ParamRule(**base)


def rule(params=None, **kw):
    base = dict(classification_id=1, ncm="8708", cest="0100100", descricao_legal="Freios", palavras_chave=["freio"],
                situacao="CONFIRMADO", destinacao="REVENDA", params=params if params is not None else [param()])
    base.update(kw)
    return Rule(**base)


def item(**kw):
    base = dict(uf_origem="SC", uf_destino="PR", regime="LUCRO_REAL", finalidade="REVENDA", ncm="87083090", cest="0100100",
                cfop="6102", cst="00", origem="0", descricao="PASTILHA DE FREIO", data_emissao=date(2026, 3, 10),
                v_prod=D("1000.00"), v_frete=D("50.00"), v_ipi=D("100.00"), v_bc_icms=D("1050.00"), v_icms=D("126.00"),
                p_icms=D("12"))
    base.update(kw)
    return ItemInput(**base)


def run(it, rules):
    cls = classify_item(it, rules)
    return cls, calculate_item(it, cls)


# --- MVA ---
def test_mva_ajustada_formula():
    assert mva_ajustada(D("0.40"), D("0.12"), D("0.20")) == D("0.540000")
    assert mva_ajustada(D("0.40"), D("0.04"), D("0.20")) == D("0.680000")  # (1.4*0.96/0.8)-1


def test_aliquota_interestadual_legal():
    assert aliquota_interestadual_legal("SC", "PR", "0")[0] == D("0.12")
    assert aliquota_interestadual_legal("SC", "PR", "1")[0] == D("0.04")
    assert aliquota_interestadual_legal("SC", "BA", "0")[0] == D("0.07")
    assert aliquota_interestadual_legal("ES", "BA", "0")[0] == D("0.12")  # ES não é S/SE para a regra dos 7%


# --- cálculo completo (conferido à mão): BC=1150; MVAaj=0.54; BCST=1771.00; ICMS bruto=354.20; dedução 126 → 228.20 ---
def test_calculo_completo_definitivo():
    cls, c = run(item(), [rule()])
    assert cls["classificacao"] == "CONFIRMADO"
    assert c["definitivo"] and c["base_origem"] == D("1150.00") and c["base_st"] == D("1771.00")
    assert c["icms_proprio"] == D("126.00") and c["icms_st"] == D("228.20")
    m = c["memoria"]
    assert m["parametro_versao"] == 1 and m["vigencia"].startswith("2020-01-01") and m["resultado_validacao"] == "VALIDADO"
    for k in ("valor_mercadoria", "frete", "seguro", "outras_despesas", "ipi", "mva_utilizada", "aliquota_interna", "base_st",
              "icms_dedutivel", "icms_st", "formula_icms_st", "fundamentacao"):
        assert k in m


def test_ipi_nao_integra_base():
    _, c = run(item(), [rule(params=[param(ipi_integra_base=False)])])
    assert c["base_origem"] == D("1050.00") and c["base_st"] == D("1617.00")  # 1050*1.54
    assert c["icms_st"] == q2(D("1617.00") * D("0.20")) - D("126.00")  # 323.40-126 = 197.40


def test_mva_original_sem_ajuste():
    _, c = run(item(), [rule(params=[param(usa_mva_ajustada=False)])])
    assert c["mva"] == D("0.40") and c["base_st"] == D("1610.00") and c["icms_st"] == D("196.00")  # 322-126


def test_deducao_menor_entre_destacado_e_legal():
    # destacado a maior (15%) → deduz só o legal (12% de 1050 = 126)
    _, c = run(item(v_icms=D("157.50"), p_icms=D("15")), [rule()])
    assert c["icms_proprio"] == D("126.00")
    _, c2 = run(item(v_icms=D("100.00")), [rule()])
    assert c2["icms_proprio"] == D("100.00") and c2["icms_st"] == D("254.20")


def test_deducao_nenhuma_e_resultado_negativo_zerado():
    _, c = run(item(), [rule(params=[param(deducao_icms="NENHUMA")])])
    assert c["icms_proprio"] == D("0.00") and c["icms_st"] == D("354.20")
    _, n = run(item(v_icms=D("900.00")), [rule(params=[param(deducao_icms="ICMS_DESTACADO")])])
    assert n["icms_st"] == D("0.00") and n["memoria"]["observacao"]


def test_importado_usa_4_porcento():
    _, c = run(item(origem="1"), [rule()])
    assert c["aliq_inter"] == D("0.04") and c["mva"] == D("0.680000")


def test_arredondamento_half_up():
    assert q2(D("1.005")) == D("1.01") and q2(D("1.004")) == D("1.00") and q2(D("2.675")) == D("2.68")
    _, c = run(item(v_prod=D("33.33"), v_frete=D("0"), v_ipi=D("0"), v_bc_icms=D("0"), v_icms=D("0")), [rule()])
    assert c["base_st"] == q2(D("33.33") * D("1.54")) == D("51.33")
    assert c["icms_st"] == D("10.27")  # 51.33*0.2=10.266


# --- validação jurídica ---
def test_parametro_nao_validado_gera_apenas_preliminar():
    cls, c = run(item(), [rule(params=[param(validado=False)])])
    assert cls["classificacao"] == "CONFIRMADO" and c["calculado"] and c["definitivo"] is False
    assert "PRELIMINAR" in c["memoria"]["tipo"] and c["memoria"]["resultado_validacao"].startswith("PENDENTE")


def test_classificacao_pendente_nao_e_definitiva():
    cls, c = run(item(), [rule(situacao="PENDENTE")])
    assert cls["classificacao"] == "PENDENTE" and c["definitivo"] is False


# --- enquadramento ---
def test_ncm_nao_localizado():
    cls, c = run(item(ncm="12345678"), [rule()])
    assert cls["classificacao"] == "NAO_LOCALIZADO" and not c["calculado"]
    assert "não implica" in cls["motivos"][0]


def test_cest_ausente_e_divergente_calcula_pelo_ncm_com_aviso():
    cls, c = run(item(cest=None), [rule()])
    assert cls["classificacao"] == "CONFIRMADO" and cls["cest_ausente"] and "CEST ausente" in cls["avisos"][0]
    assert c["calculado"] and c["icms_st"] == D("228.20")
    cls, c = run(item(cest="9999999"), [rule()])
    assert cls["divergencia_cest"] and "diverge" in cls["avisos"][0] and c["icms_st"] == D("228.20")


def test_remetente_simples_usa_mva_original():
    # CSOSN 202 sem ST destacado: BC 1150 x (1 + 0,40) = 1610,00; x 20% = 322,00; dedução = menor(0, 126) = 0 -> 322,00
    cls, c = run(item(cst="202", v_icms=D("0"), v_bc_icms=D("0"), p_icms=D("0")), [rule()])
    assert c["mva"] == D("0.40") and c["base_st"] == D("1610.00") and c["icms_st"] == D("322.00")
    assert c["memoria"]["remetente_simples_nacional"] is True and "Simples" in c["memoria"]["mva_formula"]


def test_descricao_incompativel():
    cls, c = run(item(descricao="BOLA DE FUTEBOL"), [rule()])
    assert cls["classificacao"] == "PENDENTE" and any("Descrição" in m for m in cls["motivos"])
    assert c["definitivo"] is False


def test_destinacao_diferente():
    cls, _ = run(item(finalidade="CONSUMO"), [rule()])
    assert cls["classificacao"] == "PENDENTE"


def test_nao_enquadrado_cadastrado():
    cls, c = run(item(), [rule(situacao="NAO_ENQUADRADO")])
    assert cls["classificacao"] == "NAO_ENQUADRADO" and not c["calculado"]


def test_ncm_mais_especifico_prevalece():
    gen = rule(ncm="8708", cest=None, palavras_chave=[], classification_id=1, params=[param(id=1, aliquota_interna=D("0.10"))])
    esp = rule(ncm="87083090", cest=None, palavras_chave=[], classification_id=2, params=[param(id=2, aliquota_interna=D("0.20"))])
    cls, _ = run(item(), [gen, esp])
    assert cls["rule"].classification_id == 2


# --- vigência ---
def test_vigencia_por_data_de_emissao():
    p_old = param(id=1, vigencia_inicio=date(2020, 1, 1), vigencia_fim=date(2025, 12, 31), aliquota_interna=D("0.18"))
    p_new = param(id=2, versao=2, vigencia_inicio=date(2026, 1, 1), aliquota_interna=D("0.20"))
    r = rule(params=[p_old, p_new])
    assert classify_item(item(data_emissao=date(2025, 6, 1)), [r])["param"].id == 1
    assert classify_item(item(data_emissao=date(2026, 1, 1)), [r])["param"].id == 2
    cls = classify_item(item(data_emissao=date(2019, 12, 31)), [r])
    assert cls["classificacao"] == "PENDENTE" and cls["param"] is None


# --- ST destacado ---
def test_st_destacado_nao_gera_valor_devido_mas_calcula_para_conferencia():
    cls, c = run(item(v_icms_st=D("228.20"), v_bc_icms_st=D("1771.00")), [rule()])
    assert c["retido_origem"] is True and c["memoria"]["modo"].startswith("CONFERENCIA")
    assert c["icms_st"] == D("228.20")


def test_parametro_incompleto():
    _, c = run(item(), [rule(params=[param(aliquota_interna=None)])])
    assert not c["calculado"]


def test_fingerprint_muda_com_parametro():
    a = params_fingerprint([rule()])
    b = params_fingerprint([rule(params=[param(aliquota_interna=D("0.21"))])])
    assert a != b and a == params_fingerprint([rule()])


# --- cenários dependentes de confirmação jurídica ---
@pytest.mark.skip(reason="PENDENTE DE VALIDAÇÃO JURÍDICA: texto do art. 11 do Anexo IX RICMS/PR não confirmado; sem resultado esperado oficial.")
def test_art11_destinatario_sc_pr_resultado_oficial():
    raise AssertionError


@pytest.mark.skip(reason="PENDENTE DE VALIDAÇÃO JURÍDICA: MVA/alíquota interna por item (Res. SEFA 571/2019) não carregadas.")
def test_mva_por_cest_resolucao_571():
    raise AssertionError
