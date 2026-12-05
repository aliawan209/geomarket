"""
PDF report generation (ReportLab - pure Python, works on Streamlit Cloud).

The map in the PDF is a schematic point map drawn directly from the data
(no screenshot of a web map is needed, so it works without a browser).
"""
from __future__ import annotations

import io
import math
import re
from datetime import datetime

from reportlab.graphics.charts.barcharts import HorizontalBarChart
from reportlab.graphics.shapes import Circle, Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

from . import config
from .ai_advisor import build_report

NAVY = colors.HexColor("#0B1F3A")
TEAL = colors.HexColor("#0FA3B1")
SLATE = colors.HexColor("#64748B")
LIGHT = colors.HexColor("#F1F5F9")
RED = colors.HexColor("#DC2626")
BLUE = colors.HexColor("#1D4ED8")
AMBER = colors.HexColor("#F2A541")

_styles = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=_styles["Heading1"], textColor=NAVY, fontSize=20, spaceAfter=6)
H2 = ParagraphStyle("H2", parent=_styles["Heading2"], textColor=NAVY, fontSize=14, spaceBefore=10, spaceAfter=4)
H3 = ParagraphStyle("H3", parent=_styles["Heading3"], textColor=TEAL, fontSize=11, spaceBefore=8, spaceAfter=2)
BODY = ParagraphStyle("Body", parent=_styles["BodyText"], fontSize=9.5, leading=13, alignment=TA_LEFT)
SMALL = ParagraphStyle("Small", parent=BODY, fontSize=8, leading=10.5, textColor=SLATE)
BULLET = ParagraphStyle("Bullet", parent=BODY, leftIndent=12, bulletIndent=2)

_EMOJI = re.compile("[\U0001F000-\U0001FFFF☀-➿️]")


def _clean(text: str) -> str:
    """Convert simple markdown to ReportLab mini-HTML and drop unsupported glyphs."""
    text = _EMOJI.sub("", str(text))
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<!\w)_(.+?)_(?!\w)", r"<i>\1</i>", text)
    return (text.replace("≥", ">=").replace("≤", "<=").replace("×", "x")
            .replace("per km²", "per sq km").replace("km²", "sq km"))


def _table(data, col_widths=None, header=True, font=8.5):
    t = Table(data, colWidths=col_widths, repeatRows=1 if header else 0)
    style = [("FONT", (0, 0), (-1, -1), "Helvetica", font), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
             ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#E2E8F0")),
             ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]),
             ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                  ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", font)]
    t.setStyle(TableStyle(style))
    return t


def point_map(result, size: float = 9 * cm) -> Drawing:
    """Schematic map: competitors (red), relevant generators/institutions (blue), others (grey)."""
    d = Drawing(size + 5.5 * cm, size)
    pad, r_m = 6, result.radius_m
    scale = (size / 2 - pad) / r_m
    cx = cy = size / 2
    d.add(Rect(0, 0, size, size, fillColor=colors.HexColor("#F8FAFC"), strokeColor=colors.HexColor("#CBD5E1")))
    d.add(Circle(cx, cy, r_m * scale, fillColor=None, strokeColor=NAVY, strokeDashArray=[3, 3]))
    relevant = set(config.GENERATOR_RELEVANCE.get(result.category, {})) | set(config.INSTITUTION_RELEVANCE.get(result.category, {}))
    relevant.discard("Other retail")
    coslat = math.cos(math.radians(result.lat))
    layers = [("other", colors.HexColor("#CBD5E1"), 1.3), ("gen", BLUE, 2.0), ("comp", RED, 2.8)]
    for kind, col, rad in layers:
        for _, p in result.places.iterrows():
            k = "comp" if p["category"] == result.category else ("gen" if p["category"] in relevant else "other")
            if k != kind:
                continue
            x = cx + (p["lon"] - result.lon) * 111_320 * coslat * scale
            y = cy + (p["lat"] - result.lat) * 111_320 * scale
            d.add(Circle(x, y, rad, fillColor=col, strokeColor=colors.white if kind == "comp" else None, strokeWidth=0.4))
    d.add(Polygon([cx, cy + 5, cx - 4, cy - 4, cx + 4, cy - 4], fillColor=AMBER, strokeColor=NAVY, strokeWidth=0.6))
    # scale bar (250 m)
    bar = 250 * scale
    d.add(Line(8, 10, 8 + bar, 10, strokeColor=NAVY, strokeWidth=1.5))
    d.add(String(8, 14, "250 m", fontSize=7, fillColor=NAVY))
    d.add(String(size - 14, size - 14, "N", fontSize=9, fillColor=NAVY, fontName="Helvetica-Bold"))
    lx = size + 0.5 * cm
    for i, (label, col) in enumerate([(f"Competitors ({result.category})", RED),
                                      ("Relevant customer generators", BLUE), ("Other mapped places", colors.HexColor("#CBD5E1")),
                                      ("Area centre", AMBER)]):
        y = size - 20 - i * 16
        d.add(Circle(lx + 4, y + 3, 3.5, fillColor=col, strokeColor=None))
        d.add(String(lx + 12, y, label, fontSize=7.5, fillColor=colors.black))
    d.add(String(lx, size - 100, f"Radius: {result.radius_m} m", fontSize=7.5, fillColor=SLATE))
    d.add(String(lx, size - 112, "Schematic - not to exact", fontSize=7, fillColor=SLATE))
    d.add(String(lx, size - 122, "cartographic standard", fontSize=7, fillColor=SLATE))
    return d


