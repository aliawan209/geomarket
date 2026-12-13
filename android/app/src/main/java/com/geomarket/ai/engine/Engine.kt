package com.geomarket.ai.engine

import kotlin.math.asin
import kotlin.math.cos
import kotlin.math.exp
import kotlin.math.max
import kotlin.math.roundToLong
import kotlin.math.sin
import kotlin.math.sqrt

/** One element as it comes from OpenStreetMap (already flattened). */
data class RawElement(val id: String, val lat: Double?, val lon: Double?, val tags: Map<String, String>)

/** A cleaned, classified place. */
data class Place(
    val id: String,
    val name: String,
    val hasName: Boolean,
    val category: String,
    val lat: Double,
    val lon: Double,
    val distanceM: Double,
    val tags: Map<String, String>,
) {
    val address: String
        get() = listOfNotNull(tags["addr:housenumber"], tags["addr:street"]).joinToString(" ")
    val openingHours: String get() = tags["opening_hours"] ?: ""
    val phone: String get() = tags["phone"] ?: tags["contact:phone"] ?: ""
}

data class Factor(
    val key: String,
    val label: String,
    val score: Double,
    val weight: Double,
    val contribution: Double,
    val evidence: String,
)

data class Verdict(val label: String, val colorHex: Long, val meaning: String)

enum class Kind { GOOD, BAD, INFO }

data class Reason(val kind: Kind, val text: String)

/** Full analysis of one area for one business type. */
class AreaResult(
    val area: Area,
    val category: String,
    val places: List<Place>,
    val radiusM: Int,
    val source: String,
    val retrievedAt: String,
) {
    private val counts: Map<String, Int> = places.groupingBy { it.category }.eachCount()
    fun count(cat: String): Int = counts[cat] ?: 0

    val competitors: List<Place> = places.filter { it.category == category }.sortedBy { it.distanceM }
    val nCompetitors: Int get() = competitors.size

    private val rawGenerator = Engine.weighted(counts, Config.GENERATOR_RELEVANCE[category].orEmpty())
    private val rawInstitution = Engine.weighted(counts, Config.INSTITUTION_RELEVANCE[category].orEmpty())
    val generatorIndex: Double = Engine.round1(rawGenerator)
    val institutionIndex: Double = Engine.round1(rawInstitution)
    val demandProxy: Double = Engine.round1(rawGenerator + rawInstitution)
    val supplyRatio: Double? = if (demandProxy > 0) nCompetitors / demandProxy else null
    val complementary: Map<String, Int> = Config.COMPLEMENTARY[category].orEmpty().associateWith { count(it) }

    val factors: List<Factor>
    val total: Double

    init {
        val acc = Engine.weighted(counts, Config.ACCESSIBILITY)
        val commercial = places.count { it.category in Config.BUSINESS || it.category == "Other retail" }
        val compl = complementary.values.sum()
        val other = commercial + 3.0 * compl
        val weights = Engine.normalise(Config.DEFAULT_WEIGHTS)
        val raw = linkedMapOf(
            "customer_generators" to (Engine.saturate(generatorIndex, Config.SATURATION.getValue("customer_generators"))
                to "${count("Office")} offices, ${count("Shopping centre")} malls, ${count("Bank")} banks"),
            "competition_gap" to (Engine.competitionScore(nCompetitors, demandProxy)
                to "$nCompetitors competitors"),
            "accessibility" to (Engine.saturate(acc, Config.SATURATION.getValue("accessibility"))
                to "${count("Transit stop")} bus stops, ${count("Parking")} parking"),
            "institutions" to (Engine.saturate(institutionIndex, Config.SATURATION.getValue("institutions"))
                to "${count("University")} universities, ${count("School")} schools, ${count("Hospital/Clinic")} hospitals"),
            "other_indicators" to (Engine.saturate(other, Config.SATURATION.getValue("other_indicators"))
                to "$commercial shops and businesses"),
        )
        factors = raw.map { (k, v) ->
            val w = weights.getValue(k)
            Factor(k, Config.FACTOR_LABELS.getValue(k), v.first, w, w * v.first / 100.0, v.second)
        }
        total = Engine.round1(factors.sumOf { it.contribution })
    }

    val verdict: Verdict get() = Engine.verdict(total)
    val reasons: List<Reason> get() = Engine.reasons(this)
    fun factor(key: String): Factor = factors.first { it.key == key }

    val confidence: String
        get() = when {
            places.size >= 150 -> "Medium"
            places.size >= 50 -> "Low-Medium"
            else -> "Low"
        }
}

object Engine {
    private const val EARTH_RADIUS_M = 6_371_000.0

