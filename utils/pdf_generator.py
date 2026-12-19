"""PDF assessment report (ReportLab). Tolerates missing keys; never crashes on odd input."""
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle)

NAVY, BLUE, LIGHT, GRID = colors.HexColor("#1E293B"), colors.HexColor("#2563EB"), colors.HexColor("#F8FAFC"), colors.HexColor("#CBD5E1")
LEVEL_COLORS = {"Low": "#15803D", "Moderate": "#CA8A04", "High": "#EA580C", "Very High": "#B91C1C"}


def _t(value, default="Not available"):
    if value is None or value == "":
        return escape(default)
    return escape(str(value))


def _fmt_time(value):
    if not value:
        return "Not available"
    return str(value).replace("T", " ")[:19]


def generate_assessment_pdf(report):
    """Return PDF bytes for a report dict produced by ReportGenerationAgent."""
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=16 * mm, bottomMargin=18 * mm,
                            title=report.get("report_title", "Flood Risk Assessment"), author="DisasterLens AI")
    base = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=base["BodyText"], fontName="Helvetica", fontSize=9.5, leading=13, alignment=TA_LEFT)
    small = ParagraphStyle("small", parent=body, fontSize=8.5, leading=11, textColor=colors.HexColor("#475569"))
    cell = ParagraphStyle("cell", parent=body, fontSize=8.8, leading=11.5)
    h2 = ParagraphStyle("h2", parent=body, fontName="Helvetica-Bold", fontSize=12, textColor=NAVY, spaceBefore=10, spaceAfter=4)
    title = ParagraphStyle("title", parent=body, fontName="Helvetica-Bold", fontSize=19, textColor=colors.white, leading=23)
    sub = ParagraphStyle("sub", parent=body, fontSize=9.5, textColor=colors.HexColor("#CBD5E1"))

    risk = report.get("risk_assessment", {})
    prep = report.get("emergency_preparedness", {})
    inputs = report.get("inputs", {})
    sources = report.get("data_sources", {})
    ts = report.get("timestamps", {})
    quality = report.get("data_quality", {})
    loc = report.get("location_details", {})
    level = str(risk.get("risk_level", "Unknown"))
    lvl_color = LEVEL_COLORS.get(level, "#475569")
    maxp = risk.get("max_points", {}) or {}
    W = A4[0] - 36 * mm

    def table(rows, widths, header=True):
        data = [[Paragraph(str(c), cell) for c in r] for r in rows]
        t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
        style = [("GRID", (0, 0), (-1, -1), 0.4, GRID), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                 ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                 ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
        if header:
            style += [("BACKGROUND", (0, 0), (-1, 0), NAVY)]
            data[0] = [Paragraph(f'<font color="white"><b>{c}</b></font>', cell) for c in rows[0]]
            t = Table(data, colWidths=widths, repeatRows=1)
        for i in range(1 if header else 0, len(rows)):
            if (i % 2) == 0:
                style.append(("BACKGROUND", (0, i), (-1, i), LIGHT))
        t.setStyle(TableStyle(style))
        return t

    def bullets(items):
        items = items or ["None"]
        return [Paragraph(f"&bull; {_t(i)}", body) for i in items]

    story = []
    banner = Table([[Paragraph("DisasterLens AI", title)], [Paragraph("Flood Risk Assessment &amp; Emergency Preparedness Report", sub)]], colWidths=[W])
    banner.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), NAVY), ("LEFTPADDING", (0, 0), (-1, -1), 12),
                                ("TOPPADDING", (0, 0), (0, 0), 12), ("BOTTOMPADDING", (0, -1), (-1, -1), 12),
                                ("LINEBELOW", (0, -1), (-1, -1), 3, BLUE)]))
    story += [banner, Spacer(1, 8)]

    big = ParagraphStyle("big", parent=body, fontName="Helvetica-Bold", fontSize=18, leading=24, textColor=colors.HexColor(lvl_color))
    mid = ParagraphStyle("mid", parent=big, fontSize=14, leading=24)
    summary = Table([[Paragraph(f"<b>Location</b><br/>{_t(report.get('location'))}", body),
                      [Paragraph("<b>Risk score</b>", body), Paragraph(f"{_t(risk.get('risk_score'), 'N/A')}/100", big)],
                      [Paragraph("<b>Risk level</b>", body), Paragraph(_t(level), mid)],
                      Paragraph(f"<b>Data confidence</b><br/>{_t(quality.get('confidence'))}", body)]],
                    colWidths=[W * 0.34, W * 0.22, W * 0.22, W * 0.22])
    summary.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, GRID), ("INNERGRID", (0, 0), (-1, -1), 0.4, GRID),
                                 ("BACKGROUND", (0, 0), (-1, -1), LIGHT), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                 ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    story += [summary]

    story.append(Paragraph("Score breakdown", h2))
    story.append(table([["Indicator", "Input", "Points"],
                        ["Rainfall (past 24 h)", f"{_t(inputs.get('rainfall_mm'))} mm", f"{_t(risk.get('rainfall_contribution'), '0')} / {maxp.get('rainfall', 40)}"],
                        ["River condition", _t(inputs.get("river_condition")), f"{_t(risk.get('river_contribution'), '0')} / {maxp.get('river', 40)}"],
                        ["Weather condition", _t(inputs.get("weather_condition")), f"{_t(risk.get('weather_contribution'), '0')} / {maxp.get('weather', 20)}"]],
                       [W * 0.4, W * 0.35, W * 0.25]))
    story.append(Spacer(1, 4))
    story += bullets(risk.get("contributing_factors"))

    story.append(Paragraph("Inputs, data sources &amp; timestamps", h2))
    coords = f"{_t(loc.get('latitude'), 'n/a')}, {_t(loc.get('longitude'), 'n/a')}"
    story.append(table([["Item", "Value"],
                        ["Rainfall source", _t(sources.get("rainfall", report.get("data_source")))],
                        ["Weather source", _t(sources.get("weather", report.get("data_source")))],
                        ["River source", _t(sources.get("river", report.get("data_source")))],
                        ["Coordinates / timezone", f"{coords} / {_t(loc.get('timezone'), 'n/a')}"],
                        ["Forecast rainfall (next 24 h / 48 h)", f"{_t(inputs.get('forecast_next_24h_mm'), 'n/a')} mm / {_t(inputs.get('forecast_next_48h_mm'), 'n/a')} mm (informational, not scored)"],
                        ["Data retrieved", _fmt_time(ts.get("data_retrieved_at"))],
                        ["Inputs validated", _fmt_time(ts.get("validated_at"))],
                        ["Report generated", _fmt_time(ts.get("generated_at"))]],
                       [W * 0.36, W * 0.64]))

    story.append(Paragraph("Data quality", h2))
    story += bullets(quality.get("notes") or ["No data-quality issues were flagged."])

    block = [Paragraph("Preparedness guidance", h2)]
    for a in prep.get("priority_actions", []):
        block.append(Paragraph(f"<b>Priority:</b> {_t(a)}", body))
    block.append(Spacer(1, 3))
    block += bullets(prep.get("recommendations"))
    if prep.get("contacts_note"):
        block += [Spacer(1, 3), Paragraph(_t(prep["contacts_note"]), small)]
    story.append(KeepTogether(block[:3]))
    story += block[3:]

    story.append(Paragraph("Limitations &amp; important notice", h2))
    story += [Paragraph(f"&bull; {_t(x)}", small) for x in report.get("limitations", [])]
    story += [Spacer(1, 4), Paragraph(f"<b>{_t(report.get('important_notice'), '')}</b>", small)]

    def footer(canvas, d):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.HexColor("#64748B"))
        canvas.drawString(18 * mm, 10 * mm, "DisasterLens AI - prototype decision-support tool, not an official warning service")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {d.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()
