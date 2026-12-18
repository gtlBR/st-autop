import io
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from .aviso import aviso_pendencias
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

PURPLE = colors.HexColor("#4B1D7A")
COLORS = {"VERDE": "#C6EFCE", "AMARELO": "#FFEB9C", "VERMELHO": "#FFC7CE", "CINZA": "#D9D9D9", "AZUL": "#BDD7EE"}


SIT_CURTA = {"CALCULADO": "Calculado", "PENDENTE_VALIDACAO": "Prévia: falta validação", "ST_DESTACADO": "Já destacado",
             "ST_RETIDO_ANTERIOR": "Retido anteriormente", "PENDENTE_SEM_CADASTRO": "Pendente: sem cadastro",
             "PENDENTE_SEM_PARAMETRO": "Pendente: sem parâmetro", "NAO_SUJEITO": "Não sujeito", "NAO_APURADO": "Não apurado"}


def _m(v):
    return "—" if v is None else f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _p(t, st):
    return Paragraph(escape(str(t if t is not None else "")), st)


def build_pdf(company, rows, totais, memorias, legal_refs, periodo) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm, topMargin=12 * mm, bottomMargin=12 * mm,
                            title="Relatório de Apuração ICMS-ST", author="ST AutoPR")
    ss = getSampleStyleSheet()
    small = ParagraphStyle("s", parent=ss["Normal"], fontSize=7, leading=8.5)
    norm = ParagraphStyle("n", parent=ss["Normal"], fontSize=9, leading=11)
    h1 = ParagraphStyle("h1", parent=ss["Title"], textColor=PURPLE, fontSize=18)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], textColor=PURPLE, fontSize=12)
    el = [Paragraph("ST AutoPR — Relatório de Apuração de ICMS-ST", h1),
          Paragraph("Inteligência Tributária — ICMS-ST Autopeças Paraná", norm), Spacer(1, 3 * mm)]
    tst = Table([[Paragraph("<b>VERSÃO DE TESTE GRÁTIS</b> · valores em validação. Confira antes de usar em uma apuração oficial.",
                     ParagraphStyle("tst", parent=norm, textColor=colors.white))]], colWidths=[270 * mm])
    tst.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), PURPLE), ("PADDING", (0, 0), (-1, -1), 6)]))
    el += [tst, Spacer(1, 3 * mm)]
    aviso = aviso_pendencias(totais)
    if aviso:
        av = Table([[_p(aviso, ParagraphStyle("av", parent=norm, textColor=colors.HexColor("#9C0006"), fontName="Helvetica-Bold"))]],
                   colWidths=[270 * mm])
        av.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FFC7CE")),
                                ("BOX", (0, 0), (-1, -1), .8, colors.HexColor("#9C0006")), ("PADDING", (0, 0), (-1, -1), 6)]))
        el += [av, Spacer(1, 3 * mm)]
    el.append(Paragraph("1. Identificação do contribuinte", h2))
    el.append(_p(f"{company.razao_social} — CNPJ {company.cnpj} — UF {company.uf} — Regime {company.regime.replace('_', ' ').title()}", norm))
    el.append(_p(f"Período das notas: {periodo}. Gerado em {datetime.now():%d/%m/%Y %H:%M}.", norm))
    fornec = sorted({r["fornecedor"] for r in rows if r["fornecedor"]})
    nfs = sorted({r["nf"] for r in rows if r["nf"]})
    el.append(_p(f"Fornecedores ({len(fornec)}): " + "; ".join(fornec[:30]), small))
    el.append(_p(f"Notas fiscais analisadas ({len(nfs)}): " + ", ".join(nfs[:80]), small))
    el.append(Spacer(1, 3 * mm))
    el.append(Paragraph("2. Resumo", h2))
    cnt = {}
    for r in rows:
        cnt[r["classificacao"] or "NÃO APURADO"] = cnt.get(r["classificacao"] or "NÃO APURADO", 0) + 1
    t = [["Indicador", "Valor"],
         ["Total de mercadorias", _m(totais["mercadorias"])], ["ICMS destacado", _m(totais["icms_destacado"])],
         ["ICMS-ST destacado nas NF-e", _m(totais["icms_st_destacado"])],
         ["TOTAL ICMS-ST CALCULADO (definitivo)", _m(totais["icms_st_calculado"])],
         ["ICMS-ST preliminar (simulação, NÃO validado)", _m(totais["icms_st_preliminar"])],
         ["Produtos enquadrados (confirmados)", cnt.get("CONFIRMADO", 0)], ["Produtos com enquadramento pendente", cnt.get("PENDENTE", 0)],
         ["Produtos não localizados na tabela", cnt.get("NAO_LOCALIZADO", 0)], ["Itens pendentes", totais["pendentes"]],
         ["  sem cadastro do NCM", totais.get("pendentes_sem_cadastro", 0)],
         ["  sem parâmetro vigente", totais.get("pendentes_sem_parametro", 0)],
         ["  prévia pendente de validação", totais.get("pendentes_validacao", 0)],
         ["Itens com divergências", totais["divergencias"]]]
    tb = Table(t, colWidths=[90 * mm, 40 * mm])
    tb.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), PURPLE), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                            ("GRID", (0, 0), (-1, -1), .3, colors.grey), ("FONTSIZE", (0, 0), (-1, -1), 8),
                            ("ALIGN", (1, 0), (1, -1), "RIGHT")]))
    el += [tb, Spacer(1, 3 * mm)]
    el.append(_p("AVISO: o resultado depende dos dados informados nos XMLs e dos parâmetros tributários cadastrados. Itens em "
                 "simulação preliminar ou com classificação pendente exigem validação jurídica/fiscal humana antes de qualquer recolhimento.", norm))
    el.append(PageBreak())
    el.append(Paragraph("3. Planilha de apuração", h2))
    head = ["NF", "Fornecedor", "Produto", "NCM", "CEST", "CFOP", "Valor", "MVA", "Alq.int.", "Base ST", "ICMS próprio", "ICMS-ST", "Situação", "Status"]
    data = [head]
    sty = [("BACKGROUND", (0, 0), (-1, 0), PURPLE), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONTSIZE", (0, 0), (-1, -1), 6.5),
           ("GRID", (0, 0), (-1, -1), .25, colors.lightgrey), ("VALIGN", (0, 0), (-1, -1), "TOP")]
    for i, r in enumerate(rows, 1):
        data.append([_p(r["nf"], small), _p((r["fornecedor"] or "")[:28], small), _p((r["produto"] or "")[:45], small), r["ncm"], r["cest"],
                     r["cfop"], _m(r["valor_produto"]), "—" if r["mva"] is None else f"{r['mva'] * 100:.2f}%",
                     "—" if r["aliquota_interna"] is None else f"{r['aliquota_interna'] * 100:.2f}%", _m(r["base_st"]),
                     _m(r["icms_proprio"]), _m(r["icms_st"]) if r.get("situacao") in ("CALCULADO", "PENDENTE_VALIDACAO") else "—",
                     _p(SIT_CURTA.get(r.get("situacao"), r.get("situacao") or "—"), small),
                     r["status"]])
        sty.append(("BACKGROUND", (-1, i), (-1, i), colors.HexColor(COLORS.get(r["status"], "#FFFFFF"))))
    tb = Table(data, repeatRows=1, colWidths=[16 * mm, 30 * mm, 46 * mm, 16 * mm, 14 * mm, 10 * mm, 19 * mm, 13 * mm, 13 * mm, 19 * mm, 19 * mm, 19 * mm, 24 * mm, 16 * mm])
    tb.setStyle(TableStyle(sty))
    el.append(tb)
    el.append(PageBreak())
    el.append(Paragraph("4. Memória de cálculo", h2))
    for m in memorias[:400]:
        mem = m["memoria"] or {}
        el.append(_p(f"NF {m['nf']} item {m['n_item']} — {m['produto']} — {mem.get('tipo', '')}", ParagraphStyle("b", parent=small, fontName="Helvetica-Bold")))
        if mem.get("situacao_texto"):
            el.append(_p(mem["situacao_texto"], small))
        if mem.get("base_st") is not None:
            el.append(_p(f"{mem.get('uf_origem') or '?'} → {mem.get('uf_destino') or '?'} | alíq. interestadual {mem.get('aliquota_interestadual')} ({mem.get('aliquota_interestadual_fonte')}) | "
                         f"Base origem {mem.get('base_origem')} | MVA {mem.get('mva_utilizada')} ({mem.get('mva_formula')}) | Base ST = {mem.get('formula_base_st')} = {mem.get('base_st')} | "
                         f"ICMS bruto = {mem.get('formula_icms_bruto')} = {mem.get('icms_st_bruto')} | dedução ({mem.get('criterio_deducao')}) {mem.get('icms_dedutivel')} | "
                         f"ICMS-ST = {mem.get('icms_st')} | Fundamentação: {mem.get('fundamentacao')} | Vigência {mem.get('vigencia')} | Param. v{mem.get('parametro_versao')}", small))
        else:
            el.append(_p(f"Sem cálculo: {mem.get('motivo') or '; '.join(mem.get('motivos_classificacao') or [])}", small))
        el.append(Spacer(1, 1.5 * mm))
    el.append(PageBreak())
    el.append(Paragraph("5. Fundamentação legal (status da verificação)", h2))
    for r in legal_refs:
        el.append(_p(f"[{r['status_verificacao']}] {r['titulo']} — {r['dispositivo'] or ''}. {r['observacao'] or ''}", small))
        el.append(Spacer(1, 1 * mm))
    doc.build(el)
    return buf.getvalue()
