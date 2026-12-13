package com.geomarket.ai.engine

/**
 * Same settings as the website (src/config.py), so phone and website give identical answers.
 */
data class Area(
    val name: String,
    val city: String,
    val lat: Double,
    val lon: Double,
    val custom: Boolean = false,
) {
    val shortName: String get() = name.substringBefore(" (")
    val slug: String get() = name.lowercase().replace(Regex("[^a-z0-9]+"), "-").trim('-')
}

object Config {
    const val RADIUS_M = 1000

    val AREAS: List<Area> = listOf(
        Area("F-6 (Super Market)", "Islamabad", 33.7280, 73.0760),
        Area("F-7 (Jinnah Super)", "Islamabad", 33.7210, 73.0560),
        Area("F-10 Markaz", "Islamabad", 33.6950, 73.0130),
        Area("Blue Area", "Islamabad", 33.7110, 73.0650),
        Area("G-9 Markaz", "Islamabad", 33.6880, 73.0300),
        Area("H-12", "Islamabad", 33.6430, 72.9900),
        Area("Bahria Enclave", "Islamabad", 33.7080, 73.2050),
        Area("Saddar", "Rawalpindi", 33.5970, 73.0500),
        Area("Bahria Town", "Rawalpindi", 33.5250, 73.1000),
        Area("DHA Phase II", "Rawalpindi", 33.5320, 73.1520),
        Area("Commercial Market", "Rawalpindi", 33.6380, 73.0730),
        Area("Satellite Town", "Rawalpindi", 33.6290, 73.0620),
    )

    // south, west, north, east
    val REGION = doubleArrayOf(33.40, 72.80, 33.85, 73.35)

    val BUSINESS: Map<String, List<Pair<String, String>>> = linkedMapOf(
        "Café" to listOf("amenity" to "cafe"),
        "Restaurant" to listOf("amenity" to "restaurant", "amenity" to "fast_food", "amenity" to "food_court"),
        "Clothing store" to listOf("shop" to "clothes", "shop" to "boutique", "shop" to "fashion", "shop" to "tailor"),
        "Grocery store" to listOf("shop" to "supermarket", "shop" to "convenience", "shop" to "grocery",
            "shop" to "greengrocer", "shop" to "general"),
        "Beauty salon" to listOf("shop" to "beauty", "shop" to "hairdresser", "shop" to "cosmetics"),
        "Pharmacy" to listOf("amenity" to "pharmacy", "shop" to "chemist"),
        "Fitness centre" to listOf("leisure" to "fitness_centre", "leisure" to "sports_centre", "amenity" to "gym"),
        "Bookshop" to listOf("shop" to "books", "shop" to "stationery"),
    )

    val CONTEXT: Map<String, List<Pair<String, String>>> = linkedMapOf(
        "University" to listOf("amenity" to "university", "amenity" to "college"),
        "School" to listOf("amenity" to "school", "amenity" to "kindergarten"),
        "Hospital/Clinic" to listOf("amenity" to "hospital", "amenity" to "clinic", "amenity" to "doctors"),
        "Shopping centre" to listOf("shop" to "mall", "shop" to "department_store"),
        "Office" to listOf("office" to "*"),
        "Bank" to listOf("amenity" to "bank", "amenity" to "atm"),
        "Hotel" to listOf("tourism" to "hotel", "tourism" to "guest_house"),
        "Place of worship" to listOf("amenity" to "place_of_worship"),
        "Park" to listOf("leisure" to "park"),
        "Transit stop" to listOf("highway" to "bus_stop", "amenity" to "bus_station",
            "public_transport" to "station", "public_transport" to "platform"),
        "Parking" to listOf("amenity" to "parking"),
        "Fuel station" to listOf("amenity" to "fuel"),
        "Other retail" to listOf("shop" to "*"),
    )

    val ALL: Map<String, List<Pair<String, String>>> = LinkedHashMap(BUSINESS).apply { putAll(CONTEXT) }

    val BUSINESS_ICONS = mapOf(
        "Café" to "☕", "Restaurant" to "🍽️", "Clothing store" to "👗", "Grocery store" to "🛒",
        "Beauty salon" to "💇", "Pharmacy" to "💊", "Fitness centre" to "🏋️", "Bookshop" to "📚",
    )

