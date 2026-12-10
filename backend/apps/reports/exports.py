"""PDF (ReportLab) and XLSX (openpyxl) exports of any registered report."""
import io
from decimal import Decimal

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.shapes import Drawing
from reportlab.lib.units import inch

from apps.common import pdf
from apps.common.xlsx import safe_cell

FMT = {"money": '"$"#,##0.00', "int": "#,##0", "percent": '0.00"%"'}
KPI_LABELS = {
    "gross_sales": "Ventas brutas", "net_sales": "Ventas netas", "revenue": "Ingresos", "cogs": "COGS", "gross_profit": "Ganancia bruta",
    "operating_expenses": "Gastos operacionales", "processing_fees": "Comisiones de procesamiento", "operating_result": "Resultado operacional",
    "tax_collected": "IVU cobrado (por pagar)", "orders": "Órdenes", "units_sold": "Unidades vendidas", "refunds": "Reembolsos (sin IVU)",
}


def _fmt(value, kind):
    if value is None or value == "":
        return ""
    if kind == "money":
        return f"${Decimal(value):,.2f}"
    if kind == "int":
        return f"{int(value):,}"
    if kind == "percent":
        return f"{value}%"
    return str(value)


def _chart(rows, columns):
    money_cols = [c["key"] for c in columns if c["type"] == "money"]
    if not rows or not money_cols or len(rows) > 40:
        return None
    key = money_cols[0]
    d = Drawing(9 * inch, 2.4 * inch)
    chart = VerticalBarChart()
    chart.x, chart.y, chart.width, chart.height = 40, 30, 9 * inch - 60, 2.4 * inch - 50
    chart.data = [[float(r[key] or 0) for r in rows]]
    chart.categoryAxis.categoryNames = [str(r[columns[0]["key"]])[:10] for r in rows]
    chart.categoryAxis.labels.fontSize = 6
    chart.categoryAxis.labels.angle = 30 if len(rows) > 12 else 0
    chart.valueAxis.labels.fontSize = 7
    chart.bars[0].fillColor = pdf.GOLD
    d.add(chart)
    return d


def to_pdf(report: dict, *, user_email: str) -> bytes:
    cols = report["columns"]
    story = [
        pdf.Paragraph(report["title"], pdf.H1),
        pdf.Paragraph(f"Período: {report['period']} · Generado {pdf.local_now_str()} por {user_email}", pdf.BODY),
        pdf.Paragraph("Filtros: " + (", ".join(f"{k}={v}" for k, v in report["filters"].items()) or "none"), pdf.BODY),
        pdf.Spacer(1, 8),
    ]
    kpis = [(KPI_LABELS[k], v) for k, v in report["kpis"].items() if k in KPI_LABELS]
    if kpis:
        story += [pdf.Paragraph("Indicadores principales", pdf.H2),
                  pdf.table([[a, _fmt(b, "int" if isinstance(b, int) else "money")] for a, b in kpis], [3 * inch, 1.6 * inch], header=False),
                  pdf.Spacer(1, 8)]
    if report["key"] in ("revenue", "top_products", "sales") and (chart := _chart(report["rows"], cols)):
        story += [chart, pdf.Spacer(1, 6)]
    rows = [[c["label"] for c in cols]] + [[_fmt(r.get(c["key"]), c["type"]) for c in cols] for r in report["rows"]]
    has_totals = bool(report["totals"])
    if has_totals:
        rows.append(["Total"] + [_fmt(report["totals"].get(c["key"]), c["type"]) if c["key"] in report["totals"] else "" for c in cols[1:]])
    if len(rows) == 1:
        rows.append(["No hay datos para los filtros seleccionados."] + [""] * (len(cols) - 1))
    story += [pdf.Paragraph(f"Detalle ({report['row_count']} filas)", pdf.H2), pdf.table(rows, total_row=has_totals)]
    return pdf.build_pdf(story, subtitle=report["title"], wide=len(cols) > 6)


def to_xlsx(report: dict, *, user_email: str) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Reporte"
    brown = PatternFill("solid", fgColor="65483E")
    champagne = PatternFill("solid", fgColor="F5E9E4")
    cols = report["columns"]
    ws["A1"] = safe_cell(f"Yalinnette Beauty — {report['title']}")
    ws["A1"].font = Font(size=14, bold=True, color="65483E")
    ws["A2"] = safe_cell(f"Period: {report['period']}")
    ws["A3"] = safe_cell(f"Generado por {user_email} · {pdf.local_now_str()}")
    ws["A4"] = safe_cell("Filtros: " + (", ".join(f"{k}={v}" for k, v in report["filters"].items()) or "none"))
    header_row = 6
    for i, c in enumerate(cols, 1):
        cell = ws.cell(row=header_row, column=i, value=c["label"])
        cell.font, cell.fill, cell.alignment = Font(bold=True, color="FFFFFF"), brown, Alignment(horizontal="center")
    r = header_row
    for row in report["rows"]:
        r += 1
        for i, c in enumerate(cols, 1):
            v = row.get(c["key"])
            v = float(v) if isinstance(v, Decimal) else v
            cell = ws.cell(row=r, column=i, value=safe_cell(v))
            if c["type"] in FMT:
                cell.number_format = FMT[c["type"]]
    last_data = r
    if report["totals"]:
        r += 1
        ws.cell(row=r, column=1, value="Total").font = Font(bold=True)
        for i, c in enumerate(cols, 1):
            if c["key"] in report["totals"] and i > 1:
                letter = get_column_letter(i)
                cell = ws.cell(row=r, column=i, value=f"=SUM({letter}{header_row + 1}:{letter}{last_data})" if last_data > header_row else 0)
                cell.number_format = FMT.get(c["type"], "General")
                cell.font = Font(bold=True)
            ws.cell(row=r, column=i).fill = champagne
    ws.auto_filter.ref = f"A{header_row}:{get_column_letter(len(cols))}{max(last_data, header_row)}"
    ws.freeze_panes = ws.cell(row=header_row + 1, column=1)
    for i, c in enumerate(cols, 1):
        width = max([len(c["label"])] + [len(str(row.get(c["key"], ""))) for row in report["rows"][:500]])
        ws.column_dimensions[get_column_letter(i)].width = min(max(width + 2, 10), 50)
    if report["kpis"]:
        ks = wb.create_sheet("Resumen")
        ks.append(["Indicador", "Valor"])
        for cell in ks[1]:
            cell.font, cell.fill = Font(bold=True, color="FFFFFF"), brown
        for k, v in report["kpis"].items():
            if isinstance(v, (int, Decimal, float)) and not isinstance(v, bool):
                ks.append([KPI_LABELS.get(k, k.replace("_", " ").capitalize()), float(v) if isinstance(v, Decimal) else v])
                if isinstance(v, Decimal):
                    ks.cell(row=ks.max_row, column=2).number_format = FMT["money"]
        ks.column_dimensions["A"].width, ks.column_dimensions["B"].width = 34, 18
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
