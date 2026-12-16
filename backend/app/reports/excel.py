import io
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

FILL = {"VERDE": "C6EFCE", "AMARELO": "FFEB9C", "VERMELHO": "FFC7CE", "CINZA": "D9D9D9", "AZUL": "BDD7EE"}
HEAD = ["NF", "Fornecedor", "Data", "Produto", "NCM", "CEST", "CFOP", "CST", "Valor produto", "MVA", "Alíquota interna", "Base ST",
        "ICMS próprio (dedutível)", "ICMS-ST", "Tipo", "Status", "Avisos"]
DISCLAIMER = ("Resultado dependente dos dados informados (XML) e dos parâmetros tributários cadastrados. Valores marcados como "
              "SIMULAÇÃO PRELIMINAR não foram validados juridicamente e não compõem o total apurado.")


def _safe(v):
    """Evita injeção de fórmulas em planilhas (CSV/Excel injection)."""
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@"):
        return "'" + v
    return v


def build_excel(company, rows, totais, memorias, por_nota=None) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Apuração"
    ws.append([f"ST AutoPR — Apuração de ICMS-ST — {company.razao_social} ({company.cnpj})"])
    ws["A1"].font = Font(bold=True, size=13, color="4B1D7A")
    ws.append([DISCLAIMER])
    ws.append([])
    ws.append(HEAD)
    for c in ws[4]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="4B1D7A")
        c.alignment = Alignment(horizontal="center", wrap_text=True)
    for r in rows:
        ws.append([_safe(x) for x in [r["nf"], r["fornecedor"], r["data"], r["produto"], r["ncm"], r["cest"], r["cfop"], r["cst"],
                   r["valor_produto"], r["mva"], r["aliquota_interna"], r["base_st"], r["icms_proprio"], r["icms_st"],
                   "DEFINITIVO" if r["definitivo"] else ("PRELIMINAR" if r["icms_st"] is not None else "—"), r["status"],
                   " | ".join(a["mensagem"] for a in r.get("avisos", []))]])
        ws.cell(ws.max_row, 16).fill = PatternFill("solid", fgColor=FILL.get(r["status"], "FFFFFF"))
        for col in (9, 12, 13, 14):
            ws.cell(ws.max_row, col).number_format = "#,##0.00"
        for col in (10, 11):
            ws.cell(ws.max_row, col).number_format = "0.00%"
    n = ws.max_row
    ws.append([])
    ws.append(["TOTAIS"])
    ws.cell(ws.max_row, 1).font = Font(bold=True)
    ws.append(["Total de mercadorias", None, None, None, None, None, None, None, f"=SUM(I5:I{n})"])
    ws.append(["Total ICMS-ST calculado (definitivo)", None, None, None, None, None, None, None, totais["icms_st_calculado"]])
    ws.append(["Total ICMS-ST preliminar (não validado)", None, None, None, None, None, None, None, totais["icms_st_preliminar"]])
    ws.append(["Total ICMS destacado", None, None, None, None, None, None, None, totais["icms_destacado"]])
    ws.append(["Total ICMS-ST destacado", None, None, None, None, None, None, None, totais["icms_st_destacado"]])
    ws.append(["Itens pendentes", None, None, None, None, None, None, None, totais["pendentes"]])
    ws.append(["Itens com divergências", None, None, None, None, None, None, None, totais["divergencias"]])
    for i, w in enumerate([10, 32, 12, 40, 11, 10, 8, 6, 14, 9, 10, 14, 16, 14, 13, 11, 60], 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = "A5"
    ws.auto_filter.ref = f"A4:{get_column_letter(len(HEAD))}{n}"

    wn = wb.create_sheet("ICMS-ST por nota", 0)
    wn.append([f"ICMS-ST por nota — {company.razao_social} ({company.cnpj})"])
    wn["A1"].font = Font(bold=True, size=13, color="4B1D7A")
    wn.append(["O recolhimento é feito por nota. Valores PRELIMINARES dependem de validação do cadastro tributário."])
    wn.append([])
    hn = ["NF", "Série", "Fornecedor", "Emissão", "Chave", "Itens", "Itens calculados", "Itens sem cálculo",
          "ICMS-ST definitivo", "ICMS-ST preliminar", "ICMS-ST da nota", "ICMS-ST destacado no XML", "Divergências", "Tipo"]
    wn.append(hn)
    for c in wn[4]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="4B1D7A")
        c.alignment = Alignment(horizontal="center", wrap_text=True)
    for r in por_nota or []:
        wn.append([_safe(x) for x in [r["numero"], r["serie"], r["fornecedor"], r["data"], r["chave"], r["itens"], r["itens_calculados"],
                   r["itens_sem_calculo"], r["icms_st_definitivo"], r["icms_st_preliminar"], r["icms_st_total"],
                   r["icms_st_destacado"], r["divergencias"], "DEFINITIVO" if r["tudo_definitivo"] else "PRELIMINAR"]])
        for col in (9, 10, 11, 12):
            wn.cell(wn.max_row, col).number_format = "#,##0.00"
    for i, w in enumerate([10, 6, 32, 12, 46, 7, 10, 10, 14, 14, 14, 14, 11, 12], 1):
        wn.column_dimensions[get_column_letter(i)].width = w
    wn.freeze_panes = "A5"
    wb.active = 0

    wm = wb.create_sheet("Memória de cálculo")
    wm.append(["NF", "Item", "Produto", "Campo", "Valor"])
    for c in wm[1]:
        c.font = Font(bold=True)
    for m in memorias:
        for k, v in (m["memoria"] or {}).items():
            if isinstance(v, dict):
                v = "; ".join(f"{a}={b}" for a, b in v.items())
            wm.append([m["nf"], m["n_item"], _safe(m["produto"]), k, _safe(str(v)) if v is not None else ""])
    wm.column_dimensions["C"].width = 40
    wm.column_dimensions["D"].width = 32
    wm.column_dimensions["E"].width = 90
    wr = wb.create_sheet("Informações")
    for line in [f"Gerado em {datetime.now():%d/%m/%Y %H:%M}", DISCLAIMER,
                 "Status: VERDE validado | AMARELO revisar | VERMELHO inconsistência | CINZA não localizado na tabela | AZUL ST já destacado."]:
        wr.append([line])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