    val DEFAULT_WEIGHTS: Map<String, Double> = linkedMapOf(
        "customer_generators" to 30.0, "competition_gap" to 25.0, "accessibility" to 20.0,
        "institutions" to 15.0, "other_indicators" to 10.0,
    )

    val FACTOR_LABELS = mapOf(
        "customer_generators" to "Places that bring customers",
        "competition_gap" to "Room in the market (competition)",
        "accessibility" to "Easy to reach",
        "institutions" to "Colleges, schools, hospitals",
        "other_indicators" to "General business activity",
    )

    val GENERATOR_RELEVANCE: Map<String, Map<String, Double>> = mapOf(
        "Café" to mapOf("Office" to 2.5, "Shopping centre" to 2.5, "Bank" to 1.0, "Hotel" to 1.5, "Park" to 1.0, "Other retail" to 0.3),
        "Restaurant" to mapOf("Office" to 2.0, "Shopping centre" to 3.0, "Bank" to 1.0, "Hotel" to 2.0, "Place of worship" to 0.5, "Park" to 1.0, "Other retail" to 0.3),
        "Clothing store" to mapOf("Shopping centre" to 3.0, "Office" to 1.0, "Bank" to 0.5, "Other retail" to 0.6),
        "Grocery store" to mapOf("Place of worship" to 1.0, "Park" to 1.0, "Office" to 0.5, "Bank" to 0.5, "Other retail" to 0.4),
        "Beauty salon" to mapOf("Shopping centre" to 2.0, "Office" to 1.5, "Bank" to 0.5, "Other retail" to 0.5),
        "Pharmacy" to mapOf("Shopping centre" to 1.0, "Place of worship" to 0.5, "Bank" to 0.5, "Other retail" to 0.3),
        "Fitness centre" to mapOf("Office" to 2.5, "Park" to 1.5, "Shopping centre" to 1.0, "Bank" to 0.5),
        "Bookshop" to mapOf("Office" to 1.0, "Shopping centre" to 1.5, "Bank" to 0.5, "Other retail" to 0.3),
    )

    val INSTITUTION_RELEVANCE: Map<String, Map<String, Double>> = mapOf(
        "Café" to mapOf("University" to 3.0, "School" to 0.5, "Hospital/Clinic" to 1.0),
        "Restaurant" to mapOf("University" to 2.0, "School" to 0.5, "Hospital/Clinic" to 1.5),
        "Clothing store" to mapOf("University" to 1.5, "School" to 0.5),
        "Grocery store" to mapOf("School" to 1.0, "Hospital/Clinic" to 0.5, "University" to 1.0),
        "Beauty salon" to mapOf("University" to 1.5, "School" to 0.3),
        "Pharmacy" to mapOf("Hospital/Clinic" to 3.0, "School" to 0.5, "University" to 0.5),
        "Fitness centre" to mapOf("University" to 2.0, "School" to 0.5, "Hospital/Clinic" to 0.5),
        "Bookshop" to mapOf("University" to 3.0, "School" to 3.0),
    )

    val COMPLEMENTARY: Map<String, List<String>> = mapOf(
        "Café" to listOf("Bookshop", "Clothing store", "Beauty salon", "Fitness centre"),
        "Restaurant" to listOf("Clothing store", "Café", "Grocery store"),
        "Clothing store" to listOf("Beauty salon", "Café", "Restaurant"),
        "Grocery store" to listOf("Pharmacy", "Restaurant"),
        "Beauty salon" to listOf("Clothing store", "Café", "Pharmacy"),
        "Pharmacy" to listOf("Grocery store", "Beauty salon"),
        "Fitness centre" to listOf("Café", "Pharmacy", "Grocery store"),
        "Bookshop" to listOf("Café", "Clothing store"),
    )

    val ACCESSIBILITY: Map<String, Double> = mapOf("Transit stop" to 1.0, "Parking" to 1.5, "Fuel station" to 0.5)

    val SATURATION = mapOf(
        "customer_generators" to 70.0, "accessibility" to 25.0, "institutions" to 18.0, "other_indicators" to 180.0,
    )

    val OVERPASS_ENDPOINTS = listOf(
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter",
        "https://overpass.private.coffee/api/interpreter",
        "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    )
}
