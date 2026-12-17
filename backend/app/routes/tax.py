"""Cadastro tributário (classificações + parâmetros com vigência). Escrita apenas para administradores."""
import io
import math
from datetime import date
from decimal import Decimal, InvalidOperation

from flask import Blueprint, g, jsonify, request, send_file
from openpyxl import Workbook

from ..extensions import db
from ..models import LegalReference, TaxClassification, TaxParameter, TaxParameterHistory
from ..utils.auth import admin_required, auth_required

bp = Blueprint("tax", __name__, url_prefix="/api/tax")

TEMPLATE_COLS = ["NCM", "CEST", "DESCRICAO_LEGAL", "PALAVRAS_CHAVE", "SEGMENTO", "ITEM_CONV_142", "ITEM_ANEXO_IX", "DESTINACAO",
                 "SITUACAO", "MVA_ORIGINAL_%", "MVA_AJUSTADA_%", "ALIQ_INTERNA_%",
                 "MODALIDADE", "USA_MVA_AJUSTADA", "IPI_INTEGRA_BASE", "DEDUCAO_ICMS", "REFERENCIA_LEGAL", "FUNDAMENTACAO",
                 "VIGENCIA_INICIO", "VIGENCIA_FIM", "VALIDADO_JURIDICAMENTE", "OBSERVACOES"]
SITUACOES = {"CONFIRMADO", "PENDENTE", "NAO_ENQUADRADO"}
DEDUCOES = {"ICMS_DESTACADO", "ICMS_LEGAL", "NENHUMA", "MENOR_ENTRE_DESTACADO_E_LEGAL"}


def snap_p(p):
    return {c.name: (str(getattr(p, c.name)) if getattr(p, c.name) is not None else None) for c in p.__table__.columns}


def ser_p(p):
    return {"id": p.id, "uf_origem": p.uf_origem, "uf_destino": p.uf_destino,
            "mva_original": float(p.mva_original) if p.mva_original is not None else None,
            "mva_ajustada": float(p.mva_ajustada) if p.mva_ajustada is not None else None,
            "aliquota_interna": float(p.aliquota_interna) if p.aliquota_interna is not None else None,
            "aliquota_interestadual": float(p.aliquota_interestadual) if p.aliquota_interestadual is not None else None,
            "modalidade": p.modalidade, "usa_mva_ajustada": p.usa_mva_ajustada, "ipi_integra_base": p.ipi_integra_base,
            "deducao_icms": p.deducao_icms, "legal_reference": p.legal_reference.codigo if p.legal_reference else None,
            "fundamentacao": p.fundamentacao, "vigencia_inicio": p.vigencia_inicio.isoformat(),
            "vigencia_fim": p.vigencia_fim.isoformat() if p.vigencia_fim else None,
            "validado_juridicamente": p.validado_juridicamente, "versao": p.versao, "observacoes": p.observacoes}


def ser_c(c, with_params=True):
    d = {"id": c.id, "ncm": c.ncm, "cest": c.cest, "descricao_legal": c.descricao_legal, "palavras_chave": c.palavras_chave,
         "segmento": c.segmento, "item_convenio_142": c.item_convenio_142, "item_anexo_ix": c.item_anexo_ix,
         "destinacao": c.destinacao, "situacao": c.situacao, "excecoes": c.excecoes, "observacoes": c.observacoes}
    if with_params:
        d["parametros"] = [ser_p(p) for p in c.parameters]
    return d


def _isnan(v):
    return isinstance(v, float) and math.isnan(v)


def _pct(v):
    if v is None or _isnan(v) or str(v).strip() == "":
        return None
    try:
        return Decimal(str(v).replace(",", ".").replace("%", "").strip()) / 100
    except InvalidOperation:
        raise ValueError(f"percentual inválido: {v!r}")


def _s(v):
    return None if v is None or _isnan(v) or str(v).strip() == "" else str(v).strip()


def _bool(v, default=False):
    s = _s(v)
    return default if s is None else s.upper() in ("SIM", "S", "TRUE", "1", "VERDADEIRO")


