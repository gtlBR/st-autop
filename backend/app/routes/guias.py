"""Preparação de guia de ICMS-ST (GR-PR ou GNRE) a partir do cálculo, e registro LOCAL da guia gerada pelo usuário.

O ST AutoPR NÃO gera guia, código de barras, linha digitável nem Pix, e não acessa o portal: ele só organiza os dados
para o usuário conferir e digitar/colar no portal oficial. Códigos de receita e vencimento são SUGESTÕES editáveis.
"""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from flask import Blueprint, g, jsonify, request

from ..extensions import db
from ..models import AppSetting, GuiaRegistro, Invoice
from ..utils.auth import company_required
from .invoices import resumo_por_nota

bp = Blueprint("guias", __name__, url_prefix="/api/companies/<int:company_id>/guias")

TIPOS = ("GR-PR", "GNRE")
ESCOPOS = ("PERIODO", "OPERACAO")

# Sugestões de código de receita. NENHUMA foi confirmada para o caso do destinatário paranaense: ficam editáveis,
# com aviso para conferir. Fontes: lista de códigos da página "Instruções de preenchimento da GR-PR" (SEFA/PR) e
# a tabela de receitas da GNRE (portal da SEFAZ/RJ, "GNRE simples").
SUGESTOES = {
    "GR-PR": {
        "PERIODO": {"codigo": "101-5", "descricao": "Regime Mensal de Apuração - EFD/ICMS, GIA-ST ou DeSTDA",
                    "nota": "Código da GR-PR para recolhimento mensal. Não confirmamos que vale para o ICMS-ST devido pelo destinatário."},
        "OPERACAO": {"codigo": "122-8", "descricao": "Recolhimento Antecipado - Entradas de Outros Estados",
                     "nota": "Código da GR-PR para recolhimento antecipado na entrada. Não confirmamos que vale para o ICMS-ST."},
    },
    "GNRE": {
        "PERIODO": {"codigo": "100048", "descricao": "ICMS Substituição Tributária por Apuração",
                    "nota": "Código da tabela nacional da GNRE (10004-8)."},
        "OPERACAO": {"codigo": "100099", "descricao": "ICMS Substituição Tributária por Operação",
                     "nota": "Código da tabela nacional da GNRE (10009-9)."},
    },
}
PORTAIS = {
    "GR-PR": {"nome": "emissão de GR-PR da Sefa PR", "botao": "Abrir emissão da GR-PR", "url": "https://emitirgrpr.sefa.pr.gov.br/arrecadacao/emitir/guiatela"},
    "GNRE": {"nome": "página da GNRE na Fazenda PR", "botao": "Abrir página da GNRE", "url": "https://www.fazenda.pr.gov.br/Pagina/Emissao-da-guia-nacional-de-recolhimento-de-tributos-estaduais-GNRE"},
}
DIA_VENCIMENTO_MENSAL = 9  # sugestão, ver vencimento_sugerido()


def f(v):
    return float(v) if v is not None else None


def competencia_da_nota(inv) -> str | None:
    d = inv.data_entrada or inv.data_emissao
    return d.strftime("%Y-%m") if d else None


def fmt_comp(c: str) -> str:
    return f"{c[5:7]}/{c[:4]}" if c else ""


def fmt_cnpj(c: str) -> str:
    c = c or ""
    return f"{c[:2]}.{c[2:5]}.{c[5:8]}/{c[8:12]}-{c[12:]}" if len(c) == 14 else c


def vencimento_sugerido(escopo: str, competencia: str | None, hoje: date | None = None):
    """Data SUGERIDA, nunca afirmada como prazo legal. Por operação: hoje. Mensal: dia 9 do mês seguinte (ou hoje, se já passou)."""
    hoje = hoje or date.today()
    if escopo == "OPERACAO" or not competencia:
        return hoje, ("Sugestão: hoje, data em que você prepara a guia. O prazo legal depende da sua hipótese de recolhimento; "
                      "confira na legislação ou com seu contador.")
    a, m = int(competencia[:4]), int(competencia[5:7])
    a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    d = date(a, m, DIA_VENCIMENTO_MENSAL)
    txt = (f"Sugestão: dia {DIA_VENCIMENTO_MENSAL} do mês seguinte à competência. Não é o prazo legal confirmado: confira o "
           "calendário de pagamento do ICMS-ST da SEFA/PR ou com seu contador.")
    if d < hoje:
        return hoje, txt + f" A data sugerida ({d.strftime('%d/%m/%Y')}) já passou; coloquei hoje. Se houver atraso, o portal calcula multa e juros."
    return d, txt


