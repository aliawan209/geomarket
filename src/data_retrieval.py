"""
Geospatial data retrieval.

Primary source: OpenStreetMap via the Overpass API (free, no key needed).
Resilience:
  * several Overpass mirror servers are tried in turn;
  * successful results are cached on disk (data/cache) with a timestamp;
  * if every server fails and no cache exists, the app falls back to
    clearly labelled demonstration data (see demo_data.py).
The app is therefore never dependent on a single external API.
"""
from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from typing import Any

import pandas as pd
import requests

from . import config
from .data_cleaning import clean_places
from .demo_data import generate_demo_places


class DataUnavailable(Exception):
    """Raised when no live source could be reached."""


# Remember recent failures so a down API doesn't slow every page interaction.
FAILURE_RETRY_SECONDS = 900
_RECENT_FAILURES: dict[str, float] = {}


def _key(lat: float, lon: float, radius_m: int) -> str:
    return f"{lat:.4f}|{lon:.4f}|{int(radius_m)}"


def recently_failed(lat: float, lon: float, radius_m: int) -> bool:
    t = _RECENT_FAILURES.get(_key(lat, lon, radius_m))
    return t is not None and (time.time() - t) < FAILURE_RETRY_SECONDS


def has_fresh_cache(lat: float, lon: float, radius_m: int) -> bool:
    return _read_cache(lat, lon, radius_m) is not None


# --------------------------------------------------------------------------
# Overpass query building
# --------------------------------------------------------------------------
def build_overpass_query(lat: float, lon: float, radius_m: int) -> str:
    """Build one Overpass QL query that fetches every place type we use."""
    amenity_vals, leisure_vals, tourism_vals, pt_vals = set(), set(), set(), set()
    for rules in config.ALL_CATEGORIES.values():
        for key, val in rules:
            if val == "*":
                continue
            if key == "amenity":
                amenity_vals.add(val)
            elif key == "leisure":
                leisure_vals.add(val)
            elif key == "tourism":
                tourism_vals.add(val)
            elif key == "public_transport":
                pt_vals.add(val)

    def rx(values: set[str]) -> str:
        return "^(" + "|".join(sorted(values)) + ")$"

    around = f"(around:{int(radius_m)},{lat:.6f},{lon:.6f})"
    parts = [
        f'nwr["amenity"~"{rx(amenity_vals)}"]{around};',
        f'nwr["shop"]{around};',
        f'nwr["office"]{around};',
        f'nwr["leisure"~"{rx(leisure_vals)}"]{around};',
        f'nwr["tourism"~"{rx(tourism_vals)}"]{around};',
        f'node["highway"="bus_stop"]{around};',
        f'nwr["public_transport"~"{rx(pt_vals)}"]{around};',
    ]
    return (f"[out:json][timeout:{config.OVERPASS_TIMEOUT_S}];(\n  "
            + "\n  ".join(parts) + "\n);\nout center tags;")


def classify_tags(tags: dict[str, str]) -> str | None:
    """Return the GeoMarket category for a set of OSM tags (first match wins)."""
    for category, rules in config.ALL_CATEGORIES.items():
        for key, val in rules:
            if key in tags and (val == "*" or tags[key] == val):
                return category
    return None


def elements_to_dataframe(elements: list[dict[str, Any]]) -> pd.DataFrame:
    """Convert raw Overpass elements into a flat table."""
    rows = []
    for el in elements:
        tags = el.get("tags", {}) or {}
        category = classify_tags(tags)
        if category is None:
            continue
        lat = el.get("lat", (el.get("center") or {}).get("lat"))
        lon = el.get("lon", (el.get("center") or {}).get("lon"))
        street = " ".join(filter(None, [tags.get("addr:housenumber"), tags.get("addr:street")]))
        rows.append({
            "osm_id": f"{el.get('type', 'node')}/{el.get('id')}",
            "name": tags.get("name:en") or tags.get("name"),
            "category": category,
            "lat": lat,
            "lon": lon,
            "osm_tag": next((f"{k}={tags[k]}" for k in ("amenity", "shop", "office", "leisure",
                                                       "tourism", "highway", "public_transport")
                             if k in tags), ""),
            "address": street or tags.get("addr:full") or tags.get("addr:city") or "",
            "phone": tags.get("phone") or tags.get("contact:phone") or "",
            "website": tags.get("website") or tags.get("contact:website") or "",
            "opening_hours": tags.get("opening_hours", ""),
            "brand": tags.get("brand", ""),
        })
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------
# Disk cache
# --------------------------------------------------------------------------
def _cache_path(lat: float, lon: float, radius_m: int, base=None):
    key = hashlib.md5(f"{lat:.4f}|{lon:.4f}|{int(radius_m)}".encode()).hexdigest()[:16]
    return (base or config.CACHE_DIR) / f"osm_{key}.json"


def _read_cache(lat, lon, radius_m, max_age_hours: float | None = config.CACHE_TTL_HOURS, base=None):
    path = _cache_path(lat, lon, radius_m, base)
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        fetched = datetime.fromisoformat(payload["retrieved_at"])
        age_h = (datetime.now(timezone.utc) - fetched).total_seconds() / 3600
        if max_age_hours is not None and age_h > max_age_hours:
            return None
        return payload
    except Exception:
        return None


