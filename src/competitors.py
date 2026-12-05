"""
Competitor intelligence.

Measures how many competitors exist, how concentrated they are, how far
apart they are, which complementary businesses are nearby, and where
*potential* gaps might exist. A gap is a hypothesis to validate in the
field - never proof of customer demand.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config
from .spatial import (circle_area_km2, clark_evans_ratio, grid_gaps, haversine_m,
                      nearest_neighbour_distances)


def weighted_index(df: pd.DataFrame, weights: dict[str, float]) -> tuple[float, dict[str, int]]:
    """Weighted count of place types, e.g. offices x 2.5 + malls x 2.5 ..."""
    counts = df["category"].value_counts().to_dict() if not df.empty else {}
    used = {cat: int(counts.get(cat, 0)) for cat in weights}
    total = sum(weights[c] * n for c, n in used.items())
    return float(total), used


def pattern_label(ce: float | None) -> str:
    if ce is None:
        return "Too few competitors to measure"
    if ce < 0.8:
        return "Clustered (competitors bunch together)"
    if ce <= 1.2:
        return "Random / mixed spread"
    return "Evenly dispersed"


def analyse_competition(df: pd.DataFrame, category: str, center_lat: float,
                        center_lon: float, radius_m: float) -> dict:
    """Full competitor profile for one business category in one area."""
    comp = df[df["category"] == category].copy()
    area_km2 = circle_area_km2(radius_m)

    gen_idx, gen_counts = weighted_index(df, config.GENERATOR_RELEVANCE.get(category, {}))
    inst_idx, inst_counts = weighted_index(df, config.INSTITUTION_RELEVANCE.get(category, {}))
    demand_proxy = gen_idx + inst_idx

    nn = nearest_neighbour_distances(comp)
    ce = clark_evans_ratio(comp, area_km2 * 1e6)
    comp_dist = comp["distance_m"].to_numpy() if not comp.empty else np.array([])

    complementary = {c: int((df["category"] == c).sum())
                     for c in config.COMPLEMENTARY.get(category, [])}

    generators = df[df["category"].isin(list(config.GENERATOR_RELEVANCE.get(category, {}).keys())
                                        + list(config.INSTITUTION_RELEVANCE.get(category, {}).keys()))]
    generators = generators[generators["category"] != "Other retail"]
    grid = grid_gaps(comp, generators, center_lat, center_lon, radius_m)
    gap_cells = int(grid["gap_signal"].sum()) if not grid.empty else 0

    brands = comp.loc[comp["brand"] != "", "brand"].value_counts().head(5).to_dict() if not comp.empty else {}

    return {
        "category": category,
        "n_competitors": int(len(comp)),
        "density_per_km2": round(len(comp) / area_km2, 2) if area_km2 else 0.0,
        "nearest_competitor_m": float(comp_dist.min()) if len(comp_dist) else None,
        "within_300m": int((comp_dist <= 300).sum()) if len(comp_dist) else 0,
        "avg_nn_m": float(nn.mean()) if len(nn) else None,
        "median_nn_m": float(np.median(nn)) if len(nn) else None,
        "clark_evans": ce,
        "pattern": pattern_label(ce),
        "generator_index": round(gen_idx, 1),
        "generator_counts": gen_counts,
        "institution_index": round(inst_idx, 1),
        "institution_counts": inst_counts,
        "demand_proxy": round(demand_proxy, 1),
        "supply_ratio": round(len(comp) / demand_proxy, 3) if demand_proxy > 0 else None,
        "complementary": complementary,
        "gap_cells": gap_cells,
        "grid_cells": int(len(grid)),
        "grid": grid,
        "brands": brands,
        "competitors": comp,
    }


def category_landscape(df: pd.DataFrame, radius_m: float) -> pd.DataFrame:
    """Compare all 8 business categories in one area.

    'Supply ratio' = competitors per unit of relevant customer-generating
    places. A ratio well below the area's typical value hints at a possible
    gap; well above suggests saturation. Both need field validation.
    """
    area_km2 = circle_area_km2(radius_m)
    rows = []
    for cat in config.BUSINESS_CATEGORIES:
        n = int((df["category"] == cat).sum()) if not df.empty else 0
        g, _ = weighted_index(df, config.GENERATOR_RELEVANCE.get(cat, {}))
        i, _ = weighted_index(df, config.INSTITUTION_RELEVANCE.get(cat, {}))
        demand = g + i
        rows.append({"Category": cat, "Competitors": n,
                     "Per km²": round(n / area_km2, 1),
                     "Demand proxy": round(demand, 1),
                     "Supply ratio": round(n / demand, 2) if demand > 0 else np.nan})
    out = pd.DataFrame(rows)
    med = out["Supply ratio"].median()

    def signal(row):
        r = row["Supply ratio"]
        if pd.isna(r):
            return "Insufficient data"
        if row["Demand proxy"] < 3:
            return "Weak demand signals"
        if r < 0.5 * med:
            return "Possible gap (validate)"
        if r > 1.5 * med:
            return "Possibly saturated"
        return "Balanced"

    out["Signal"] = out.apply(signal, axis=1)
    return out


def nearest_competitors(comp: pd.DataFrame, lat: float, lon: float, n: int = 5) -> pd.DataFrame:
    if comp.empty:
        return comp
    c = comp.copy()
    c["dist_to_site_m"] = haversine_m(lat, lon, c["lat"].values, c["lon"].values)
    return c.nsmallest(n, "dist_to_site_m")
