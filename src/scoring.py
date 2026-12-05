"""
Location Opportunity Score (0-100) - an explainable, illustrative index.

IMPORTANT: this is a transparent rule-of-thumb index built from mapped
places. It is NOT a validated prediction of sales or success. It ignores
rent, footfall, incomes, visibility and many other real-world factors.

Each factor is scaled to 0-100 with a "saturation" curve
    score = 100 x (1 - e^(-x / k))
so that the first few nearby places matter most and extra places add less
(diminishing returns). The final score is the weighted average of factors.
"""
from __future__ import annotations

import math

import pandas as pd

from . import config
from .competitors import weighted_index


def saturate(x: float, k: float) -> float:
    if x <= 0 or k <= 0:
        return 0.0
    return 100.0 * (1.0 - math.exp(-x / k))


def normalise_weights(weights: dict[str, float]) -> dict[str, float]:
    total = sum(max(0.0, float(v)) for v in weights.values())
    if total == 0:
        return {k: 100 / len(weights) for k in weights}
    return {k: 100 * max(0.0, float(v)) / total for k, v in weights.items()}


def competition_score(n_comp: int, demand_proxy: float) -> tuple[float, str]:
    """High score = few competitors relative to customer-generating places."""
    if n_comp == 0:
        if demand_proxy >= 5:
            return 80.0, ("No mapped competitors despite nearby customer-generating places. "
                          "This may be a gap - or simply unmapped businesses. Verify on the ground.")
        return 40.0, ("No mapped competitors, but also few demand signals. Absence of "
                      "competitors here is NOT evidence of demand.")
    ratio = n_comp / max(demand_proxy, 1.0)
    score = 100.0 * math.exp(-ratio / 0.6)
    return score, (f"{n_comp} competitor(s) vs. a demand proxy of {demand_proxy:.1f} "
                   f"(ratio {ratio:.2f}). Lower ratios score higher.")


def data_confidence(n_records: int, is_demo: bool) -> tuple[str, str]:
    if is_demo:
        return "None (demo)", "Demonstration data - scores are illustrative only."
    if n_records >= 150:
        return "Medium", "Reasonable OSM coverage, but some businesses are likely unmapped."
    if n_records >= 50:
        return "Low-Medium", "Moderate OSM coverage. Treat results as indicative."
    return "Low", "Sparse OSM coverage. Many real businesses are probably missing."


def opportunity_score(df: pd.DataFrame, comp: dict, weights: dict | None = None,
                      is_demo: bool = False) -> dict:
    """Compute factor scores and the weighted total for one area/category."""
    category = comp["category"]
    w = normalise_weights(weights or config.DEFAULT_WEIGHTS)

    gen_idx = comp["generator_index"]
    inst_idx = comp["institution_index"]
    acc_idx, acc_counts = weighted_index(df, config.ACCESSIBILITY_TYPES)
    commercial = int(df["category"].isin(list(config.BUSINESS_CATEGORIES) + ["Other retail"]).sum())
    compl = sum(comp["complementary"].values())
    other_idx = commercial + 3 * compl
    comp_score, comp_note = competition_score(comp["n_competitors"], comp["demand_proxy"])

    factors = {
        "customer_generators": {
            "score": saturate(gen_idx, config.SATURATION["customer_generators"]),
            "input": f"Weighted index {gen_idx:.1f}",
            "detail": ", ".join(f"{k}: {v}" for k, v in comp["generator_counts"].items()) or "none",
            "explanation": f"Offices, malls, banks, hotels etc. weighted by relevance to a {category.lower()}.",
        },
        "competition_gap": {
            "score": comp_score, "input": f"{comp['n_competitors']} competitors",
            "detail": f"Supply ratio {comp['supply_ratio'] if comp['supply_ratio'] is not None else 'n/a'}",
            "explanation": comp_note,
        },
        "accessibility": {
            "score": saturate(acc_idx, config.SATURATION["accessibility"]),
            "input": f"Weighted index {acc_idx:.1f}",
            "detail": ", ".join(f"{k}: {v}" for k, v in acc_counts.items()),
            "explanation": "Mapped transit stops, parking and fuel stations as access proxies (road traffic not measured).",
        },
        "institutions": {
            "score": saturate(inst_idx, config.SATURATION["institutions"]),
            "input": f"Weighted index {inst_idx:.1f}",
            "detail": ", ".join(f"{k}: {v}" for k, v in comp["institution_counts"].items()) or "none",
            "explanation": f"Universities, schools, hospitals weighted by relevance to a {category.lower()}.",
        },
        "other_indicators": {
            "score": saturate(other_idx, config.SATURATION["other_indicators"]),
            "input": f"{commercial} commercial places, {compl} complementary",
            "detail": ", ".join(f"{k}: {v}" for k, v in comp["complementary"].items()),
            "explanation": "Overall commercial activity plus complementary businesses (counted 3x).",
        },
    }
    total = sum(w[k] * factors[k]["score"] for k in factors) / 100.0
    for k in factors:
        factors[k]["weight"] = w[k]
        factors[k]["contribution"] = w[k] * factors[k]["score"] / 100.0
        factors[k]["label"] = config.FACTOR_LABELS[k]

    conf, conf_note = data_confidence(len(df), is_demo)
    return {
        "total": round(total, 1),
        "band": score_band(total),
        "factors": factors,
        "weights": w,
        "confidence": conf,
        "confidence_note": conf_note,
    }


def score_band(total: float) -> str:
    if total >= 70:
        return "Strong indicators"
    if total >= 55:
        return "Promising - investigate"
    if total >= 40:
        return "Mixed indicators"
    return "Weak indicators"


def factor_table(score: dict) -> pd.DataFrame:
    return pd.DataFrame([{
        "Factor": f["label"], "Weight %": round(f["weight"], 1), "Score (0-100)": round(f["score"], 1),
        "Contribution": round(f["contribution"], 1), "Input": f["input"], "Detail": f["detail"],
    } for f in score["factors"].values()])
