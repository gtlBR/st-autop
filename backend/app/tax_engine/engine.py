"""Motor tributário ICMS-ST — independente de Flask/banco.

PRINCÍPIOS
- Nenhum percentual (MVA, alíquota interna) está no código: vêm de ParamRule (banco/Excel),
  cada um com fundamentação, vigência e flag `validado` (validação jurídica humana).
- Cálculo DEFINITIVO só ocorre com classificação confirmada + parâmetro validado + dados completos.
  Com parâmetro não validado, gera apenas SIMULAÇÃO PRELIMINAR (definitivo=False), nunca somada ao total apurado.
- Todo valor monetário em Decimal; arredondamento ROUND_HALF_UP a 2 casas (centavos) na base e no imposto.
"""
import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass, field, asdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

ENGINE_VERSION = "2.0.0"
CENT = Decimal("0.01")
MVA_AJ_PLACES = Decimal("0.000001")  # 4 casas em % — PENDENTE de confirmação jurídica (ver docs/LEGISLACAO.md)
S_SE = {"SP", "RJ", "MG", "PR", "SC", "RS"}
IMPORTADO = {"1", "2", "3", "8"}  # Res. Senado 13/2012 → 4%
CSOSN = {"101", "102", "103", "201", "202", "203", "300", "400", "500", "900"}  # remetente do Simples Nacional


def remetente_simples(cst: Optional[str], crt: Optional[str] = None) -> bool:
    """O XML traz CSOSN (3 dígitos) em vez de CST quando o emitente é do Simples Nacional (CRT 1)."""
    return (cst or "").strip() in CSOSN or (crt or "").strip() == "1"


def q2(v: Decimal) -> Decimal:
    return Decimal(v).quantize(CENT, rounding=ROUND_HALF_UP)


def D(v) -> Decimal:
    return v if isinstance(v, Decimal) else Decimal(str(v if v is not None else 0))


@dataclass
class ItemInput:
    uf_origem: str
    uf_destino: str
    regime: str
    finalidade: str  # REVENDA
    ncm: str
    cest: Optional[str]
    cfop: Optional[str]
    cst: Optional[str]
    origem: Optional[str]
    descricao: str
    data_emissao: date
    v_prod: Decimal
    v_desc: Decimal = Decimal("0")
    v_frete: Decimal = Decimal("0")
    v_seg: Decimal = Decimal("0")
    v_outro: Decimal = Decimal("0")
    v_ipi: Decimal = Decimal("0")
    v_bc_icms: Decimal = Decimal("0")
    v_icms: Decimal = Decimal("0")
    p_icms: Decimal = Decimal("0")
    v_icms_st: Decimal = Decimal("0")
    v_bc_icms_st: Decimal = Decimal("0")
    st_retido_anterior: bool = False  # ST lido de vICMSSTRet (CST 60 / CSOSN 500)
    crt: Optional[str] = None         # CRT do emitente (1 = Simples Nacional)


@dataclass
class ParamRule:
    """Parâmetro tributário com vigência (linha de tax_parameters)."""
    id: int
    versao: int
    uf_origem: Optional[str]   # legado: não é mais usado no enquadramento (UFs vêm da nota)
    uf_destino: Optional[str]
    mva_original: Optional[Decimal]
    mva_ajustada_fixa: Optional[Decimal]
    aliquota_interna: Optional[Decimal]
    aliquota_interestadual: Optional[Decimal]
    modalidade: str
    usa_mva_ajustada: bool
    ipi_integra_base: bool
    deducao_icms: str
    fundamentacao: str
    vigencia_inicio: date
    vigencia_fim: Optional[date]
    validado: bool


@dataclass
class Rule:
    """Enquadramento (tax_classifications) + parâmetros."""
    classification_id: int
    ncm: str
    cest: Optional[str]
    descricao_legal: str
    palavras_chave: list
    situacao: str  # CONFIRMADO | PENDENTE | NAO_ENQUADRADO
    destinacao: str
    item_convenio_142: Optional[str] = None
    item_anexo_ix: Optional[str] = None
    params: list = field(default_factory=list)


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s)


def operacao_interna(uf_origem: Optional[str], uf_destino: Optional[str]) -> bool:
    return bool(uf_origem) and uf_origem == uf_destino