def _pendencias_txt(notas) -> str:
    sem_cad = sum(n["itens_sem_cadastro"] for n in notas)
    pend = sum(n["itens_pendentes"] for n in notas)
    nao_ap = sum(n["itens"] - n["itens_apurados"] for n in notas)
    outros = pend - sem_cad - nao_ap
    partes = [f"{sem_cad} sem cadastro" if sem_cad else "", f"{nao_ap} não apurado(s)" if nao_ap else "",
              f"{outros} a validar ou sem parâmetro" if outros > 0 else ""]
    return f"{pend} item(ns) pendente(s) ({', '.join(p for p in partes if p)})"


def avaliar(notas, escopo):
    """Diz se o valor é definitivo (pode preparar a guia) e, se não for, por quê."""
    total = round(sum(n["icms_st_definitivo"] for n in notas), 2)
    previa = round(sum(n["icms_st_total"] for n in notas), 2)
    if not notas:
        return False, "Não há notas nesta referência.", total, previa
    if any(n["itens_pendentes"] for n in notas):
        qtd = sum(1 for n in notas if n["itens_pendentes"])
        if escopo == "OPERACAO":
            alvo = "Esta nota ainda tem"
        elif qtd == 1:
            alvo = "1 nota do período ainda tem"
        else:
            alvo = f"{qtd} notas do período ainda têm"
        return False, (f"{alvo} {_pendencias_txt(notas)}. O valor é uma prévia e não deve ser usado para recolhimento. "
                       "Cadastre e valide os NCMs e apure de novo."), total, previa
    if total <= 0:
        return False, ("Nada a recolher pelo cálculo: o ICMS-ST já veio destacado ou retido no XML, ou o valor apurado é zero."), total, previa
    return True, "", total, previa


def ser_guia(gr):
    return {"id": gr.id, "escopo": gr.escopo, "competencia": gr.competencia, "invoice_id": gr.invoice_id, "nf_numero": gr.nf_numero,
            "nf_chave": gr.nf_chave, "tipo": gr.tipo, "codigo_receita": gr.codigo_receita, "numero": gr.numero,
            "data_emissao": gr.data_emissao.isoformat() if gr.data_emissao else None,
            "vencimento": gr.vencimento.isoformat() if gr.vencimento else None, "valor": f(gr.valor),
            "valor_calculado": f(gr.valor_calculado), "valor_alterado": gr.valor_alterado}


def _situacao_registro(guias, total):
    soma = round(sum(float(x.valor) for x in guias), 2)
    return {"guias": [ser_guia(x) for x in guias], "total_registrado": soma if guias else None,
            "divergente": bool(guias) and abs(soma - total) > 0.005, "diferenca": round(soma - total, 2) if guias else None}


def _notas_por_competencia(company_id):
    notas = resumo_por_nota(company_id)
    comp = {i.id: competencia_da_nota(i) for i in Invoice.query.filter_by(company_id=company_id).all()}
    grupos = {}
    for n in notas:
        n["competencia"] = comp.get(n["invoice_id"])
        grupos.setdefault(n["competencia"], []).append(n)
    return notas, grupos


def _pref_key(company_id):
    return f"guia_ultimo_codigo:{company_id}"


def _prefs(company_id):
    s = db.session.get(AppSetting, _pref_key(company_id))
    return dict(s.value or {}) if s else {}


