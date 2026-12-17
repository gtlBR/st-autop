from decimal import Decimal

from flask import Blueprint, current_app, g, jsonify, request
from sqlalchemy import func

from ..extensions import db
from ..models import (AuditOccurrence, CalculationVersion, ImportLog, Invoice, InvoiceItem, Supplier, TaxCalculation)
from ..services.apuracao import invoices_com_pendencia, run_apuracao
from ..tax_engine import SITUACOES, SITUACOES_PENDENTES
from ..services.importer import import_files
from ..utils.auth import company_required

bp = Blueprint("invoices", __name__, url_prefix="/api/companies/<int:company_id>")


def f(v):
    return float(v) if v is not None else None


def situacao(tc):
    """Código da situação do cálculo do item (o que de fato aconteceu)."""
    if tc is None:
        return "NAO_APURADO"
    return (tc.memoria or {}).get("situacao_calculo") or ("CALCULADO" if tc.definitivo and tc.icms_st is not None else
                                                          "PENDENTE_VALIDACAO" if tc.icms_st is not None else "PENDENTE_SEM_PARAMETRO")


def situacao_texto(tc):
    if tc is None:
        return "Ainda não apurado: clique em Apurar."
    return (tc.memoria or {}).get("situacao_texto") or SITUACOES.get(situacao(tc), "")


def novo_totais():
    return {"mercadorias": 0.0, "icms_destacado": 0.0, "icms_st_destacado": 0.0, "icms_st_calculado": 0.0,
            "icms_st_preliminar": 0.0, "pendentes": 0, "pendentes_sem_cadastro": 0, "pendentes_sem_parametro": 0,
            "pendentes_validacao": 0, "nao_apurados": 0, "divergencias": 0, "itens": 0}


def somar(tot, it, tc):
    """Soma um item nos totais. Pendentes contam ITENS (não notas)."""
    tot["itens"] += 1
    tot["mercadorias"] += float(it.v_prod or 0)
    tot["icms_destacado"] += float(it.v_icms or 0)
    tot["icms_st_destacado"] += float(it.v_icms_st or 0)
    sit = situacao(tc)
    if tc is not None and tc.icms_st is not None:
        if sit == "CALCULADO":
            tot["icms_st_calculado"] += float(tc.icms_st or 0)
        elif sit == "PENDENTE_VALIDACAO":
            tot["icms_st_preliminar"] += float(tc.icms_st or 0)
    if sit in SITUACOES_PENDENTES or sit == "NAO_APURADO":
        tot["pendentes"] += 1
        key = {"PENDENTE_SEM_CADASTRO": "pendentes_sem_cadastro", "PENDENTE_SEM_PARAMETRO": "pendentes_sem_parametro",
               "PENDENTE_VALIDACAO": "pendentes_validacao", "NAO_APURADO": "nao_apurados"}[sit]
        tot[key] += 1
    if tc and tc.status == "VERMELHO":
        tot["divergencias"] += 1


def item_row(it, inv, sup, tc):
    sit = situacao(tc)
    xml_st = sit in ("ST_DESTACADO", "ST_RETIDO_ANTERIOR")  # mostra os valores do XML, não um recálculo
    pct_xml = lambda v: (float(v) / 100) if v not in (None, 0) else None  # noqa: E731
    return {
        "item_id": it.id, "invoice_id": inv.id, "nf": inv.numero, "serie": inv.serie, "chave": inv.chave,
        "fornecedor": sup.razao_social, "fornecedor_cnpj": sup.cnpj, "fornecedor_uf": sup.uf,
        "data": inv.data_emissao.isoformat() if inv.data_emissao else None, "n_item": it.n_item, "codigo": it.codigo,
        "produto": it.descricao, "ncm": it.ncm, "cest": it.cest, "cfop": it.cfop, "cst": it.cst,
        "valor_produto": f(it.v_prod), "icms_destacado": f(it.v_icms), "icms_st_destacado": f(it.v_icms_st),
        "mva": pct_xml(it.p_mva_st) if xml_st else (f(tc.mva_utilizada) if tc else None),
        "aliquota_interna": pct_xml(it.p_icms_st) if xml_st else (f(tc.aliquota_interna) if tc else None),
        "base_st": f(it.v_bc_icms_st) if xml_st else (f(tc.base_st) if tc else None),
        "icms_proprio": None if xml_st else (f(tc.icms_proprio) if tc else None), "valores_do_xml": xml_st,
        "icms_st": f(tc.icms_st) if tc and sit in ("CALCULADO", "PENDENTE_VALIDACAO") else None, "status": tc.status if tc else "NAO_APURADO",
        "classificacao": tc.classificacao if tc else None, "definitivo": tc.definitivo if tc else False,
        "situacao": sit, "situacao_texto": situacao_texto(tc), "st_retido_anterior": bool(it.st_retido_anterior),
        "avisos": [{"codigo": o.codigo, "severidade": o.severidade, "mensagem": o.mensagem}
                   for o in (tc.occurrences if tc else []) if o.codigo in AVISOS_LINHA],
    }