def aliquota_interestadual_legal(uf_origem: str, uf_destino: str, origem_mercadoria: Optional[str]):
    """Alíquota interestadual legal, sempre derivada das UFs da nota e da origem da mercadoria (nunca cadastrada por linha):
    4% importados (origem 1, 2, 3 ou 8 — Res. Senado 13/2012); 7% de S/SE (exceto ES) para N/NE/CO/ES; 12% nas demais."""
    if origem_mercadoria in IMPORTADO:
        return Decimal("0.04"), "Res. Senado 13/2012 (origem da mercadoria importada)"
    if uf_origem in S_SE and uf_destino not in S_SE:
        return Decimal("0.07"), "Res. Senado 22/1989 (S/SE → N/NE/CO/ES)"
    return Decimal("0.12"), "Res. Senado 22/1989 (demais operações interestaduais)"


def mva_ajustada(mva_original: Decimal, aliq_inter: Decimal, aliq_interna: Decimal) -> Decimal:
    """MVA_AJUSTADA = ((1+MVA)*(1-ALQ_INTER)/(1-ALQ_INTERNA)) - 1  (fórmula do art. 1º, §5º, Anexo IX RICMS/PR)."""
    r = ((1 + D(mva_original)) * (1 - D(aliq_inter)) / (1 - D(aliq_interna))) - 1
    return r.quantize(MVA_AJ_PLACES, rounding=ROUND_HALF_UP)


def classify_item(item: ItemInput, rules: list) -> dict:
    """Enquadra o item. Retorna {classificacao, rule, param, motivos[]}.
    classificacao ∈ CONFIRMADO | PENDENTE | NAO_LOCALIZADO | NAO_ENQUADRADO.
    Ausência na tabela NÃO significa que a mercadoria não esteja sujeita à ST."""
    ncm = (item.ncm or "").strip()
    cands = [r for r in rules if ncm and ncm.startswith(r.ncm)]
    if not cands:
        return {"classificacao": "NAO_LOCALIZADO", "rule": None, "param": None, "avisos": [],
                "motivos": ["NCM não localizado na tabela cadastrada — não implica ausência de ST; requer análise."]}
    cands.sort(key=lambda r: (len(r.ncm), 1 if r.cest else 0), reverse=True)
    motivos, avisos = [], []
    divergencia_cest = cest_ausente = False
    # O produto é identificado pelo NCM. O CEST serve para escolher entre candidatos e, se divergir,
    # gera apenas aviso na linha (o cálculo segue pelo NCM).
    chosen = next((r for r in cands if r.cest and item.cest and r.cest == item.cest), None)
    if chosen is None:
        chosen = next((r for r in cands if not r.cest), None) or cands[0]
        if chosen.cest:
            if not item.cest:
                cest_ausente = True
                avisos.append(f"CEST ausente no XML; o cadastro deste NCM indica CEST {chosen.cest}. Cálculo feito pelo NCM.")
            else:
                divergencia_cest = True
                avisos.append(f"CEST do XML ({item.cest}) diverge do cadastro para este NCM ({chosen.cest}). Cálculo feito pelo NCM.")
    extra = {"avisos": avisos, "divergencia_cest": divergencia_cest, "cest_ausente": cest_ausente}
    if chosen.palavras_chave:
        d = _norm(item.descricao)
        if not any(_norm(k) in d for k in chosen.palavras_chave):
            motivos.append("Descrição do item não corresponde à descrição legal cadastrada.")
    if chosen.destinacao and item.finalidade and chosen.destinacao != item.finalidade:
        motivos.append(f"Destinação ({item.finalidade}) diferente da cadastrada ({chosen.destinacao}).")
    if chosen.situacao == "NAO_ENQUADRADO" and not motivos:
        return {"classificacao": "NAO_ENQUADRADO", "rule": chosen, "param": None,
                "motivos": ["Enquadramento cadastrado como NÃO sujeito à ST."], **extra}
    if chosen.situacao != "CONFIRMADO":
        motivos.append("Enquadramento cadastrado com situação pendente de validação.")
    # vigência / parâmetro — o cadastro é único por NCM/CEST; as UFs da nota não filtram o parâmetro
    d0 = item.data_emissao
    pars = [p for p in chosen.params if p.vigencia_inicio <= d0 and (p.vigencia_fim is None or d0 <= p.vigencia_fim)]
    param = None
    if pars:
        ini = max(p.vigencia_inicio for p in pars)
        mais_recentes = [p for p in pars if p.vigencia_inicio == ini]
        if len({param_valores(p) for p in mais_recentes}) > 1:
            extra["conflito_parametros"] = True
            motivos.append("Há mais de um parâmetro vigente com valores diferentes para este NCM/CEST "
                           "(conflito da migração ou cadastro em duplicidade): revise o cadastro.")
        else:
            param = max(mais_recentes, key=lambda p: (p.validado, p.versao))
    else:
        motivos.append("Nenhum parâmetro tributário (MVA/alíquota interna) vigente na data de emissão para este NCM/CEST.")
    extra["sem_parametro"] = param is None
    if motivos:
        return {"classificacao": "PENDENTE", "rule": chosen, "param": param, "motivos": motivos, **extra}
    return {"classificacao": "CONFIRMADO", "rule": chosen, "param": param, "motivos": [], **extra}


