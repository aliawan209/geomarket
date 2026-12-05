"""
AI Marketing Advisor.

Two engines:
1. Rule-based engine (always available, no API key). It reads the computed
   analytics (competitors, customer generators, scores) and applies
   marketing frameworks (STP, differentiation, 7Ps) to them. Every claim it
   makes is traceable to a number in the app.
2. Optional LLM engine. If an API key is configured (Anthropic, OpenAI or
   Google Gemini), the same analytics are sent to the model as context and
   it is instructed to use ONLY that data. If the call fails, the app falls
   back to the rule-based engine and says so.
"""
from __future__ import annotations

import json
import re
from typing import Callable

import requests

from . import config
from .analysis import AreaResult

ENGINE_RULES = "Rule-based analytics engine (no AI API key needed)"

# --------------------------------------------------------------------------
# Segment knowledge base
# --------------------------------------------------------------------------
SEGMENT_EVIDENCE = {
    "University students":            {"University": 3.0, "School": 0.3, "Bookshop": 0.3},
    "Office professionals":           {"Office": 1.0, "Bank": 0.8},
    "Shoppers & families":            {"Shopping centre": 3.0, "Other retail": 0.08, "Park": 1.0, "Clothing store": 0.1},
    "Local residents (daily needs)":  {"Place of worship": 1.0, "School": 1.0, "Park": 0.8, "Grocery store": 0.3},
    "Patients & caregivers":          {"Hospital/Clinic": 1.2},
    "Visitors & travellers":          {"Hotel": 2.0, "Transit stop": 0.3, "Fuel station": 0.5},
}

CATEGORY_SEGMENT_FIT = {
    "Café":           {"University students": 1.5, "Office professionals": 1.5, "Shoppers & families": 1.0, "Visitors & travellers": 1.0},
    "Restaurant":     {"Office professionals": 1.3, "Shoppers & families": 1.5, "Visitors & travellers": 1.2, "University students": 1.0},
    "Clothing store": {"Shoppers & families": 1.6, "University students": 1.2, "Office professionals": 0.8},
    "Grocery store":  {"Local residents (daily needs)": 2.0, "Office professionals": 0.6},
    "Beauty salon":   {"Shoppers & families": 1.2, "Office professionals": 1.2, "University students": 1.0, "Local residents (daily needs)": 1.0},
    "Pharmacy":       {"Patients & caregivers": 2.0, "Local residents (daily needs)": 1.5},
    "Fitness centre": {"Office professionals": 1.5, "University students": 1.3, "Local residents (daily needs)": 1.0},
    "Bookshop":       {"University students": 2.0, "Local residents (daily needs)": 0.8, "Shoppers & families": 0.6},
}

SEGMENT_PROFILES = {
    "University students": ("price-sensitive, social, digitally active; value Wi-Fi, study space, deals",
                            "student discounts, combo deals, Instagram/TikTok content, campus society partnerships"),
    "Office professionals": ("time-poor, convenience-focused; peak demand at breakfast, lunch and after work",
                             "fast service, pre-ordering, corporate packages, lunch-hour offers, LinkedIn/WhatsApp groups"),
    "Shoppers & families": ("browse-and-buy visitors; weekends and evenings; group decisions",
                            "family deals, weekend events, eye-catching storefront, Facebook/Instagram reels"),
    "Local residents (daily needs)": ("repeat purchases, loyalty-driven; value proximity and trust",
                                      "loyalty cards, home delivery via WhatsApp, community presence, reliable stock"),
    "Patients & caregivers": ("need-driven, urgent purchases; value availability and trust",
                              "extended/24-hour opening, home delivery, qualified staff, clear signage"),
    "Visitors & travellers": ("one-time or occasional visitors; rely on maps and reviews",
                              "Google Business Profile, strong review ratings, visible signage, easy parking"),
}