def _write_cache(lat, lon, radius_m, elements, endpoint):
    payload = {
        "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "endpoint": endpoint,
        "elements": elements,
    }
    try:
        _cache_path(lat, lon, radius_m).write_text(json.dumps(payload), encoding="utf-8")
    except OSError:
        pass  # read-only file systems: caching is optional
    return payload


# --------------------------------------------------------------------------
# Live fetching
# --------------------------------------------------------------------------
def fetch_overpass(lat: float, lon: float, radius_m: int,
                   endpoints: list[str] | None = None,
                   session: requests.Session | None = None) -> dict:
    """Query Overpass mirrors in turn. Returns the cache payload dict."""
    query = build_overpass_query(lat, lon, radius_m)
    endpoints = endpoints or config.OVERPASS_ENDPOINTS
    http = session or requests
    errors = []
    started = time.time()
    for url in endpoints:
        if time.time() - started > config.OVERPASS_TOTAL_BUDGET_S:
            errors.append("time budget exceeded")
            break
        try:
            resp = http.post(url, data={"data": query},
                             headers={"User-Agent": config.USER_AGENT},
                             timeout=(8, config.OVERPASS_TIMEOUT_S + 10))  # (connect, read)
            if resp.status_code in (429, 504):   # busy / rate limited -> next mirror
                errors.append(f"{url}: HTTP {resp.status_code}")
                continue
            resp.raise_for_status()
            data = resp.json()
            if "remark" in data and not data.get("elements"):   # server-side timeout message
                errors.append(f"{url}: {data['remark'][:60]}")
                continue
            return _write_cache(lat, lon, radius_m, data.get("elements", []), url)
        except Exception as exc:   # network error, bad JSON, timeout ...
            errors.append(f"{url}: {type(exc).__name__}")
    raise DataUnavailable("; ".join(errors))


def get_places(lat: float, lon: float, radius_m: int, area_name: str,
               mode: str = "live") -> tuple[pd.DataFrame, dict]:
    """Main entry point used by the app.

    Returns (clean_dataframe, metadata). Metadata explains where the data
    came from so the UI can always show source and retrieval time.
    mode: "live" (try OSM, fall back to cache, then demo) or "demo".
    """
    meta = {"area": area_name, "lat": lat, "lon": lon, "radius_m": radius_m}

    if mode == "live":
        payload = _read_cache(lat, lon, radius_m)
        source_note = "OpenStreetMap (cached)"
        if payload is None:
            try:
                if recently_failed(lat, lon, radius_m):
                    raise DataUnavailable("Overpass unreachable on a recent attempt; retrying in a few minutes")
                payload = fetch_overpass(lat, lon, radius_m)
                source_note = "OpenStreetMap (live)"
                _RECENT_FAILURES.pop(_key(lat, lon, radius_m), None)
            except DataUnavailable as exc:
                _RECENT_FAILURES.setdefault(_key(lat, lon, radius_m), time.time())
                stale = _read_cache(lat, lon, radius_m, max_age_hours=None)
                snapshot = _read_cache(lat, lon, radius_m, max_age_hours=None, base=config.SNAPSHOT_DIR)
                if stale is not None:
                    payload, source_note = stale, "OpenStreetMap (older cached copy - live API unavailable)"
                elif snapshot is not None:
                    payload, source_note = snapshot, "OpenStreetMap (bundled snapshot - live API unavailable)"
                else:
                    meta["fallback_reason"] = str(exc)
                    payload = None
        if payload is not None:
            df = elements_to_dataframe(payload["elements"])
            df = clean_places(df, lat, lon, radius_m)
            df["data_status"] = config.DATA_STATUS_REAL
            meta.update({
                "status": config.DATA_STATUS_REAL,
                "source": source_note,
                "retrieved_at": payload["retrieved_at"],
                "endpoint": payload.get("endpoint", ""),
                "raw_count": len(payload["elements"]),
            })
            return df, meta

    # Demonstration fallback
    df = generate_demo_places(area_name, lat, lon, radius_m)
    df = clean_places(df, lat, lon, radius_m)
    df["data_status"] = config.DATA_STATUS_DEMO
    meta.update({
        "status": config.DATA_STATUS_DEMO,
        "source": "Simulated demonstration data (NOT real businesses)",
        "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "raw_count": len(df),
    })
    return df, meta


# --------------------------------------------------------------------------
# Geocoding (location search) with Nominatim
# --------------------------------------------------------------------------
def geocode(query: str, limit: int = 5) -> list[dict]:
    """Search for a place inside Islamabad/Rawalpindi.

    Returns a list of {name, lat, lon}. Falls back to matching the built-in
    area list when Nominatim is unreachable.
    """
    query = (query or "").strip()
    if not query:
        return []
    south, west, north, east = config.REGION_BBOX
    try:
        resp = requests.get(
            config.NOMINATIM_URL,
            params={"q": query, "format": "json", "limit": limit,
                    "viewbox": f"{west},{north},{east},{south}", "bounded": 1},
            headers={"User-Agent": config.USER_AGENT}, timeout=10)
        resp.raise_for_status()
        results = [{"name": r.get("display_name", query), "lat": float(r["lat"]),
                    "lon": float(r["lon"]), "source": "OpenStreetMap Nominatim"}
                   for r in resp.json()]
        if results:
            return results
    except Exception:
        pass
    q = query.lower()
    return [{"name": f"{name}, {a['city']}", "lat": a["lat"], "lon": a["lon"],
             "source": "Built-in area list (offline match)"}
            for name, a in config.AREAS.items() if q in name.lower() or q in a["city"].lower()]