def param_valores(p: ParamRule):
    return (str(p.mva_original), str(p.mva_ajustada_fixa), str(p.aliquota_interna), p.usa_mva_ajustada,
            p.ipi_integra_base, p.deducao_icms, p.modalidade, p.validado)


def calculate_item(item: ItemInput, cls: dict) -> dict:
    """Calcula ICMS-ST (responsabilidade do destinatário / estrutura geral) com memória completa.
    Retorna dict com: calculado(bool), definitivo(bool), valores e `memoria`."""
    rule, param = cls.get("rule"), cls.get("param")
    out = {"calculado": False, "definitivo": False, "motivo_nao_calculo": None}
    retido = bool(item.v_icms_st and item.v_icms_st > 0)  # ST destacado: cálculo só p/ conferência (sem duplicar tributação)
    if param is None or cls["classificacao"] not in ("CONFIRMADO", "PENDENTE") or rule is None:
        out["motivo_nao_calculo"] = "Sem enquadramento/parâmetro vigente — cálculo não realizado."
        return out
    if param.aliquota_interna is None or (param.mva_original is None and param.mva_ajustada_fixa is None):
        out["motivo_nao_calculo"] = "Parâmetro incompleto (alíquota interna/MVA ausentes) — cálculo não realizado."
        return out
    # Classificação PENDENTE (descrição, destinação ou cadastro não validado) ainda é calculada,
    # como simulação preliminar (definitivo=False), para o usuário ver o valor com o aviso na linha.

    valor_operacao = D(item.v_prod) - D(item.v_desc)
    despesas = D(item.v_frete) + D(item.v_seg) + D(item.v_outro)
    ipi_in = D(item.v_ipi) if param.ipi_integra_base else Decimal("0")
    bc_origem = q2(valor_operacao + despesas + ipi_in)

    aq_int = D(param.aliquota_interna)
    interna = operacao_interna(item.uf_origem, item.uf_destino)
    if interna:
        aq_inter, aq_inter_fonte = aq_int, f"Operação interna ({item.uf_origem} → {item.uf_destino}): usa a alíquota interna"
    else:
        aq_inter, aq_inter_fonte = aliquota_interestadual_legal(item.uf_origem, item.uf_destino, item.origem)
    simples = remetente_simples(item.cst, item.crt)
    mo = param.mva_original
    if param.usa_mva_ajustada and param.mva_ajustada_fixa is not None and not interna and not simples:
        mva, mva_tipo = D(param.mva_ajustada_fixa), "MVA_AJUSTADA_FIXA"
        mva_formula = f"MVA ajustada informada no cadastro: {mva}"
    elif mo is None:
        mva, mva_tipo = D(param.mva_ajustada_fixa), "MVA_AJUSTADA_FIXA"
        mva_formula = f"MVA original ausente; usada a MVA ajustada informada no cadastro: {mva}"
    elif interna:
        mva, mva_tipo = D(mo), "MVA_ORIGINAL"
        mva_formula = f"MVA original {mo}: operação interna ({item.uf_origem} → {item.uf_destino}), não há ajuste"
    elif not param.usa_mva_ajustada:
        mva, mva_tipo = D(mo), "MVA_ORIGINAL"
        mva_formula = f"MVA original {mo}: o cadastro deste NCM indica que não se aplica o ajuste"
    elif simples:
        mva, mva_tipo = D(mo), "MVA_ORIGINAL"
        mva_formula = (f"MVA original {mo}, sem ajuste: remetente do Simples Nacional "
                       f"({'CSOSN ' + item.cst if item.cst in CSOSN else 'CRT 1'}), RICMS/PR Anexo IX, art. 11, §4º (conferir)")
    elif aq_inter == aq_int:
        mva, mva_tipo = D(mo), "MVA_ORIGINAL"
        mva_formula = f"MVA original {mo}: alíquota interestadual ({aq_inter}) igual à interna ({aq_int}), não há ajuste"
    else:
        mva, mva_tipo = mva_ajustada(mo, aq_inter, aq_int), "MVA_AJUSTADA"
        mva_formula = (f"MVA ajustada = [(1 + MVA original) × (1 − alíq. interestadual) ÷ (1 − alíq. interna)] − 1 "
                       f"= [(1 + {mo}) × (1 − {aq_inter}) ÷ (1 − {aq_int})] − 1 = {mva}")
    base_st = q2(bc_origem * (1 + mva))
    icms_bruto = q2(base_st * aq_int)

    bc_proprio = D(item.v_bc_icms) if D(item.v_bc_icms) > 0 else q2(valor_operacao + despesas)
    icms_legal = q2(bc_proprio * aq_inter)
    icms_dest = D(item.v_icms)
    deducao_explicacao = None
    if simples and icms_dest == 0:
        deducao_explicacao = (
            "Remetente do Simples Nacional sem ICMS destacado: com o critério 'menor entre destacado e legal' a dedução é zero, "
            "porque não há ICMS próprio destacado na nota a compensar. É a opção conservadora (resulta no maior ST); "
            "se o seu entendimento for deduzir o ICMS pela alíquota interestadual sobre o valor da mercadoria, "
            "troque o critério do cadastro para 'ICMS legal'. Ponto a validar.")
    ded = {"ICMS_DESTACADO": icms_dest, "ICMS_LEGAL": icms_legal, "NENHUMA": Decimal("0"),
           "MENOR_ENTRE_DESTACADO_E_LEGAL": min(icms_dest, icms_legal)}.get(param.deducao_icms)
    if ded is None:
        out["motivo_nao_calculo"] = f"Critério de dedução desconhecido: {param.deducao_icms}"
        return out
    ded = q2(ded)
    st = q2(icms_bruto - ded)
    nota_neg = None
    if st < 0:
        nota_neg, st = f"Resultado negativo ({st}) zerado.", Decimal("0.00")

    definitivo = bool(cls["classificacao"] == "CONFIRMADO" and param.validado)
    memoria = {
        "motor_versao": ENGINE_VERSION,
        "tipo": "DEFINITIVO" if definitivo else "SIMULAÇÃO PRELIMINAR — parâmetro/classificação NÃO validado juridicamente",
        "modalidade": param.modalidade,
        "valor_mercadoria": str(item.v_prod), "desconto": str(item.v_desc), "valor_operacao": str(q2(valor_operacao)),
        "frete": str(item.v_frete), "seguro": str(item.v_seg), "outras_despesas": str(item.v_outro),
        "ipi": str(item.v_ipi), "ipi_integra_base": param.ipi_integra_base, "ipi_considerado": str(ipi_in),
        "base_origem": str(bc_origem),
        "mva_original": str(param.mva_original) if param.mva_original is not None else None,
        "mva_utilizada": str(mva), "mva_formula": mva_formula, "usa_mva_ajustada": param.usa_mva_ajustada,
        "mva_tipo": mva_tipo, "uf_origem": item.uf_origem, "uf_destino": item.uf_destino, "operacao_interna": interna,
        "origem_mercadoria": item.origem, "deducao_explicacao": deducao_explicacao,
        "aliquota_interestadual": str(aq_inter), "aliquota_interestadual_fonte": aq_inter_fonte,
        "aliquota_interna": str(aq_int),
        "base_st": str(base_st), "formula_base_st": f"{bc_origem} * (1 + {mva})",
        "icms_st_bruto": str(icms_bruto), "formula_icms_bruto": f"{base_st} * {aq_int}",
        "criterio_deducao": param.deducao_icms, "icms_destacado_nf": str(icms_dest), "icms_legal_calculado": str(icms_legal),
        "icms_dedutivel": str(ded), "icms_st": str(st), "formula_icms_st": f"{icms_bruto} - {ded}",
        "observacao": nota_neg,
        "fundamentacao": param.fundamentacao, "parametro_id": param.id, "parametro_versao": param.versao,
        "vigencia": f"{param.vigencia_inicio.isoformat()} a {param.vigencia_fim.isoformat() if param.vigencia_fim else 'vigente'}",
        "parametro_validado_juridicamente": param.validado,
        "enquadramento": {"ncm": rule.ncm, "cest": rule.cest, "descricao_legal": rule.descricao_legal,
                          "item_convenio_142_2018": rule.item_convenio_142, "item_anexo_ix": rule.item_anexo_ix},
        "arredondamento": "ROUND_HALF_UP, 2 casas na base e no imposto; MVA ajustada com 6 casas decimais (fração)",
        "retido_origem": retido, "icms_st_destacado_nf": str(item.v_icms_st or 0),
        "cst_csosn": item.cst, "remetente_simples_nacional": simples,
        "modo": "CONFERENCIA_DO_ST_DESTACADO (valor devido pelo destinatário = 0 para evitar duplicidade)" if retido else "APURACAO_DESTINATARIO",
        "resultado_validacao": "VALIDADO" if definitivo else "PENDENTE DE VALIDAÇÃO JURÍDICA",
    }
    out.update(calculado=True, retido_origem=retido, definitivo=definitivo, modalidade=param.modalidade, base_origem=bc_origem, mva=mva,
               aliq_interna=aq_int, aliq_inter=aq_inter, base_st=base_st, icms_proprio=ded, icms_st=st, memoria=memoria)
    return out


