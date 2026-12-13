package com.geomarket.ai.engine

import com.geomarket.ai.data.Repository
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * The fixture was produced by the Python engine that powers the website
 * (scripts/make_engine_fixture.py). The phone must give the same answers.
 */
class EngineMatchesWebsiteTest {
    private val fixture: JSONObject by lazy {
        val text = javaClass.classLoader!!.getResourceAsStream("engine_fixture.json")!!.readBytes().toString(Charsets.UTF_8)
        JSONObject(text)
    }

    @Test
    fun phoneEngineMatchesWebsiteEngine() {
        val cases = fixture.getJSONArray("cases")
        var checked = 0
        for (i in 0 until cases.length()) {
            val c = cases.getJSONObject(i)
            val area = Config.AREAS.first { it.name == c.getString("area") }
            val raw = Repository.parseElements(c.getJSONArray("elements"))
            val expected = c.getJSONObject("expected")
            for (cat in Config.BUSINESS.keys) {
                val e = expected.getJSONObject(cat)
                val r = Engine.analyze(area, cat, raw, "test", "2026-01-01", c.getInt("radius"))
                val where = "${area.name} / $cat"
                assertEquals("places $where", e.getInt("places"), r.places.size)
                assertEquals("competitors $where", e.getInt("competitors"), r.nCompetitors)
                assertEquals("generator index $where", e.getDouble("generator_index"), r.generatorIndex, 0.051)
                assertEquals("institution index $where", e.getDouble("institution_index"), r.institutionIndex, 0.051)
                val f = e.getJSONObject("factors")
                for (factor in r.factors) {
                    assertEquals("factor ${factor.key} $where", f.getDouble(factor.key), factor.score, 0.01)
                }
                assertEquals("total $where", e.getDouble("total"), r.total, 0.051)
                assertEquals("verdict $where", e.getString("verdict"), r.verdict.label)
                val reasons = e.getJSONArray("reasons")
                assertEquals("reason count $where", reasons.length(), r.reasons.size)
                for (j in 0 until reasons.length()) assertEquals("reason $j $where", reasons.getString(j), r.reasons[j].text)
                val segs = e.getJSONArray("segments")
                val got = Advisor.segments(r).map { it.name }
                for (j in 0 until segs.length()) assertEquals("segment $j $where", segs.getString(j), got[j])
                checked++
            }
        }
        assertEquals(24, checked)
    }

    @Test
    fun verdictBands() {
        assertEquals("Great spot", Engine.verdict(85.0).label)
        assertEquals("Good spot", Engine.verdict(60.0).label)
        assertEquals("Think twice", Engine.verdict(45.0).label)
        assertEquals("Not recommended", Engine.verdict(5.0).label)
    }

    @Test
    fun noCompetitorsIsNeverPerfect() {
        assertEquals(40.0, Engine.competitionScore(0, 0.0), 1e-9)
        assertEquals(80.0, Engine.competitionScore(0, 20.0), 1e-9)
        assertTrue(Engine.competitionScore(2, 20.0) > Engine.competitionScore(20, 20.0))
    }

    @Test
    fun advisorAnswersEveryKindOfQuestion() {
        val c = fixture.getJSONArray("cases")
        val results = (0 until c.length()).map { i ->
            val o = c.getJSONObject(i)
            val area = Config.AREAS.first { it.name == o.getString("area") }
            Engine.analyze(area, "Café", Repository.parseElements(o.getJSONArray("elements")), "test", "2026-01-01")
        }
        for (q in Advisor.SAMPLE_QUESTIONS + listOf("pricing for my café", "hello")) {
            val a = Advisor.answer(q, "Café", null) { cat ->
                if (cat == "Café") results else results.map { Engine.analyze(it.area, cat, emptyList(), "t", "t") }
            }
            assertTrue("answer for '$q'", a.length > 40)
        }
        assertEquals("Fitness centre", Advisor.detectCategory("best place for a gym", "Café"))
        assertEquals("fewer", Advisor.detectIntent("Which area has fewer clothing shops?"))
    }

    @Test
    fun overpassQueryLooksRight() {
        val q = Repository.buildQuery(33.72, 73.05, 1000)
        for (frag in listOf("around:1000", "\"shop\"", "\"office\"", "cafe", "university", "bus_stop", "out center tags")) {
            assertTrue(frag, q.contains(frag))
        }
    }
}
