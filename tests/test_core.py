"""Automated tests for GeoMarket. Run with:  python -m pytest -q"""
import pandas as pd
import pytest
import requests

from src import config
from src import data_retrieval as dr
from src.ai_advisor import advise, answer_question, build_report, detect_area, detect_category, detect_intent
from src.analysis import run_analysis
from src.data_cleaning import clean_places
from src.report import generate_pdf
from src.scoring import competition_score, normalise_weights, saturate
from src.spatial import clark_evans_ratio, haversine_m

LAT, LON = config.AREAS["F-7 (Jinnah Super)"]["lat"], config.AREAS["F-7 (Jinnah Super)"]["lon"]

# A small Overpass-style response (structure identical to the real API)
SAMPLE_ELEMENTS = [
    {"type": "node", "id": 1, "lat": LAT + 0.001, "lon": LON, "tags": {"amenity": "cafe", "name": "Cafe A", "opening_hours": "09:00-23:00"}},
    {"type": "node", "id": 2, "lat": LAT + 0.0011, "lon": LON, "tags": {"amenity": "cafe", "name": "Cafe A"}},  # duplicate
    {"type": "node", "id": 3, "lat": LAT - 0.002, "lon": LON + 0.001, "tags": {"amenity": "cafe"}},            # unnamed
    {"type": "way", "id": 4, "center": {"lat": LAT, "lon": LON + 0.002}, "tags": {"amenity": "university", "name": "Uni X"}},
    {"type": "node", "id": 5, "lat": LAT, "lon": LON - 0.001, "tags": {"office": "company", "name": "Office Y"}},
    {"type": "node", "id": 6, "lat": LAT + 0.003, "lon": LON, "tags": {"shop": "mall", "name": "Mall Z"}},
    {"type": "node", "id": 7, "lat": LAT, "lon": LON, "tags": {"highway": "bus_stop"}},
    {"type": "node", "id": 8, "lat": LAT, "lon": LON, "tags": {"shop": "books", "name": "Books"}},
    {"type": "node", "id": 9, "lat": None, "lon": LON, "tags": {"amenity": "cafe", "name": "No coords"}},       # invalid
    {"type": "node", "id": 10, "lat": 40.0, "lon": -70.0, "tags": {"amenity": "cafe", "name": "Far away"}},      # outside region
    {"type": "node", "id": 11, "lat": LAT, "lon": LON, "tags": {"shop": "hardware"}},                            # other retail
]


@pytest.fixture(autouse=True)
def reset_failures():
    dr._RECENT_FAILURES.clear()
    yield
    dr._RECENT_FAILURES.clear()


@pytest.fixture
def sample_df():
    raw = dr.elements_to_dataframe(SAMPLE_ELEMENTS)
    return clean_places(raw, LAT, LON, 1000).assign(data_status=config.DATA_STATUS_REAL)


def test_haversine():
    # 0.01 degree latitude is about 1.11 km
    assert abs(haversine_m(33.7, 73.0, 33.71, 73.0) - 1112) < 5


def test_classification():
    assert dr.classify_tags({"amenity": "cafe"}) == "Café"
    assert dr.classify_tags({"shop": "chemist"}) == "Pharmacy"
    assert dr.classify_tags({"office": "government"}) == "Office"
    assert dr.classify_tags({"shop": "hardware"}) == "Other retail"
    assert dr.classify_tags({"natural": "tree"}) is None


def test_query_contains_all_keys():
    q = dr.build_overpass_query(LAT, LON, 800)
    for frag in ["around:800", '"shop"', '"office"', "cafe", "university", "bus_stop", "out center tags"]:
        assert frag in q


def test_cleaning(sample_df):
    assert not sample_df["name"].str.contains("No coords|Far away").any()   # invalid coords removed
    assert (sample_df["name"] == "Cafe A").sum() == 1                        # duplicate removed
    assert "Unnamed café" in sample_df["name"].tolist()                       # missing name filled
    assert sample_df["distance_m"].is_monotonic_increasing
    assert clean_places(pd.DataFrame(), LAT, LON, 1000).empty                  # empty input safe