    fun haversine(lat1: Double, lon1: Double, lat2: Double, lon2: Double): Double {
        val p1 = Math.toRadians(lat1)
        val p2 = Math.toRadians(lat2)
        val dLat = p2 - p1
        val dLon = Math.toRadians(lon2 - lon1)
        val a = sin(dLat / 2) * sin(dLat / 2) + cos(p1) * cos(p2) * sin(dLon / 2) * sin(dLon / 2)
        return 2 * EARTH_RADIUS_M * asin(sqrt(a))
    }

    fun round1(x: Double): Double = (x * 10).roundToLong() / 10.0

    fun weighted(counts: Map<String, Int>, weights: Map<String, Double>): Double =
        weights.entries.sumOf { (cat, w) -> w * (counts[cat] ?: 0) }

    fun saturate(x: Double, k: Double): Double = if (x <= 0 || k <= 0) 0.0 else 100.0 * (1.0 - exp(-x / k))

    fun normalise(w: Map<String, Double>): Map<String, Double> {
        val total = w.values.sumOf { max(0.0, it) }
        if (total == 0.0) return w.mapValues { 100.0 / w.size }
        return w.mapValues { 100.0 * max(0.0, it.value) / total }
    }

    fun competitionScore(n: Int, demand: Double): Double {
        if (n == 0) return if (demand >= 5) 80.0 else 40.0
        val ratio = n / max(demand, 1.0)
        return 100.0 * exp(-ratio / 0.6)
    }

    fun classify(tags: Map<String, String>): String? {
        for ((cat, rules) in Config.ALL) {
            for ((k, v) in rules) {
                val t = tags[k] ?: continue
                if (v == "*" || t == v) return cat
            }
        }
        return null
    }

    private fun normaliseName(s: String) = s.lowercase().replace(Regex("[^a-z0-9]"), "")

    /** Validate, classify, keep places inside the radius, fill names, remove duplicates. */
    fun clean(raw: List<RawElement>, lat: Double, lon: Double, radiusM: Int): List<Place> {
        val (s, w, n, e) = Config.REGION.toList()
        val seenIds = HashSet<String>()
        val candidates = ArrayList<Place>()
        for (el in raw) {
            val cat = classify(el.tags) ?: continue
            val plat = el.lat ?: continue
            val plon = el.lon ?: continue
            if (plat.isNaN() || plon.isNaN()) continue
            if (plat !in (s - 0.5)..(n + 0.5) || plon !in (w - 0.5)..(e + 0.5)) continue
            val d = haversine(lat, lon, plat, plon)
            if (d > radiusM * 1.05) continue
            if (!seenIds.add(el.id)) continue
            val rawName = el.tags["name:en"]?.takeIf { it.isNotEmpty() } ?: el.tags["name"]?.takeIf { it.isNotEmpty() }
            val hasName = rawName != null && rawName.trim().isNotEmpty()
            val name = if (hasName) rawName!!.trim() else "Unnamed ${cat.lowercase()}"
            candidates.add(Place(el.id, name, hasName, cat, plat, plon, d, el.tags))
        }
        // Same name + category within 30 m = the same business mapped twice.
        val drop = HashSet<Int>()
        candidates.withIndex().filter { it.value.hasName }
            .groupBy { normaliseName(it.value.name) + "|" + it.value.category }
            .values.filter { it.size > 1 }
            .forEach { group ->
                val kept = ArrayList<Place>()
                for ((idx, p) in group) {
                    if (kept.any { haversine(p.lat, p.lon, it.lat, it.lon) < 30 }) drop.add(idx) else kept.add(p)
                }
            }
        return candidates.filterIndexed { i, _ -> i !in drop }.sortedBy { it.distanceM }
    }

    fun analyze(area: Area, category: String, raw: List<RawElement>, source: String, retrievedAt: String,
                radiusM: Int = Config.RADIUS_M): AreaResult =
        AreaResult(area, category, clean(raw, area.lat, area.lon, radiusM), radiusM, source, retrievedAt)

    // ------------------------------------------------------------------ plain language
    private val VERDICTS = listOf(
        Triple(70.0, "Great spot", 0xFF16A34A) to "Strong signs: customers nearby and room for a new business.",
        Triple(55.0, "Good spot", 0xFF0FA3B1) to "Promising. Worth a visit to check it in person.",
        Triple(40.0, "Think twice", 0xFFF59E0B) to "Mixed signs. Only consider it with a clear plan to stand out.",
        Triple(0.0, "Not recommended", 0xFFDC2626) to "Weak signs from the data. Look at other areas first.",
    )