# Ocorrências mostradas na própria linha do produto (divergências de CEST, CST/CSOSN, alíquota etc.)
AVISOS_LINHA = {"ST_RETIDO_ANTERIOR", "NCM_CEST_DIVERGENTE", "CEST_AUSENTE", "CST_INCOMPATIVEL", "CST60_ENTRADA", "REMETENTE_SIMPLES",
                "ALIQUOTA_DIVERGENTE", "BASE_ICMS_INCONSISTENTE", "ST_DIVERGENTE", "BASE_ST_INCONSISTENTE",
                "DESCRICAO_INCOMPATIVEL", "CFOP_INCOMPATIVEL", "CFOP_REVISAR", "UF_DESTINO", "NCM_NAO_LOCALIZADO"}


def resumo_por_nota(company_id, invoice_ids=None):
    """ICMS-ST apurado separado por nota (o recolhimento é feito nota a nota)."""
    q = (db.session.query(Invoice, Supplier).join(Supplier, Supplier.id == Invoice.supplier_id)
         .filter(Invoice.company_id == company_id, Invoice.cancelada.is_(False)))
    if invoice_ids:
        q = q.filter(Invoice.id.in_(invoice_ids))
    notas = q.order_by(Invoice.data_emissao.desc(), Invoice.id.desc()).all()
    calcs = {}
    if notas:
        rows = (db.session.query(InvoiceItem.invoice_id, TaxCalculation)
                .join(TaxCalculation, (TaxCalculation.item_id == InvoiceItem.id) & (TaxCalculation.is_current.is_(True)))
                .filter(InvoiceItem.invoice_id.in_([i.id for i, _ in notas])).all())
        for inv_id, tc in rows:
            calcs.setdefault(inv_id, []).append(tc)
    out = []
    for inv, sup in notas:
        tcs = calcs.get(inv.id, [])
        dfn = sum((tc.icms_st or 0) for tc in tcs if situacao(tc) == "CALCULADO" and tc.icms_st is not None)
        pre = sum((tc.icms_st or 0) for tc in tcs if situacao(tc) == "PENDENTE_VALIDACAO" and tc.icms_st is not None)
        sits = [situacao(tc) for tc in tcs] + ["NAO_APURADO"] * (len(inv.items) - len(tcs))
        out.append({
            "invoice_id": inv.id, "numero": inv.numero, "serie": inv.serie, "chave": inv.chave, "fornecedor": sup.razao_social,
            "uf": inv.emit_uf, "data": inv.data_emissao.isoformat() if inv.data_emissao else None,
            "v_nf": f(inv.v_nf), "icms_st_destacado": max(f(inv.v_icms_st) or 0.0, round(sum(float(it.v_icms_st or 0) for it in inv.items), 2)), "itens": len(inv.items), "itens_apurados": len(tcs),
            "itens_calculados": sum(1 for tc in tcs if tc.icms_st is not None),
            "itens_sem_calculo": sum(1 for tc in tcs if tc.icms_st is None),
            "itens_pendentes": sum(1 for x in sits if x in SITUACOES_PENDENTES or x == "NAO_APURADO"),
            "itens_sem_cadastro": sits.count("PENDENTE_SEM_CADASTRO"),
            "itens_st_destacado": sum(1 for x in sits if x in ("ST_DESTACADO", "ST_RETIDO_ANTERIOR")),
            "icms_st_definitivo": round(float(dfn), 2), "icms_st_preliminar": round(float(pre), 2),
            "icms_st_total": round(float(dfn + pre), 2),
            "tudo_definitivo": bool(tcs) and not any(x in SITUACOES_PENDENTES or x == "NAO_APURADO" for x in sits),
            "divergencias": sum(1 for tc in tcs if tc.status == "VERMELHO"),
            "apurada": bool(tcs),
        })
    return out


