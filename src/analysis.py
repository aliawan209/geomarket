"""
Glue layer: runs the full analysis pipeline for one location.
Keeps the Streamlit pages thin and makes the logic easy to test.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from . import config
from .competitors import analyse_competition, category_landscape
from .data_cleaning import data_quality_summary
from .scoring import opportunity_score


@dataclass
class AreaResult:
    name: str
    city: str
    lat: float
    lon: float
    radius_m: int
    category: str
    places: pd.DataFrame
    meta: dict
    competition: dict
    score: dict
    landscape: pd.DataFrame
    quality: dict = field(default_factory=dict)

    @property
    def is_demo(self) -> bool:
        return self.meta.get("status") == config.DATA_STATUS_DEMO

    def summary_row(self) -> dict:
        c = self.competition
        return {
            "Location": self.name, "City": self.city,
            "Opportunity score": self.score["total"], "Band": self.score["band"],
            "Competitors": c["n_competitors"], "Competitors / km²": c["density_per_km2"],
            "Nearest competitor (m)": round(c["nearest_competitor_m"]) if c["nearest_competitor_m"] is not None else None,
            "Customer generators": c["generator_index"],
            "Institutions": sum(c["institution_counts"].values()),
            "Universities": int((self.places["category"] == "University").sum()),
            "Offices": int((self.places["category"] == "Office").sum()),
            "Transit stops": int((self.places["category"] == "Transit stop").sum()),
            "Parking": int((self.places["category"] == "Parking").sum()),
            "Total places": len(self.places),
            "Data": self.meta.get("status", ""),
        }


def run_analysis(name: str, lat: float, lon: float, radius_m: int, category: str,
                 places: pd.DataFrame, meta: dict, weights: dict | None = None,
                 city: str = "") -> AreaResult:
    comp = analyse_competition(places, category, lat, lon, radius_m)
    is_demo = meta.get("status") == config.DATA_STATUS_DEMO
    score = opportunity_score(places, comp, weights, is_demo=is_demo)
    return AreaResult(name=name, city=city or config.AREAS.get(name, {}).get("city", "Custom"),
                      lat=lat, lon=lon, radius_m=radius_m, category=category,
                      places=places, meta=meta, competition=comp, score=score,
                      landscape=category_landscape(places, radius_m),
                      quality=data_quality_summary(places))
