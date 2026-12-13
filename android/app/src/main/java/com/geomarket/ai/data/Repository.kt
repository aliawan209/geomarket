package com.geomarket.ai.data

import android.content.Context
import com.geomarket.ai.BuildConfig
import com.geomarket.ai.engine.Area
import com.geomarket.ai.engine.AreaResult
import com.geomarket.ai.engine.Config
import com.geomarket.ai.engine.Engine
import com.geomarket.ai.engine.RawElement
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.TimeZone
import java.util.concurrent.ConcurrentHashMap

/** Places for one area plus where they came from. */
data class PlaceSet(val elements: List<RawElement>, val source: String, val retrievedAt: String)

class DataUnavailableException(message: String) : Exception(message)

/**
 * Where data comes from, in order:
 * 1. data downloaded on this phone (Refresh), up to 30 days old
 * 2. real OpenStreetMap data built into the app at release time
 * 3. a live download (needed for "my location" and custom points)
 */
class Repository(private val context: Context) {
    private val memory = ConcurrentHashMap<String, PlaceSet>()
    private val cacheDir = File(context.filesDir, "osm").apply { mkdirs() }

    private fun key(area: Area) = if (area.custom) "pt_%.4f_%.4f".format(Locale.US, area.lat, area.lon) else area.slug

    fun placesFor(area: Area, allowNetwork: Boolean = true): PlaceSet {
        val k = key(area)
        memory[k]?.let { return it }
        val set = readCached(k)?.takeIf { ageDays(it.retrievedAt) <= 30 }
            ?: (if (!area.custom) readAsset(area.slug) else null)
            ?: readCached(k)
            ?: if (allowNetwork) download(area.lat, area.lon, k) else throw DataUnavailableException("No data for ${area.shortName}")
        memory[k] = set
        return set
    }

    fun analyze(area: Area, category: String): AreaResult {
        val set = placesFor(area)
        return Engine.analyze(area, category, set.elements, set.source, set.retrievedAt)
    }

    /** Analyse many areas; areas that fail are skipped and counted. */
    fun analyzeAll(areas: List<Area>, category: String): Pair<List<AreaResult>, Int> {
        var failed = 0
        val out = areas.mapNotNull { a ->
            try {
                analyze(a, category)
            } catch (e: Exception) {
                failed++
                null
            }
        }
        return out to failed
    }

    /** Download fresh data for every research area. Returns (ok, failed). */
    fun refreshAll(onProgress: (Int, Int) -> Unit): Pair<Int, Int> {
        var ok = 0
        var failed = 0
        Config.AREAS.forEachIndexed { i, a ->
            try {
                memory[key(a)] = download(a.lat, a.lon, key(a))
                ok++
            } catch (e: Exception) {
                failed++
            }
            onProgress(i + 1, Config.AREAS.size)
        }
        return ok to failed
    }

    fun clearMemory() = memory.clear()

    fun sourceSummary(): String {
        val sets = Config.AREAS.mapNotNull { a -> runCatching { placesFor(a, allowNetwork = false) }.getOrNull() }
        if (sets.isEmpty()) return "No data loaded yet."
        val newest = sets.maxOf { it.retrievedAt }.take(10)
        val oldest = sets.minOf { it.retrievedAt }.take(10)
        val kinds = sets.map { it.source }.distinct().joinToString(" + ")
        return "$kinds · dated ${if (newest == oldest) newest else "$oldest to $newest"} · ${sets.size}/${Config.AREAS.size} areas"
    }

    // ------------------------------------------------------------------ sources
    private fun readAsset(slug: String): PlaceSet? = try {
        context.assets.open("osm/$slug.json").use { s ->
            val obj = JSONObject(s.readBytes().toString(Charsets.UTF_8))
            PlaceSet(parseElements(obj.getJSONArray("elements")), "Built-in OpenStreetMap data", obj.optString("retrieved_at", ""))
        }
    } catch (e: Exception) {
        null
    }

    private fun readCached(k: String): PlaceSet? = try {
        val f = File(cacheDir, "$k.json")
        if (!f.exists()) null else {
            val obj = JSONObject(f.readText())
            PlaceSet(parseElements(obj.getJSONArray("elements")), "OpenStreetMap (downloaded)", obj.optString("retrieved_at", ""))
        }
    } catch (e: Exception) {
        null
    }

