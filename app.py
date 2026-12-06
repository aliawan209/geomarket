"""
GeoMarket - Intelligent Location & Marketing Analytics
for Islamabad and Rawalpindi, Pakistan.

Run locally with:   streamlit run app.py
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from src import charts, config, maps, simple, ui
from src.ai_advisor import ENGINE_RULES, advise, build_report, llm_provider, report_to_markdown
from src.analysis import AreaResult, run_analysis
from src.competitors import nearest_competitors
from src.data_retrieval import geocode, get_places, has_fresh_cache, recently_failed
from src.report import generate_pdf
from src.scoring import factor_table
from src.spatial import haversine_m, nearest_neighbour_distances

st.set_page_config(page_title=f"{config.APP_NAME} · Islamabad & Rawalpindi", page_icon="📍",
                   layout="wide", initial_sidebar_state="collapsed")
ui.inject_css()

# ==========================================================================
# Session state
# ==========================================================================
st.session_state.setdefault("weights", dict(config.DEFAULT_WEIGHTS))
st.session_state.setdefault("custom_locations", {})
st.session_state.setdefault("chat", [])
st.session_state.setdefault("loaded_meta", {})


def all_locations() -> dict[str, dict]:
    return {**config.AREAS, **st.session_state["custom_locations"]}


# ==========================================================================
# Data access (cached)
# ==========================================================================
@st.cache_data(show_spinner=False, ttl=6 * 3600, max_entries=300)
def _cached_places(lat: float, lon: float, radius: int, name: str, mode: str, retry_bucket: int):
    return get_places(lat, lon, radius, name, mode)


def cached_places(lat: float, lon: float, radius: int, name: str, mode: str):
    """Cache results in memory. If live data is not yet on disk (API down or
    first visit), the cache key changes every 15 minutes so the app retries
    instead of keeping demo data for hours."""
    bucket = 0 if (mode == "demo" or has_fresh_cache(lat, lon, radius)) else int(time.time() // 900)
    return _cached_places(lat, lon, radius, name, mode, bucket)


def settings() -> tuple[str, int, str]:
    return (st.session_state.get("category", "Café"),
            int(st.session_state.get("radius", config.DEFAULT_RADIUS_M)),
            "demo" if st.session_state.get("mode", "").startswith("Demo") else "live")


def get_result(name: str, category: str | None = None) -> AreaResult:
    cat, radius, mode = settings()
    loc = all_locations()[name]
    places, meta = cached_places(loc["lat"], loc["lon"], radius, name, mode)
    st.session_state["loaded_meta"][f"{name}|{radius}"] = {**meta, "records": len(places)}
    return run_analysis(name, loc["lat"], loc["lon"], radius, category or cat, places, meta,
                        st.session_state["weights"], city=loc.get("city", "Custom"))


def warm_cache(names: list[str]) -> None:
    """Fetch uncached live areas in parallel (2 at a time, polite to Overpass)."""
    _, radius, mode = settings()
    if mode != "live":
        return
    locs = all_locations()
    todo = [n for n in names if not has_fresh_cache(locs[n]["lat"], locs[n]["lon"], radius)
            and not recently_failed(locs[n]["lat"], locs[n]["lon"], radius)]
    if not todo:
        return
    with st.status(f"Retrieving OpenStreetMap data for {len(todo)} area(s)... first load can take a minute",
                   expanded=False) as status:
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(lambda n: get_places(locs[n]["lat"], locs[n]["lon"], radius, n, "live"), todo))
        status.update(label="Data ready", state="complete")


def get_results(names: list[str], category: str | None = None) -> list[AreaResult]:
    warm_cache(names)
    return [get_result(n, category) for n in names]


def data_banner(results: list[AreaResult]) -> None:
    demo = [r.name for r in results if r.is_demo]
    if demo and len(demo) == len(results):
        ui.note("<b>Demonstration data.</b> OpenStreetMap could not be reached (or demo mode is selected), so the "
                "places shown are <b>simulated</b> and do not represent real businesses. Switch to <i>Live "
                "OpenStreetMap</i> in the sidebar when online.")
    elif demo:
        ui.note(f"<b>Mixed data:</b> {', '.join(demo)} use simulated demo data because live data was unavailable.")


# ==========================================================================
# Shared widgets
# ==========================================================================
def location_picker(key: str, label: str = "Location") -> str:
    locs = all_locations()
    names = list(locs)
    pending = st.session_state.pop("pending_focus", None)
    if pending in names:
        st.session_state[key] = pending
        st.session_state["focus_location"] = pending
    default = st.session_state.get("focus_location", names[0])
    if st.session_state.get(key) not in names:
        st.session_state[key] = default if default in names else names[0]
    choice = st.selectbox(label, names, key=key,
                          format_func=lambda n: f"{n}  ·  {locs[n].get('city', 'Custom')}")
    st.session_state["focus_location"] = choice
    return choice


def add_location_form(key: str) -> None:
    with st.expander("➕ Explore another location (search or coordinates)"):
        c1, c2 = st.columns([3, 1])
        q = c1.text_input("Search a place in Islamabad / Rawalpindi", key=f"{key}_q",
                          placeholder="e.g. I-8 Markaz, Gulberg Greens, Chandni Chowk")
        if c2.button("Search", key=f"{key}_s", width="stretch"):
            st.session_state[f"{key}_geo"] = geocode(q)
            if not st.session_state[f"{key}_geo"]:
                st.warning("No match found. Try another spelling or enter coordinates below.")
        hits = st.session_state.get(f"{key}_geo") or []
        if hits:
            pick = st.selectbox("Results", range(len(hits)), key=f"{key}_pick",
                                format_func=lambda i: f"{hits[i]['name'][:90]}  ({hits[i]['source']})")
            if st.button("Add this location", key=f"{key}_add", type="primary"):
                h = hits[pick]
                nm = h["name"].split(",")[0][:40]
                st.session_state["custom_locations"][nm] = {"city": "Custom", "lat": h["lat"], "lon": h["lon"]}
                st.session_state["pending_focus"] = nm
                st.rerun()
        st.caption("Or enter coordinates directly:")
        c1, c2, c3, c4 = st.columns([2, 1.3, 1.3, 1])
        nm = c1.text_input("Name", key=f"{key}_nm", placeholder="My candidate site")
        lat = c2.number_input("Latitude", value=33.6844, format="%.5f", key=f"{key}_lat")
        lon = c3.number_input("Longitude", value=73.0479, format="%.5f", key=f"{key}_lon")
        c4.write("")
        c4.write("")
        if c4.button("Add", key=f"{key}_addll"):
            s, w, n, e = config.REGION_BBOX
            if not (s <= lat <= n and w <= lon <= e):
                st.error("Coordinates are outside the Islamabad/Rawalpindi study region.")
            else:
                label = nm.strip() or f"Point {lat:.4f}, {lon:.4f}"
                st.session_state["custom_locations"][label] = {"city": "Custom", "lat": lat, "lon": lon}
                st.session_state["pending_focus"] = label
                st.rerun()


# ==========================================================================
# Pages
# ==========================================================================
def page_home():
    cat, radius, mode = settings()
    ui.hero(config.APP_NAME, "Make smarter location decisions. GeoMarket combines OpenStreetMap data, spatial "
            "analytics and marketing strategy to show where competitors cluster, where customers come from, and "
            "how to position a new business in Islamabad and Rawalpindi.",
            eyebrow="Location intelligence for entrepreneurs",
            pills=["12 research areas", "8 business types", "Explainable scoring", "Marketing advisor", "PDF reports"])

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.page_link(PAGES["dashboard"], label="Open dashboard", icon=":material/dashboard:")
    with c2:
        st.page_link(PAGES["analysis"], label="Analyse a location", icon=":material/target:")
    with c3:
        st.page_link(PAGES["advisor"], label="Ask the advisor", icon=":material/smart_toy:")
    with c4:
        st.page_link(PAGES["reports"], label="Download a report", icon=":material/picture_as_pdf:")

    ui.section("What GeoMarket does", "Six connected tools that take you from raw map data to a marketing plan.")
    feats = [("01", "Interactive geospatial map", "Explore cafés, restaurants, shops, universities, offices and malls; filter, search and inspect any place."),
             ("02", "Competitor intelligence", "Count competitors, measure clustering and spacing, find complementary businesses and potential micro-gaps."),
             ("03", "Opportunity score", "A transparent 0-100 index with five weighted factors you can adjust - every point is explained."),
             ("04", "marketing advisor", "Ask questions in plain English and get STP, differentiation and 7P recommendations grounded in the data."),
             ("05", "Location comparison", "Benchmark two or more areas side by side with radar, bar and mix charts."),
             ("06", "Professional reports", "Export a PDF with map, competitor analysis, score, recommendations and data sources.")]
    for row in (feats[:3], feats[3:]):
        cols = st.columns(3)
        for col, (i, t, d) in zip(cols, row):
            with col:
                ui.feature_card(i, t, d)
        st.write("")

    ui.section("How it works")
    steps = [("1", "Choose a business type", "Pick café, pharmacy, gym... in the sidebar."),
             ("2", "Collect map data", "Real places are pulled from OpenStreetMap and cleaned."),
             ("3", "Analyse", "Competition, demand signals and access are measured within your radius."),
             ("4", "Decide & plan", "Compare areas, read the marketing plan, download the report.")]
    cols = st.columns(4)
    for col, (n, t, d) in zip(cols, steps):
        col.markdown(f'<div class="gm-card"><div class="gm-step">{n}</div><h4>{t}</h4><p>{d}</p></div>',
                     unsafe_allow_html=True)

    ui.section("Responsible use")
    ui.note("The opportunity score is an <b>illustrative, explainable index</b> - not a scientifically validated "
            "prediction. OpenStreetMap coverage in Pakistan is incomplete, and <b>absence of competitors does not prove "
            "customer demand</b>. The app never invents population, income, revenue or demand figures. Use it to build "
            "a shortlist, then validate with site visits.")
    st.caption(f"Current settings: **{cat}**, radius **{radius} m**, data mode **{'Demo' if mode == 'demo' else 'Live OpenStreetMap'}**. "
               f"Advisor engine: **{llm_provider() or 'rule-based (no key)'}**.")


def page_dashboard():
    cat, radius, _ = settings()
    ui.page_header("Market Dashboard", f"Opportunity overview for a {cat.lower()} across all research areas "
                   f"(radius {radius} m).", "Overview")
    names = list(all_locations())
    results = get_results(names)
    data_banner(results)
    summary = pd.DataFrame([r.summary_row() for r in results])
    top = summary.loc[summary["Opportunity score"].idxmax()]
    fewest = summary.loc[summary["Competitors"].idxmin()]
    ui.kpi_row([
        ("Areas analysed", len(results), f"{(summary['City'] == 'Islamabad').sum()} Islamabad · {(summary['City'] == 'Rawalpindi').sum()} Rawalpindi"),
        ("Mapped competitors", int(summary["Competitors"].sum()), f"{cat} across all areas"),
        ("Average score", f"{summary['Opportunity score'].mean():.1f}", "out of 100 (illustrative)"),
        ("Top-scoring area", top["Location"], f"{top['Opportunity score']:.1f} / 100", ui.PALETTE["green"]),
        ("Fewest competitors", fewest["Location"], f"{int(fewest['Competitors'])} mapped", ui.PALETTE["amber"]),
    ])
    st.write("")
    c1, c2 = st.columns([1.25, 1])
    with c1:
        ui.section("Opportunity map", "Circle colour = score band; label = score.")
        st_folium(maps.overview_map(results), height=470, use_container_width=True, returned_objects=[], key="dash_map")
    with c2:
        st.plotly_chart(charts.ranking_chart(summary), width="stretch")
    st.plotly_chart(charts.competition_vs_demand(summary), width="stretch")
    ui.section("Area summary table")
    st.dataframe(summary, width="stretch", hide_index=True,
                 column_config={"Opportunity score": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.1f")})
    st.download_button("Download table (CSV)", summary.to_csv(index=False).encode(), f"geomarket_{cat}_summary.csv", "text/csv")


def page_map():
    cat, radius, _ = settings()
    ui.page_header("Map Explorer", "Browse mapped businesses and customer-generating places. Click a marker for "
                   "details or click anywhere on the map to analyse that point.", "Feature A · Interactive map")
    c1, c2 = st.columns([1, 2])
    with c1:
        name = location_picker("map_loc")
    res = get_result(name)
    data_banner([res])
    available = res.places["category"].value_counts()
    default_layers = [c for c in [cat, "University", "Office", "Shopping centre", "Transit stop"] if c in available]
    with c2:
        layers = st.multiselect("Show categories", list(available.index), default=default_layers,
                                format_func=lambda c: f"{c} ({available[c]})", key=f"layers_{name}_{cat}")
    add_location_form("map")
    c1, c2, c3 = st.columns([2, 1, 1])
    query = c1.text_input("🔎 Search businesses by name in this area", key="map_search", placeholder="e.g. Gloria Jeans, Hospital, Bank")
    heat = c2.toggle("Competitor heatmap", value=True)
    cluster = c3.toggle("Cluster dense layers", value=True)

    highlight = None
    if query:
        hits = res.places[res.places["name"].str.contains(query, case=False, na=False)]
        if hits.empty:
            st.info(f"No mapped place matching “{query}” in this area.")
        else:
            st.caption(f"{len(hits)} match(es) - the closest is highlighted with a star.")
            highlight = (hits.iloc[0]["lat"], hits.iloc[0]["lon"])
            layers = sorted(set(layers) | set(hits["category"].head(20)))

    m = maps.area_map(res.places, res.lat, res.lon, radius, layers, competitor_category=cat, heatmap=heat,
                      cluster=cluster, highlight=highlight)
    out = st_folium(m, height=620, use_container_width=True,
                    returned_objects=["last_object_clicked", "last_clicked"], key=f"explorer_{name}")

    left, right = st.columns([1, 1])
    with left:
        ui.section("Selected place")
        obj = (out or {}).get("last_object_clicked")
        if obj and not res.places.empty:
            d = haversine_m(obj["lat"], obj["lng"], res.places["lat"].values, res.places["lon"].values)
            i = int(d.argmin())
            if d[i] < 40:
                p = res.places.iloc[i]
                st.markdown(f"**{p['name']}** · {p['category']}  \n"
                            f"{p['distance_m']:.0f} m from centre · `{p['osm_tag']}`  \n"
                            + (f"Address: {p['address']}  \n" if p["address"] else "")
                            + (f"Hours: {p['opening_hours']}  \n" if p["opening_hours"] else "")
                            + (f"Phone: {p['phone']}  \n" if p["phone"] else "")
                            + f"Data: {p['data_status']}")
            else:
                st.caption("Click a coloured marker to see its details.")
        else:
            st.caption("Click a coloured marker to see its details.")
    with right:
        ui.section("Analyse a point")
        clicked = (out or {}).get("last_clicked")
        if clicked:
            st.write(f"Clicked: {clicked['lat']:.5f}, {clicked['lng']:.5f}")
            if st.button("Analyse this point as a new location", type="primary"):
                label = f"Point {clicked['lat']:.4f}, {clicked['lng']:.4f}"
                st.session_state["custom_locations"][label] = {"city": "Custom", "lat": clicked["lat"], "lon": clicked["lng"]}
                st.session_state["pending_focus"] = label
                st.switch_page(PAGES["analysis"])
        else:
            st.caption("Click anywhere on the map to pick a candidate site.")

    with st.expander(f"Data table - {len(res.places)} places"):
        cols = ["name", "category", "distance_m", "address", "opening_hours", "phone", "osm_tag", "data_status"]
        tbl = res.places[res.places["category"].isin(layers)] if layers else res.places
        st.dataframe(tbl[cols].round({"distance_m": 0}), width="stretch", hide_index=True)
        st.download_button("Download CSV", tbl[cols].to_csv(index=False).encode(), f"places_{name}.csv", "text/csv")
    st.caption(f"Source: {res.meta.get('source')} · retrieved {res.meta.get('retrieved_at')} UTC")


def _reset_weights():
    st.session_state["weights"] = dict(config.DEFAULT_WEIGHTS)
    for k, v in config.DEFAULT_WEIGHTS.items():
        st.session_state[f"w_{k}"] = v


def weights_editor():
    st.markdown("**Adjust factor weights** (they are normalised to total 100%).")
    w = st.session_state["weights"]
    cols = st.columns(5)
    new = {}
    for col, (k, label) in zip(cols, config.FACTOR_LABELS.items()):
        st.session_state.setdefault(f"w_{k}", int(w[k]))
        new[k] = col.slider(label, 0, 50, step=1, key=f"w_{k}")
    total = sum(new.values())
    c1, c2 = st.columns([3, 1])
    c1.caption(f"Raw total {total} → normalised to 100%. Default illustrative weights: 30 / 25 / 20 / 15 / 10.")
    c2.button("Reset to defaults", width="stretch", on_click=_reset_weights)
    if new != w:
        st.session_state["weights"] = new
        st.rerun()


def page_analysis():
    cat, radius, _ = settings()
    ui.page_header("Location Analysis", "Business location finder, competitor intelligence and opportunity score.",
                   "Features B · C · D")
    c1, c2 = st.columns([1.2, 1])
    with c1:
        name = location_picker("ana_loc")
    with c2:
        cat = st.selectbox("Business category", list(config.BUSINESS_CATEGORIES),
                           index=list(config.BUSINESS_CATEGORIES).index(cat), key="ana_cat")
    add_location_form("ana")
    res = get_result(name, cat)
    data_banner([res])
    c, s = res.competition, res.score

    ui.kpi_row([
        ("Opportunity score", f"{s['total']:.1f}", s["band"], ui.score_color(s["total"])),
        ("Competitors", c["n_competitors"], f"{c['density_per_km2']} per km²"),
        ("Nearest competitor", f"{c['nearest_competitor_m']:.0f} m" if c["nearest_competitor_m"] is not None else "None", "from area centre"),
        ("Demand proxy", c["demand_proxy"], "weighted generators + institutions"),
        ("Data confidence", s["confidence"], f"{len(res.places)} mapped places"),
    ])

    tab1, tab2, tab3, tab4 = st.tabs(["Business environment", "Competitor intelligence", "Opportunity score", "Methodology"])
    with tab1:
        c1, c2 = st.columns([1.3, 1])
        with c1:
            layers = [x for x in [cat, *config.GENERATOR_RELEVANCE.get(cat, {}), *config.INSTITUTION_RELEVANCE.get(cat, {}),
                                  "Transit stop", "Parking"] if x != "Other retail"]
            st_folium(maps.area_map(res.places, res.lat, res.lon, radius, list(dict.fromkeys(layers)), cat, heatmap=False),
                      height=470, use_container_width=True, returned_objects=[], key=f"env_{name}_{cat}")
        with c2:
            st.plotly_chart(charts.category_mix(res.places), width="stretch")
        ui.section("Category landscape", "How every business type compares here. 'Supply ratio' = competitors per "
                   "unit of demand proxy. Signals are hypotheses, not facts.")
        st.plotly_chart(charts.landscape_chart(res.landscape, cat), width="stretch")
        st.dataframe(res.landscape, width="stretch", hide_index=True)

    with tab2:
        c1, c2 = st.columns([1.3, 1])
        with c1:
            ui.section("Competitor concentration", f"Mapped {cat.lower()}s with density heatmap.")
            st_folium(maps.area_map(res.places, res.lat, res.lon, radius, [cat], cat, heatmap=True),
                      height=430, use_container_width=True, returned_objects=[], key=f"comp_{name}_{cat}")
        with c2:
            ui.section("Key findings")
            st.markdown(f"- **{c['n_competitors']}** competitors within {radius} m ({c['within_300m']} within 300 m of centre)\n"
                        f"- Spatial pattern: **{c['pattern']}**"
                        + (f" (Clark-Evans R = {c['clark_evans']:.2f})" if c["clark_evans"] else "") + "\n"
                        + (f"- Average spacing: **{c['avg_nn_m']:.0f} m**, median {c['median_nn_m']:.0f} m\n" if c["avg_nn_m"] else "")
                        + f"- Supply ratio: **{c['supply_ratio'] if c['supply_ratio'] is not None else 'n/a'}** competitors per demand-proxy point\n"
                        f"- Potential micro-gap cells: **{c['gap_cells']} of {c['grid_cells']}**\n"
                        + (f"- Chains present: {', '.join(c['brands'])}\n" if c["brands"] else ""))
            ui.note("A gap means <b>customer-generating places exist but no competitor is mapped within 300 m</b>. "
                    "It may also reflect unmapped shops. Competitor absence is not proof of demand.")
        if c["n_competitors"]:
            c1, c2 = st.columns(2)
            c1.plotly_chart(charts.distance_histogram(c["competitors"], cat), width="stretch")
            nn = nearest_neighbour_distances(c["competitors"])
            if len(nn):
                c2.plotly_chart(charts.nn_histogram(nn, cat), width="stretch")
        c1, c2 = st.columns([1.3, 1])
        with c1:
            ui.section("Potential gap map", "Green = demand signals, no competitor within 300 m · red = competitor coverage.")
            st_folium(maps.gap_map(res), height=420, use_container_width=True, returned_objects=[], key=f"gap_{name}_{cat}")
        with c2:
            st.plotly_chart(charts.complementary_chart(c["complementary"]), width="stretch")
        ui.section("Nearest competitors")
        near = nearest_competitors(c["competitors"], res.lat, res.lon, 10)
        if near.empty:
            st.info(f"No {cat.lower()} is mapped in this radius.")
        else:
            st.dataframe(near[["name", "dist_to_site_m", "address", "opening_hours", "brand", "data_status"]]
                         .rename(columns={"dist_to_site_m": "distance (m)"}).round(0), width="stretch", hide_index=True)

    with tab3:
        c1, c2 = st.columns([1, 1.6])
        with c1:
            st.plotly_chart(charts.score_gauge(s["total"]), width="stretch")
            st.markdown(f"**{s['band']}** · Data confidence: **{s['confidence']}**  \n{s['confidence_note']}")
        with c2:
            st.plotly_chart(charts.contribution_waterfall(s), width="stretch")
        weights_editor()
        st.dataframe(factor_table(s), width="stretch", hide_index=True)
        for f in s["factors"].values():
            st.markdown(f"**{f['label']}** - {f['score']:.0f}/100 × {f['weight']:.0f}% = {f['contribution']:.1f} pts. {f['explanation']}")
        ui.note("This score is an <b>illustrative index</b> of mapped indicators, not a validated prediction of sales "
                "or success. Rent, footfall, incomes, visibility and regulations are not included.")

    with tab4:
        methodology_md()


def methodology_md():
    st.markdown(f"""