@bp.post("/import")
@company_required
def do_import(company_id):
    files = request.files.getlist("files")
    if not files:
        return jsonify(error="Nenhum arquivo enviado (campo 'files')"), 400
    if len(files) > current_app.config["MAX_FILES_PER_REQUEST"]:
        return jsonify(error="Quantidade de arquivos excede o limite por requisição"), 400
    data = [(fl.filename or "sem_nome", fl.read()) for fl in files]
    res = import_files(g.company, g.user, data)
    resumo = {}
    for r in res:
        resumo[r["resultado"]] = resumo.get(r["resultado"], 0) + 1
    return jsonify(resumo=resumo, resultados=res), 200


@bp.get("/import-logs")
@company_required
def import_logs(company_id):
    rows = ImportLog.query.filter_by(company_id=company_id).order_by(ImportLog.id.desc()).limit(300).all()
    return jsonify([{"id": r.id, "arquivo": r.filename, "resultado": r.result, "mensagem": r.message, "chave": r.chave,
                     "data": r.created_at.isoformat()} for r in rows])


@bp.get("/invoices")
@company_required
def list_invoices(company_id):
    rows = (db.session.query(Invoice, Supplier).join(Supplier, Supplier.id == Invoice.supplier_id)
            .filter(Invoice.company_id == company_id).order_by(Invoice.data_emissao.desc(), Invoice.id.desc()).limit(1000).all())
    por = {r["invoice_id"]: r for r in resumo_por_nota(company_id) if r["apurada"]}
    return jsonify([{"id": i.id, "numero": i.numero, "serie": i.serie, "chave": i.chave, "fornecedor": s.razao_social,
                     "uf": i.emit_uf, "data": i.data_emissao.isoformat() if i.data_emissao else None,
                     "v_prod": f(i.v_prod), "v_nf": f(i.v_nf), "v_icms": f(i.v_icms), "v_icms_st": f(i.v_icms_st),
                     "itens": len(i.items), "status": i.status, "cancelada": i.cancelada,
                     "icms_st_apurado": por.get(i.id, {}).get("icms_st_total"),
                     "icms_st_definitivo": por.get(i.id, {}).get("tudo_definitivo", False)} for i, s in rows])


@bp.get("/apuracao/por-nota")
@company_required
def apuracao_por_nota(company_id):
    return jsonify(resumo_por_nota(company_id))


@bp.get("/invoices/<int:invoice_id>")
@company_required
def invoice_detail(company_id, invoice_id):
    i = Invoice.query.filter_by(id=invoice_id, company_id=company_id).first_or_404()
    return jsonify({
        "id": i.id, "chave": i.chave, "numero": i.numero, "serie": i.serie, "emitente": i.emit_nome, "emit_cnpj": i.emit_cnpj,
        "emit_uf": i.emit_uf, "dest_nome": i.dest_nome, "dest_uf": i.dest_uf, "natureza": i.natureza_operacao,
        "data_emissao": i.data_emissao.isoformat() if i.data_emissao else None,
        "data_entrada": i.data_entrada.isoformat() if i.data_entrada else None,
        "totais": {k: f(getattr(i, k)) for k in ("v_prod", "v_nf", "v_frete", "v_seg", "v_outro", "v_ipi", "v_icms", "v_icms_st")},
        "cancelada": i.cancelada, "protocolo": i.protocolo_cstat,
        "itens": [{c: (f(getattr(it, c)) if isinstance(getattr(it, c), Decimal) else getattr(it, c))
                   for c in ("id", "n_item", "codigo", "descricao", "ncm", "cest", "cfop", "cst", "origem", "quantidade", "unidade",
                             "v_unit", "v_prod", "v_desc", "v_frete", "v_seg", "v_outro", "v_bc_icms", "p_icms", "v_icms",
                             "v_bc_icms_st", "p_icms_st", "v_icms_st", "v_ipi", "frete_rateado")} for it in i.items]})