def _date(v):
    import pandas as pd  # carregado só na importação de Excel (pesado no navegador)
    if v is None or (not isinstance(v, str) and pd.isna(v)) or str(v).strip() == "":
        return None
    return pd.to_datetime(v, dayfirst=True).date()


@bp.get("/legal-references")
@auth_required
def legal_refs():
    return jsonify([{"codigo": r.codigo, "titulo": r.titulo, "dispositivo": r.dispositivo, "fonte_url": r.fonte_url,
                     "status_verificacao": r.status_verificacao, "observacao": r.observacao,
                     "vigencia_inicio": r.vigencia_inicio.isoformat() if r.vigencia_inicio else None}
                    for r in LegalReference.query.order_by(LegalReference.codigo)])


@bp.get("/classifications")
@auth_required
def list_c():
    q = TaxClassification.query
    if request.args.get("ncm"):
        q = q.filter(TaxClassification.ncm.like(request.args["ncm"] + "%"))
    if request.args.get("cest"):
        q = q.filter(TaxClassification.cest == request.args["cest"])
    return jsonify([ser_c(c) for c in q.order_by(TaxClassification.ncm).limit(2000)])


@bp.post("/classifications")
@admin_required
def create_c():
    d = request.get_json(silent=True) or {}
    ncm = "".join(ch for ch in str(d.get("ncm", "")) if ch.isdigit())
    if len(ncm) < 4 or len(ncm) > 8:
        return jsonify(error="NCM deve ter de 4 a 8 dígitos"), 400
    if d.get("situacao", "PENDENTE") not in SITUACOES:
        return jsonify(error="situacao inválida"), 400
    cest = "".join(ch for ch in str(d.get("cest") or "") if ch.isdigit()) or None
    if cest and len(cest) != 7:
        return jsonify(error="CEST deve ter 7 dígitos"), 400
    dup = TaxClassification.query.filter_by(ncm=ncm, cest=cest).first()
    if dup:
        return jsonify(error=f"Este NCM/CEST já está cadastrado (o cadastro é único por NCM/CEST).", id=dup.id), 409
    c = TaxClassification(ncm=ncm, cest=cest, descricao_legal=d.get("descricao_legal"), palavras_chave=d.get("palavras_chave"),
                          segmento=d.get("segmento", "Autopeças"), item_convenio_142=d.get("item_convenio_142"),
                          item_anexo_ix=d.get("item_anexo_ix"), destinacao=d.get("destinacao", "REVENDA"),
                          situacao=d.get("situacao", "PENDENTE"), excecoes=d.get("excecoes"), observacoes=d.get("observacoes"))
    db.session.add(c)
    db.session.commit()
    return jsonify(ser_c(c)), 201


@bp.put("/classifications/<int:cid>")
@admin_required
def update_c(cid):
    c = db.session.get(TaxClassification, cid) or None
    if not c:
        return jsonify(error="não encontrado"), 404
    d = request.get_json(silent=True) or {}
    old_obs = c.observacoes or ""
    for k in ("cest", "descricao_legal", "palavras_chave", "segmento", "item_convenio_142", "item_anexo_ix", "destinacao",
              "situacao", "excecoes", "observacoes"):
        if k in d:
            if k == "situacao" and d[k] not in SITUACOES:
                return jsonify(error="situacao inválida"), 400
            setattr(c, k, d[k])
    from ..services.base_autopecas import MARCA
    if old_obs.startswith(MARCA) and not (c.observacoes or "").startswith(MARCA):
        c.observacoes = (MARCA + " " + (c.observacoes or "")).strip()  # mantém o item ligado à base de autopeças
    db.session.commit()
    return jsonify(ser_c(c))


@bp.post("/classifications/<int:cid>/parameters")
@admin_required
def add_param(cid):
    c = db.session.get(TaxClassification, cid)
    if not c:
        return jsonify(error="não encontrado"), 404
    try:
        p = _param_from_dict(request.get_json(silent=True) or {})
    except (ValueError, KeyError) as e:
        return jsonify(error=f"Dados inválidos: {e}"), 400
    p.classification_id = c.id
    db.session.add(p)
    db.session.flush()
    db.session.add(TaxParameterHistory(parameter_id=p.id, user_id=g.user.id, action="CREATE", snapshot=snap_p(p)))
    db.session.commit()
    return jsonify(ser_p(p)), 201


