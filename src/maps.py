"""Interactive Folium maps (OpenStreetMap-based)."""
from __future__ import annotations

import folium
import pandas as pd
from folium.plugins import Fullscreen, HeatMap, MarkerCluster, MiniMap

from . import config
from .ui import PALETTE, esc, score_color

TILE_ATTR = ('&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors '
             '&copy; <a href="https://carto.com/attributions">CARTO</a>')


def base_map(center=config.MAP_CENTER, zoom: int = 12) -> folium.Map:
    m = folium.Map(location=center, zoom_start=zoom, tiles=None, control_scale=True)
    folium.TileLayer("https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png",
                     attr=TILE_ATTR, name="Light (CARTO)", max_zoom=20).add_to(m)
    folium.TileLayer("OpenStreetMap", name="OpenStreetMap standard").add_to(m)
    Fullscreen(position="topright").add_to(m)
    return m


def _popup_html(row: pd.Series, competitor: bool = False) -> str:
    parts = [f"<div style='font-family:Inter,sans-serif;min-width:190px'>",
             f"<div style='font-weight:700;font-size:14px;color:{PALETTE['navy']}'>{esc(row['name'])}</div>",
             f"<div style='color:{config.CATEGORY_COLORS.get(row['category'], '#555')};font-weight:600;"
             f"font-size:12px'>{esc(row['category'])}{' · competitor' if competitor else ''}</div>",
             f"<div style='font-size:12px;color:#475569;margin-top:4px'>"]
    if row.get("address"):
        parts.append(f"📍 {esc(row['address'])}<br>")
    if row.get("opening_hours"):
        parts.append(f"🕑 {esc(row['opening_hours'])}<br>")
    if row.get("phone"):
        parts.append(f"☎ {esc(row['phone'])}<br>")
    if row.get("website"):
        parts.append(f"🔗 <a href='{esc(row['website'])}' target='_blank'>website</a><br>")
    parts.append(f"{row['distance_m']:.0f} m from area centre<br>")
    parts.append(f"<span style='color:#94A3B8'>{esc(row.get('osm_tag', ''))} · {esc(row.get('data_status', ''))}</span>")
    parts.append("</div></div>")
    return "".join(parts)


def area_map(places: pd.DataFrame, center_lat: float, center_lon: float, radius_m: int,
             categories: list[str], competitor_category: str | None = None,
             heatmap: bool = True, cluster: bool = True, height_zoom: int | None = None,
             highlight: tuple[float, float] | None = None) -> folium.Map:
    zoom = height_zoom or (16 if radius_m <= 500 else 15 if radius_m <= 1000 else 14)
    m = base_map((center_lat, center_lon), zoom)
    folium.Circle((center_lat, center_lon), radius=radius_m, color=PALETTE["navy"], weight=2,
                  fill=True, fill_opacity=0.03, dash_array="6 6",
                  tooltip=f"Analysis radius: {radius_m} m").add_to(m)
    folium.Marker((center_lat, center_lon), tooltip="Area centre",
                  icon=folium.Icon(color="darkblue", icon="crosshairs", prefix="fa")).add_to(m)

    shown = places[places["category"].isin(categories)] if categories else places.iloc[0:0]
    for cat in categories:
        sub = shown[shown["category"] == cat]
        if sub.empty:
            continue
        is_comp = cat == competitor_category
        fg = folium.FeatureGroup(name=f"{cat} ({len(sub)})", show=True)
        layer = MarkerCluster(disableClusteringAtZoom=16).add_to(fg) if (cluster and len(sub) > 40 and not is_comp) else fg
        color = config.CATEGORY_COLORS.get(cat, "#555")
        for _, row in sub.iterrows():
            folium.CircleMarker(
                (row["lat"], row["lon"]), radius=8 if is_comp else 5, color="white" if not is_comp else "#111827",
                weight=2 if is_comp else 1, fill=True, fill_color=color, fill_opacity=0.95 if is_comp else 0.8,
                tooltip=f"{row['name']} · {cat}", popup=folium.Popup(_popup_html(row, is_comp), max_width=280),
            ).add_to(layer)
        fg.add_to(m)

    if heatmap and competitor_category:
        comp = places[places["category"] == competitor_category]
        if len(comp) >= 2:
            HeatMap(comp[["lat", "lon"]].values.tolist(), name=f"{competitor_category} concentration",
                    radius=28, blur=22, min_opacity=0.3,
                    gradient={0.2: "#FDE68A", 0.5: "#F59E0B", 0.8: "#DC2626", 1.0: "#7F1D1D"}).add_to(m)
    if highlight:
        folium.Marker(highlight, tooltip="Selected point",
                      icon=folium.Icon(color="orange", icon="star", prefix="fa")).add_to(m)
    folium.LayerControl(collapsed=True).add_to(m)
    MiniMap(toggle_display=True, position="bottomleft").add_to(m)
    return m