def params_fingerprint(rules: list) -> str:
    payload = []
    for r in rules:
        for p in r.params:
            d = asdict(p)
            d.update(ncm=r.ncm, cest=r.cest)
            payload.append(d)
    payload.sort(key=lambda x: x["id"])
    return hashlib.sha256(json.dumps(payload, default=str, sort_keys=True).encode()).hexdigest()


SITUACOES = {
    "CALCULADO": "Calculado",
    "PENDENTE_VALIDACAO": "Calculado como prévia: pendente por falta de validação",
    "ST_DESTACADO": "ICMS-ST já destacado na nota",
    "ST_RETIDO_ANTERIOR": "ICMS-ST retido anteriormente",
    "PENDENTE_SEM_CADASTRO": "Pendente por falta de cadastro do NCM",
    "PENDENTE_SEM_PARAMETRO": "Pendente por falta de parâmetro (MVA/alíquota)",
    "NAO_SUJEITO": "Cadastrado como não sujeito à ST",
}
SITUACOES_PENDENTES = {"PENDENTE_SEM_CADASTRO", "PENDENTE_SEM_PARAMETRO", "PENDENTE_VALIDACAO"}


def _brl(v) -> str:
    s = f"{q2(D(v)):,.2f}"
    return "R$ " + s.replace(",", "X").replace(".", ",").replace("X", ".")