MARKETING_MIX = {
    "Café": {"Product": "Signature drinks plus a focused food menu; Wi-Fi and seating suited to the main segment.",
             "Price": "Benchmark the nearest cafés' menus; offer an entry-price item plus premium signatures.",
             "Place": "Ground-floor frontage on a walking route; delivery via food apps for wider reach.",
             "Promotion": "Instagram/TikTok launch content, opening-week offers, loyalty stamp card.",
             "People/Process": "Fast, consistent service; train baristas on 2-3 hero drinks.",
             "Physical evidence": "Distinctive interior that is photographable - it becomes free marketing."},
    "Restaurant": {"Product": "Clear cuisine focus; a few signature dishes rather than a huge menu.",
                   "Price": "Price relative to nearby competitors; lunch deals for weekday traffic.",
                   "Place": "Visible location with parking; list on food-delivery platforms from day one.",
                   "Promotion": "Food-blogger tastings, Ramadan/Eid deals, Google reviews campaign.",
                   "People/Process": "Kitchen consistency and hygiene standards; quick table turnover at peaks.",
                   "Physical evidence": "Clean, well-lit dining area; visible hygiene practices build trust."},
    "Clothing store": {"Product": "Defined style niche (e.g. modern eastern, modest fashion, kids) to stand apart.",
                       "Price": "Tiered ranges; seasonal sales aligned with Eid and wedding season.",
                       "Place": "Near malls or clothing clusters - shoppers compare; pair with online store.",
                       "Promotion": "Instagram catalogue, influencer try-ons, WhatsApp Business broadcast lists.",
                       "People/Process": "Helpful styling advice; easy exchange policy.",
                       "Physical evidence": "Attractive window displays and fitting rooms."},
    "Grocery store": {"Product": "Daily essentials with reliable stock; fresh produce if supply allows.",
                      "Price": "Competitive on staples; margins on convenience and specialty items.",
                      "Place": "Within walking distance of homes; parking for car-based shoppers.",
                      "Promotion": "WhatsApp ordering and home delivery, loyalty discounts, neighbourhood flyers.",
                      "People/Process": "Quick checkout; accurate delivery.",
                      "Physical evidence": "Clean aisles, clear price labels."},
    "Beauty salon": {"Product": "Core services plus one specialty (bridal, skincare, men's grooming).",
                     "Price": "Packages and memberships; transparent price list.",
                     "Place": "Accessible, safe and private location; parking matters.",
                     "Promotion": "Before/after content on Instagram, referral discounts, bridal packages.",
                     "People/Process": "Qualified staff, appointment booking via WhatsApp.",
                     "Physical evidence": "Hygiene, ambience and visible certifications."},
    "Pharmacy": {"Product": "Wide prescription range, OTC, personal care; reliable availability.",
                 "Price": "Follow regulated prices; compete on service and availability.",
                 "Place": "Near hospitals/clinics and residential streets; long opening hours.",
                 "Promotion": "Home delivery, partnerships with nearby clinics, Google Maps listing.",
                 "People/Process": "Qualified pharmacist on duty; fast dispensing.",
                 "Physical evidence": "Clean, organised, clearly signed store."},
    "Fitness centre": {"Product": "Clear format (strength gym, ladies-only, classes) with modern equipment.",
                       "Price": "Monthly/annual memberships, student and corporate rates, free trial.",
                       "Place": "Near offices/universities; parking and safe access in evenings.",
                       "Promotion": "Transformation stories, corporate wellness tie-ups, launch challenges.",
                       "People/Process": "Certified trainers; induction programme for beginners.",
                       "Physical evidence": "Clean changing rooms, good ventilation, visible equipment."},
    "Bookshop": {"Product": "Course books, stationery, plus a curated general section; pre-order service.",
                 "Price": "Student discounts; competitive on textbooks, margin on stationery/gifts.",
                 "Place": "Near universities/schools; consider a café corner (complementary).",
                 "Promotion": "Back-to-school campaigns, book clubs, school/university partnerships.",
                 "People/Process": "Knowledgeable staff; quick ordering of unavailable titles.",
                 "Physical evidence": "Inviting browsing space and reading area."},
}