#### How the Opportunity Score works
1. **Collect** all mapped places within the radius from OpenStreetMap and classify them into business and context categories.
2. **Weight** nearby places by how relevant they are to the selected business (e.g. universities matter a lot for a bookshop, hospitals for a pharmacy). Relevance weights are analyst assumptions shown in *Data & Methodology*.
3. **Scale** each factor to 0-100 with a diminishing-returns curve: `score = 100 × (1 − e^(−x / k))` - the first few places matter most.
4. **Competition** uses the ratio of competitors to the demand proxy: `score = 100 × e^(−ratio / 0.6)`. If no competitors are mapped, the score is capped at 80 (with demand signals) or 40 (without) because absence of competitors is not proof of demand.
5. **Combine** the five factors with the weights (default 30 / 25 / 20 / 15 / 10, adjustable).

| Band | Score |
|---|---|
| Strong indicators | ≥ 70 |
| Promising - investigate | 55-70 |
| Mixed indicators | 40-55 |
| Weak indicators | < 40 |

**Spatial pattern** uses the Clark-Evans nearest-neighbour ratio R (R < 0.8 clustered, ≈ 1 random, > 1.2 dispersed).
""")


def page_compare():
    cat, radius, _ = settings()
    ui.page_header("Compare Locations", f"Benchmark areas side by side for a {cat.lower()}.", "Feature F")
    names = list(all_locations())
    picked = st.multiselect("Choose 2 or more locations", names, default=names[:3] if len(names) >= 3 else names,
                            key="cmp_pick")
    add_location_form("cmp")
    if len(picked) < 2:
        st.info("Select at least two locations to compare.")
        return
    results = get_results(picked)
    data_banner(results)
    summary = pd.DataFrame([r.summary_row() for r in results])
    best = summary.loc[summary["Opportunity score"].idxmax()]
    ui.kpi_row([("Locations", len(results), ", ".join(summary["City"].unique())),
                ("Best score", best["Location"], f"{best['Opportunity score']:.1f} / 100", ui.PALETTE["green"]),
                ("Competitor range", f"{summary['Competitors'].min()}-{summary['Competitors'].max()}", cat),
                ("Score spread", f"{summary['Opportunity score'].max() - summary['Opportunity score'].min():.1f}", "points")])
    c1, c2 = st.columns(2)
    c1.plotly_chart(charts.radar_chart(results), width="stretch")
    c2.plotly_chart(charts.comparison_bars(summary, ["Opportunity score", "Competitors", "Institutions",
                                                     "Transit stops", "Parking"]), width="stretch")
    c1, c2 = st.columns([1, 1])
    c1.plotly_chart(charts.category_stack(results), width="stretch")
    with c2:
        ui.section("Locations on the map")
        st_folium(maps.overview_map(results), height=380, use_container_width=True, returned_objects=[], key="cmp_map")
    ui.section("Comparison table")
    t = summary.set_index("Location").T
    st.dataframe(t.astype(str), width="stretch")
    st.download_button("Download comparison (CSV)", summary.to_csv(index=False).encode(), "comparison.csv", "text/csv")


def page_advisor():
    cat, radius, _ = settings()
    provider = llm_provider()
    engine_html = (f'<span class="gm-badge ai">Advisor engine: {provider} (grounded in app data)</span>' if provider
                   else '<span class="gm-badge real">Rule-based analytics engine - no API key required</span>')
    ui.page_header("Ask for Advice", "Ask anything about where to open your business and how to attract "
                   "customers. Tap an example or type your own question.", "Marketing advisor")
    with st.expander("ℹ️ How answers are made"):
        st.markdown(engine_html, unsafe_allow_html=True)
        st.caption("Answers use only GeoMarket's map analysis - never invented figures. Add ANTHROPIC_API_KEY, "
                   "OPENAI_API_KEY or GEMINI_API_KEY (see README) for AI-written answers.")
    c1, c2, c3 = st.columns([1.2, 1, 1])
    with c1:
        focus = location_picker("adv_loc", "Area")
    with c2:
        cat = st.selectbox("Business type", list(config.BUSINESS_CATEGORIES),
                           index=list(config.BUSINESS_CATEGORIES).index(cat), key="adv_cat")
    use_llm = c3.toggle("Use AI model", value=True) if provider else False

    names = list(all_locations())
    cache: dict[str, list[AreaResult]] = {}

    def results_for(category: str) -> list[AreaResult]:
        if category not in cache:
            cache[category] = get_results(names, category)
        return cache[category]

    tab_chat, tab_report = st.tabs(["💬 Ask a question", "📋 Full marketing plan"])
    with tab_chat:
        area_short = focus.split(" (")[0]
        samples = {
            f"Best area for a {cat.lower()}": f"Where should I open a {cat.lower()}?",
            "Fewest clothing competitors": "Which area has fewer competing clothing stores?",
            "Who should I target?": f"What customers should I target for a {cat.lower()} in {area_short}?",
            "How to position": f"How should I position my {cat.lower()} in {area_short}?",
            "Promotion strategy": f"What promotional strategy should I use for a {cat.lower()} in {area_short}?",
        }
        cols = st.columns(len(samples))
        clicked = None
        for col, (label, q) in zip(cols, samples.items()):
            if col.button(label, width="stretch", help=q):
                clicked = q
        for msg in st.session_state["chat"]:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])
                if msg.get("engine"):
                    st.caption(f"Engine: {msg['engine']}")
        prompt = st.chat_input("Ask e.g. “Which area is best for a pharmacy?”") or clicked
        if prompt:
            st.session_state["chat"].append({"role": "user", "content": prompt})
            with st.chat_message("user"):
                st.markdown(prompt)
            with st.chat_message("assistant"):
                with st.spinner("Analysing area data..."):
                    ans = advise(prompt, results_for, cat, focus, use_llm=use_llm)
                st.markdown(ans["answer"])
                st.caption(f"Engine: {ans['engine']} · category: {ans['category']}")
            st.session_state["chat"].append({"role": "assistant", "content": ans["answer"], "engine": ans["engine"]})
        if st.session_state["chat"] and st.button("Clear conversation"):
            st.session_state["chat"] = []
            st.rerun()

    with tab_report:
        st.write(f"Seven-section marketing report for a **{cat.lower()}** in **{focus}**.")
        if st.button("Generate report", type="primary"):
            res = get_result(focus, cat)
            rep = build_report(res, results_for(cat))
            st.session_state["adv_report"] = (focus, cat, rep)
        if st.session_state.get("adv_report"):
            f, c, rep = st.session_state["adv_report"]
            st.caption(f"Engine: {rep['engine']}")
            for sec, lines in rep["sections"].items():
                with st.expander(sec, expanded=sec.startswith(("1.", "4."))):
                    st.markdown("\n".join(f"- {x}" for x in lines))
            st.download_button("Download report (Markdown)", report_to_markdown(rep, f"{c} in {f}").encode(),
                               f"marketing_report_{c}_{f}.md", "text/markdown")


def page_reports():
    cat, radius, _ = settings()
    ui.page_header("Get a Report", "Download a PDF with a map, competitors, the rating and marketing advice - "
                   "ready to print or share.", "PDF report")
    names = list(all_locations())
    c1, c2 = st.columns([2, 1])
    picked = c1.multiselect("Locations to include (1-6)", names, default=[st.session_state.get("focus_location", names[0])],
                            max_selections=6, key="rep_pick")
    cat = c2.selectbox("Business type", list(config.BUSINESS_CATEGORIES),
                       index=list(config.BUSINESS_CATEGORIES).index(cat), key="rep_cat")
    c1, c2 = st.columns([2, 1])
    who = c1.text_input("Prepared for (optional)", placeholder="e.g. Ali Khan - café start-up")
    mk = c2.checkbox("Include marketing recommendations", value=True)
    if not picked:
        st.info("Choose at least one location.")
        return
    if st.button("Generate PDF report", type="primary"):
        with st.spinner("Building report..."):
            results = get_results(picked, cat)
            pdf = generate_pdf(results, cat, include_marketing=mk, prepared_for=who)
        st.session_state["pdf"] = (pdf, f"GeoMarket_{cat.replace(' ', '_')}_{datetime.now():%Y%m%d_%H%M}.pdf", len(results))
        if any(r.is_demo for r in results):
            st.warning("The report is labelled as demonstration data because live data was unavailable.")
    if st.session_state.get("pdf"):
        pdf, fname, n = st.session_state["pdf"]
        st.success(f"Report ready - {n} location(s), {len(pdf) / 1024:.0f} KB.")
        st.download_button("⬇ Download PDF", pdf, fname, "application/pdf", type="primary")
    ui.section("What's inside")
    st.markdown("- Executive summary and ranking\n- Schematic map per location\n- Opportunity score with factor breakdown\n"
                "- Competitor metrics and nearest competitors\n- Seven-section marketing plan (STP, differentiation, 7Ps)\n"
                "- Data sources, retrieval times, methodology and limitations")


def page_data():
    ui.page_header("Data & Methodology", "Where the data comes from, how it is cleaned, and what it cannot tell you.",
                   "Transparency")
    t1, t2, t3, t4 = st.tabs(["Sources & status", "Data quality", "Scoring assumptions", "Category definitions"])
    with t1:
        st.markdown("""