def situacao_calculo(item: ItemInput, cls: dict, calc: dict) -> tuple:
    """Diz, sem exagero, o que de fato aconteceu com o item. Retorna (código, texto)."""
    st_nf = D(item.v_icms_st)
    if st_nf > 0:
        if item.st_retido_anterior:
            return "ST_RETIDO_ANTERIOR", (f"ICMS-ST retido anteriormente ({_brl(st_nf)}, informado no XML): "
                                         "nada a recolher pelo destinatário nesta entrada.")
        return "ST_DESTACADO", f"ICMS-ST já destacado na nota ({_brl(st_nf)}): nada a recolher pelo destinatário."
    c = cls.get("classificacao")
    if c == "NAO_ENQUADRADO":
        return "NAO_SUJEITO", "Cadastrado como não sujeito à ST: não há ICMS-ST a recolher."
    if c == "NAO_LOCALIZADO" or not cls.get("rule"):
        return "PENDENTE_SEM_CADASTRO", (f"Pendente por falta de cadastro: o NCM {item.ncm or '—'}"
                                         f"{' / CEST ' + item.cest if item.cest else ''} não está no cadastro tributário. "
                                         "Nenhum valor foi calculado.")
    if not calc.get("calculado"):
        motivo = calc.get("motivo_nao_calculo") or ""
        extra = " ".join(m for m in cls.get("motivos", []) if "parâmetro" in m.lower())
        return "PENDENTE_SEM_PARAMETRO", ("Pendente por falta de parâmetro: " + (extra or motivo) + " Nenhum valor foi calculado.").strip()
    if calc.get("definitivo"):
        return "CALCULADO", f"Calculado: ICMS-ST de {_brl(calc['icms_st'])} devido pelo destinatário."
    return "PENDENTE_VALIDACAO", (f"Calculado como prévia ({_brl(calc['icms_st'])}), pendente por falta de validação: "
                                  "o cadastro deste NCM ainda não foi validado ou há divergência no enquadramento.")
