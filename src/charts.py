"""Plotly charts with a consistent professional style."""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from . import config
from .ui import PALETTE, score_color

FONT = "Inter, -apple-system, Segoe UI, sans-serif"
SEQ = [PALETTE["teal"], PALETTE["navy"], PALETTE["amber"], "#7C3AED", PALETTE["red"], "#16A34A", "#DB2777", "#0891B2"]


def _style(fig: go.Figure, height: int = 360, legend: bool = True) -> go.Figure:
    fig.update_layout(
        height=height, margin=dict(l=10, r=10, t=40, b=10), font=dict(family=FONT, size=12, color="#334155"),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", showlegend=legend,
        title_font=dict(size=14, color=PALETTE["navy"]), hoverlabel=dict(font_family=FONT),
        legend=dict(orientation="h", yanchor="top", y=-0.18, xanchor="left", x=0, title_text=""),
    )
    fig.update_xaxes(gridcolor="#EEF2F7", zerolinecolor="#E2E8F0")
    fig.update_yaxes(gridcolor="#EEF2F7", zerolinecolor="#E2E8F0")
    return fig


def score_gauge(total: float, title: str = "Opportunity score") -> go.Figure:
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=total, number={"suffix": "/100", "font": {"size": 34, "color": PALETTE["navy"]}},
        title={"text": title, "font": {"size": 13, "color": PALETTE["slate"]}},
        gauge={"axis": {"range": [0, 100], "tickcolor": "#CBD5E1"}, "bar": {"color": score_color(total), "thickness": 0.28},
               "bgcolor": "white", "borderwidth": 0,
               "steps": [{"range": [0, 40], "color": "#FEE2E2"}, {"range": [40, 55], "color": "#FEF3C7"},
                         {"range": [55, 70], "color": "#CCFBF1"}, {"range": [70, 100], "color": "#DCFCE7"}]}))
    return _style(fig, 250, False)


def factor_bars(score: dict) -> go.Figure:
    f = list(score["factors"].values())
    df = pd.DataFrame({"Factor": [x["label"] for x in f], "Score": [x["score"] for x in f],
                       "Weight": [x["weight"] for x in f], "Contribution": [x["contribution"] for x in f]})
    fig = go.Figure()
    fig.add_bar(y=df["Factor"], x=df["Score"], orientation="h", name="Factor score (0-100)",
                marker_color=[score_color(s) for s in df["Score"]],
                text=[f"{s:.0f}" for s in df["Score"]], textposition="outside",
                customdata=df[["Weight", "Contribution"]].values,
                hovertemplate="%{y}<br>Score %{x:.1f}<br>Weight %{customdata[0]:.0f}%<br>"
                              "Adds %{customdata[1]:.1f} points<extra></extra>")
    fig.update_xaxes(range=[0, 110], title="Factor score (0-100)")
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(title="Factor scores")
    return _style(fig, 300, False)


def contribution_waterfall(score: dict) -> go.Figure:
    f = list(score["factors"].values())
    fig = go.Figure(go.Waterfall(
        x=[x["label"].replace(" & ", " &<br>").replace("-generating", "-<br>generating") for x in f] + ["Total"],
        y=[x["contribution"] for x in f] + [0], measure=["relative"] * len(f) + ["total"],
        text=[f"+{x['contribution']:.1f}" for x in f] + [f"{score['total']:.1f}"], textposition="outside",
        connector={"line": {"color": "#CBD5E1"}}, increasing={"marker": {"color": PALETTE["teal"]}},
        totals={"marker": {"color": PALETTE["navy"]}}))
    fig.update_yaxes(range=[0, 110], title="Points")
    fig.update_layout(title="How the score is built (weight × factor score)")
    return _style(fig, 340, False)


def category_mix(places: pd.DataFrame, top: int = 14) -> go.Figure:
    counts = places["category"].value_counts().head(top).reset_index()
    counts.columns = ["Category", "Count"]
    fig = px.bar(counts, x="Count", y="Category", orientation="h", color="Category",
                 color_discrete_map=config.CATEGORY_COLORS, text="Count")
    fig.update_yaxes(autorange="reversed", title=None)
    fig.update_layout(title="Mapped places by type")
    return _style(fig, 420, False)


def landscape_chart(landscape: pd.DataFrame, highlight: str) -> go.Figure:
    colors = [PALETTE["navy"] if c == highlight else "#94A3B8" for c in landscape["Category"]]
    fig = go.Figure()
    fig.add_bar(x=landscape["Category"], y=landscape["Competitors"], name="Competitors", marker_color=colors)
    fig.add_scatter(x=landscape["Category"], y=landscape["Demand proxy"], name="Demand proxy",
                    mode="markers+lines", marker=dict(size=10, color=PALETTE["amber"]), yaxis="y2",
                    line=dict(dash="dot", color=PALETTE["amber"]))
    fig.update_layout(title="Supply vs. demand signals across business categories",
                      yaxis=dict(title="Mapped competitors", rangemode="tozero"),
                      yaxis2=dict(title="Demand proxy (weighted)", overlaying="y", side="right", showgrid=False,
                                  rangemode="tozero"))
    return _style(fig, 380)