    private fun download(lat: Double, lon: Double, k: String): PlaceSet {
        val body = "data=" + URLEncoder.encode(buildQuery(lat, lon, Config.RADIUS_M), "UTF-8")
        var lastError = "no server reached"
        for (endpoint in Config.OVERPASS_ENDPOINTS) {
            try {
                val conn = (URL(endpoint).openConnection() as HttpURLConnection).apply {
                    requestMethod = "POST"
                    doOutput = true
                    connectTimeout = 15_000
                    readTimeout = 60_000
                    setRequestProperty("User-Agent", "GeoMarket-Android/${BuildConfig.VERSION_NAME}")
                    setRequestProperty("Content-Type", "application/x-www-form-urlencoded")
                }
                conn.outputStream.use { it.write(body.toByteArray()) }
                if (conn.responseCode != 200) {
                    lastError = "HTTP ${conn.responseCode}"
                    conn.disconnect()
                    continue
                }
                val text = conn.inputStream.use { it.readBytes().toString(Charsets.UTF_8) }
                conn.disconnect()
                val elements = parseElements(JSONObject(text).getJSONArray("elements"))
                val now = nowIso()
                val out = JSONObject().put("retrieved_at", now).put("elements", toJson(elements))
                File(cacheDir, "$k.json").writeText(out.toString())
                return PlaceSet(elements, "OpenStreetMap (downloaded)", now)
            } catch (e: Exception) {
                lastError = e.javaClass.simpleName
            }
        }
        throw DataUnavailableException("Could not download map data ($lastError). Check your internet connection.")
    }

    companion object {
        fun buildQuery(lat: Double, lon: Double, radius: Int): String {
            val amenity = sortedSetOf<String>()
            val leisure = sortedSetOf<String>()
            val tourism = sortedSetOf<String>()
            val pt = sortedSetOf<String>()
            for (rules in Config.ALL.values) for ((k, v) in rules) {
                if (v == "*") continue
                when (k) {
                    "amenity" -> amenity += v
                    "leisure" -> leisure += v
                    "tourism" -> tourism += v
                    "public_transport" -> pt += v
                }
            }
            fun rx(s: Set<String>) = "^(" + s.joinToString("|") + ")$"
            val around = "(around:$radius,${"%.6f".format(Locale.US, lat)},${"%.6f".format(Locale.US, lon)})"
            return "[out:json][timeout:40];(" +
                "nwr[\"amenity\"~\"${rx(amenity)}\"]$around;" +
                "nwr[\"shop\"]$around;" +
                "nwr[\"office\"]$around;" +
                "nwr[\"leisure\"~\"${rx(leisure)}\"]$around;" +
                "nwr[\"tourism\"~\"${rx(tourism)}\"]$around;" +
                "node[\"highway\"=\"bus_stop\"]$around;" +
                "nwr[\"public_transport\"~\"${rx(pt)}\"]$around;" +
                ");out center tags;"
        }

        /** Reads both the slim format (id "node/1", lat, lon) and raw Overpass output (type, id, center). */
        fun parseElements(arr: JSONArray): List<RawElement> {
            val out = ArrayList<RawElement>(arr.length())
            for (i in 0 until arr.length()) {
                val el = arr.optJSONObject(i) ?: continue
                val rawId = el.opt("id")
                val id = if (rawId is String && rawId.contains("/")) rawId else "${el.optString("type", "node")}/$rawId"
                val center = el.optJSONObject("center")
                val lat = numberOrNull(el, "lat") ?: center?.let { numberOrNull(it, "lat") }
                val lon = numberOrNull(el, "lon") ?: center?.let { numberOrNull(it, "lon") }
                val tags = HashMap<String, String>()
                el.optJSONObject("tags")?.let { t -> t.keys().forEach { k -> tags[k] = t.optString(k, "") } }
                out.add(RawElement(id, lat, lon, tags))
            }
            return out
        }

        private fun numberOrNull(o: JSONObject, k: String): Double? =
            if (!o.has(k) || o.isNull(k)) null else o.optDouble(k).takeIf { !it.isNaN() }

        private fun toJson(elements: List<RawElement>): JSONArray {
            val arr = JSONArray()
            for (e in elements) {
                val o = JSONObject().put("id", e.id)
                e.lat?.let { o.put("lat", it) }
                e.lon?.let { o.put("lon", it) }
                o.put("tags", JSONObject(e.tags as Map<*, *>))
                arr.put(o)
            }
            return arr
        }

        fun nowIso(): String = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss'Z'", Locale.US)
            .apply { timeZone = TimeZone.getTimeZone("UTC") }.format(Date())

        fun ageDays(iso: String): Long = try {
            val d = SimpleDateFormat("yyyy-MM-dd", Locale.US).apply { timeZone = TimeZone.getTimeZone("UTC") }.parse(iso.take(10))
            (System.currentTimeMillis() - (d?.time ?: 0L)) / 86_400_000L
        } catch (e: Exception) {
            Long.MAX_VALUE
        }
    }
}