# --------------------------------------------------------------------------
# Rule-based helpers
# --------------------------------------------------------------------------
def rank_segments(result: AreaResult, top: int = 3) -> list[tuple[str, float, str]]:
    counts = result.places["category"].value_counts().to_dict()
    fit = CATEGORY_SEGMENT_FIT.get(result.category, {})
    ranked = []
    for seg, weights in SEGMENT_EVIDENCE.items():
        evidence = sum(w * counts.get(cat, 0) for cat, w in weights.items())
        score = evidence * fit.get(seg, 0.5)
        drivers = ", ".join(f"{counts.get(c, 0)} {c.lower()}" for c in weights if counts.get(c, 0))
        ranked.append((seg, round(score, 1), drivers or "no mapped evidence"))
    ranked.sort(key=lambda x: x[1], reverse=True)
    return [r for r in ranked if r[1] > 0][:top] or ranked[:1]


def competition_level(result: AreaResult) -> str:
    c = result.competition
    if c["n_competitors"] == 0:
        return "none mapped"
    r = c["supply_ratio"]
    if r is None or r > 0.8:
        return "high"
    if r > 0.35:
        return "moderate"
    return "low"


def positioning_strategy(result: AreaResult, segments) -> tuple[str, str]:
    level = competition_level(result)
    seg = segments[0][0] if segments else "local customers"
    cat = result.category.lower()
    if level == "high":
        return ("Niche differentiation",
                f"Competition is dense, so avoid a generic {cat}. Position as the specialist choice for "
                f"{seg.lower()} - e.g. a distinctive offer, superior service or a clear price-value promise.")
    if level == "moderate":
        return ("Focused differentiation",
                f"Some competitors exist. Win by serving {seg.lower()} better than incumbents: identify what "
                f"nearby competitors do poorly (check their reviews) and make that your strength.")
    if level == "low":
        return ("Early-mover convenience",
                f"Few competitors relative to customer-generating places. A well-run, accessible {cat} "
                f"focused on {seg.lower()} could capture demand - but confirm demand with field visits first.")
    return ("Validate before positioning",
            f"No {cat}s are mapped here. This could be an untapped gap, unmapped businesses, or simply no "
            f"demand. Run a footfall count and talk to locals before committing.")


