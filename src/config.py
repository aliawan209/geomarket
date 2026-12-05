"""
Central configuration for GeoMarket AI.

Everything a non-programmer may want to change (areas, categories, weights,
colours) lives here so the rest of the code never needs editing.
"""
from __future__ import annotations

import os
from pathlib import Path

# --------------------------------------------------------------------------
# Paths
# --------------------------------------------------------------------------
ROOT_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT_DIR / "data" / "cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)
# Real OSM data saved by `python prefetch_data.py` and committed to GitHub,
# so the deployed app has real data even if every Overpass server is down.
SNAPSHOT_DIR = ROOT_DIR / "data" / "snapshot"

APP_NAME = "GeoMarket AI"
APP_TAGLINE = "Intelligent Location & Marketing Analytics for Islamabad and Rawalpindi"
APP_VERSION = "1.0.0"

# --------------------------------------------------------------------------
# Research areas
# Coordinates are APPROXIMATE centre points of each commercial area, chosen
# manually from OpenStreetMap. They are a starting point for analysis, not
# official boundaries.
# --------------------------------------------------------------------------
AREAS: dict[str, dict] = {
    # Islamabad
    "F-6 (Super Market)":      {"city": "Islamabad",  "lat": 33.7280, "lon": 73.0760},
    "F-7 (Jinnah Super)":      {"city": "Islamabad",  "lat": 33.7210, "lon": 73.0560},
    "F-10 Markaz":             {"city": "Islamabad",  "lat": 33.6950, "lon": 73.0130},
    "Blue Area":               {"city": "Islamabad",  "lat": 33.7110, "lon": 73.0650},
    "G-9 Markaz":              {"city": "Islamabad",  "lat": 33.6880, "lon": 73.0300},
    "H-12":                    {"city": "Islamabad",  "lat": 33.6430, "lon": 72.9900},
    "Bahria Enclave":          {"city": "Islamabad",  "lat": 33.7080, "lon": 73.2050},
    # Rawalpindi
    "Saddar":                  {"city": "Rawalpindi", "lat": 33.5970, "lon": 73.0500},
    "Bahria Town":             {"city": "Rawalpindi", "lat": 33.5250, "lon": 73.1000},
    "DHA Phase II":            {"city": "Rawalpindi", "lat": 33.5320, "lon": 73.1520},
    "Commercial Market":       {"city": "Rawalpindi", "lat": 33.6380, "lon": 73.0730},
    "Satellite Town":          {"city": "Rawalpindi", "lat": 33.6290, "lon": 73.0620},
}

MAP_CENTER = (33.6500, 73.0700)       # roughly between the two cities
# Bounding box (south, west, north, east) used to keep searches local
REGION_BBOX = (33.40, 72.80, 33.85, 73.35)

DEFAULT_RADIUS_M = 1000
RADIUS_OPTIONS_M = [500, 750, 1000, 1500, 2000]

# --------------------------------------------------------------------------
# Place categories and the OpenStreetMap tags that define them.
# The first matching rule wins, so more specific rules come first.
# --------------------------------------------------------------------------
# Business categories that users can analyse
BUSINESS_CATEGORIES: dict[str, list[tuple[str, str]]] = {
    "Café":            [("amenity", "cafe")],
    "Restaurant":      [("amenity", "restaurant"), ("amenity", "fast_food"), ("amenity", "food_court")],
    "Clothing store":  [("shop", "clothes"), ("shop", "boutique"), ("shop", "fashion"), ("shop", "tailor")],
    "Grocery store":   [("shop", "supermarket"), ("shop", "convenience"), ("shop", "grocery"),
                        ("shop", "greengrocer"), ("shop", "general")],
    "Beauty salon":    [("shop", "beauty"), ("shop", "hairdresser"), ("shop", "cosmetics")],
    "Pharmacy":        [("amenity", "pharmacy"), ("shop", "chemist")],
    "Fitness centre":  [("leisure", "fitness_centre"), ("leisure", "sports_centre"), ("amenity", "gym")],
    "Bookshop":        [("shop", "books"), ("shop", "stationery")],
}

# Context layers: places that generate customers or indicate access
CONTEXT_CATEGORIES: dict[str, list[tuple[str, str]]] = {
    "University":       [("amenity", "university"), ("amenity", "college")],
    "School":           [("amenity", "school"), ("amenity", "kindergarten")],
    "Hospital/Clinic":  [("amenity", "hospital"), ("amenity", "clinic"), ("amenity", "doctors")],
    "Shopping centre":  [("shop", "mall"), ("shop", "department_store")],
    "Office":           [("office", "*")],
    "Bank":             [("amenity", "bank"), ("amenity", "atm")],
    "Hotel":            [("tourism", "hotel"), ("tourism", "guest_house")],
    "Place of worship": [("amenity", "place_of_worship")],
    "Park":             [("leisure", "park")],
    "Transit stop":     [("highway", "bus_stop"), ("amenity", "bus_station"),
                         ("public_transport", "station"), ("public_transport", "platform")],
    "Parking":          [("amenity", "parking")],
    "Fuel station":     [("amenity", "fuel")],
    "Other retail":     [("shop", "*")],   # catch-all for remaining shops
}

ALL_CATEGORIES = {**BUSINESS_CATEGORIES, **CONTEXT_CATEGORIES}