@bp.put("/parameters/<int:pid>")
@admin_required
def update_param(pid):
    p = db.session.get(TaxParameter, pid)
    if not p:
        return jsonify(error="não encontrado"), 404
    db.session.add(TaxParameterHistory(parameter_id=p.id, user_id=g.user.id, action="UPDATE_BEFORE", snapshot=snap_p(p)))
    try:
        new = _param_from_dict(request.get_json(silent=True) or {})
    except (ValueError, KeyError) as e:
        db.session.rollback()
        return jsonify(error=f"Dados inválidos: {e}"), 400
    for c in ("uf_origem", "uf_destino", "mva_original", "mva_ajustada", "aliquota_interna", "aliquota_interestadual", "modalidade",  # UFs ficam vazias

              "usa_mva_ajustada", "ipi_integra_base", "deducao_icms", "legal_reference_id", "fundamentacao", "vigencia_inicio",
              "vigencia_fim", "validado_juridicamente", "observacoes"):
        setattr(p, c, getattr(new, c))
    p.versao += 1
    db.session.flush()
    db.session.add(TaxParameterHistory(parameter_id=p.id, user_id=g.user.id, action="UPDATE_AFTER", snapshot=snap_p(p)))
    db.session.commit()
    return jsonify(ser_p(p))


def _param_from_dict(d):
    """d com percentuais em % (ex.: 71.78)."""
    ded = d.get("deducao_icms", "MENOR_ENTRE_DESTACADO_E_LEGAL")
    if ded not in DEDUCOES:
        raise ValueError("deducao_icms inválida")
    ref = None
    if d.get("legal_reference"):
        ref = LegalReference.query.filter_by(codigo=d["legal_reference"]).first()
        if not ref:
            raise ValueError("referência legal inexistente")
    vi = d["vigencia_inicio"]
    vi = date.fromisoformat(vi) if isinstance(vi, str) else vi
    vf = d.get("vigencia_fim")
    vf = date.fromisoformat(vf) if isinstance(vf, str) and vf else None
    if vf and vf < vi:
        raise ValueError("vigencia_fim anterior ao início")
    if d.get("validado_juridicamente") and not ref:
        raise ValueError("parâmetro validado exige referência legal")
    return TaxParameter(
        # Cadastro único por NCM/CEST: UFs e alíquota interestadual não são cadastradas (vêm da nota)
        uf_origem=None, uf_destino=None, mva_original=_pct(d.get("mva_original")),
        mva_ajustada=_pct(d.get("mva_ajustada")), aliquota_interna=_pct(d.get("aliquota_interna")),
        aliquota_interestadual=None, modalidade=d.get("modalidade", "DESTINATARIO_MVA_AJUSTADA"),
        usa_mva_ajustada=bool(d.get("usa_mva_ajustada", True)), ipi_integra_base=bool(d.get("ipi_integra_base", True)),
        deducao_icms=ded, legal_reference_id=ref.id if ref else None, fundamentacao=d.get("fundamentacao"),
        vigencia_inicio=vi, vigencia_fim=vf, validado_juridicamente=bool(d.get("validado_juridicamente", False)),
        observacoes=d.get("observacoes"))


@bp.get("/parameters/<int:pid>/history")
@auth_required
def param_history(pid):
    rows = TaxParameterHistory.query.filter_by(parameter_id=pid).order_by(TaxParameterHistory.id.desc()).all()
    return jsonify([{"id": r.id, "acao": r.action, "usuario_id": r.user_id, "data": r.created_at.isoformat(), "snapshot": r.snapshot} for r in rows])