@bp.delete("/invoices/<int:invoice_id>")
@company_required
def delete_invoice(company_id, invoice_id):
    i = Invoice.query.filter_by(id=invoice_id, company_id=company_id).first_or_404()
    numero = i.numero
    from ..models import GuiaRegistro
    GuiaRegistro.query.filter_by(company_id=company_id, invoice_id=i.id).delete()  # registros locais da guia desta nota
    db.session.delete(i)  # itens, cálculos e ocorrências saem em cascata
    db.session.commit()
    return jsonify(ok=True, numero=numero)


@bp.post("/apuracao")
@company_required
def apurar(company_id):
    body = request.get_json(silent=True) or {}
    ids = [int(x) for x in body.get("invoice_ids", []) if str(x).isdigit()]
    return jsonify(run_apuracao(g.company, g.user, ids or None))


@bp.post("/apuracao/pendentes")
@company_required
def apurar_pendentes(company_id):
    """Recalcula só as notas com itens pendentes (ex.: depois de cadastrar um NCM), sem reimportar XML."""
    ids = invoices_com_pendencia(g.company)
    if not ids:
        return jsonify(itens_apurados=0, notas=0, mensagem="Nenhum item pendente para recalcular.")
    return jsonify(run_apuracao(g.company, g.user, ids))


@bp.get("/apuracao/ncm-faltantes")
@company_required
def ncm_faltantes(company_id):
    """NCM/CEST dos itens pendentes por falta de cadastro, agrupados, para o botão "Cadastrar este NCM"."""
    from ..models import TaxClassification
    rows = (db.session.query(InvoiceItem, TaxCalculation)
            .join(Invoice, Invoice.id == InvoiceItem.invoice_id)
            .join(TaxCalculation, (TaxCalculation.item_id == InvoiceItem.id) & (TaxCalculation.is_current.is_(True)))
            .filter(InvoiceItem.company_id == company_id, Invoice.cancelada.is_(False)).all())
    grupos = {}
    for it, tc in rows:
        sit = situacao(tc)
        if sit not in ("PENDENTE_SEM_CADASTRO", "PENDENTE_SEM_PARAMETRO"):
            continue
        k = (it.ncm or "", it.cest or "", sit)
        g_ = grupos.setdefault(k, {"ncm": it.ncm, "cest": it.cest, "situacao": sit, "descricao_exemplo": it.descricao,
                                   "itens": 0, "classificacao_id": None, "motivo": situacao_texto(tc)})
        g_["itens"] += 1
    for g_ in grupos.values():
        if g_["situacao"] == "PENDENTE_SEM_PARAMETRO":
            cands = [x for x in TaxClassification.query.all() if g_["ncm"] and g_["ncm"].startswith(x.ncm)]
            cands.sort(key=lambda x: (bool(g_["cest"]) and x.cest == g_["cest"], len(x.ncm)), reverse=True)
            g_["classificacao_id"] = cands[0].id if cands else None
    return jsonify(sorted(grupos.values(), key=lambda x: (-x["itens"], x["ncm"] or "")))


