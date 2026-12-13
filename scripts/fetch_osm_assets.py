"""
Download real OpenStreetMap data for all 12 research areas and save it inside the
Android app (android/app/src/main/assets/osm/), so the phone app works offline
with real data. Runs automatically on GitHub before each APK build.
Uses only the Python standard library.
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src import config  # noqa: E402  (standard library only)


def build_overpass_query(lat, lon, radius):
    """Same query as the website and the app (src/data_retrieval.py)."""
    vals = {"amenity": set(), "leisure": set(), "tourism": set(), "public_transport": set()}
    for rules in config.ALL_CATEGORIES.values():
        for key, val in rules:
            if val != "*" and key in vals:
                vals[key].add(val)
    rx = {k: "^(" + "|".join(sorted(v)) + ")$" for k, v in vals.items()}
    around = f"(around:{int(radius)},{lat:.6f},{lon:.6f})"
    return (f"[out:json][timeout:{config.OVERPASS_TIMEOUT_S}];("
            f'nwr["amenity"~"{rx["amenity"]}"]{around};nwr["shop"]{around};nwr["office"]{around};'
            f'nwr["leisure"~"{rx["leisure"]}"]{around};nwr["tourism"~"{rx["tourism"]}"]{around};'
            f'node["highway"="bus_stop"]{around};nwr["public_transport"~"{rx["public_transport"]}"]{around};'
            ");out center tags;")

OUT = ROOT / "android" / "app" / "src" / "main" / "assets" / "osm"
KEEP_TAGS = {"name", "name:en", "amenity", "shop", "office", "leisure", "tourism", "highway",
             "public_transport", "brand", "opening_hours", "phone", "contact:phone",
             "addr:street", "addr:housenumber"}


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def fetch(lat, lon, radius, start=0):
    data = urllib.parse.urlencode({"data": build_overpass_query(lat, lon, radius)}).encode()
    last = None
    eps = config.OVERPASS_ENDPOINTS
    for i in range(len(eps) * 2):  # each server at most twice, different start per area
        url = eps[(start + i) % len(eps)]
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": config.USER_AGENT})
            with urllib.request.urlopen(req, timeout=45) as r:
                payload = json.loads(r.read().decode("utf-8"))
            if payload.get("elements"):
                return payload["elements"], url
            last = f"{url}: empty"
        except Exception as exc:  # noqa: BLE001
            last = f"{url}: {type(exc).__name__}"
        time.sleep(2)
    raise RuntimeError(last)


def slim(el):
    lat = el.get("lat", (el.get("center") or {}).get("lat"))
    lon = el.get("lon", (el.get("center") or {}).get("lon"))
    tags = {k: v for k, v in (el.get("tags") or {}).items() if k in KEEP_TAGS}
    return {"id": f"{el.get('type', 'node')}/{el.get('id')}", "lat": lat, "lon": lon, "tags": tags}


def main(radius=config.DEFAULT_RADIUS_M):
    OUT.mkdir(parents=True, exist_ok=True)
    from concurrent.futures import ThreadPoolExecutor

    def one(job):
        idx, (name, a) = job
        target = OUT / f"{slug(name)}.json"
        try:
            elements, url = fetch(a["lat"], a["lon"], radius, start=idx)
            target.write_text(json.dumps({
                "area": name, "radius_m": radius,
                "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "source": "OpenStreetMap contributors (ODbL) via Overpass API",
                "elements": [slim(e) for e in elements]}, ensure_ascii=False, separators=(",", ":")),
                encoding="utf-8")
            print(f"OK   {name}: {len(elements)} places", flush=True)
            return 1
        except Exception as exc:  # noqa: BLE001
            print(f"FAIL {name}: {exc}", flush=True)
            return 0

    with ThreadPoolExecutor(max_workers=4) as pool:  # one per server
        ok = sum(pool.map(one, enumerate(config.AREAS.items())))
    print(f"{ok}/{len(config.AREAS)} areas saved to {OUT}")


if __name__ == "__main__":
    main()
