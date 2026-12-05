"""
Demonstration data generator.

Used ONLY when OpenStreetMap cannot be reached (or when the user selects
"Demo mode"). Every record is randomly simulated, named "Demo ...", and
tagged "Simulated (demo data)" everywhere in the interface and PDF.
These records do NOT represent real businesses or real market conditions.
"""
from __future__ import annotations

import hashlib

import numpy as np
import pandas as pd

from . import config

# Average number of simulated places per km² for each category. These are
# arbitrary values chosen only to make the demo look plausible.
_DEMO_DENSITY = {
    "Café": 6, "Restaurant": 14, "Clothing store": 12, "Grocery store": 10,
    "Beauty salon": 7, "Pharmacy": 5, "Fitness centre": 2, "Bookshop": 2,
    "University": 0.6, "School": 4, "Hospital/Clinic": 3, "Shopping centre": 1,
    "Office": 9, "Bank": 6, "Hotel": 1.5, "Place of worship": 3, "Park": 1.5,
    "Transit stop": 4, "Parking": 3, "Fuel station": 1, "Other retail": 20,
}


def _seed(area_name: str, lat: float, lon: float, radius_m: int) -> int:
    key = f"{area_name}|{lat:.4f}|{lon:.4f}|{radius_m}"
    return int(hashlib.md5(key.encode()).hexdigest()[:8], 16)


def generate_demo_places(area_name: str, lat: float, lon: float, radius_m: int) -> pd.DataFrame:
    rng = np.random.default_rng(_seed(area_name, lat, lon, radius_m))
    area_km2 = np.pi * (radius_m / 1000) ** 2
    activity = rng.uniform(0.25, 0.9)     # random "busyness" so areas differ
    rows = []
    for category, density in _DEMO_DENSITY.items():
        n = rng.poisson(density * area_km2 * activity * rng.uniform(0.5, 1.5))
        # clustered around a few random hotspots to mimic markets
        hotspots = rng.normal(0, radius_m * 0.35, size=(max(1, rng.integers(1, 4)), 2))
        for i in range(n):
            h = hotspots[rng.integers(len(hotspots))]
            dx, dy = h + rng.normal(0, radius_m * 0.25, 2)
            r = np.hypot(dx, dy)
            if r > radius_m * 0.98:
                dx, dy = dx / r * radius_m * 0.9, dy / r * radius_m * 0.9
            plat = lat + dy / 111_320
            plon = lon + dx / (111_320 * np.cos(np.radians(lat)))
            rows.append({
                "osm_id": f"demo/{area_name}/{category}/{i}",
                "name": f"Demo {category} {i + 1}",
                "category": category, "lat": plat, "lon": plon,
                "osm_tag": "simulated", "address": "", "phone": "", "website": "",
                "opening_hours": "", "brand": "",
            })
    return pd.DataFrame(rows)
