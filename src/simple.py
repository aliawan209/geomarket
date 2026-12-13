"""
Plain-language helpers for the simple "Find a Location" screen.

Turns the technical analysis (scores, indices, ratios) into short sentences
and verdicts that anyone can understand.
"""
from __future__ import annotations

from .analysis import AreaResult

BUSINESS_ICONS = {
    "Café": "☕", "Restaurant": "🍽️", "Clothing store": "👗", "Grocery store": "🛒",
    "Beauty salon": "💇", "Pharmacy": "💊", "Fitness centre": "🏋️", "Bookshop": "📚",
}

# How each business type is written inside a sentence (singular, plural)
NOUNS = {
    "Café": ("café", "cafés"), "Restaurant": ("restaurant", "restaurants"),
    "Clothing store": ("clothing shop", "clothing shops"), "Grocery store": ("grocery shop", "grocery shops"),
    "Beauty salon": ("salon", "salons"), "Pharmacy": ("pharmacy", "pharmacies"),
    "Fitness centre": ("gym", "gyms"), "Bookshop": ("bookshop", "bookshops"),
}

# Place types shown to users as "places that bring customers"
CUSTOMER_PLACES = {
    "Office": ("office", "offices"), "University": ("university / college", "universities / colleges"),
    "Shopping centre": ("shopping mall", "shopping malls"), "Hospital/Clinic": ("hospital / clinic", "hospitals / clinics"),
    "School": ("school", "schools"), "Bank": ("bank", "banks"), "Hotel": ("hotel", "hotels"),
    "Park": ("park", "parks"), "Place of worship": ("mosque / place of worship", "mosques / places of worship"),
}

VERDICTS = [  # (minimum score, label, colour, one-line meaning)
    (70, "Great spot", "#16A34A", "Strong signs: customers nearby and room for a new business."),
    (55, "Good spot", "#0FA3B1", "Promising. Worth a visit to check it in person."),
    (40, "Think twice", "#F59E0B", "Mixed signs. Only consider it with a clear plan to stand out."),
    (0, "Not recommended", "#DC2626", "Weak signs from the data. Look at other areas first."),
]


def noun(category: str, n: int = 2) -> str:
    one, many = NOUNS.get(category, (category.lower(), category.lower() + "s"))
    return one if n == 1 else many


def verdict(score: float) -> dict:
    for minimum, label, color, meaning in VERDICTS:
        if score >= minimum:
            return {"label": label, "color": color, "meaning": meaning}
    return {"label": VERDICTS[-1][1], "color": VERDICTS[-1][2], "meaning": VERDICTS[-1][3]}


def _count(result: AreaResult, category: str) -> int:
    return int((result.places["category"] == category).sum())


def _join(parts: list[str]) -> str:
    if len(parts) <= 1:
        return "".join(parts)
    return ", ".join(parts[:-1]) + " and " + parts[-1]


def reasons(result: AreaResult) -> list[tuple[str, str]]:
    """Return [(kind, sentence)] where kind is 'good', 'bad' or 'info'."""
    cat = result.category
    out: list[tuple[str, str]] = []

    # 1. Competition
    n = result.competition["n_competitors"]
    if n == 0:
        out.append(("info", f"No other {noun(cat)} found nearby. That could be a gap, "
                            f"but first check that people here actually need one."))
    elif n <= 3:
        out.append(("good", f"Little competition: only {n} other {noun(cat, n)} nearby."))
    elif n <= 8:
        out.append(("info", f"Some competition: {n} other {noun(cat)} nearby."))
    else:
        out.append(("bad", f"Lots of competition: {n} other {noun(cat)} nearby."))

    # 2. Customers - the place types that matter most for this business
    from . import config
    relevant = set(config.GENERATOR_RELEVANCE.get(cat, {})) | set(config.INSTITUTION_RELEVANCE.get(cat, {}))
    found = []
    for key in sorted(relevant, key=lambda k: (-_count(result, k), k)):
        if key in CUSTOMER_PLACES and _count(result, key) > 0:
            c = _count(result, key)
            one, many = CUSTOMER_PLACES[key]
            found.append(f"{c} {one if c == 1 else many}")
    if result.score["factors"]["customer_generators"]["score"] >= 45 and found:
        out.append(("good", "Plenty of places that bring customers: " + _join(found[:3]) + "."))
    elif found:
        out.append(("info", "Some places that bring customers: " + _join(found[:3]) + "."))
    else:
        out.append(("bad", "Few places nearby that bring customers (offices, colleges, malls)."))

    # 3. Getting there
    stops, parking = _count(result, "Transit stop"), _count(result, "Parking")
    if stops + parking >= 6:
        out.append(("good", f"Easy to reach: {stops} bus stops and {parking} parking areas nearby."))
    elif stops + parking >= 2:
        out.append(("info", f"Reasonable access: {stops} bus stops and {parking} parking areas nearby."))
    else:
        out.append(("bad", "Harder to reach: few bus stops or parking areas found."))
    return out


def headline(results: list[AreaResult], category: str) -> str:
    best = max(results, key=lambda r: r.score["total"])
    return f"The best area for a {noun(category, 1)} is {best.name.split(' (')[0]}"


NEXT_STEPS = [
    "Visit your top 2-3 areas at different times (morning, lunch, evening, weekend).",
    "Count how many people walk past in 15 minutes. More people usually means more customers.",
    "Visit the nearest competitors: check their prices, how busy they are, and their Google reviews.",
    "Ask a property dealer about shop rent in each area. This app does not know rents.",
    "Talk to 5-10 people nearby and ask whether they would use your business.",
]