# Colours for map markers / charts (one per category)
CATEGORY_COLORS: dict[str, str] = {
    "Café": "#C2410C", "Restaurant": "#DC2626", "Clothing store": "#7C3AED",
    "Grocery store": "#16A34A", "Beauty salon": "#DB2777", "Pharmacy": "#0891B2",
    "Fitness centre": "#EA580C", "Bookshop": "#4F46E5",
    "University": "#1D4ED8", "School": "#2563EB", "Hospital/Clinic": "#0E7490",
    "Shopping centre": "#9333EA", "Office": "#475569", "Bank": "#0F766E",
    "Hotel": "#B45309", "Place of worship": "#65A30D", "Park": "#15803D",
    "Transit stop": "#334155", "Parking": "#64748B", "Fuel station": "#78716C",
    "Other retail": "#94A3B8",
}

# --------------------------------------------------------------------------
# Scoring methodology (ILLUSTRATIVE weights - not scientifically validated)
# --------------------------------------------------------------------------
DEFAULT_WEIGHTS = {
    "customer_generators": 30,
    "competition_gap": 25,
    "accessibility": 20,
    "institutions": 15,
    "other_indicators": 10,
}

FACTOR_LABELS = {
    "customer_generators": "Customer-generating places",
    "competition_gap": "Competition & market gaps",
    "accessibility": "Commercial accessibility",
    "institutions": "Relevant institutions",
    "other_indicators": "Other market indicators",
}

# How much each nearby place type matters as a source of customers for each
# business type (0 = irrelevant, 3 = very relevant). These are analyst
# assumptions based on general retail-marketing logic and can be edited.
GENERATOR_RELEVANCE: dict[str, dict[str, float]] = {
    "Café":           {"Office": 2.5, "Shopping centre": 2.5, "Bank": 1.0, "Hotel": 1.5, "Park": 1.0, "Other retail": 0.3},
    "Restaurant":     {"Office": 2.0, "Shopping centre": 3.0, "Bank": 1.0, "Hotel": 2.0, "Place of worship": 0.5, "Park": 1.0, "Other retail": 0.3},
    "Clothing store": {"Shopping centre": 3.0, "Office": 1.0, "Bank": 0.5, "Other retail": 0.6},
    "Grocery store":  {"Place of worship": 1.0, "Park": 1.0, "Office": 0.5, "Bank": 0.5, "Other retail": 0.4},
    "Beauty salon":   {"Shopping centre": 2.0, "Office": 1.5, "Bank": 0.5, "Other retail": 0.5},
    "Pharmacy":       {"Shopping centre": 1.0, "Place of worship": 0.5, "Bank": 0.5, "Other retail": 0.3},
    "Fitness centre": {"Office": 2.5, "Park": 1.5, "Shopping centre": 1.0, "Bank": 0.5},
    "Bookshop":       {"Office": 1.0, "Shopping centre": 1.5, "Bank": 0.5, "Other retail": 0.3},
}

INSTITUTION_RELEVANCE: dict[str, dict[str, float]] = {
    "Café":           {"University": 3.0, "School": 0.5, "Hospital/Clinic": 1.0},
    "Restaurant":     {"University": 2.0, "School": 0.5, "Hospital/Clinic": 1.5},
    "Clothing store": {"University": 1.5, "School": 0.5},
    "Grocery store":  {"School": 1.0, "Hospital/Clinic": 0.5, "University": 1.0},
    "Beauty salon":   {"University": 1.5, "School": 0.3},
    "Pharmacy":       {"Hospital/Clinic": 3.0, "School": 0.5, "University": 0.5},
    "Fitness centre": {"University": 2.0, "School": 0.5, "Hospital/Clinic": 0.5},
    "Bookshop":       {"University": 3.0, "School": 3.0},
}

# Businesses that tend to benefit each other (complementary footfall)
COMPLEMENTARY: dict[str, list[str]] = {
    "Café":           ["Bookshop", "Clothing store", "Beauty salon", "Fitness centre"],
    "Restaurant":     ["Clothing store", "Café", "Grocery store"],
    "Clothing store": ["Beauty salon", "Café", "Restaurant"],
    "Grocery store":  ["Pharmacy", "Restaurant"],
    "Beauty salon":   ["Clothing store", "Café", "Pharmacy"],
    "Pharmacy":       ["Grocery store", "Beauty salon"],
    "Fitness centre": ["Café", "Pharmacy", "Grocery store"],
    "Bookshop":       ["Café", "Clothing store"],
}

ACCESSIBILITY_TYPES = {"Transit stop": 1.0, "Parking": 1.5, "Fuel station": 0.5}

# Saturation constants: the weighted count at which a factor reaches ~63/100.
SATURATION = {
    "customer_generators": 70.0,
    "accessibility": 25.0,
    "institutions": 18.0,
    "other_indicators": 180.0,
}

# --------------------------------------------------------------------------
# External services
# --------------------------------------------------------------------------
OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
]
OVERPASS_TIMEOUT_S = 40
OVERPASS_TOTAL_BUDGET_S = 75   # give up on live data for an area after this long
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = f"GeoMarketAI/{APP_VERSION} (educational MBA project)"
CACHE_TTL_HOURS = 24 * 7   # cached OSM results are reused for a week

DATA_STATUS_REAL = "Real (OpenStreetMap)"
DATA_STATUS_DEMO = "Simulated (demo data)"


def get_secret(name: str, default: str = "") -> str:
    """Read a secret from Streamlit secrets or environment variables.

    API keys are NEVER written in source code. Locally they come from a
    `.env` file / environment; on Streamlit Cloud from the Secrets panel.
    """
    try:
        import streamlit as st  # imported lazily so tests run without Streamlit
        if name in st.secrets:
            return str(st.secrets[name])
    except Exception:
        pass
    return os.environ.get(name, default)


def load_dotenv_file() -> None:
    """Minimal .env loader (avoids an extra dependency)."""
    env_path = ROOT_DIR / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_dotenv_file()