def distance_histogram(comp: pd.DataFrame, category: str) -> go.Figure:
    fig = px.histogram(comp, x="distance_m", nbins=12, color_discrete_sequence=[PALETTE["teal"]])
    fig.update_layout(title=f"{category} distance from area centre", bargap=0.08)
    fig.update_xaxes(title="Metres from centre")
    fig.update_yaxes(title="Count")
    return _style(fig, 300, False)


def nn_histogram(nn_values, category: str) -> go.Figure:
    fig = px.histogram(x=nn_values, nbins=12, color_discrete_sequence=[PALETTE["navy"]])
    fig.update_layout(title=f"Distance to nearest other {category.lower()}", bargap=0.08)
    fig.update_xaxes(title="Metres")
    fig.update_yaxes(title="Count")
    return _style(fig, 300, False)


def complementary_chart(compl: dict) -> go.Figure:
    df = pd.DataFrame({"Category": list(compl), "Count": list(compl.values())})
    fig = px.bar(df, x="Category", y="Count", color="Category", color_discrete_map=config.CATEGORY_COLORS, text="Count")
    fig.update_layout(title="Complementary businesses nearby")
    return _style(fig, 300, False)


def ranking_chart(summary: pd.DataFrame) -> go.Figure:
    s = summary.sort_values("Opportunity score")
    fig = go.Figure(go.Bar(
        x=s["Opportunity score"], y=s["Location"], orientation="h",
        marker_color=[score_color(v) for v in s["Opportunity score"]],
        text=[f"{v:.0f}" for v in s["Opportunity score"]], textposition="outside",
        customdata=s[["Competitors", "City"]].values,
        hovertemplate="%{y} (%{customdata[1]})<br>Score %{x:.1f}<br>Competitors %{customdata[0]}<extra></extra>"))
    fig.update_xaxes(range=[0, 108], title="Opportunity score (illustrative)")
    fig.update_layout(title="Opportunity ranking")
    return _style(fig, max(320, 34 * len(s) + 80), False)


def competition_vs_demand(summary: pd.DataFrame) -> go.Figure:
    fig = px.scatter(summary, x="Customer generators", y="Competitors", size="Total places", color="City",
                     text="Location", color_discrete_sequence=[PALETTE["teal"], PALETTE["amber"], PALETTE["navy"]],
                     size_max=38)
    fig.update_traces(textposition="top center", textfont_size=10)
    fig.update_layout(title="Competition vs. customer-generator signals (bottom-right = fewer competitors per demand signal)")
    return _style(fig, 470)


def comparison_bars(summary: pd.DataFrame, metrics: list[str]) -> go.Figure:
    long = summary.melt(id_vars="Location", value_vars=metrics, var_name="Metric", value_name="Value")
    fig = px.bar(long, x="Metric", y="Value", color="Location", barmode="group", color_discrete_sequence=SEQ, text="Value")
    fig.update_traces(texttemplate="%{text:.0f}", textposition="outside")
    fig.update_layout(title="Side-by-side indicators", xaxis_title=None, yaxis_title=None)
    fig.update_xaxes(tickangle=0)
    return _style(fig, 470)


def radar_chart(results: list) -> go.Figure:
    fig = go.Figure()
    for i, r in enumerate(results):
        f = list(r.score["factors"].values())
        short = {"Customer-generating places": "Customer<br>generators", "Competition & market gaps": "Competition<br>& gaps",
                 "Commercial accessibility": "Access", "Relevant institutions": "Institutions",
                 "Other market indicators": "Other<br>indicators"}
        labels = [short.get(x["label"], x["label"]) for x in f]
        vals = [x["score"] for x in f]
        fig.add_trace(go.Scatterpolar(r=vals + vals[:1], theta=labels + labels[:1], name=r.name, fill="toself",
                                      opacity=0.55, line=dict(color=SEQ[i % len(SEQ)], width=2)))
    fig.update_layout(title="Factor profile", polar=dict(radialaxis=dict(range=[0, 100], gridcolor="#E2E8F0"),
                                                         angularaxis=dict(gridcolor="#E2E8F0")))
    fig = _style(fig, 470)
    fig.update_layout(margin=dict(l=90, r=90, t=50, b=40), legend=dict(y=-0.08))
    return fig


def category_stack(results: list) -> go.Figure:
    rows = []
    for r in results:
        for cat in config.BUSINESS_CATEGORIES:
            rows.append({"Location": r.name, "Category": cat, "Count": int((r.places["category"] == cat).sum())})
    df = pd.DataFrame(rows)
    fig = px.bar(df, x="Location", y="Count", color="Category", color_discrete_map=config.CATEGORY_COLORS)
    fig.update_layout(title="Business category mix", barmode="stack", xaxis_title=None)
    return _style(fig, 470)