def factor_chart(score: dict) -> Drawing:
    f = list(score["factors"].values())
    d = Drawing(16 * cm, 4.6 * cm)
    ch = HorizontalBarChart()
    ch.x, ch.y, ch.width, ch.height = 5.4 * cm, 0.4 * cm, 9.5 * cm, 3.9 * cm
    ch.data = [[x["score"] for x in f][::-1]]
    ch.categoryAxis.categoryNames = [x["label"] for x in f][::-1]
    ch.categoryAxis.labels.fontSize = 7.5
    ch.categoryAxis.labels.boxAnchor = "e"
    ch.valueAxis.valueMin, ch.valueAxis.valueMax, ch.valueAxis.valueStep = 0, 100, 20
    ch.valueAxis.labels.fontSize = 7
    ch.bars[0].fillColor = TEAL
    ch.bars[0].strokeColor = None
    ch.barLabelFormat = "%.0f"
    ch.barLabels.fontSize = 7
    ch.barLabels.nudge = 8
    d.add(ch)
    return d


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(SLATE)
    canvas.drawString(1.8 * cm, 1.1 * cm, f"{config.APP_NAME} · Map data © OpenStreetMap contributors (ODbL) · "
                                          "Illustrative analysis - verify in the field")
    canvas.drawRightString(A4[0] - 1.8 * cm, 1.1 * cm, f"Page {doc.page}")
    canvas.setFillColor(NAVY)
    canvas.rect(0, A4[1] - 0.35 * cm, A4[0], 0.35 * cm, fill=1, stroke=0)
    canvas.restoreState()