def build_report(result: AreaResult, peers: list[AreaResult] | None = None) -> dict:
    """Seven-section marketing report built only from computed analytics."""
    c, s, cat = result.competition, result.score, result.category
    segments = rank_segments(result)
    pos_name, pos_text = positioning_strategy(result, segments)
    demo_note = (" **Note: this analysis uses simulated demonstration data, so the findings are "
                 "illustrative only.**" if result.is_demo else "")

    # 1. Market overview
    top_types = (result.places[result.places["category"] != "Other retail"]["category"]
                 .value_counts().head(4))
    overview = [
        f"Within {result.radius_m} m of **{result.name}** ({result.city}), {len(result.places)} places are mapped."
        + demo_note,
        "Most common mapped place types: " + ", ".join(f"{k} ({v})" for k, v in top_types.items()) + "."
        if len(top_types) else "Very few places are mapped here.",
        f"Opportunity score for a **{cat.lower()}**: **{s['total']}/100** ({s['band']}); "
        f"data confidence: {s['confidence']}.",
    ]
    if peers:
        ranked = sorted(peers, key=lambda r: r.score["total"], reverse=True)
        pos = next((i for i, r in enumerate(ranked, 1) if r.name == result.name), None)
        if pos:
            overview.append(f"It ranks **#{pos} of {len(ranked)}** analysed areas for this category "
                            f"(top: {ranked[0].name}, {ranked[0].score['total']}).")

    # 2. Competitor analysis
    comp_lines = [f"**{c['n_competitors']}** mapped competing {cat.lower()}(s) "
                  f"({c['density_per_km2']} per km²); competition level: **{competition_level(result)}**."]
    if c["nearest_competitor_m"] is not None:
        comp_lines.append(f"Nearest competitor to the area centre: {c['nearest_competitor_m']:.0f} m; "
                          f"{c['within_300m']} within 300 m.")
    if c["avg_nn_m"] is not None:
        comp_lines.append(f"Average spacing between competitors: {c['avg_nn_m']:.0f} m - pattern: {c['pattern']}.")
    if c["brands"]:
        comp_lines.append("Branded/chain presence: " + ", ".join(f"{b} ({n})" for b, n in c["brands"].items()) + ".")
    named = c["competitors"][c["competitors"]["has_name"]].head(5)["name"].tolist() if c["n_competitors"] else []
    if named:
        comp_lines.append("Closest named competitors to study: " + ", ".join(named) + ".")
    comp_lines.append(f"Complementary businesses nearby: "
                      + (", ".join(f"{k} ({v})" for k, v in c["complementary"].items()) or "none mapped") + ".")
    if c["gap_cells"]:
        comp_lines.append(f"{c['gap_cells']} of {c['grid_cells']} grid cells have customer-generating places but "
                          f"no competitor within 300 m - **potential** micro-gaps (see Gap map).")
    gaps = result.landscape[result.landscape["Signal"].str.startswith("Possible gap")]["Category"].tolist()
    if gaps:
        comp_lines.append("Other categories that look under-supplied here: " + ", ".join(gaps) + ".")

    # 3. Target segments
    seg_lines = []
    for seg, score, drivers in segments:
        needs, tactics = SEGMENT_PROFILES[seg]
        seg_lines.append(f"**{seg}** (evidence score {score}; based on {drivers}). Needs: {needs}.")

    # 4. STP
    primary = segments[0][0] if segments else "local residents"
    secondary = segments[1][0] if len(segments) > 1 else None
    stp = [
        f"**Segmentation:** customers near {result.name} grouped by the place types that bring them "
        f"to the area (students, professionals, shoppers, residents, patients, visitors).",
        f"**Targeting:** primary - {primary}" + (f"; secondary - {secondary}" if secondary else "") + ".",
        f"**Positioning ({pos_name}):** {pos_text}",
        f"**Example positioning statement:** For {primary.lower()} around {result.name}, our {cat.lower()} "
        f"is the most convenient and dependable choice because it is designed around their routine.",
    ]

    # 5. Differentiation
    diff = []
    lvl = competition_level(result)
    if lvl in ("high", "moderate"):
        diff.append("Read Google reviews of the closest competitors; turn their most common complaints into your promise.")
    diff.append(f"Tailor the offer to {primary.lower()}: {SEGMENT_PROFILES[primary][1]}." if primary in SEGMENT_PROFILES else "")
    if c["complementary"] and max(c["complementary"].values()) > 0:
        best = max(c["complementary"], key=c["complementary"].get)
        diff.append(f"Partner with nearby {best.lower()}s (cross-promotions, shared offers).")
    if s["factors"]["accessibility"]["score"] < 40:
        diff.append("Mapped access points are limited - make parking/directions and delivery part of your offer.")
    diff = [d for d in diff if d]

    # 6. Marketing mix
    mix = [f"**{k}:** {v}" for k, v in MARKETING_MIX.get(cat, {}).items()]

    # 7. Risks and limitations
    risks = [
        "The opportunity score is an illustrative index, not a validated forecast of sales or profit.",
        "OpenStreetMap coverage in Pakistan is incomplete; some competitors and institutions are likely missing.",
        "Absence of mapped competitors does NOT prove customer demand.",
        "Rent, footfall, household income, visibility and licensing (CDA/RDA/cantonment rules) are not included - check them before investing.",
        f"Data confidence: {s['confidence']} - {s['confidence_note']}",
    ]
    if result.is_demo:
        risks.insert(0, "This report uses SIMULATED demonstration data, not real businesses.")

    return {
        "engine": ENGINE_RULES,
        "sections": {
            "1. Market overview": overview,
            "2. Competitor analysis": comp_lines,
            "3. Potential target segments": seg_lines,
            "4. Segmentation, Targeting & Positioning (STP)": stp,
            "5. Differentiation strategy": diff,
            "6. Marketing mix recommendations (7Ps)": mix,
            "7. Risks and limitations": risks,
        },
    }


