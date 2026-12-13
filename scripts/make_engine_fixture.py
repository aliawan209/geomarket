"""Create test data + expected results so the Android engine can be checked
against the Python engine (the website) on identical input."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src import config, simple  # noqa: E402
from src.ai_advisor import rank_segments  # noqa: E402
from src.analysis import run_analysis  # noqa: E402
from src.data_cleaning import clean_places  # noqa: E402
from src.data_retrieval import elements_to_dataframe  # noqa: E402
from src.demo_data import generate_demo_places  # noqa: E402

TAG_FOR = {c: (rules[0][0], "company" if rules[0][1] == "*" and rules[0][0] == "office"
               else "hardware" if rules[0][1] == "*" else rules[0][1])
           for c, rules in config.ALL_CATEGORIES.items()}

cases = []
for name in ["F-7 (Jinnah Super)", "Saddar", "Bahria Enclave"]:
    a = config.AREAS[name]
    demo = generate_demo_places(name, a["lat"], a["lon"], 1000)
    elements = []
    for i, r in demo.reset_index(drop=True).iterrows():
        k, v = TAG_FOR[r["category"]]
        tags = {k: v}
        if i % 4:  # leave some unnamed
            tags["name"] = r["name"]
        elements.append({"id": f"node/{i}", "lat": float(r["lat"]), "lon": float(r["lon"]), "tags": tags})
    # edge cases: duplicate shop 10 m away, missing coords, far away, unknown tag
    elements += [
        {"id": "node/9001", "lat": a["lat"] + 0.001, "lon": a["lon"], "tags": {"amenity": "cafe", "name": "Dup Cafe"}},
        {"id": "way/9002", "lat": a["lat"] + 0.00109, "lon": a["lon"], "tags": {"amenity": "cafe", "name": "Dup  cafe"}},
        {"id": "node/9003", "lat": None, "lon": a["lon"], "tags": {"amenity": "cafe", "name": "No coords"}},
        {"id": "node/9004", "lat": a["lat"] + 0.05, "lon": a["lon"], "tags": {"amenity": "cafe", "name": "Too far"}},
        {"id": "node/9005", "lat": a["lat"], "lon": a["lon"], "tags": {"natural": "tree"}},
        {"id": "node/9006", "lat": a["lat"] - 0.002, "lon": a["lon"], "tags": {"office": "government"}},
        {"id": "node/9007", "lat": a["lat"] - 0.003, "lon": a["lon"], "tags": {"shop": "chemist", "name": "  "}},
    ]
    raw = [{"type": e["id"].split("/")[0], "id": int(e["id"].split("/")[1]), "lat": e["lat"], "lon": e["lon"],
            "tags": e["tags"]} for e in elements]
    df = clean_places(elements_to_dataframe(raw), a["lat"], a["lon"], 1000)
    df["data_status"] = config.DATA_STATUS_REAL
    expected = {}
    for cat in config.BUSINESS_CATEGORIES:
        r = run_analysis(name, a["lat"], a["lon"], 1000, cat, df, {"status": config.DATA_STATUS_REAL})
        expected[cat] = {
            "places": len(df),
            "competitors": r.competition["n_competitors"],
            "generator_index": r.competition["generator_index"],
            "institution_index": r.competition["institution_index"],
            "factors": {k: round(f["score"], 4) for k, f in r.score["factors"].items()},
            "total": r.score["total"],
            "verdict": simple.verdict(r.score["total"])["label"],
            "reasons": [t for _, t in simple.reasons(r)],
            "segments": [s[0] for s in rank_segments(r)],
        }
    cases.append({"area": name, "lat": a["lat"], "lon": a["lon"], "radius": 1000,
                  "elements": elements, "expected": expected})

out = ROOT / "android" / "app" / "src" / "test" / "resources" / "engine_fixture.json"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps({"cases": cases}, ensure_ascii=False), encoding="utf-8")
print("fixture:", out, sum(len(c["elements"]) for c in cases), "elements")
print(json.dumps(cases[0]["expected"]["Café"], ensure_ascii=False, indent=1)[:900])