def items_query(company_id, args):
    q = (db.session.query(InvoiceItem, Invoice, Supplier, TaxCalculation)
         .join(Invoice, Invoice.id == InvoiceItem.invoice_id).join(Supplier, Supplier.id == Invoice.supplier_id)
         .outerjoin(TaxCalculation, (TaxCalculation.item_id == InvoiceItem.id) & (TaxCalculation.is_current.is_(True)))
         .filter(InvoiceItem.company_id == company_id, Invoice.cancelada.is_(False)))
    if args.get("fornecedor"):
        q = q.filter(Supplier.razao_social.ilike(f"%{args['fornecedor']}%") | (Supplier.cnpj == args["fornecedor"]))
    if args.get("nf"):
        q = q.filter(Invoice.numero == args["nf"])
    if args.get("ncm"):
        q = q.filter(InvoiceItem.ncm.like(f"{args['ncm']}%"))
    if args.get("cest"):
        q = q.filter(InvoiceItem.cest == args["cest"])
    if args.get("status"):
        q = q.filter(TaxCalculation.status == args["status"].upper())
    if args.get("q"):
        like = f"%{args['q']}%"
        q = q.filter(InvoiceItem.descricao.ilike(like) | InvoiceItem.codigo.ilike(like))
    cols = {"nf": Invoice.numero, "fornecedor": Supplier.razao_social, "data": Invoice.data_emissao, "produto": InvoiceItem.descricao,
            "ncm": InvoiceItem.ncm, "cest": InvoiceItem.cest, "cfop": InvoiceItem.cfop, "cst": InvoiceItem.cst,
            "valor_produto": InvoiceItem.v_prod, "icms_st": TaxCalculation.icms_st, "status": TaxCalculation.status,
            "base_st": TaxCalculation.base_st, "mva": TaxCalculation.mva_utilizada}
    col = cols.get(args.get("sort", "data"), Invoice.data_emissao)
    q = q.order_by(col.desc() if args.get("dir") == "desc" else col.asc(), InvoiceItem.id)
    return q


@bp.get("/items")
@company_required
def list_items(company_id):
    page = max(int(request.args.get("page", 1)), 1)
    size = min(max(int(request.args.get("size", 50)), 1), 500)
    q = items_query(company_id, request.args)
    total = q.count()
    rows = q.offset((page - 1) * size).limit(size).all()
    # totais sobre o conjunto filtrado
    allrows = q.all()
    tot = novo_totais()
    for it, inv, sup, tc in allrows:
        somar(tot, it, tc)
    return jsonify(total=total, page=page, size=size, totais={k: round(v, 2) if isinstance(v, float) else v for k, v in tot.items()},
                   itens=[item_row(*r[:2], r[2], r[3]) for r in rows])


@bp.get("/items/<int:item_id>/memoria")
@company_required
def memoria(company_id, item_id):
    row = (db.session.query(InvoiceItem, Invoice, Supplier, TaxCalculation)
           .join(Invoice, Invoice.id == InvoiceItem.invoice_id).join(Supplier, Supplier.id == Invoice.supplier_id)
           .outerjoin(TaxCalculation, (TaxCalculation.item_id == InvoiceItem.id) & (TaxCalculation.is_current.is_(True)))
           .filter(InvoiceItem.id == item_id, InvoiceItem.company_id == company_id).first_or_404())
    it, inv, sup, tc = row
    occ = [{"codigo": o.codigo, "severidade": o.severidade, "mensagem": o.mensagem} for o in tc.occurrences] if tc else []
    hist = TaxCalculation.query.filter_by(item_id=item_id).order_by(TaxCalculation.id.desc()).all()
    return jsonify(item=item_row(it, inv, sup, tc), memoria=tc.memoria if tc else None, ocorrencias=occ,
                   historico=[{"id": h.id, "data": h.created_at.isoformat(), "status": h.status, "icms_st": f(h.icms_st),
                               "vigente": h.is_current, "versao_calculo": h.version_id} for h in hist])


def _pendentes_dash(company_id, n_itens):
    tcs = TaxCalculation.query.filter_by(company_id=company_id, is_current=True).all()
    return sum(1 for tc in tcs if situacao(tc) in SITUACOES_PENDENTES) + max(n_itens - len(tcs), 0)


