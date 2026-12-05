"""
Spatial analysis helpers (pure NumPy - no heavy GIS install required).

GeoPandas/Shapely were considered, but they are large and sometimes fail to
install on free hosting. All calculations needed here (distances, nearest
neighbours, densities, clustering) are done with the haversine formula,
which is accurate to well under 1% at city scale.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

EARTH_RADIUS_M = 6_371_000


def haversine_m(lat1, lon1, lat2, lon2):
    """Great-circle distance in metres (works with scalars or arrays)."""
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    dlat, dlon = lat2 - lat1, lon2 - lon1
    a = np.sin(dlat / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_M * np.arcsin(np.sqrt(a))


def pairwise_distances(df: pd.DataFrame) -> np.ndarray:
    lat, lon = df["lat"].to_numpy(), df["lon"].to_numpy()
    return haversine_m(lat[:, None], lon[:, None], lat[None, :], lon[None, :])


def nearest_neighbour_distances(df: pd.DataFrame) -> np.ndarray:
    """Distance from each point to its closest other point (metres)."""
    if len(df) < 2:
        return np.array([])
    d = pairwise_distances(df)
    np.fill_diagonal(d, np.inf)
    return d.min(axis=1)


def clark_evans_ratio(df: pd.DataFrame, area_m2: float) -> float | None:
    """Clark-Evans nearest-neighbour index.

    R < 1 -> clustered, R ~ 1 -> random, R > 1 -> evenly spread.
    Returns None when there are too few points to say anything.
    """
    nn = nearest_neighbour_distances(df)
    if len(nn) < 3 or area_m2 <= 0:
        return None
    density = len(df) / area_m2
    expected = 0.5 / np.sqrt(density)
    return float(nn.mean() / expected)


def circle_area_km2(radius_m: float) -> float:
    return float(np.pi * (radius_m / 1000) ** 2)


def count_within(df: pd.DataFrame, lat: float, lon: float, radius_m: float) -> int:
    if df.empty:
        return 0
    return int((haversine_m(lat, lon, df["lat"].values, df["lon"].values) <= radius_m).sum())


def grid_gaps(competitors: pd.DataFrame, generators: pd.DataFrame, center_lat: float,
              center_lon: float, radius_m: float, cell_m: float = 250) -> pd.DataFrame:
    """Split the study circle into grid cells and find cells with
    customer-generating places but no competitor within 300 m.

    These are *potential* gaps only - absence of competitors does not prove
    there is demand.
    """
    steps = np.arange(-radius_m, radius_m + 1, cell_m)
    rows = []
    for dy in steps:
        for dx in steps:
            if np.hypot(dx, dy) > radius_m:
                continue
            lat = center_lat + dy / 111_320
            lon = center_lon + dx / (111_320 * np.cos(np.radians(center_lat)))
            gen = count_within(generators, lat, lon, 300)
            comp = count_within(competitors, lat, lon, 300)
            rows.append({"lat": lat, "lon": lon, "generators_300m": gen, "competitors_300m": comp})
    grid = pd.DataFrame(rows)
    if grid.empty:
        return grid
    grid["gap_signal"] = (grid["generators_300m"] >= 2) & (grid["competitors_300m"] == 0)
    return grid