@bp.get("/template.xlsx")
@auth_required
def template():
    wb = Workbook()
    ws = wb.active
    ws.title = "Enquadramento"
    ws.append(TEMPLATE_COLS)
    ws2 = wb.create_sheet("Instruções")
    for line in ["PREENCHER SOMENTE COM DADOS CONFERIDOS NA LEGISLAÇÃO OFICIAL (Res. SEFA 571/2019, Anexo IX RICMS/PR, Conv. ICMS 142/2018).",
                 "Percentuais em % (ex.: 71,78). Datas dd/mm/aaaa. SITUACAO: CONFIRMADO | PENDENTE | NAO_ENQUADRADO.",
                 "Uma linha por NCM/CEST (vale para qualquer UF de origem). A alíquota interestadual e a MVA ajustada são "
                 "calculadas pelas UFs da nota; ALIQ_INTERNA_% é a alíquota interna do estado de destino.",
                 "DEDUCAO_ICMS: ICMS_DESTACADO | ICMS_LEGAL | NENHUMA | MENOR_ENTRE_DESTACADO_E_LEGAL.",
                 "VALIDADO_JURIDICAMENTE=SIM somente após validação humana e com REFERENCIA_LEGAL (código da aba de referências legais).",
                 "Sem VALIDADO_JURIDICAMENTE=SIM o sistema gera apenas simulação preliminar, nunca apuração definitiva."]:
        ws2.append([line])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name="modelo_enquadramento_st_autopr.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@bp.post("/import-excel")
@admin_required
def import_excel():
    fl = request.files.get("file")
    if not fl or not (fl.filename or "").lower().endswith(".xlsx"):
        return jsonify(error="Envie um arquivo .xlsx (campo 'file')"), 400
    import pandas as pd  # carregado só aqui (pesado no navegador)
    try:
        df = pd.read_excel(fl, sheet_name=0, dtype=str, engine="openpyxl")
    except Exception:
        return jsonify(error="Planilha ilegível"), 400
    missing = [c for c in ("NCM", "VIGENCIA_INICIO") if c not in df.columns]
    if missing:
        return jsonify(error=f"Colunas obrigatórias ausentes: {missing}"), 400
    if len(df) > 20000:
        return jsonify(error="Planilha excede 20.000 linhas"), 400
    criados = atualizados = 0
    erros = []
    for idx, r in df.iterrows():
        linha = idx + 2
        try:
            ncm = "".join(ch for ch in (_s(r.get("NCM")) or "") if ch.isdigit())
            if not 4 <= len(ncm) <= 8:
                raise ValueError("NCM inválido")
            cest = _s(r.get("CEST"))
            cest = "".join(ch for ch in cest if ch.isdigit()) if cest else None
            sit = (_s(r.get("SITUACAO")) or "PENDENTE").upper()
            if sit not in SITUACOES:
                raise ValueError("SITUACAO inválida")
            c = TaxClassification.query.filter_by(ncm=ncm, cest=cest).first()
            if not c:
                c = TaxClassification(ncm=ncm, cest=cest)
                db.session.add(c)
            c.descricao_legal = _s(r.get("DESCRICAO_LEGAL")); c.palavras_chave = _s(r.get("PALAVRAS_CHAVE"))
            c.segmento = _s(r.get("SEGMENTO")) or "Autopeças"; c.item_convenio_142 = _s(r.get("ITEM_CONV_142"))
            c.item_anexo_ix = _s(r.get("ITEM_ANEXO_IX")); c.destinacao = _s(r.get("DESTINACAO")) or "REVENDA"
            c.situacao = sit; c.observacoes = _s(r.get("OBSERVACOES"))
            db.session.flush()
            pd_ = {"mva_original": _s(r.get("MVA_ORIGINAL_%")), "mva_ajustada": _s(r.get("MVA_AJUSTADA_%")),
                   "aliquota_interna": _s(r.get("ALIQ_INTERNA_%")),
                   "modalidade": _s(r.get("MODALIDADE")) or "DESTINATARIO_MVA_AJUSTADA",
                   "usa_mva_ajustada": _bool(r.get("USA_MVA_AJUSTADA"), True), "ipi_integra_base": _bool(r.get("IPI_INTEGRA_BASE"), True),
                   "deducao_icms": _s(r.get("DEDUCAO_ICMS")) or "MENOR_ENTRE_DESTACADO_E_LEGAL",
                   "legal_reference": _s(r.get("REFERENCIA_LEGAL")), "fundamentacao": _s(r.get("FUNDAMENTACAO")),
                   "vigencia_inicio": _date(r.get("VIGENCIA_INICIO")), "vigencia_fim": _date(r.get("VIGENCIA_FIM")),
                   "validado_juridicamente": _bool(r.get("VALIDADO_JURIDICAMENTE")), "observacoes": None}
            if pd_["vigencia_inicio"] is None:
                raise ValueError("VIGENCIA_INICIO obrigatória")
            # percentuais já em %: _param_from_dict divide por 100 via _pct
            new = _param_from_dict(pd_)
            ex = TaxParameter.query.filter_by(classification_id=c.id, vigencia_inicio=new.vigencia_inicio).first()
            if ex:
                db.session.add(TaxParameterHistory(parameter_id=ex.id, user_id=g.user.id, action="IMPORT_BEFORE", snapshot=snap_p(ex)))
                for col in ("mva_original", "mva_ajustada", "aliquota_interna", "aliquota_interestadual", "modalidade", "usa_mva_ajustada",
                            "ipi_integra_base", "deducao_icms", "legal_reference_id", "fundamentacao", "vigencia_fim",
                            "validado_juridicamente"):
                    setattr(ex, col, getattr(new, col))
                ex.versao += 1
                atualizados += 1
                db.session.flush()
                db.session.add(TaxParameterHistory(parameter_id=ex.id, user_id=g.user.id, action="IMPORT_AFTER", snapshot=snap_p(ex)))
            else:
                new.classification_id = c.id
                db.session.add(new)
                db.session.flush()
                db.session.add(TaxParameterHistory(parameter_id=new.id, user_id=g.user.id, action="IMPORT_CREATE", snapshot=snap_p(new)))
                criados += 1
            db.session.commit()
        except Exception as e:  # erro por linha não interrompe o lote
            db.session.rollback()
            erros.append({"linha": linha, "erro": str(e)})
    db.session.commit()
    return jsonify(criados=criados, atualizados=atualizados, erros=erros)


