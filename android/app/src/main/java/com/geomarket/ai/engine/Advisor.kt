package com.geomarket.ai.engine

import kotlin.math.roundToLong

data class Segment(val name: String, val score: Double, val drivers: String) {
    val needs: String get() = Advisor.PROFILES[name]?.first ?: ""
    val tactics: String get() = Advisor.PROFILES[name]?.second ?: ""
}

data class Positioning(val name: String, val text: String)

/** Rule-based marketing advisor: every answer comes from the computed numbers. */
object Advisor {
    private val SEGMENT_EVIDENCE: Map<String, Map<String, Double>> = linkedMapOf(
        "University students" to mapOf("University" to 3.0, "School" to 0.3, "Bookshop" to 0.3),
        "Office professionals" to mapOf("Office" to 1.0, "Bank" to 0.8),
        "Shoppers & families" to mapOf("Shopping centre" to 3.0, "Other retail" to 0.08, "Park" to 1.0, "Clothing store" to 0.1),
        "Local residents (daily needs)" to mapOf("Place of worship" to 1.0, "School" to 1.0, "Park" to 0.8, "Grocery store" to 0.3),
        "Patients & caregivers" to mapOf("Hospital/Clinic" to 1.2),
        "Visitors & travellers" to mapOf("Hotel" to 2.0, "Transit stop" to 0.3, "Fuel station" to 0.5),
    )

    private val FIT: Map<String, Map<String, Double>> = mapOf(
        "Café" to mapOf("University students" to 1.5, "Office professionals" to 1.5, "Shoppers & families" to 1.0, "Visitors & travellers" to 1.0),
        "Restaurant" to mapOf("Office professionals" to 1.3, "Shoppers & families" to 1.5, "Visitors & travellers" to 1.2, "University students" to 1.0),
        "Clothing store" to mapOf("Shoppers & families" to 1.6, "University students" to 1.2, "Office professionals" to 0.8),
        "Grocery store" to mapOf("Local residents (daily needs)" to 2.0, "Office professionals" to 0.6),
        "Beauty salon" to mapOf("Shoppers & families" to 1.2, "Office professionals" to 1.2, "University students" to 1.0, "Local residents (daily needs)" to 1.0),
        "Pharmacy" to mapOf("Patients & caregivers" to 2.0, "Local residents (daily needs)" to 1.5),
        "Fitness centre" to mapOf("Office professionals" to 1.5, "University students" to 1.3, "Local residents (daily needs)" to 1.0),
        "Bookshop" to mapOf("University students" to 2.0, "Local residents (daily needs)" to 0.8, "Shoppers & families" to 0.6),
    )

    val PROFILES: Map<String, Pair<String, String>> = mapOf(
        "University students" to ("price-sensitive, social, active online; value Wi-Fi, study space and deals"
            to "student discounts, combo deals, Instagram/TikTok content, campus society partnerships"),
        "Office professionals" to ("short on time, want convenience; busiest at breakfast, lunch and after work"
            to "fast service, pre-ordering, corporate packages, lunch-hour offers, WhatsApp groups"),
        "Shoppers & families" to ("come to browse and buy; weekends and evenings; decide as a group"
            to "family deals, weekend events, an eye-catching shop front, Facebook/Instagram reels"),
        "Local residents (daily needs)" to ("buy again and again, loyal; value being close and trusted"
            to "loyalty cards, home delivery via WhatsApp, community presence, reliable stock"),
        "Patients & caregivers" to ("need-driven, urgent purchases; value availability and trust"
            to "long or 24-hour opening, home delivery, qualified staff, clear signs"),
        "Visitors & travellers" to ("one-time visitors; rely on maps and reviews"
            to "Google Business Profile, strong reviews, visible signs, easy parking"),
    )