def generate_pdf(results: list, category: str, include_marketing: bool = True,
                 prepared_for: str = "") -> bytes:
    """Build the PDF and return its bytes (for st.download_button)."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm,
                            topMargin=1.6 * cm, bottomMargin=1.8 * cm,
                            title=f"GeoMarket AI report - {category}", author=config.APP_NAME)
    story = []
    any_demo = any(r.is_demo for r in results)
    now = datetime.now().strftime("%d %B %Y, %H:%M")

    # ----- Cover / summary
    story.append(Paragraph("GeoMarket AI", ParagraphStyle("brand", parent=BODY, textColor=TEAL, fontSize=10,
                                                         fontName="Helvetica-Bold")))
    story.append(Paragraph(f"Location &amp; Marketing Analysis: {_clean(category)}", H1))
    story.append(Paragraph(f"Locations: {_clean(', '.join(r.name for r in results))}<br/>"
                           f"Generated: {now}" + (f"<br/>Prepared for: {_clean(prepared_for)}" if prepared_for else ""), BODY))
    if any_demo:
        story.append(Spacer(1, 6))
        story.append(_table([[Paragraph("<b>DEMONSTRATION DATA:</b> some or all locations in this report use simulated "
                                        "data because OpenStreetMap could not be reached. Figures are illustrative "
                                        "only and do not describe real businesses.", BODY)]],
                            [17.4 * cm], header=False))
    story.append(Spacer(1, 8))
    story.append(Paragraph("Executive summary", H2))
    rows = [["Location", "City", "Score", "Band", "Competitors", "Per sq km", "Data"]]
    for r in sorted(results, key=lambda x: x.score["total"], reverse=True):
        rows.append([Paragraph(_clean(r.name), SMALL), r.city, f"{r.score['total']:.1f}", r.score["band"], r.competition["n_competitors"],
                     r.competition["density_per_km2"], "Demo" if r.is_demo else "OSM"])
    story.append(_table(rows, [4.2 * cm, 2.2 * cm, 1.4 * cm, 3.6 * cm, 2 * cm, 1.6 * cm, 1.4 * cm]))
    best = max(results, key=lambda x: x.score["total"])
    story.append(Spacer(1, 6))
    story.append(Paragraph(f"Highest indicative score: <b>{_clean(best.name)}</b> ({best.score['total']:.1f}/100). "
                           "Scores summarise mapped data only; they are not forecasts of sales or success.", BODY))

    # ----- Per location
    for r in results:
        story.append(PageBreak())
        c, s = r.competition, r.score
        story.append(Paragraph(f"{_clean(r.name)} <font size=10 color='#64748B'>({_clean(r.city)})</font>", H1))
        story.append(Paragraph(f"Business type: <b>{_clean(category)}</b> · Radius {r.radius_m} m · "
                               f"Data: {_clean(r.meta.get('status', ''))} · Retrieved: {_clean(r.meta.get('retrieved_at', ''))}", SMALL))
        story.append(Spacer(1, 6))
        kpis = [["Score", "Competitors", "Nearest competitor", "Generator index", "Data confidence"],
                [f"{s['total']:.1f} / 100", str(c["n_competitors"]),
                 f"{c['nearest_competitor_m']:.0f} m" if c["nearest_competitor_m"] is not None else "n/a",
                 f"{c['generator_index']}", s["confidence"]]]
        story.append(_table(kpis, [3.5 * cm] * 5, font=8.5))
        story.append(Paragraph("Map", H2))
        story.append(point_map(r))
        story.append(KeepTogether([Paragraph("Opportunity score breakdown", H2), factor_chart(s)]))
        frows = [["Factor", "Weight", "Score", "Points", "Evidence"]]
        for f in s["factors"].values():
            frows.append([Paragraph(f["label"], SMALL), f"{f['weight']:.0f}%", f"{f['score']:.0f}",
                          f"{f['contribution']:.1f}", Paragraph(_clean(f"{f['input']}. {f['detail']}"), SMALL)])
        story.append(_table(frows, [4.2 * cm, 1.4 * cm, 1.3 * cm, 1.3 * cm, 9.2 * cm]))

        story.append(Paragraph("Competitor analysis", H2))
        crow = [["Metric", "Value"],
                ["Competitors in radius", c["n_competitors"]], ["Density (per sq km)", c["density_per_km2"]],
                ["Within 300 m of centre", c["within_300m"]],
                ["Average spacing between competitors", f"{c['avg_nn_m']:.0f} m" if c["avg_nn_m"] else "n/a"],
                ["Spatial pattern", c["pattern"]],
                ["Demand proxy (weighted generators + institutions)", c["demand_proxy"]],
                ["Potential micro-gap grid cells", f"{c['gap_cells']} of {c['grid_cells']}"],
                ["Complementary businesses", ", ".join(f"{k}: {v}" for k, v in c["complementary"].items())]]
        story.append(_table(crow, [8 * cm, 9.4 * cm]))
        near = c["competitors"].head(8)
        if not near.empty:
            story.append(Spacer(1, 6))
            nrows = [["Nearest competitors to centre", "Distance", "Address / tag"]]
            for _, p in near.iterrows():
                nrows.append([Paragraph(_clean(p["name"]), SMALL), f"{p['distance_m']:.0f} m",
                              Paragraph(_clean(p["address"] or p["osm_tag"]), SMALL)])
            story.append(_table(nrows, [7 * cm, 2 * cm, 8.4 * cm]))

        if include_marketing:
            rep = build_report(r, results if len(results) > 1 else None)
            story.append(Paragraph("Marketing recommendations", H2))
            story.append(Paragraph(f"<i>Engine: {_clean(rep['engine'])}</i>", SMALL))
            for sec, lines in rep["sections"].items():
                story.append(Paragraph(_clean(sec), H3))
                for line in lines:
                    story.append(Paragraph(_clean(line), BULLET, bulletText="•"))

    # ----- Sources & limitations
    story.append(PageBreak())
    story.append(Paragraph("Data sources, methodology and limitations", H1))
    srows = [["Location", "Data status", "Source", "Retrieved (UTC)", "Records"]]
    for r in results:
        srows.append([r.name, r.meta.get("status", ""), Paragraph(_clean(r.meta.get("source", "")), SMALL),
                      r.meta.get("retrieved_at", ""), len(r.places)])
    story.append(_table(srows, [3.6 * cm, 3.4 * cm, 4.6 * cm, 3.8 * cm, 1.6 * cm]))
    for title, text in [
        ("Sources", "Business and place locations: OpenStreetMap contributors via the Overpass API (Open Database "
                    "License). Base maps: OpenStreetMap / CARTO. No population, income, revenue or footfall figures are "
                    "used or invented by this application."),
        ("Scoring methodology", "Each factor is a weighted count of relevant mapped places converted to 0-100 with a "
                                "diminishing-returns curve: score = 100 x (1 - e^(-x/k)). Competition is scored from the "
                                "ratio of competitors to a demand proxy. The total is the weighted average of factors "
                                "using weights: " + ", ".join(f"{config.FACTOR_LABELS[k]} {v:.0f}%"
                                                              for k, v in results[0].score["weights"].items()) + "."),
        ("Limitations", "OpenStreetMap coverage in Pakistan is incomplete and uneven, so counts understate reality. "
                        "The score is an illustrative index, not a validated prediction. Absence of competitors does not "
                        "prove customer demand. Rent, footfall, visibility, household income, regulations and competitor "
                        "quality are not measured. Area centre points are approximate. Always validate with site visits, "
                        "footfall counts and conversations with customers and property agents."),
    ]:
        story.append(Paragraph(title, H2))
        story.append(Paragraph(_clean(text), BODY))

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buf.getvalue()