@bp.get("/migracao-ncm")
@auth_required
def migracao_ncm():
    from ..services.migracao_ncm import relatorio
    return jsonify(relatorio() or {})


@bp.get("/base-autopecas")
@auth_required
def base_status():
    from ..services.base_autopecas import BASE_CODIGO, base_rows
    rows = base_rows().all()
    return jsonify(carregada=LegalReference.query.filter_by(codigo=BASE_CODIGO).first() is not None, linhas=len(rows),
                   confirmadas=sum(1 for c in rows if c.situacao == "CONFIRMADO"),
                   parametros_validados=sum(1 for c in rows for p in c.parameters if p.validado_juridicamente))


@bp.post("/base-autopecas/carregar")
@admin_required
def base_load():
    """Carrega a base (só se ainda não foi carregada neste banco)."""
    from ..services.base_autopecas import seed_base_autopecas
    return jsonify(criados=seed_base_autopecas())


@bp.post("/base-autopecas/validar")
@admin_required
def base_validate():
    """Validação humana em lote: o usuário declara que conferiu a base na legislação. Fica registrada no histórico."""
    from ..services.base_autopecas import base_rows
    d = request.get_json(silent=True) or {}
    if d.get("confirmo") is not True:
        return jsonify(error="Confirmação obrigatória"), 400
    n = 0
    for c in base_rows().all():
        c.situacao = "CONFIRMADO"
        for p in c.parameters:
            if p.validado_juridicamente:
                continue
            db.session.add(TaxParameterHistory(parameter_id=p.id, user_id=g.user.id, action="UPDATE_BEFORE", snapshot=snap_p(p)))
            p.validado_juridicamente = True
            p.versao += 1
            db.session.flush()
            db.session.add(TaxParameterHistory(parameter_id=p.id, user_id=g.user.id, action="VALIDACAO_LOTE", snapshot=snap_p(p)))
            n += 1
    db.session.commit()
    return jsonify(parametros_validados=n)
