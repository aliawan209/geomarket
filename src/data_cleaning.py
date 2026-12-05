"""
Data cleaning and validation.

Steps: validate coordinates -> keep points inside the study radius ->
fill missing names -> remove duplicates -> compute distance from centre.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from . import config
from .spatial import haversine_m

EXPECTED_COLUMNS = ["osm_id", "name", "category", "lat", "lon", "osm_tag", "address",
                    "phone", "website", "opening_hours", "brand"]


def _normalise_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


def clean_places(df: pd.DataFrame, center_lat: float, center_lon: float,
                 radius_m: float) -> pd.DataFrame:
    """Return a cleaned copy of the places table."""
    if df is None or df.empty:
        return pd.DataFrame(columns=EXPECTED_COLUMNS + ["distance_m", "has_name"])

    df = df.copy()
    for col in EXPECTED_COLUMNS:
        if col not in df.columns:
            df[col] = ""

    # 1. Validate coordinates
    df["lat"] = pd.to_numeric(df["lat"], errors="coerce")
    df["lon"] = pd.to_numeric(df["lon"], errors="coerce")
    df = df.dropna(subset=["lat", "lon"])
    south, west, north, east = config.REGION_BBOX
    in_region = df["lat"].between(-90, 90) & df["lon"].between(-180, 180)
    in_region &= df["lat"].between(south - 0.5, north + 0.5) & df["lon"].between(west - 0.5, east + 0.5)
    df = df[in_region]

    # 2. Keep points inside the analysis radius (small tolerance for way centres)
    df["distance_m"] = haversine_m(center_lat, center_lon, df["lat"].values, df["lon"].values)
    df = df[df["distance_m"] <= radius_m * 1.05]

    # 3. Missing values
    for col in ["osm_tag", "address", "phone", "website", "opening_hours", "brand"]:
        df[col] = df[col].fillna("").astype(str)
    df["has_name"] = df["name"].notna() & (df["name"].astype(str).str.strip() != "")
    df["name"] = np.where(df["has_name"], df["name"].astype(str).str.strip(),
                          "Unnamed " + df["category"].astype(str).str.lower())

    # 4. Duplicates: same OSM id, or same name + category within 30 m
    #    (the same shop is often mapped both as a point and as a building)
    df = df.drop_duplicates(subset=["osm_id"])
    df["_key"] = df["name"].map(_normalise_name) + "|" + df["category"]
    drop_idx = []
    for _, grp in df[df["has_name"]].groupby("_key"):
        if len(grp) < 2:
            continue
        kept: list[tuple[float, float]] = []
        for idx, row in grp.iterrows():
            if any(haversine_m(row["lat"], row["lon"], la, lo) < 30 for la, lo in kept):
                drop_idx.append(idx)
            else:
                kept.append((row["lat"], row["lon"]))
    df = df.drop(index=drop_idx).drop(columns="_key")

    return df.sort_values("distance_m").reset_index(drop=True)


def data_quality_summary(df: pd.DataFrame) -> dict:
    """Simple data-completeness indicators shown in the UI."""
    if df.empty:
        return {"records": 0, "named_pct": 0.0, "with_phone_pct": 0.0,
                "with_hours_pct": 0.0, "with_address_pct": 0.0}
    n = len(df)
    return {
        "records": n,
        "named_pct": round(100 * df["has_name"].mean(), 1),
        "with_phone_pct": round(100 * (df["phone"] != "").mean(), 1),
        "with_hours_pct": round(100 * (df["opening_hours"] != "").mean(), 1),
        "with_address_pct": round(100 * (df["address"] != "").mean(), 1),
    }