def test_scoring_helpers():
    assert saturate(0, 10) == 0 and 99 < saturate(1000, 10) <= 100
    w = normalise_weights({"a": 1, "b": 3})
    assert abs(sum(w.values()) - 100) < 1e-9 and w["b"] == 75
    assert normalise_weights({"a": 0, "b": 0}) == {"a": 50, "b": 50}
    # absence of competitors is capped and never treated as perfect
    assert competition_score(0, 0)[0] == 40
    assert competition_score(0, 20)[0] == 80
    assert competition_score(2, 20)[0] > competition_score(20, 20)[0]


def test_full_analysis(sample_df):
    meta = {"status": config.DATA_STATUS_REAL}
    r = run_analysis("F-7 (Jinnah Super)", LAT, LON, 1000, "Café", sample_df, meta)
    assert r.competition["n_competitors"] == 2
    assert 0 <= r.score["total"] <= 100
    assert set(r.score["factors"]) == set(config.DEFAULT_WEIGHTS)
    assert abs(sum(f["contribution"] for f in r.score["factors"].values()) - r.score["total"]) < 0.11
    assert r.score["confidence"] == "Low"   # tiny dataset -> low confidence
    # weights change the score
    r2 = run_analysis("F-7 (Jinnah Super)", LAT, LON, 1000, "Café", sample_df, meta,
                      weights={"customer_generators": 0, "competition_gap": 100, "accessibility": 0,
                               "institutions": 0, "other_indicators": 0})
    assert r2.score["total"] != r.score["total"]


def test_clark_evans():
    import numpy as np
    pts = pd.DataFrame({"lat": LAT + np.linspace(0, 0.0005, 6), "lon": [LON] * 6})
    assert clark_evans_ratio(pts, 3.14e6) < 0.8      # tightly packed -> clustered
    assert clark_evans_ratio(pts.head(2), 3.14e6) is None