def _salvar_pref(company_id, tipo, escopo, codigo):
    if tipo not in TIPOS or escopo not in ESCOPOS or not codigo:
        return
    s = db.session.get(AppSetting, _pref_key(company_id)) or AppSetting(key=_pref_key(company_id), value={})
    v = dict(s.value or {})
    v[f"{tipo}:{escopo}"] = str(codigo)[:20]
    v["ultimo_tipo"] = tipo
    s.value = v
    db.session.add(s)


@bp.get("/periodos")
@company_required
def periodos(company_id):
    """Uma linha por competência (mês da entrada, ou da emissão quando o XML não traz a entrada)."""
    _, grupos = _notas_por_competencia(company_id)
    guias = GuiaRegistro.query.filter_by(company_id=company_id, escopo="PERIODO").all()
    out = []
    for c in sorted((k for k in grupos if k), reverse=True):
        ns = grupos[c]
        pronto, motivo, total, previa = avaliar(ns, "PERIODO")
        out.append({"competencia": c, "referencia": fmt_comp(c), "notas": len(ns), "pronto": pronto, "motivo": motivo,
                    "valor": total, "previa": previa, **_situacao_registro([x for x in guias if x.competencia == c], total)})
    return jsonify(out)


@bp.get("")
@company_required
def listar(company_id):
    """Guias registradas por operação (para a tabela por nota), com divergência em relação ao cálculo atual."""
    notas = {n["invoice_id"]: n for n in resumo_por_nota(company_id)}
    guias = GuiaRegistro.query.filter_by(company_id=company_id, escopo="OPERACAO").all()
    por_nota = {}
    for x in guias:
        por_nota.setdefault(x.invoice_id, []).append(x)
    return jsonify({str(k): _situacao_registro(v, notas.get(k, {}).get("icms_st_definitivo", 0.0)) for k, v in por_nota.items()})


def _contexto(company_id, escopo, competencia=None, invoice_id=None):
    c = g.company
    _, grupos = _notas_por_competencia(company_id)
    if escopo == "OPERACAO":
        inv = Invoice.query.filter_by(id=invoice_id, company_id=company_id).first()
        if not inv:
            return None, ("Nota não encontrada", 404)
        notas = [n for ns in grupos.values() for n in ns if n["invoice_id"] == inv.id]
        competencia = competencia_da_nota(inv)
        guias = GuiaRegistro.query.filter_by(company_id=company_id, escopo="OPERACAO", invoice_id=inv.id).all()
        ref = {"periodo": fmt_comp(competencia), "nf_numero": inv.numero, "nf_serie": inv.serie, "nf_chave": inv.chave,
               "fornecedor": inv.emit_nome, "data_emissao": inv.data_emissao.isoformat() if inv.data_emissao else None}
        info = f"ICMS-ST NF-e {inv.numero}/{inv.serie} de {inv.emit_nome or ''}, chave {inv.chave}"
    else:
        if not competencia or len(competencia) != 7:
            return None, ("Informe a competência (AAAA-MM)", 400)
        notas = grupos.get(competencia, [])
        guias = GuiaRegistro.query.filter_by(company_id=company_id, escopo="PERIODO", competencia=competencia).all()
        ref = {"periodo": fmt_comp(competencia), "notas": len(notas)}
        info = f"ICMS-ST apurado na entrada, referência {fmt_comp(competencia)}, {len(notas)} nota(s)"
    pronto, motivo, total, previa = avaliar(notas, escopo)
    venc, venc_txt = vencimento_sugerido(escopo, competencia)
    prefs = _prefs(company_id)
    sug = {t: {**SUGESTOES[t][escopo], "ultimo": prefs.get(f"{t}:{escopo}")} for t in TIPOS}
    return {
        "escopo": escopo, "competencia": competencia, "invoice_id": invoice_id, "pronto": pronto, "motivo": motivo,
        "valor": total, "previa": previa, "divergencias": sum(n["divergencias"] for n in notas),
        "contribuinte": {"razao_social": c.razao_social, "cnpj": fmt_cnpj(c.cnpj), "ie": c.inscricao_estadual or "",
                         "uf": c.uf, "municipio": c.municipio or ""},
        "ie_faltando": not (c.inscricao_estadual or "").strip(),
        "referencia": ref, "informacoes_complementares": info,
        "vencimento_sugerido": venc.isoformat(), "vencimento_ajuda": venc_txt,
        "sugestoes": sug, "tipo_padrao": prefs.get("ultimo_tipo") or "GR-PR", "portais": PORTAIS,
        **_situacao_registro(guias, total),
    }, None