def report_to_markdown(report: dict, title: str = "") -> str:
    out = [f"## {title}"] if title else []
    out.append(f"_Engine: {report['engine']}_")
    for sec, lines in report["sections"].items():
        out.append(f"\n### {sec}")
        out.extend(f"- {line}" for line in lines)
    return "\n".join(out)


# --------------------------------------------------------------------------
# Question answering (rule-based)
# --------------------------------------------------------------------------
_CATEGORY_KEYWORDS = {
    "Café": ["cafe", "café", "coffee", "tea"], "Restaurant": ["restaurant", "food", "eatery", "dhaba", "fast food"],
    "Clothing store": ["clothing", "clothes", "boutique", "fashion", "apparel"],
    "Grocery store": ["grocery", "supermarket", "mart", "kiryana", "convenience"],
    "Beauty salon": ["salon", "beauty", "parlour", "parlor", "barber", "hair"],
    "Pharmacy": ["pharmacy", "chemist", "medical store", "medicine"],
    "Fitness centre": ["gym", "fitness"], "Bookshop": ["book", "stationery"],
}


def detect_category(question: str, default: str) -> str:
    q = question.lower()
    for cat, words in _CATEGORY_KEYWORDS.items():
        if any(w in q for w in words):
            return cat
    return default


def detect_area(question: str, default: str | None) -> str | None:
    q = question.lower().replace(" ", "")
    for name in config.AREAS:
        short = name.split(" (")[0].lower().replace(" ", "")
        if short in q:
            return name
    return default


def detect_intent(question: str) -> str:
    q = question.lower()
    rules = [
        ("fewer", ["fewer", "less compet", "least compet", "low compet", "lowest compet", "gap"]),
        ("where", ["where", "best area", "which area", "which location", "best location", "open a", "open my"]),
        ("target", ["target", "customer", "segment", "audience", "who should"]),
        ("position", ["position", "differentiat", "stand out", "brand", "unique", "stp"]),
        ("promotion", ["promot", "advertis", "marketing strategy", "social media", "campaign", "launch"]),
        ("price", ["price", "pricing", "charge"]),
        ("report", ["report", "full analysis", "everything"]),
    ]
    for intent, words in rules:
        if any(w in q for w in words):
            return intent
    return "report"


