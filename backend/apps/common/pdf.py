"""Branded PDF building blocks (ReportLab) shared by receipts and reports."""
import io
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

CHAMPAGNE = colors.HexColor("#F5E9E4")
NUDE = colors.HexColor("#D8B4A6")
GOLD = colors.HexColor("#A47E65")
BROWN = colors.HexColor("#65483E")
DARK = colors.HexColor("#49342B")
CREAM = colors.HexColor("#FAF7F4")

styles = getSampleStyleSheet()
H1 = ParagraphStyle("yb-h1", parent=styles["Title"], fontName="Times-Roman", textColor=BROWN, fontSize=20, alignment=0, spaceAfter=6)
H2 = ParagraphStyle("yb-h2", parent=styles["Heading2"], fontName="Times-Roman", textColor=BROWN, fontSize=13, spaceBefore=10)
BODY = ParagraphStyle("yb-body", parent=styles["BodyText"], fontName="Helvetica", textColor=DARK, fontSize=9, leading=12)
SMALL = ParagraphStyle("yb-small", parent=BODY, fontSize=7.5, textColor=BROWN)


def local_now_str() -> str:
    return timezone.now().astimezone(ZoneInfo(settings.BUSINESS_TIME_ZONE)).strftime("%Y-%m-%d %H:%M %Z")


def _decorate(canvas, doc, subtitle: str):
    w, h = doc.pagesize
    canvas.saveState()
    canvas.setFillColor(CHAMPAGNE)
    canvas.rect(0, h - 0.85 * inch, w, 0.85 * inch, stroke=0, fill=1)
    canvas.setFillColor(BROWN)
    canvas.circle(0.75 * inch, h - 0.42 * inch, 0.22 * inch, stroke=0, fill=1)
    canvas.setFillColor(CHAMPAGNE)
    canvas.setFont("Times-Roman", 16)
    canvas.drawCentredString(0.75 * inch, h - 0.48 * inch, "Y")
    canvas.setFillColor(BROWN)
    canvas.setFont("Times-Roman", 17)
    canvas.drawString(1.1 * inch, h - 0.42 * inch, settings.BRAND["name"])
    canvas.setFillColor(GOLD)
    canvas.setFont("Helvetica", 7.5)
    canvas.drawString(1.1 * inch, h - 0.6 * inch, settings.BRAND["slogan"].upper())
    canvas.setFillColor(DARK)
    canvas.setFont("Helvetica", 8)
    canvas.drawRightString(w - 0.6 * inch, h - 0.45 * inch, subtitle)
    canvas.setFillColor(BROWN)
    canvas.drawString(0.6 * inch, 0.45 * inch, f"{settings.BRAND['name']} · {settings.BRAND['domain']}")
    canvas.drawRightString(w - 0.6 * inch, 0.45 * inch, f"Página {doc.page}")
    canvas.restoreState()


def build_pdf(story, *, subtitle: str, wide: bool = False) -> bytes:
    buf = io.BytesIO()
    size = landscape(LETTER) if wide else LETTER
    doc = SimpleDocTemplate(buf, pagesize=size, topMargin=1.1 * inch, bottomMargin=0.8 * inch,
                            leftMargin=0.6 * inch, rightMargin=0.6 * inch, title=subtitle, author=settings.BRAND["name"])
    doc.build(story, onFirstPage=lambda c, d: _decorate(c, d, subtitle), onLaterPages=lambda c, d: _decorate(c, d, subtitle))
    return buf.getvalue()


def table(rows, col_widths=None, *, header=True, total_row=False):
    cells = [[Paragraph(str(c), BODY) if isinstance(c, str) and len(c) > 28 else c for c in r] for r in rows]
    t = Table(cells, colWidths=col_widths, repeatRows=1 if header else 0)
    style = [
        ("FONT", (0, 0), (-1, -1), "Helvetica", 8),
        ("TEXTCOLOR", (0, 0), (-1, -1), DARK),
        ("GRID", (0, 0), (-1, -1), 0.25, NUDE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, CREAM]),
    ]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), BROWN), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                  ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8)]
    if total_row:
        style += [("FONT", (0, -1), (-1, -1), "Helvetica-Bold", 8), ("BACKGROUND", (0, -1), (-1, -1), CHAMPAGNE)]
    t.setStyle(TableStyle(style))
    return t


__all__ = ["BODY", "H1", "H2", "SMALL", "Paragraph", "Spacer", "build_pdf", "local_now_str", "table"]
