"""Orquestra classificação → cálculo → auditoria, persistindo memória imutável."""
from decimal import Decimal

from ..extensions import db
from ..models import (AuditOccurrence, CalculationVersion, Invoice, InvoiceItem, TaxClassification, TaxCalculation)
from ..tax_engine import (ENGINE_VERSION, ItemInput, ParamRule, Rule, calculate_item, classify_item, params_fingerprint,
                          situacao_calculo)
from ..validators import audit_item


def _f(v):
    return Decimal(str(v)) if v is not None else None


def load_rules(today=None):
    rules = []
    for c in TaxClassification.query.all():
        r = Rule(classification_id=c.id, ncm=c.ncm, cest=c.cest, descricao_legal=c.descricao_legal or "",
                 palavras_chave=[k.strip() for k in (c.palavras_chave or "").split(";") if k.strip()],
                 situacao=c.situacao, destinacao=c.destinacao or "REVENDA",
                 item_convenio_142=c.item_convenio_142, item_anexo_ix=c.item_anexo_ix)
        for p in c.parameters:
            r.params.append(ParamRule(
                id=p.id, versao=p.versao, uf_origem=p.uf_origem, uf_destino=p.uf_destino,
                mva_original=_f(p.mva_original), mva_ajustada_fixa=_f(p.mva_ajustada), aliquota_interna=_f(p.aliquota_interna),
                aliquota_interestadual=_f(p.aliquota_interestadual), modalidade=p.modalidade,
                usa_mva_ajustada=bool(p.usa_mva_ajustada), ipi_integra_base=bool(p.ipi_integra_base),
                deducao_icms=p.deducao_icms, fundamentacao=(p.legal_reference.codigo + " — " if p.legal_reference else "") + (p.fundamentacao or ""),
                vigencia_inicio=p.vigencia_inicio, vigencia_fim=p.vigencia_fim, validado=p.validado_juridicamente))
        rules.append(r)
    return rules


def to_input(it: InvoiceItem, inv: Invoice, company) -> ItemInput:
    return ItemInput(
        uf_origem=inv.emit_uf, uf_destino=inv.dest_uf or company.uf, regime=company.regime, finalidade="REVENDA",
        ncm=it.ncm or "", cest=it.cest, cfop=it.cfop, cst=it.cst, origem=it.origem, descricao=it.descricao or "",
        data_emissao=inv.data_emissao, v_prod=_f(it.v_prod), v_desc=_f(it.v_desc), v_frete=_f(it.v_frete),
        v_seg=_f(it.v_seg), v_outro=_f(it.v_outro), v_ipi=_f(it.v_ipi), v_bc_icms=_f(it.v_bc_icms),
        v_icms=_f(it.v_icms), p_icms=_f(it.p_icms), v_icms_st=_f(it.v_icms_st), v_bc_icms_st=_f(it.v_bc_icms_st),
        st_retido_anterior=bool(it.st_retido_anterior), crt=inv.emit_crt)


def invoices_com_pendencia(company):
    """Notas com algum item pendente (sem cadastro, sem parâmetro, prévia não validada) ou ainda não apurado."""
    from ..tax_engine import SITUACOES_PENDENTES
    ids = set()
    for inv in Invoice.query.filter_by(company_id=company.id, cancelada=False).all():
        for it in inv.items:
            tc = TaxCalculation.query.filter_by(item_id=it.id, is_current=True).first()
            if tc is None or (tc.memoria or {}).get("situacao_calculo") in SITUACOES_PENDENTES or not (tc.memoria or {}).get("situacao_calculo"):
                ids.add(inv.id)
                break
    return sorted(ids)


def run_apuracao(company, user, invoice_ids=None):
    q = Invoice.query.filter_by(company_id=company.id, cancelada=False)
    if invoice_ids:
        q = q.filter(Invoice.id.in_(invoice_ids))
    invoices = q.all()
    rules = load_rules()
    ver = CalculationVersion(company_id=company.id, user_id=user.id, engine_version=ENGINE_VERSION,
                             params_hash=params_fingerprint(rules), n_items=0)
    db.session.add(ver)
    db.session.flush()
    n = 0
    for inv in invoices:
        for it in inv.items:
            TaxCalculation.query.filter_by(item_id=it.id, is_current=True).update({"is_current": False})
            ii = to_input(it, inv, company)
            cls = classify_item(ii, rules)
            calc = calculate_item(ii, cls)
            status, occs = audit_item(ii, cls, calc)
            retido = calc.get("retido_origem")
            memoria = calc.get("memoria") or {"tipo": "SEM CÁLCULO", "motivo": calc.get("motivo_nao_calculo"),
                                              "motivos_classificacao": cls.get("motivos")}
            sit, sit_txt = situacao_calculo(ii, cls, calc)
            memoria["situacao_calculo"], memoria["situacao_texto"] = sit, sit_txt
            memoria["classificacao"] = cls["classificacao"]
            memoria["motivos_classificacao"] = cls.get("motivos")
            tc = TaxCalculation(
                item_id=it.id, company_id=company.id, version_id=ver.id, status=status, classificacao=cls["classificacao"],
                modalidade=calc.get("modalidade"), definitivo=bool(calc.get("definitivo")),
                base_origem=calc.get("base_origem"), mva_utilizada=calc.get("mva"), aliquota_interna=calc.get("aliq_interna"),
                aliquota_interestadual=calc.get("aliq_inter"), base_st=calc.get("base_st"),
                icms_proprio=calc.get("icms_proprio"),
                icms_st=(Decimal("0.00") if retido else calc.get("icms_st")), memoria=memoria)
            db.session.add(tc)
            db.session.flush()
            for o in occs:
                db.session.add(AuditOccurrence(calculation_id=tc.id, company_id=company.id, **o))
            n += 1
        inv.status = "APURADA"
    ver.n_items = n
    db.session.commit()
    return {"version_id": ver.id, "itens_apurados": n, "notas": len(invoices), "params_hash": ver.params_hash}