    val MIX: Map<String, List<Pair<String, String>>> = mapOf(
        "Café" to listOf("Product" to "Signature drinks plus a short food menu; Wi-Fi and seating that suit your main customers.",
            "Price" to "Check the nearest cafés' menus; offer one low-priced item plus premium signatures.",
            "Place" to "Ground-floor shop on a walking route; list on food-delivery apps for wider reach.",
            "Promotion" to "Instagram/TikTok launch posts, opening-week offers, a loyalty stamp card.",
            "People & process" to "Fast, consistent service; train staff on 2-3 hero drinks.",
            "Look & feel" to "A distinctive interior people want to photograph: free marketing."),
        "Restaurant" to listOf("Product" to "A clear cuisine focus with a few signature dishes, not a huge menu.",
            "Price" to "Price against nearby competitors; weekday lunch deals.",
            "Place" to "Visible location with parking; join food-delivery apps from day one.",
            "Promotion" to "Food-blogger tastings, Ramadan/Eid deals, a Google reviews push.",
            "People & process" to "Consistent kitchen and hygiene standards; quick table turnover at peak times.",
            "Look & feel" to "Clean, well-lit dining area; visible hygiene builds trust."),
        "Clothing store" to listOf("Product" to "A clear style niche (modern eastern, modest wear, kids) to stand apart.",
            "Price" to "Tiered ranges; seasonal sales around Eid and wedding season.",
            "Place" to "Near malls or clothing clusters, where shoppers compare; add an online shop.",
            "Promotion" to "Instagram catalogue, influencer try-ons, WhatsApp Business broadcasts.",
            "People & process" to "Helpful styling advice; an easy exchange policy.",
            "Look & feel" to "Attractive window displays and fitting rooms."),
        "Grocery store" to listOf("Product" to "Daily essentials always in stock; fresh produce if supply allows.",
            "Price" to "Competitive on staples; earn margin on convenience and specialty items.",
            "Place" to "Walking distance from homes; parking for car shoppers.",
            "Promotion" to "WhatsApp ordering and home delivery, loyalty discounts, neighbourhood flyers.",
            "People & process" to "Quick checkout; accurate deliveries.",
            "Look & feel" to "Clean aisles and clear price labels."),
        "Beauty salon" to listOf("Product" to "Core services plus one specialty (bridal, skincare or men's grooming).",
            "Price" to "Packages and memberships; a clear price list.",
            "Place" to "Accessible, safe and private; parking matters.",
            "Promotion" to "Before/after posts on Instagram, referral discounts, bridal packages.",
            "People & process" to "Qualified staff; appointments on WhatsApp.",
            "Look & feel" to "Hygiene, ambience and visible certificates."),
        "Pharmacy" to listOf("Product" to "Wide range of prescription and everyday items, reliably in stock.",
            "Price" to "Follow regulated prices; compete on service and availability.",
            "Place" to "Near hospitals/clinics and homes; long opening hours.",
            "Promotion" to "Home delivery, ties with nearby clinics, a Google Maps listing.",
            "People & process" to "A qualified pharmacist on duty; fast service.",
            "Look & feel" to "Clean, organised, clearly signed shop."),
        "Fitness centre" to listOf("Product" to "A clear format (strength gym, ladies-only, classes) with modern equipment.",
            "Price" to "Monthly and yearly plans, student and corporate rates, a free trial.",
            "Place" to "Near offices/universities; parking and safe access in the evening.",
            "Promotion" to "Transformation stories, corporate wellness deals, launch challenges.",
            "People & process" to "Certified trainers; a beginner induction.",
            "Look & feel" to "Clean changing rooms, good ventilation, visible equipment."),
        "Bookshop" to listOf("Product" to "Course books and stationery plus a curated general section; pre-orders.",
            "Price" to "Student discounts; competitive on textbooks, margin on stationery and gifts.",
            "Place" to "Near universities/schools; consider a small café corner.",
            "Promotion" to "Back-to-school campaigns, book clubs, school partnerships.",
            "People & process" to "Knowledgeable staff; quick ordering of missing titles.",
            "Look & feel" to "An inviting browsing space and reading corner."),
    )

    private fun round1(x: Double) = (x * 10).roundToLong() / 10.0

    fun segments(r: AreaResult, top: Int = 3): List<Segment> {
        val fit = FIT[r.category].orEmpty()
        val ranked = SEGMENT_EVIDENCE.map { (seg, weights) ->
            val evidence = weights.entries.sumOf { (c, w) -> w * r.count(c) }
            val drivers = weights.keys.filter { r.count(it) > 0 }.joinToString(", ") { "${r.count(it)} ${it.lowercase()}" }
            Segment(seg, round1(evidence * (fit[seg] ?: 0.5)), drivers.ifEmpty { "no mapped evidence" })
        }.sortedByDescending { it.score }
        return ranked.filter { it.score > 0 }.take(top).ifEmpty { ranked.take(1) }
    }