**Data hierarchy (the app never depends on one API):**
1. Recent disk cache of OpenStreetMap results (up to 7 days old)
2. Live **Overpass API** - four mirror servers are tried in turn
3. Older cache or a **bundled snapshot** (`data/snapshot`, created with `prefetch_data.py`)
4. **Simulated demonstration data** - clearly labelled everywhere, never presented as real

**Sources:** © OpenStreetMap contributors (ODbL) via Overpass API · geocoding by Nominatim · base maps by OSM/CARTO.
The Pakistan Bureau of Statistics publishes census data mainly at district/tehsil level, which is too coarse for
sector-level analysis, so population figures are deliberately **not** used or estimated.
""")
        meta = pd.DataFrame(st.session_state["loaded_meta"].values())
        if meta.empty:
            st.info("No areas loaded yet in this session - open the Dashboard or Location Analysis first.")
        else:
            cols = [c for c in ["area", "radius_m", "status", "source", "retrieved_at", "records", "raw_count", "fallback_reason"] if c in meta]
            st.dataframe(meta[cols], width="stretch", hide_index=True)
        if st.button("Clear cache and re-fetch data"):
            st.cache_data.clear()
            for f in config.CACHE_DIR.glob("osm_*.json"):
                f.unlink(missing_ok=True)
            from src import data_retrieval
            data_retrieval._RECENT_FAILURES.clear()
            st.session_state["loaded_meta"] = {}
            st.success("Cache cleared. Data will be re-downloaded on next view.")
    with t2:
        st.markdown("**Cleaning steps:** coordinate validation (numeric, inside the study region) → keep points inside the "
                    "radius → fill missing names as 'Unnamed …' → remove duplicates (same OSM id, or same name + category "
                    "within ~15 m) → compute distance to centre.")
        name = location_picker("dq_loc")
        res = get_result(name)
        q = res.quality
        ui.kpi_row([("Records", q["records"], res.meta.get("status", "")), ("Named", f"{q['named_pct']}%", "have a name"),
                    ("With address", f"{q['with_address_pct']}%", ""), ("With hours", f"{q['with_hours_pct']}%", ""),
                    ("With phone", f"{q['with_phone_pct']}%", "")])
        st.caption("Low completeness is normal for OpenStreetMap in Pakistan - one reason scores are labelled illustrative.")
    with t3:
        methodology_md()
        st.markdown("**Customer-generator relevance weights** (0-3, analyst assumptions):")
        st.dataframe(pd.DataFrame(config.GENERATOR_RELEVANCE).T.fillna(0), width="stretch")
        st.markdown("**Institution relevance weights:**")
        st.dataframe(pd.DataFrame(config.INSTITUTION_RELEVANCE).T.fillna(0), width="stretch")
        st.markdown("**Accessibility weights:** " + ", ".join(f"{k} ×{v}" for k, v in config.ACCESSIBILITY_TYPES.items()))
        st.markdown("**Complementary businesses:** " + "; ".join(f"{k} → {', '.join(v)}" for k, v in config.COMPLEMENTARY.items()))
    with t4:
        rows = [{"Category": c, "Group": "Business" if c in config.BUSINESS_CATEGORIES else "Context",
                 "OpenStreetMap tags": ", ".join(f"{k}={v}" for k, v in rules)} for c, rules in config.ALL_CATEGORIES.items()]
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
        st.markdown("**Research area centres** (approximate, chosen manually):")
        st.dataframe(pd.DataFrame([{"Area": n, **a} for n, a in config.AREAS.items()]), width="stretch", hide_index=True)



# ==========================================================================
# Simple screens for everyday users
# ==========================================================================
CITY_CHOICES = ["Islamabad & Rawalpindi", "Islamabad", "Rawalpindi"]


def _sync_category():
    """Keep the expert pages on the same business type the user picked here."""
    if st.session_state.get("find_cat"):
        st.session_state["category"] = st.session_state["find_cat"]


def _verdict_chip(score: float) -> str:
    v = simple.verdict(score)
    return (f'<span style="background:{v["color"]};color:white;padding:.25rem .7rem;border-radius:999px;'
            f'font-weight:700;font-size:.85rem;white-space:nowrap">{v["label"]}</span>')


def _rating_bar(score: float) -> str:
    v = simple.verdict(score)
    return (f'<div style="display:flex;align-items:center;gap:.6rem;margin:.5rem 0 .2rem">'
            f'<div style="flex:1;height:10px;background:#E2E8F0;border-radius:99px;overflow:hidden">'
            f'<div style="width:{max(3, min(score, 100)):.0f}%;height:100%;background:{v["color"]}"></div></div>'
            f'<b style="color:{ui.PALETTE["navy"]}">{score:.0f}/100</b></div>')


def page_find():
    st.markdown(f"""<div class="gm-hero" style="padding:2rem 2rem 1.7rem">
        <div class="gm-eyebrow">GeoMarket · Islamabad &amp; Rawalpindi</div>
        <h1 style="font-size:2.1rem">Where should I open my business?</h1>
        <p>Answer 2 quick questions. GeoMarket checks competitors, customers and transport in
        12 areas and tells you which ones look best.</p></div>""", unsafe_allow_html=True)
    q1, q2, q3 = st.columns(3)
    q1.page_link(PAGES["advisor"], label="Ask for advice", icon=":material/chat:")
    q2.page_link(PAGES["reports"], label="Get a report", icon=":material/picture_as_pdf:")
    q3.page_link(PAGES["help"], label="How to use", icon=":material/help:")

    st.markdown("### 1️⃣ What business do you want to open?")
    cat = st.pills("Business type", list(config.BUSINESS_CATEGORIES), selection_mode="single", key="find_cat",
                   format_func=lambda c: f"{simple.BUSINESS_ICONS.get(c, '')} {c}",
                   label_visibility="collapsed", on_change=_sync_category)
    st.markdown("### 2️⃣ Where are you looking?")
    city = st.pills("City", CITY_CHOICES, selection_mode="single", default=CITY_CHOICES[0], key="find_city",
                    label_visibility="collapsed") or CITY_CHOICES[0]
    if not cat:
        st.info("👆 Tap the type of business you want to open to see the results.")
        st.page_link(PAGES["help"], label="New here? See how to use GeoMarket", icon=":material/help:")
        return

    names = [n for n, a in config.AREAS.items() if city == CITY_CHOICES[0] or a["city"] == city]
    with st.spinner(f"Checking {len(names)} areas for you… the first time can take up to a minute"):
        results = get_results(names, cat)
    data_banner(results)
    ranked = sorted(results, key=lambda r: r.score["total"], reverse=True)
    best = ranked[0]
    v = simple.verdict(best.score["total"])

    st.markdown("### 3️⃣ Your answer")
    st.markdown(f"""<div class="gm-card" style="border-left:6px solid {v['color']};padding:1.3rem 1.4rem">
        <div style="font-size:1.45rem;font-weight:800;color:{ui.PALETTE['navy']}">
        {simple.BUSINESS_ICONS.get(cat, '')} {ui.esc(simple.headline(results, cat))}</div>
        <p style="margin-top:.4rem;font-size:1rem">{ui.esc(v['meaning'])}</p></div>""", unsafe_allow_html=True)

    st.markdown("#### 🏆 Top 3 places")
    cols = st.columns(min(3, len(ranked)))
    for i, (col, r) in enumerate(zip(cols, ranked[:3]), 1):
        with col.container(border=True):
            st.markdown(f"<div style='color:{ui.PALETTE['slate']};font-weight:700'>#{i} · {r.city}</div>"
                        f"<div style='font-size:1.3rem;font-weight:800;color:{ui.PALETTE['navy']};margin:.1rem 0 .4rem'>"
                        f"{ui.esc(r.name.split(' (')[0])}</div>{_verdict_chip(r.score['total'])}"
                        f"{_rating_bar(r.score['total'])}", unsafe_allow_html=True)
            icon = {"good": "✅", "bad": "⚠️", "info": "ℹ️"}
            st.markdown("\n".join(f"- {icon[k]} {t}" for k, t in simple.reasons(r)))

    st.markdown("#### 🗺️ See it on the map")
    pick = st.selectbox("Choose an area", [r.name for r in ranked], key="find_map_area",
                        format_func=lambda n: f"{n.split(' (')[0]} - {simple.verdict(next(x for x in ranked if x.name == n).score['total'])['label']}")
    chosen = next(r for r in ranked if r.name == pick)
    customer_cats = [c for c in simple.CUSTOMER_PLACES
                     if c in config.GENERATOR_RELEVANCE.get(cat, {}) or c in config.INSTITUTION_RELEVANCE.get(cat, {})]
    st.markdown(f"🔴 **Red** = other {simple.noun(cat)} (your competitors) &nbsp;&nbsp; 🔵 **Blue** = places that "
                f"bring customers &nbsp;&nbsp; ⭐ = centre of {chosen.name.split(' (')[0]}")
    st_folium(maps.simple_map(chosen, customer_cats), height=430, use_container_width=True, returned_objects=[],
              key=f"find_map_{chosen.name}_{cat}")

    with st.expander(f"📋 See all {len(ranked)} areas"):
        for i, r in enumerate(ranked, 1):
            st.markdown(f"<div style='display:flex;justify-content:space-between;align-items:center;padding:.45rem 0;"
                        f"border-bottom:1px solid #E2E8F0'><span><b>{i}. {ui.esc(r.name.split(' (')[0])}</b> "
                        f"<span style='color:#64748B'>· {r.city} · {r.competition['n_competitors']} "
                        f"{simple.noun(cat, r.competition['n_competitors'])}</span></span>"
                        f"{_verdict_chip(r.score['total'])}</div>", unsafe_allow_html=True)

    st.markdown("#### ✅ What to do next")
    st.markdown("\n".join(f"{i}. {s}" for i, s in enumerate(simple.NEXT_STEPS, 1)))

    c1, c2 = st.columns(2)
    key = f"simple_pdf_{cat}_{city}"
    if key not in st.session_state:
        st.session_state[key] = generate_pdf(ranked[:3], cat)
    c1.download_button("📄 Download report (PDF)", st.session_state[key],
                       f"GeoMarket_{cat.replace(' ', '_')}_top3.pdf", "application/pdf", type="primary",
                       width="stretch")
    with c2:
        st.page_link(PAGES["advisor"], label="Ask a question about this", icon=":material/chat:")
    st.caption("Ratings are a guide based on public map data, not a guarantee. Some shops may be missing from the "
               "map, and rent or footfall are not included. Always visit an area before you decide.")


def page_help():
    ui.page_header("How to use GeoMarket", "Find the best place for your business in 3 steps. No experience needed.",
                   "Help")
    steps = [("1", "Pick your business", "On the Find a Location screen, tap what you want to open: café, "
                                         "restaurant, clothing shop, grocery, salon, pharmacy, gym or bookshop."),
             ("2", "Pick the city", "Choose Islamabad, Rawalpindi, or both. GeoMarket checks 12 well-known "
                                    "commercial areas."),
             ("3", "Read your answer", "You get the best area, the top 3 places with simple reasons, and a map. "
                                       "Download the PDF to keep or share it.")]
    cols = st.columns(3)
    for col, (n, t, d) in zip(cols, steps):
        col.markdown(f'<div class="gm-card"><div class="gm-step">{n}</div><h4>{t}</h4><p>{d}</p></div>',
                     unsafe_allow_html=True)
    st.page_link(PAGES["find"], label="Start now: Find a Location", icon=":material/search:")
    ui.section("What do the ratings mean?")
    for minimum, label, color, meaning in simple.VERDICTS:
        st.markdown(f"{_verdict_chip(minimum + 1 if minimum else 20)} &nbsp; {meaning}", unsafe_allow_html=True)
    ui.section("Common questions")
    faq = [
        ("How does GeoMarket decide?", "It counts, within 1 km of each area's centre: competitors (shops like "
         "yours), places that bring customers (offices, colleges, malls, hospitals), and how easy the area is to "
         "reach (bus stops, parking). Fewer competitors plus more customer places gives a better rating."),
        ("Where does the information come from?", "From OpenStreetMap, a free public map of the world. Some small "
         "shops are not on it, so use the results as a guide and check in person."),
        ("Why is it slow sometimes?", "If nobody has used the app for a while, the server sleeps. The first visit "
         "takes up to a minute; after that it is fast."),
        ("Can I ask questions?", "Yes. Open Ask for Advice and type a question like \"Who should my café target in "
         "F-7?\" or tap one of the example questions."),
        ("Can I check an area that isn't listed?", "Yes. Open Expert tools → Location Analysis and use \"Explore "
         "another location\" to search a place or tap on the map."),
        ("Does it know rent or sales?", "No. GeoMarket never guesses rent, income or sales figures. Ask a "
         "property dealer about rent and visit the area to see how busy it is."),
    ]
    for q, a in faq:
        with st.expander(q):
            st.write(a)

# ==========================================================================
# Navigation + sidebar
# ==========================================================================
PAGES = {
    "find": st.Page(page_find, title="Find a Location", icon=":material/search:", default=True, url_path="find"),
    "help": st.Page(page_help, title="How to Use", icon=":material/help:", url_path="help"),
    "home": st.Page(page_home, title="About GeoMarket", icon=":material/info:", url_path="about"),
    "dashboard": st.Page(page_dashboard, title="Dashboard", icon=":material/dashboard:", url_path="dashboard"),
    "map": st.Page(page_map, title="Map Explorer", icon=":material/map:", url_path="map"),
    "analysis": st.Page(page_analysis, title="Location Analysis", icon=":material/target:", url_path="analysis"),
    "compare": st.Page(page_compare, title="Compare Locations", icon=":material/compare_arrows:", url_path="compare"),
    "advisor": st.Page(page_advisor, title="Ask for Advice", icon=":material/smart_toy:", url_path="advisor"),
    "reports": st.Page(page_reports, title="Get a Report", icon=":material/picture_as_pdf:", url_path="reports"),
    "data": st.Page(page_data, title="Data & Methodology", icon=":material/database:", url_path="data"),
}

nav = st.navigation({"": [PAGES["find"], PAGES["advisor"], PAGES["reports"], PAGES["help"]],
                     "Expert tools": [PAGES["dashboard"], PAGES["map"], PAGES["analysis"], PAGES["compare"],
                                      PAGES["data"], PAGES["home"]]},
                    position="top")
st.logo(str(config.ROOT_DIR / "assets" / "logo_wide.png"), size="large",
        icon_image=str(config.ROOT_DIR / "assets" / "logo_icon.png"))

with st.sidebar:
    st.markdown("**⚙️ Expert settings**")
    with st.container():
        st.selectbox("Business type (expert tools)", list(config.BUSINESS_CATEGORIES), key="category")
        st.select_slider("Distance checked (m)", config.RADIUS_OPTIONS_M, value=config.DEFAULT_RADIUS_M, key="radius")
        st.radio("Data", ["Live OpenStreetMap", "Demo (simulated)"], key="mode",
                 help="Live mode uses real places from OpenStreetMap and falls back to saved or clearly labelled "
                      "demo data if the map service is unreachable.")
        st.caption(f"Advisor engine: **{llm_provider() or 'Rule-based'}**")
    st.caption("Map data © OpenStreetMap contributors")

nav.run()
ui.footer()
