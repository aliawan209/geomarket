"""
Download real OpenStreetMap data for all research areas and save it as a
bundled snapshot in data/snapshot/.

Run this on your own computer (with internet) before pushing to GitHub:

    python prefetch_data.py            # default radii 1000 m
    python prefetch_data.py 500 1000 1500

Commit the data/snapshot folder. The deployed app will then always have real
data, even if the Overpass API is down.
"""
import shutil
import sys
import time

from src import config
from src.data_retrieval import DataUnavailable, _cache_path, fetch_overpass


def main(radii: list[int]) -> None:
    config.SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
    ok = 0
    for radius in radii:
        for name, a in config.AREAS.items():
            print(f"Fetching {name} ({radius} m) ...", end=" ", flush=True)
            try:
                payload = fetch_overpass(a["lat"], a["lon"], radius)
                shutil.copy(_cache_path(a["lat"], a["lon"], radius),
                            _cache_path(a["lat"], a["lon"], radius, config.SNAPSHOT_DIR))
                print(f"{len(payload['elements'])} elements")
                ok += 1
            except DataUnavailable as exc:
                print(f"FAILED ({exc})")
            time.sleep(2)   # be polite to the free Overpass servers
    print(f"\nDone: {ok} snapshots saved in {config.SNAPSHOT_DIR}")


if __name__ == "__main__":
    main([int(x) for x in sys.argv[1:]] or [config.DEFAULT_RADIUS_M])