def overview_map(results: list, height_zoom: int = 11) -> folium.Map:
    m = base_map(config.MAP_CENTER, height_zoom)
    for r in results:
        color = score_color(r.score["total"])
        folium.Circle((r.lat, r.lon), radius=r.radius_m, color=color, weight=2, fill=True,
                      fill_color=color, fill_opacity=0.25).add_to(m)
        folium.Marker(
            (r.lat, r.lon),
            icon=folium.DivIcon(html=f"""<div style="transform:translate(-50%,-50%);background:{color};
                color:white;font:700 12px Inter,sans-serif;padding:3px 7px;border-radius:999px;
                box-shadow:0 2px 6px rgba(0,0,0,.3);white-space:nowrap">{r.score['total']:.0f}</div>"""),
            tooltip=(f"<b>{esc(r.name)}</b> ({esc(r.city)})<br>Score: {r.score['total']}/100<br>"
                     f"Competitors: {r.competition['n_competitors']}<br>{esc(r.meta.get('status', ''))}"),
        ).add_to(m)
    return m


def gap_map(result) -> folium.Map:
    """Grid cells: green = customer-generators but no competitor within 300 m."""
    c = result.competition
    m = base_map((result.lat, result.lon), 15 if result.radius_m <= 1000 else 14)
    grid = c["grid"]
    half_lat = 125 / 111_320
    import math
    half_lon = 125 / (111_320 * math.cos(math.radians(result.lat)))
    for _, g in grid.iterrows():
        if g["gap_signal"]:
            color, op, tip = PALETTE["green"], 0.45, "Potential gap: customer-generators, no competitor within 300 m"
        elif g["competitors_300m"] > 0:
            op = min(0.15 + 0.08 * g["competitors_300m"], 0.6)
            color, tip = PALETTE["red"], f"{int(g['competitors_300m'])} competitor(s) within 300 m"
        else:
            color, op, tip = "#CBD5E1", 0.15, "Few mapped customer-generators"
        folium.Rectangle([(g["lat"] - half_lat, g["lon"] - half_lon), (g["lat"] + half_lat, g["lon"] + half_lon)],
                         color=None, fill=True, fill_color=color, fill_opacity=op,
                         tooltip=f"{tip} · generators: {int(g['generators_300m'])}").add_to(m)
    for _, row in c["competitors"].iterrows():
        folium.CircleMarker((row["lat"], row["lon"]), radius=5, color="#111827", weight=1, fill=True,
                            fill_color=PALETTE["red"], fill_opacity=1, tooltip=row["name"]).add_to(m)
    folium.Circle((result.lat, result.lon), radius=result.radius_m, color=PALETTE["navy"], weight=2,
                  dash_array="6 6", fill=False).add_to(m)
    return m


def simple_map(result, customer_categories: list[str]) -> folium.Map:
    """Easy-to-read map: red = competitors, blue = places that bring customers."""
    zoom = 16 if result.radius_m <= 500 else 15 if result.radius_m <= 1000 else 14
    m = base_map((result.lat, result.lon), zoom)
    folium.Circle((result.lat, result.lon), radius=result.radius_m, color=PALETTE["navy"], weight=2,
                  fill=True, fill_opacity=0.04, dash_array="6 6").add_to(m)
    folium.Marker((result.lat, result.lon), tooltip=result.name,
                  icon=folium.Icon(color="darkblue", icon="star", prefix="fa")).add_to(m)
    places = result.places
    for _, row in places[places["category"].isin(customer_categories)].iterrows():
        folium.CircleMarker((row["lat"], row["lon"]), radius=5, color="white", weight=1, fill=True,
                            fill_color="#2563EB", fill_opacity=0.85,
                            tooltip=f"{row['name']} ({row['category']})").add_to(m)
    for _, row in places[places["category"] == result.category].iterrows():
        folium.CircleMarker((row["lat"], row["lon"]), radius=8, color="white", weight=2, fill=True,
                            fill_color="#DC2626", fill_opacity=0.95,
                            tooltip=f"Competitor: {row['name']}",
                            popup=folium.Popup(_popup_html(row, True), max_width=260)).add_to(m)
    return m