    fun competitionLevel(r: AreaResult): String {
        if (r.nCompetitors == 0) return "none"
        val ratio = r.supplyRatio?.let { (it * 1000).roundToLong() / 1000.0 }
        return when {
            ratio == null || ratio > 0.8 -> "high"
            ratio > 0.35 -> "moderate"
            else -> "low"
        }
    }

    fun positioning(r: AreaResult): Positioning {
        val seg = segments(r).firstOrNull()?.name?.lowercase() ?: "local customers"
        val cat = Engine.noun(r.category, 1)
        return when (competitionLevel(r)) {
            "high" -> Positioning("Stand out from the crowd",
                "There are many competitors, so avoid being just another $cat. Be the specialist choice for $seg: a distinctive offer, better service or a clear value-for-money promise.")
            "moderate" -> Positioning("Do it better",
                "Some competitors exist. Win by serving $seg better than they do: read their Google reviews and make their weak points your strength.")
            "low" -> Positioning("Be first and convenient",
                "Few competitors for the number of customer places. A well-run, easy-to-reach $cat focused on $seg could do well, but check demand in person first.")
            else -> Positioning("Check demand first",
                "No ${Engine.noun(r.category)} are on the map here. It could be a gap, shops missing from the map, or simply no demand. Count passers-by and talk to locals before deciding.")
        }
    }

    fun differentiation(r: AreaResult): List<String> {
        val out = ArrayList<String>()
        if (competitionLevel(r) in listOf("high", "moderate")) {
            out += "Read the Google reviews of the nearest competitors and turn their most common complaints into your promise."
        }
        segments(r).firstOrNull()?.let { out += "Design the offer around ${it.name.lowercase()}: ${it.tactics}." }
        val best = r.complementary.maxByOrNull { it.value }
        if (best != null && best.value > 0) out += "Partner with nearby ${Engine.noun(best.key)} for shared offers."
        if (r.factor("accessibility").score < 40) out += "Access looks limited: make directions, parking info and delivery part of your offer."
        return out
    }

    // ------------------------------------------------------------------ questions
    private val CATEGORY_WORDS = linkedMapOf(
        "Café" to listOf("cafe", "café", "coffee", "tea"), "Restaurant" to listOf("restaurant", "food", "eatery", "dhaba", "fast food"),
        "Clothing store" to listOf("clothing", "clothes", "boutique", "fashion", "apparel"),
        "Grocery store" to listOf("grocery", "supermarket", "mart", "kiryana", "convenience"),
        "Beauty salon" to listOf("salon", "beauty", "parlour", "parlor", "barber", "hair"),
        "Pharmacy" to listOf("pharmacy", "chemist", "medical store", "medicine"),
        "Fitness centre" to listOf("gym", "fitness"), "Bookshop" to listOf("book", "stationery"),
    )

    fun detectCategory(q: String, default: String): String {
        val s = q.lowercase()
        for ((cat, words) in CATEGORY_WORDS) if (words.any { it in s }) return cat
        return default
    }

    fun detectArea(q: String, areas: List<Area>): Area? {
        val s = q.lowercase().replace(" ", "")
        return areas.firstOrNull { s.contains(it.shortName.lowercase().replace(" ", "")) }
    }

    fun detectIntent(q: String): String {
        val s = q.lowercase()
        val rules = listOf(
            "fewer" to listOf("fewer", "less compet", "least compet", "low compet", "lowest compet", "gap"),
            "where" to listOf("where", "best area", "which area", "which location", "best location", "best place", "open a", "open my"),
            "target" to listOf("target", "customer", "segment", "audience", "who should"),
            "position" to listOf("position", "differentiat", "stand out", "brand", "unique"),
            "promotion" to listOf("promot", "advertis", "marketing", "social media", "campaign", "launch"),
            "price" to listOf("price", "pricing", "charge"),
        )
        for ((intent, words) in rules) if (words.any { it in s }) return intent
        return "summary"
    }