@bp.get("/preparo")
@company_required
def preparo(company_id):
    escopo = (request.args.get("escopo") or "").upper()
    if escopo not in ESCOPOS:
        return jsonify(error="Escopo inválido"), 400
    inv_id = request.args.get("invoice_id", type=int)
    ctx, err = _contexto(company_id, escopo, request.args.get("competencia"), inv_id)
    if err:
        return jsonify(error=err[0]), err[1]
    return jsonify(ctx)


@bp.put("/preferencia")
@company_required
def preferencia(company_id):
    b = request.get_json(silent=True) or {}
    _salvar_pref(company_id, b.get("tipo"), (b.get("escopo") or "").upper(), (b.get("codigo_receita") or "").strip())
    db.session.commit()
    return jsonify(ok=True)


def _data(v, campo, obrigatoria=False):
    if not v:
        if obrigatoria:
            raise ValueError(f"Informe {campo}.")
        return None
    try:
        return datetime.strptime(str(v)[:10], "%Y-%m-%d").date()
    except ValueError:
        raise ValueError(f"{campo.capitalize()} inválida.")


@bp.post("")
@company_required
def registrar(company_id):
    b = request.get_json(silent=True) or {}
    escopo = (b.get("escopo") or "").upper()
    tipo = b.get("tipo")
    if escopo not in ESCOPOS or tipo not in TIPOS:
        return jsonify(error="Tipo ou escopo inválido"), 400
    inv_id = int(b["invoice_id"]) if escopo == "OPERACAO" and str(b.get("invoice_id", "")).isdigit() else None
    ctx, err = _contexto(company_id, escopo, b.get("competencia"), inv_id)
    if err:
        return jsonify(error=err[0]), err[1]
    if not ctx["pronto"]:
        return jsonify(error="O valor ainda não é definitivo: " + ctx["motivo"]), 409
    try:
        valor = Decimal(str(b.get("valor"))).quantize(Decimal("0.01"))
        if valor <= 0:
            raise InvalidOperation
        emissao = _data(b.get("data_emissao"), "a data de emissão", True)
        venc = _data(b.get("vencimento"), "o vencimento")
    except (InvalidOperation, TypeError):
        return jsonify(error="Valor inválido."), 400
    except ValueError as e:
        return jsonify(error=str(e)), 400
    calculado = Decimal(str(ctx["valor"])).quantize(Decimal("0.01"))
    alterado = valor != calculado
    if alterado and not b.get("confirmar_valor_alterado"):
        return jsonify(error=f"O valor informado (R$ {valor}) é diferente do calculado (R$ {calculado}). Confirme a alteração."), 400
    codigo = (b.get("codigo_receita") or "").strip()[:20]
    inv = db.session.get(Invoice, inv_id) if inv_id else None
    gr = GuiaRegistro(company_id=company_id, escopo=escopo, competencia=ctx["competencia"], invoice_id=inv_id,
                      nf_numero=inv.numero if inv else None, nf_chave=inv.chave if inv else None, tipo=tipo, codigo_receita=codigo,
                      numero=(b.get("numero") or "").strip()[:60] or None, data_emissao=emissao, vencimento=venc, valor=valor,
                      valor_calculado=calculado, valor_alterado=alterado)
    db.session.add(gr)
    _salvar_pref(company_id, tipo, escopo, codigo)
    db.session.commit()
    return jsonify(ser_guia(gr)), 201


@bp.delete("/<int:guia_id>")
@company_required
def excluir(company_id, guia_id):
    gr = GuiaRegistro.query.filter_by(id=guia_id, company_id=company_id).first_or_404()
    db.session.delete(gr)
    db.session.commit()
    return jsonify(ok=True)