def test_api_failure_falls_back_to_demo(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(config, "SNAPSHOT_DIR", tmp_path / "snap")

    def boom(*a, **k):
        raise requests.ConnectionError("offline")
    monkeypatch.setattr(dr.requests, "post", boom)
    monkeypatch.setattr(dr.time, "sleep", lambda s: None)
    df, meta = dr.get_places(LAT, LON, 1000, "F-7 (Jinnah Super)", mode="live")
    assert meta["status"] == config.DATA_STATUS_DEMO
    assert "fallback_reason" in meta
    assert (df["data_status"] == config.DATA_STATUS_DEMO).all()
    assert df["name"].str.startswith("Demo").all()


def test_live_success_and_cache(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "CACHE_DIR", tmp_path)
    calls = {"n": 0}

    class Resp:
        status_code = 200
        def raise_for_status(self): pass
        def json(self): return {"elements": SAMPLE_ELEMENTS}

    def fake_post(*a, **k):
        calls["n"] += 1
        return Resp()
    monkeypatch.setattr(dr.requests, "post", fake_post)
    df, meta = dr.get_places(LAT, LON, 1000, "F-7", mode="live")
    assert meta["status"] == config.DATA_STATUS_REAL and meta["source"] == "OpenStreetMap (live)"
    df2, meta2 = dr.get_places(LAT, LON, 1000, "F-7", mode="live")
    assert calls["n"] == 1 and meta2["source"] == "OpenStreetMap (cached)"
    assert len(df) == len(df2)


def test_mirror_rotation(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "CACHE_DIR", tmp_path)
    seen = []

    class Resp:
        def __init__(self, code): self.status_code = code
        def raise_for_status(self):
            if self.status_code >= 400: raise requests.HTTPError(str(self.status_code))
        def json(self): return {"elements": SAMPLE_ELEMENTS}

    def fake_post(url, **k):
        seen.append(url)
        return Resp(429 if len(seen) == 1 else 200)
    monkeypatch.setattr(dr.requests, "post", fake_post)
    payload = dr.fetch_overpass(LAT, LON, 1000)
    assert len(seen) == 2 and payload["endpoint"] == config.OVERPASS_ENDPOINTS[1]


def test_geocode_offline(monkeypatch):
    def boom(*a, **k):
        raise requests.ConnectionError()
    monkeypatch.setattr(dr.requests, "get", boom)
    hits = dr.geocode("saddar")
    assert hits and hits[0]["name"].startswith("Saddar")
    assert dr.geocode("") == []


def _demo_results(cat):
    out = []
    for n, a in config.AREAS.items():
        df, m = dr.get_places(a["lat"], a["lon"], 1000, n, mode="demo")
        out.append(run_analysis(n, a["lat"], a["lon"], 1000, cat, df, m))
    return out


def test_advisor_intents_and_answers():
    assert detect_category("best place for a gym", "Café") == "Fitness centre"
    assert detect_area("cafe in f-7 please", None) == "F-7 (Jinnah Super)"
    assert detect_intent("Which area has fewer competing clothing stores?") == "fewer"
    assert detect_intent("What promotional strategy should I use?") == "promotion"
    for q in ["Where should I open a café?", "Which area has fewer competing clothing stores?",
              "What customers should I target?", "How should I position my business in Saddar?",
              "What promotional strategy should I use?", "pricing for pharmacy in G-9"]:
        a = answer_question(q, _demo_results, "Café", "F-7 (Jinnah Super)")
        assert len(a["answer"]) > 80 and "simulated" in a["answer"].lower()


def test_advisor_without_key_uses_rules(monkeypatch):
    for k in ["ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY"]:
        monkeypatch.delenv(k, raising=False)
    a = advise("Where should I open a café?", _demo_results, "Café")
    assert a["engine"].startswith("Rule-based")


def test_advisor_llm_failure_falls_back(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    def boom(*a, **k):
        raise requests.ConnectionError("down")
    import src.ai_advisor as adv
    monkeypatch.setattr(adv.requests, "post", boom)
    a = advise("Where should I open a café?", _demo_results, "Café")
    assert "AI call failed" in a["engine"] and "Top areas" in a["answer"]


def test_report_sections_and_pdf():
    results = _demo_results("Pharmacy")[:3]
    rep = build_report(results[0], results)
    assert len(rep["sections"]) == 7
    pdf = generate_pdf(results, "Pharmacy", prepared_for="Test")
    assert pdf[:4] == b"%PDF" and len(pdf) > 10_000


def test_recent_failure_skips_network(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(config, "SNAPSHOT_DIR", tmp_path / "snap")
    calls = {"n": 0}

    def boom(*a, **k):
        calls["n"] += 1
        raise requests.ConnectionError("offline")
    monkeypatch.setattr(dr.requests, "post", boom)
    monkeypatch.setattr(dr.time, "sleep", lambda s: None)
    dr.get_places(LAT, LON, 1000, "F-7", mode="live")
    first = calls["n"]
    dr.get_places(LAT, LON, 1000, "F-7", mode="live")
    assert first == len(config.OVERPASS_ENDPOINTS) and calls["n"] == first   # no second network attempt


def test_snapshot_used_when_api_down(monkeypatch, tmp_path):
    import json
    snap = tmp_path / "snap"
    snap.mkdir()
    monkeypatch.setattr(config, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(config, "SNAPSHOT_DIR", snap)
    dr._cache_path(LAT, LON, 1000, snap).write_text(json.dumps(
        {"retrieved_at": "2026-11-01T10:00:00+00:00", "endpoint": "x", "elements": SAMPLE_ELEMENTS}))
    monkeypatch.setattr(dr.requests, "post", lambda *a, **k: (_ for _ in ()).throw(requests.Timeout()))
    monkeypatch.setattr(dr.time, "sleep", lambda s: None)
    df, meta = dr.get_places(LAT, LON, 1000, "F-7", mode="live")
    assert meta["status"] == config.DATA_STATUS_REAL and "snapshot" in meta["source"]
    assert meta["retrieved_at"].startswith("2026-11-01")


def test_simple_language():
    from src import simple
    assert simple.verdict(85)["label"] == "Great spot"
    assert simple.verdict(60)["label"] == "Good spot"
    assert simple.verdict(45)["label"] == "Think twice"
    assert simple.verdict(5)["label"] == "Not recommended"
    assert simple.noun("Fitness centre", 1) == "gym" and simple.noun("Pharmacy") == "pharmacies"
    results = _demo_results("Café")
    for r in results:
        rs = simple.reasons(r)
        assert len(rs) == 3 and all(k in ("good", "bad", "info") for k, _ in rs)
        assert all("score" not in t.lower() and "index" not in t.lower() for _, t in rs)  # no jargon
    assert simple.headline(results, "Café").startswith("The best area for a café is")