@bp.get("/dashboard")
@company_required
def dashboard(company_id):
    cur = TaxCalculation.query.filter_by(company_id=company_id, is_current=True)
    n_notas = Invoice.query.filter_by(company_id=company_id, cancelada=False).count()
    n_itens = InvoiceItem.query.filter_by(company_id=company_id).count()
    por_status = dict(db.session.query(TaxCalculation.status, func.count()).filter_by(company_id=company_id, is_current=True)
                      .group_by(TaxCalculation.status).all())
    por_class = dict(db.session.query(TaxCalculation.classificacao, func.count()).filter_by(company_id=company_id, is_current=True)
                     .group_by(TaxCalculation.classificacao).all())
    st_def = db.session.query(func.coalesce(func.sum(TaxCalculation.icms_st), 0)).filter_by(
        company_id=company_id, is_current=True, definitivo=True).scalar()
    st_pre = db.session.query(func.coalesce(func.sum(TaxCalculation.icms_st), 0)).filter_by(
        company_id=company_id, is_current=True, definitivo=False).scalar()
    sujeitos = sum(v for k, v in por_class.items() if k in ("CONFIRMADO", "PENDENTE"))
    # por fornecedor e por período (apenas cálculos definitivos)
    forn = (db.session.query(Supplier.razao_social, func.sum(TaxCalculation.icms_st))
            .select_from(TaxCalculation).join(InvoiceItem, InvoiceItem.id == TaxCalculation.item_id)
            .join(Invoice, Invoice.id == InvoiceItem.invoice_id).join(Supplier, Supplier.id == Invoice.supplier_id)
            .filter(TaxCalculation.company_id == company_id, TaxCalculation.is_current.is_(True), TaxCalculation.definitivo.is_(True))
            .group_by(Supplier.razao_social).order_by(func.sum(TaxCalculation.icms_st).desc()).limit(10).all())
    all_inv = Invoice.query.filter_by(company_id=company_id, cancelada=False).all()
    notas_mes, st_mes = {}, {}
    for i in all_inv:
        k = i.data_emissao.strftime("%Y-%m") if i.data_emissao else "s/data"
        notas_mes[k] = notas_mes.get(k, 0) + 1
    per = (db.session.query(Invoice.data_emissao, TaxCalculation.icms_st).select_from(TaxCalculation)
           .join(InvoiceItem, InvoiceItem.id == TaxCalculation.item_id).join(Invoice, Invoice.id == InvoiceItem.invoice_id)
           .filter(TaxCalculation.company_id == company_id, TaxCalculation.is_current.is_(True), TaxCalculation.definitivo.is_(True)).all())
    for d, v in per:
        k = d.strftime("%Y-%m") if d else "s/data"
        st_mes[k] = st_mes.get(k, 0) + float(v or 0)
    ultimas = [{"versao": v.id, "data": v.created_at.isoformat(), "itens": v.n_items} for v in
               CalculationVersion.query.filter_by(company_id=company_id).order_by(CalculationVersion.id.desc()).limit(8)]
    return jsonify(
        notas_importadas=n_notas, itens_analisados=sum(por_status.values()), itens_total=n_itens,
        icms_st_calculado=float(st_def), icms_st_preliminar=float(st_pre), produtos_sujeitos_st=sujeitos,
        sem_enquadramento=por_class.get("NAO_LOCALIZADO", 0), inconsistencias=por_status.get("VERMELHO", 0),
        pendentes_revisao=_pendentes_dash(company_id, n_itens),
        por_status=por_status, por_classificacao=por_class,
        st_por_fornecedor=[{"fornecedor": a, "valor": float(b or 0)} for a, b in forn],
        st_por_periodo=[{"periodo": k, "valor": round(v, 2)} for k, v in sorted(st_mes.items())],
        notas_por_periodo=[{"periodo": k, "qtd": v} for k, v in sorted(notas_mes.items())], ultimas_apuracoes=ultimas)
