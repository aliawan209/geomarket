"""Reusable interface components and the app's visual theme (CSS)."""
from __future__ import annotations

import html

import streamlit as st

from . import config

PALETTE = {
    "navy": "#0B1F3A", "navy2": "#132C4F", "teal": "#0FA3B1", "teal_dark": "#0B7C87",
    "amber": "#F2A541", "red": "#E4572E", "green": "#2BA84A", "slate": "#64748B",
    "bg": "#F5F7FA", "card": "#FFFFFF", "border": "#E3E8EF", "text": "#0F172A",
}

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"], .stMarkdown, .stText, button, input, textarea, select {{
    font-family: 'Inter', -apple-system, 'Segoe UI', Roboto, sans-serif;
}}
.block-container {{ padding-top: 3.2rem; padding-bottom: 3rem; max-width: 1400px; }}
[data-testid="stSidebar"] {{ background: linear-gradient(180deg, {PALETTE['navy']} 0%, {PALETTE['navy2']} 100%); }}
[data-testid="stSidebar"] * {{ color: #E2E8F0; }}
[data-testid="stSidebar"] [data-baseweb="select"] *, [data-testid="stSidebar"] input {{ color: {PALETTE['text']} !important; }}
[data-testid="stSidebar"] hr {{ border-color: rgba(255,255,255,0.12); }}
h1, h2, h3 {{ color: {PALETTE['navy']}; letter-spacing: -0.02em; }}
.gm-hero {{
    background: radial-gradient(circle at 85% 20%, rgba(15,163,177,0.35), transparent 45%),
                linear-gradient(135deg, {PALETTE['navy']} 0%, #183B66 100%);
    border-radius: 18px; padding: 2.6rem 2.6rem 2.2rem; color: white; margin-bottom: 1.4rem;
    box-shadow: 0 18px 40px -20px rgba(11,31,58,0.6);
}}
.gm-hero h1 {{ color: white; font-size: 2.6rem; font-weight: 800; margin: 0 0 .4rem; }}
.gm-hero p {{ color: #CBD5E1; font-size: 1.08rem; max-width: 760px; margin: 0; }}
.gm-eyebrow {{ text-transform: uppercase; letter-spacing: .14em; font-size: .74rem; font-weight: 700;
    color: {PALETTE['teal']}; margin-bottom: .5rem; }}
.gm-hero .gm-eyebrow {{ color: #5EEAD4; }}
.gm-pill {{ display:inline-block; padding: .22rem .7rem; border-radius: 999px; font-size: .75rem;
    font-weight: 600; margin-right: .4rem; margin-top: .9rem; background: rgba(255,255,255,0.1);
    border: 1px solid rgba(255,255,255,0.2); color: #E2E8F0; }}
.gm-card {{ background: {PALETTE['card']}; border: 1px solid {PALETTE['border']}; border-radius: 14px;
    padding: 1.1rem 1.2rem; height: 100%; box-shadow: 0 1px 2px rgba(15,23,42,0.04); }}
.gm-card h4 {{ margin: .2rem 0 .35rem; font-size: 1rem; color: {PALETTE['navy']}; }}
.gm-card p {{ margin: 0; color: {PALETTE['slate']}; font-size: .9rem; line-height: 1.45; }}
.gm-icon {{ width: 36px; height: 36px; border-radius: 10px; display:flex; align-items:center;
    justify-content:center; background: rgba(15,163,177,0.12); color: {PALETTE['teal_dark']};
    font-weight: 800; font-size: .95rem; }}
.gm-kpi {{ min-height: 118px; background: {PALETTE['card']}; border: 1px solid {PALETTE['border']}; border-radius: 14px;
    padding: 1rem 1.1rem; box-shadow: 0 1px 2px rgba(15,23,42,0.04); border-top: 3px solid {PALETTE['teal']}; }}
.gm-kpi .label {{ font-size: .74rem; text-transform: uppercase; letter-spacing: .08em; color: {PALETTE['slate']}; font-weight: 600; }}
.gm-kpi .value {{ font-size: 1.75rem; font-weight: 800; color: {PALETTE['navy']}; line-height: 1.2; margin-top: .2rem; }}
.gm-kpi .sub {{ font-size: .8rem; color: {PALETTE['slate']}; margin-top: .15rem; }}
.gm-section {{ margin: 1.6rem 0 .6rem; }}
.gm-section h2 {{ font-size: 1.35rem; margin: 0; }}
.gm-section p {{ color: {PALETTE['slate']}; margin: .2rem 0 0; font-size: .92rem; }}
.gm-badge {{ display:inline-block; padding: .18rem .6rem; border-radius: 6px; font-size: .74rem; font-weight: 700; }}
.gm-badge.real {{ background: #DCFCE7; color: #166534; }}
.gm-badge.demo {{ background: #FEF3C7; color: #92400E; }}
.gm-badge.ai {{ background: #E0F2FE; color: #075985; }}
.gm-note {{ background: #F8FAFC; border-left: 3px solid {PALETTE['amber']}; padding: .7rem 1rem;
    border-radius: 6px; font-size: .86rem; color: #334155; margin: .6rem 0; }}
.gm-footer {{ margin-top: 2.5rem; padding-top: 1rem; border-top: 1px solid {PALETTE['border']};
    color: {PALETTE['slate']}; font-size: .78rem; }}
.gm-step {{ font-weight: 800; color: {PALETTE['teal']}; font-size: 1.4rem; }}
div[data-testid="stMetric"] {{ background: white; border: 1px solid {PALETTE['border']}; border-radius: 12px; padding: .6rem .9rem; }}
.stTabs [data-baseweb="tab-list"] {{ gap: .3rem; overflow-x: auto; }}
/* Bigger, friendlier choice buttons (pills) */
button[data-testid^="stBaseButton-pills"] {{ font-size: 1rem !important; padding: .5rem 1rem !important;
    min-height: 44px; border-radius: 999px !important; }}
button[data-testid="stBaseButton-pillsActive"] {{ background: {PALETTE['teal']} !important; color: white !important;
    border-color: {PALETTE['teal']} !important; }}
div[data-testid="stDownloadButton"] button, div[data-testid="stButton"] button {{ min-height: 44px; }}
@media (max-width: 640px) {{
    html, body {{ font-size: 16px; }}
    h3 {{ font-size: 1.2rem !important; }}
    h4 {{ font-size: 1.05rem !important; }}
    button[data-testid^="stBaseButton-pills"] {{ font-size: .95rem !important; padding: .45rem .8rem !important; }}
    iframe {{ max-height: 380px; }}
    .block-container {{ padding: 1rem .8rem 2rem; }}
    .gm-hero {{ padding: 1.6rem 1.3rem; border-radius: 16px; }}
    .gm-hero h1 {{ font-size: 1.9rem; }}
    .gm-hero p {{ font-size: .95rem; }}
    .gm-kpi {{ min-height: 0; padding: .8rem .9rem; margin-bottom: .5rem; }}
    .gm-kpi .value {{ font-size: 1.35rem !important; }}
    .gm-card {{ margin-bottom: .6rem; }}
    .gm-section h2 {{ font-size: 1.15rem; }}
    .stTabs [data-baseweb="tab"] {{ padding: .45rem .7rem; font-size: .85rem; white-space: nowrap; }}
}}
.stTabs [data-baseweb="tab"] {{ border-radius: 8px 8px 0 0; padding: .5rem 1rem; font-weight: 600; }}
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def esc(text) -> str:
    return html.escape(str(text))


def hero(title: str, subtitle: str, eyebrow: str = "", pills: list[str] | None = None) -> None:
    pills_html = "".join(f'<span class="gm-pill">{esc(p)}</span>' for p in (pills or []))
    st.markdown(f"""<div class="gm-hero"><div class="gm-eyebrow">{esc(eyebrow)}</div>
        <h1>{esc(title)}</h1><p>{esc(subtitle)}</p>{pills_html}</div>""", unsafe_allow_html=True)


def page_header(title: str, subtitle: str = "", eyebrow: str = "") -> None:
    st.markdown(f"""<div class="gm-eyebrow">{esc(eyebrow)}</div>
        <h1 style="margin:0 0 .2rem;font-size:2rem;">{esc(title)}</h1>
        <p style="color:{PALETTE['slate']};margin:0 0 1rem;">{esc(subtitle)}</p>""", unsafe_allow_html=True)


def section(title: str, subtitle: str = "") -> None:
    sub = f"<p>{esc(subtitle)}</p>" if subtitle else ""
    st.markdown(f'<div class="gm-section"><h2>{esc(title)}</h2>{sub}</div>', unsafe_allow_html=True)


def kpi(label: str, value, sub: str = "", accent: str | None = None) -> None:
    style = f' style="border-top-color:{accent}"' if accent else ""
    size = "" if len(str(value)) <= 9 else ' style="font-size:1.15rem;line-height:1.35;"'
    st.markdown(f"""<div class="gm-kpi"{style}><div class="label">{esc(label)}</div>
        <div class="value"{size}>{esc(value)}</div><div class="sub">{esc(sub)}</div></div>""", unsafe_allow_html=True)


def kpi_row(items: list[tuple]) -> None:
    cols = st.columns(len(items))
    for col, item in zip(cols, items):
        with col:
            kpi(*item)


def feature_card(icon: str, title: str, text: str) -> None:
    st.markdown(f"""<div class="gm-card"><div class="gm-icon">{esc(icon)}</div>
        <h4>{esc(title)}</h4><p>{esc(text)}</p></div>""", unsafe_allow_html=True)


def data_badge(status: str) -> str:
    cls = "demo" if status == config.DATA_STATUS_DEMO else "real"
    return f'<span class="gm-badge {cls}">{esc(status)}</span>'


def note(text: str) -> None:
    st.markdown(f'<div class="gm-note">{text}</div>', unsafe_allow_html=True)


def score_color(score: float) -> str:
    if score >= 70:
        return PALETTE["green"]
    if score >= 55:
        return PALETTE["teal"]
    if score >= 40:
        return PALETTE["amber"]
    return PALETTE["red"]


def footer() -> None:
    st.markdown(f"""<div class="gm-footer">{config.APP_NAME} v{config.APP_VERSION} · Map data ©
        <a href="https://www.openstreetmap.org/copyright" target="_blank">OpenStreetMap contributors</a> (ODbL) ·
        Opportunity scores are illustrative indices, not validated predictions. Verify all findings in the field
        before making investment decisions.</div>""", unsafe_allow_html=True)