    /** Answer a question. Text may contain **bold** markers. */
    fun answer(question: String, defaultCategory: String, focus: Area?, resultsFor: (String) -> List<AreaResult>): String {
        val cat = detectCategory(question, defaultCategory)
        val intent = detectIntent(question)
        val results = resultsFor(cat)
        if (results.isEmpty()) return "Sorry, no area data is available yet. Connect to the internet and tap Refresh data in More."
        val named = detectArea(question, results.map { it.area })
        val sb = StringBuilder()
        val noun1 = Engine.noun(cat, 1)
        if (intent == "fewer" || (intent == "where" && named == null)) {
            if (intent == "fewer") {
                sb.append("**Areas with the fewest ${Engine.noun(cat)}:**\n")
                results.sortedWith(compareBy<AreaResult>({ it.nCompetitors }, { -it.total })).take(5).forEachIndexed { i, r ->
                    sb.append("${i + 1}. **${r.area.shortName}**: ${r.nCompetitors} competitors, rating ${r.total.toInt()}/100 (${r.verdict.label})\n")
                }
                sb.append("\nFewer competitors only helps if customers are there too, so also check the rating.")
            } else {
                sb.append("**Best areas for a $noun1:**\n")
                results.sortedByDescending { it.total }.take(5).forEachIndexed { i, r ->
                    sb.append("${i + 1}. **${r.area.shortName}** (${r.area.city}): ${r.total.toInt()}/100, ${r.verdict.label}\n")
                }
                val top = results.maxByOrNull { it.total }!!
                sb.append("\nVisit the top 2-3 in person. In ${top.area.shortName}, your strongest customer group looks like **${segments(top).first().name.lowercase()}**.")
            }
            return sb.toString()
        }
        val r = results.firstOrNull { it.area == named } ?: results.firstOrNull { it.area == focus } ?: results.maxByOrNull { it.total }!!
        val where = r.area.shortName
        when (intent) {
            "target" -> {
                sb.append("**Who to target with a $noun1 in $where:**\n")
                segments(r).forEach { s -> sb.append("• **${s.name}** (${s.drivers}). They are ${s.needs}. Reach them with ${s.tactics}.\n") }
            }
            "position" -> {
                val p = positioning(r)
                sb.append("**How to position a $noun1 in $where: ${p.name}**\n${p.text}\n\n**Ideas to stand out:**\n")
                differentiation(r).forEach { sb.append("• $it\n") }
            }
            "promotion" -> {
                sb.append("**Promotion plan for a $noun1 in $where:**\n")
                sb.append("• ${MIX[cat]?.firstOrNull { it.first == "Promotion" }?.second ?: ""}\n")
                segments(r).take(2).forEach { sb.append("• For ${it.name.lowercase()}: ${it.tactics}.\n") }
                sb.append("• Claim your Google Business Profile so people find you on Maps.\n")
                sb.append("• Track walk-ins and promo-code use every week, and drop what doesn't work.")
            }
            "price" -> {
                sb.append("**Pricing for a $noun1 in $where:** ${MIX[cat]?.firstOrNull { it.first == "Price" }?.second ?: ""}\n")
                val near = r.competitors.filter { it.hasName }.take(5).map { it.name }
                if (near.isNotEmpty()) sb.append("\nCompare prices at: ${near.joinToString(", ")}.\n")
                sb.append("\nGeoMarket has no price or income data, so it can't suggest exact prices.")
            }
            else -> {
                sb.append("**A $noun1 in $where: ${r.verdict.label} (${r.total.toInt()}/100)**\n")
                r.reasons.forEach { sb.append("• ${it.text}\n") }
                sb.append("\n**Main customers:** ${segments(r).first().name}\n**Strategy:** ${positioning(r).name}. ${positioning(r).text}")
            }
        }
        return sb.toString()
    }

    val SAMPLE_QUESTIONS = listOf(
        "Where should I open a café?",
        "Which area has fewer clothing shops?",
        "Who should my gym target in F-7?",
        "How should I position a pharmacy in Saddar?",
        "What promotion should a restaurant in Blue Area use?",
    )
}