def answer_question(question: str, results_for: Callable[[str], list[AreaResult]],
                    default_category: str, focus_area: str | None = None) -> dict:
    """Answer a free-text question using computed analytics only."""
    cat = detect_category(question, default_category)
    intent = detect_intent(question)
    results = results_for(cat)
    area = detect_area(question, focus_area)
    by_name = {r.name: r for r in results}
    focus = by_name.get(area) if area else None
    demo = any(r.is_demo for r in results)
    lines: list[str] = []

    if intent in ("where", "fewer") or (focus is None and intent not in ("report",)):
        if intent == "fewer":
            ranked = sorted(results, key=lambda r: (r.competition["n_competitors"], -r.score["total"]))
            lines.append(f"**Areas with the fewest mapped competing {cat.lower()}s** (within each area's radius):")
            for i, r in enumerate(ranked[:5], 1):
                c = r.competition
                lines.append(f"{i}. **{r.name}** - {c['n_competitors']} competitors, demand proxy "
                             f"{c['demand_proxy']}, score {r.score['total']}/100")
            lines.append("\nFewer competitors is only attractive if customers are present - compare the demand "
                         "proxy column. A low count with a low demand proxy may simply mean low demand.")
        else:
            ranked = sorted(results, key=lambda r: r.score["total"], reverse=True)
            lines.append(f"**Top areas for a {cat.lower()}** by opportunity score:")
            for i, r in enumerate(ranked[:5], 1):
                f = r.score["factors"]
                best = max(f.values(), key=lambda x: x["contribution"])["label"]
                lines.append(f"{i}. **{r.name}** ({r.city}) - {r.score['total']}/100; "
                             f"{r.competition['n_competitors']} competitors; strongest factor: {best}")
            top = ranked[0]
            segs = rank_segments(top)
            lines.append(f"\n**Suggested shortlist:** visit {', '.join(r.name for r in ranked[:3])}. In "
                         f"{top.name} the strongest customer segment signal is **{segs[0][0].lower()}**.")
        if intent not in ("where", "fewer") and focus is None:
            lines.append("\n_Tip: name an area (e.g. 'F-7') for a specific answer._")
    if focus is not None or intent == "report":
        focus = focus or max(results, key=lambda r: r.score["total"])
        segs = rank_segments(focus)
        if intent == "target":
            lines.append(f"**Target customers for a {cat.lower()} in {focus.name}:**")
            for seg, sc, drivers in segs:
                needs, tactics = SEGMENT_PROFILES[seg]
                lines.append(f"- **{seg}** - evidence: {drivers}. Needs: {needs}. Reach them with: {tactics}.")
        elif intent == "position":
            name, text = positioning_strategy(focus, segs)
            lines.append(f"**Positioning for a {cat.lower()} in {focus.name}: {name}**\n\n{text}")
            rep = build_report(focus, results)
            lines.append("\n**Differentiation ideas:**")
            lines.extend(f"- {d}" for d in rep["sections"]["5. Differentiation strategy"])
        elif intent == "promotion":
            mix = MARKETING_MIX.get(cat, {})
            lines.append(f"**Promotion strategy for a {cat.lower()} in {focus.name}:**")
            lines.append(f"- Core: {mix.get('Promotion', '')}")
            for seg, _, _ in segs[:2]:
                lines.append(f"- For {seg.lower()}: {SEGMENT_PROFILES[seg][1]}.")
            lines.append("- Claim and optimise your Google Business Profile - many customers find local businesses via Maps.")
            lines.append("- Measure: track walk-ins, promo-code redemptions and follower growth weekly; drop what doesn't work.")
        elif intent == "price":
            near = focus.competition["competitors"].head(5)
            lines.append(f"**Pricing approach for a {cat.lower()} in {focus.name}:** {MARKETING_MIX.get(cat, {}).get('Price', '')}")
            if not near.empty:
                lines.append("Benchmark these nearest competitors first: " + ", ".join(near["name"].tolist()) + ".")
            lines.append("_The app has no price or income data, so it cannot recommend specific price levels._")
        else:
            rep = build_report(focus, results)
            lines.append(report_to_markdown(rep, f"{cat} in {focus.name}"))
    if demo:
        lines.append("\n> ⚠️ Some or all areas use **simulated demonstration data** - findings are illustrative only.")
    return {"answer": "\n".join(lines), "engine": ENGINE_RULES, "category": cat,
            "area": focus.name if focus else None, "intent": intent}


# --------------------------------------------------------------------------
# Optional LLM engine
# --------------------------------------------------------------------------
def llm_provider() -> str | None:
    if config.get_secret("ANTHROPIC_API_KEY"):
        return "anthropic"
    if config.get_secret("OPENAI_API_KEY"):
        return "openai"
    if config.get_secret("GEMINI_API_KEY"):
        return "gemini"
    return None