    fun verdict(score: Double): Verdict {
        for ((t, meaning) in VERDICTS) if (score >= t.first) return Verdict(t.second, t.third, meaning)
        val last = VERDICTS.last()
        return Verdict(last.first.second, last.first.third, last.second)
    }

    val VERDICT_LIST: List<Verdict> get() = VERDICTS.map { (t, m) -> Verdict(t.second, t.third, m) }

    private val NOUNS = mapOf(
        "Café" to ("café" to "cafés"), "Restaurant" to ("restaurant" to "restaurants"),
        "Clothing store" to ("clothing shop" to "clothing shops"), "Grocery store" to ("grocery shop" to "grocery shops"),
        "Beauty salon" to ("salon" to "salons"), "Pharmacy" to ("pharmacy" to "pharmacies"),
        "Fitness centre" to ("gym" to "gyms"), "Bookshop" to ("bookshop" to "bookshops"),
    )

    fun noun(category: String, n: Int = 2): String {
        val (one, many) = NOUNS[category] ?: (category.lowercase() to category.lowercase() + "s")
        return if (n == 1) one else many
    }

    val CUSTOMER_PLACES: Map<String, Pair<String, String>> = linkedMapOf(
        "Office" to ("office" to "offices"), "University" to ("university / college" to "universities / colleges"),
        "Shopping centre" to ("shopping mall" to "shopping malls"), "Hospital/Clinic" to ("hospital / clinic" to "hospitals / clinics"),
        "School" to ("school" to "schools"), "Bank" to ("bank" to "banks"), "Hotel" to ("hotel" to "hotels"),
        "Park" to ("park" to "parks"), "Place of worship" to ("mosque / place of worship" to "mosques / places of worship"),
    )

    fun customerCategories(category: String): List<String> {
        val relevant = Config.GENERATOR_RELEVANCE[category].orEmpty().keys + Config.INSTITUTION_RELEVANCE[category].orEmpty().keys
        return CUSTOMER_PLACES.keys.filter { it in relevant }
    }

    private fun join(parts: List<String>): String =
        if (parts.size <= 1) parts.joinToString("") else parts.dropLast(1).joinToString(", ") + " and " + parts.last()

    fun reasons(r: AreaResult): List<Reason> {
        val cat = r.category
        val out = ArrayList<Reason>()
        val n = r.nCompetitors
        out += when {
            n == 0 -> Reason(Kind.INFO, "No other ${noun(cat)} found nearby. That could be a gap, but first check that people here actually need one.")
            n <= 3 -> Reason(Kind.GOOD, "Little competition: only $n other ${noun(cat, n)} nearby.")
            n <= 8 -> Reason(Kind.INFO, "Some competition: $n other ${noun(cat)} nearby.")
            else -> Reason(Kind.BAD, "Lots of competition: $n other ${noun(cat)} nearby.")
        }
        val relevant = (Config.GENERATOR_RELEVANCE[cat].orEmpty().keys + Config.INSTITUTION_RELEVANCE[cat].orEmpty().keys).toSet()
        val found = relevant.sortedWith(compareBy<String>({ -r.count(it) }, { it }))
            .filter { it in CUSTOMER_PLACES && r.count(it) > 0 }
            .map { key ->
                val c = r.count(key)
                val (one, many) = CUSTOMER_PLACES.getValue(key)
                "$c ${if (c == 1) one else many}"
            }
        out += when {
            r.factor("customer_generators").score >= 45 && found.isNotEmpty() ->
                Reason(Kind.GOOD, "Plenty of places that bring customers: " + join(found.take(3)) + ".")
            found.isNotEmpty() -> Reason(Kind.INFO, "Some places that bring customers: " + join(found.take(3)) + ".")
            else -> Reason(Kind.BAD, "Few places nearby that bring customers (offices, colleges, malls).")
        }
        val stops = r.count("Transit stop")
        val parking = r.count("Parking")
        out += when {
            stops + parking >= 6 -> Reason(Kind.GOOD, "Easy to reach: $stops bus stops and $parking parking areas nearby.")
            stops + parking >= 2 -> Reason(Kind.INFO, "Reasonable access: $stops bus stops and $parking parking areas nearby.")
            else -> Reason(Kind.BAD, "Harder to reach: few bus stops or parking areas found.")
        }
        return out
    }

    val NEXT_STEPS = listOf(
        "Visit your top 2-3 areas at different times (morning, lunch, evening, weekend).",
        "Count how many people walk past in 15 minutes. More people usually means more customers.",
        "Visit the nearest competitors: check their prices, how busy they are, and their Google reviews.",
        "Ask a property dealer about shop rent in each area. This app does not know rents.",
        "Talk to 5-10 people nearby and ask whether they would use your business.",
    )
}
