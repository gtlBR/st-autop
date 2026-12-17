from flask import Blueprint, Response, g, request

from ..models import Invoice, LegalReference
from ..reports import build_excel, build_pdf
from ..utils.auth import company_required
from .invoices import item_row, items_query, novo_totais, resumo_por_nota, somar

bp = Blueprint("reports", __name__, url_prefix="/api/companies/<int:company_id>/export")


def _collect(company_id):
    rows, mem, tot = [], [], novo_totais()
    for it, inv, sup, tc in items_query(company_id, request.args).all():
        r = item_row(it, inv, sup, tc)
        rows.append(r)
        mem.append({"nf": inv.numero, "n_item": it.n_item, "produto": it.descricao, "memoria": tc.memoria if tc else None})
        somar(tot, it, tc)
    return rows, tot, mem


@bp.get("/xlsx")
@company_required
def xlsx(company_id):
    rows, tot, mem = _collect(company_id)
    ids = sorted({r["invoice_id"] for r in rows})
    data = build_excel(g.company, rows, tot, mem, resumo_por_nota(company_id, ids) if ids else [])
    return Response(data, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": "attachment; filename=apuracao_icms_st.xlsx"})


@bp.get("/pdf")
@company_required
def pdf(company_id):
    rows, tot, mem = _collect(company_id)
    datas = sorted(r["data"] for r in rows if r["data"])
    periodo = f"{datas[0]} a {datas[-1]}" if datas else "—"
    refs = [{"titulo": r.titulo, "dispositivo": r.dispositivo, "status_verificacao": r.status_verificacao, "observacao": r.observacao}
            for r in LegalReference.query.order_by(LegalReference.codigo)]
    data = build_pdf(g.company, rows, tot, mem, refs, periodo)
    return Response(data, mimetype="application/pdf", headers={"Content-Disposition": "attachment; filename=relatorio_icms_st.pdf"})