SYSTEM_PROMPT = (
    "You are GeoMarket AI, a marketing-strategy advisor for small businesses in Islamabad and "
    "Rawalpindi, Pakistan. Answer ONLY from the JSON analytics provided. Do not invent population, "
    "income, rent, sales or demand figures. Say clearly when data is missing. Remind the user that the "
    "opportunity score is illustrative, OpenStreetMap coverage is incomplete, and absence of competitors "
    "does not prove demand. If data_status says simulated/demo, state that findings are illustrative. "
    "Use clear headings and concise bullet points, and apply marketing frameworks (STP, 7Ps) where useful."
)


def build_llm_context(results: list[AreaResult], focus: AreaResult | None) -> str:
    areas = []
    for r in results:
        c = r.competition
        areas.append({
            "area": r.name, "city": r.city, "radius_m": r.radius_m, "data_status": r.meta.get("status"),
            "opportunity_score": r.score["total"], "band": r.score["band"],
            "factor_scores": {f["label"]: round(f["score"], 1) for f in r.score["factors"].values()},
            "competitors": c["n_competitors"], "competitors_per_km2": c["density_per_km2"],
            "demand_proxy": c["demand_proxy"], "pattern": c["pattern"],
            "generators": c["generator_counts"], "institutions": c["institution_counts"],
            "complementary": c["complementary"],
            "top_segments": [s[0] for s in rank_segments(r)],
        })
    ctx = {"business_category": results[0].category if results else None, "areas": areas}
    if focus:
        ctx["focus_area"] = focus.name
        ctx["focus_competitor_names"] = focus.competition["competitors"].head(8)["name"].tolist()
    return json.dumps(ctx, ensure_ascii=False)


def ask_llm(question: str, context_json: str, timeout: int = 60) -> str:
    provider = llm_provider()
    if provider is None:
        raise RuntimeError("No LLM API key configured")
    user = f"ANALYTICS DATA (JSON):\n{context_json}\n\nUSER QUESTION:\n{question}"
    if provider == "anthropic":
        r = requests.post("https://api.anthropic.com/v1/messages", timeout=timeout, headers={
            "x-api-key": config.get_secret("ANTHROPIC_API_KEY"), "anthropic-version": "2023-06-01",
            "content-type": "application/json"}, json={
            "model": config.get_secret("ANTHROPIC_MODEL", "claude-haiku-5-5"), "max_tokens": 1500,
            "system": SYSTEM_PROMPT, "messages": [{"role": "user", "content": user}]})
        r.raise_for_status()
        return "".join(b.get("text", "") for b in r.json().get("content", []))
    if provider == "openai":
        r = requests.post("https://api.openai.com/v1/chat/completions", timeout=timeout, headers={
            "Authorization": f"Bearer {config.get_secret('OPENAI_API_KEY')}"}, json={
            "model": config.get_secret("OPENAI_MODEL", "gpt-4o-mini"),
            "messages": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}]})
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]
    model = config.get_secret("GEMINI_MODEL", "gemini-2.5-flash")
    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                      params={"key": config.get_secret("GEMINI_API_KEY")}, timeout=timeout, json={
                          "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
                          "contents": [{"role": "user", "parts": [{"text": user}]}]})
    r.raise_for_status()
    return r.json()["candidates"][0]["content"]["parts"][0]["text"]


def advise(question: str, results_for: Callable[[str], list[AreaResult]], default_category: str,
           focus_area: str | None = None, use_llm: bool = True) -> dict:
    """Try the LLM (if configured), otherwise/if it fails use the rule engine."""
    rule = answer_question(question, results_for, default_category, focus_area)
    provider = llm_provider()
    if not (use_llm and provider):
        return rule
    try:
        results = results_for(rule["category"])
        focus = next((r for r in results if r.name == rule["area"]), None)
        text = ask_llm(question, build_llm_context(results, focus))
        return {**rule, "answer": text, "engine": f"LLM ({provider}) grounded in app analytics"}
    except Exception as exc:
        msg = re.sub(r"key=[^&\s]+", "key=***", str(exc))[:160]
        rule["engine"] = f"{ENGINE_RULES} - AI call failed ({type(exc).__name__}: {msg})"
        return rule
