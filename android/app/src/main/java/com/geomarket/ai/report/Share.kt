package com.geomarket.ai.report

import android.content.Context
import android.content.Intent
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Typeface
import android.graphics.pdf.PdfDocument
import android.net.Uri
import androidx.core.content.FileProvider
import com.geomarket.ai.engine.Advisor
import com.geomarket.ai.engine.AreaResult
import com.geomarket.ai.engine.Engine
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

object Share {

    fun summaryText(r: AreaResult): String {
        val sb = StringBuilder()
        sb.append("📍 GeoMarket: a ${Engine.noun(r.category, 1)} in ${r.area.shortName}\n")
        sb.append("Rating: ${r.total.toInt()}/100 (${r.verdict.label})\n\n")
        r.reasons.forEach { sb.append("• ${it.text}\n") }
        sb.append("\nMain customers: ${Advisor.segments(r).first().name}\n")
        sb.append("Strategy: ${Advisor.positioning(r).name}\n\n")
        sb.append("Map data © OpenStreetMap contributors. Ratings are a guide, not a guarantee; visit the area before deciding.")
        return sb.toString()
    }

    fun shareText(context: Context, text: String) {
        val send = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text)
        context.startActivity(Intent.createChooser(send, "Share with"))
    }

    fun openInMaps(context: Context, lat: Double, lon: Double, label: String) {
        val uri = Uri.parse("geo:$lat,$lon?q=$lat,$lon(${Uri.encode(label)})")
        val intent = Intent(Intent.ACTION_VIEW, uri)
        try {
            context.startActivity(intent)
        } catch (e: Exception) {
            context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("https://www.openstreetmap.org/?mlat=$lat&mlon=$lon#map=16/$lat/$lon")))
        }
    }

    fun openUrl(context: Context, url: String) {
        try {
            context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
        } catch (_: Exception) {
        }
    }

    fun sharePdf(context: Context, r: AreaResult) = shareFile(context, r, buildPdf(context, r))

    fun shareFile(context: Context, r: AreaResult, file: File) {
        val uri = FileProvider.getUriForFile(context, "${context.packageName}.fileprovider", file)
        val send = Intent(Intent.ACTION_SEND)
            .setType("application/pdf")
            .putExtra(Intent.EXTRA_STREAM, uri)
            .putExtra(Intent.EXTRA_SUBJECT, "GeoMarket report: ${r.category} in ${r.area.shortName}")
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        context.startActivity(Intent.createChooser(send, "Share report"))
    }

    // ------------------------------------------------------------------ PDF (A4, drawn directly)
    private class Writer(private val doc: PdfDocument) {
        val width = 595
        val height = 842
        val margin = 48f
        private var pageNo = 0
        private var page: PdfDocument.Page? = null
        var y = 0f

        val title = Paint(Paint.ANTI_ALIAS_FLAG).apply { textSize = 22f; typeface = Typeface.DEFAULT_BOLD; color = 0xFF0B1F3A.toInt() }
        val h2 = Paint(Paint.ANTI_ALIAS_FLAG).apply { textSize = 14f; typeface = Typeface.DEFAULT_BOLD; color = 0xFF0B7C87.toInt() }
        val body = Paint(Paint.ANTI_ALIAS_FLAG).apply { textSize = 10.5f; color = 0xFF0F172A.toInt() }
        val small = Paint(Paint.ANTI_ALIAS_FLAG).apply { textSize = 8.5f; color = 0xFF64748B.toInt() }
        val fill = Paint(Paint.ANTI_ALIAS_FLAG)

        fun newPage() {
            page?.let { doc.finishPage(it) }
            pageNo++
            page = doc.startPage(PdfDocument.PageInfo.Builder(width, height, pageNo).create())
            val c = page!!.canvas
            fill.color = 0xFF0B1F3A.toInt()
            c.drawRect(0f, 0f, width.toFloat(), 8f, fill)
            c.drawText("GeoMarket · Map data © OpenStreetMap contributors · Page $pageNo", margin, height - 24f, small)
            y = margin + 10f
        }

        fun canvas() = page!!.canvas

        fun ensure(space: Float) {
            if (page == null || y + space > height - 50f) newPage()
        }

        fun text(s: String, paint: Paint = body, indent: Float = 0f, gapAfter: Float = 4f) {
            val maxW = width - 2 * margin - indent
            val words = s.split(" ")
            var line = StringBuilder()
            val lineH = paint.textSize * 1.4f
            for (w in words) {
                val test = if (line.isEmpty()) w else "$line $w"
                if (paint.measureText(test) > maxW && line.isNotEmpty()) {
                    ensure(lineH)
                    canvas().drawText(line.toString(), margin + indent, y + paint.textSize, paint)
                    y += lineH
                    line = StringBuilder(w)
                } else {
                    line = StringBuilder(test)
                }
            }
            if (line.isNotEmpty()) {
                ensure(lineH)
                canvas().drawText(line.toString(), margin + indent, y + paint.textSize, paint)
                y += lineH
            }
            y += gapAfter
        }

        fun heading(s: String) {
            ensure(40f)
            y += 8f
            text(s, h2, gapAfter = 2f)
        }

        fun bullet(s: String) = text("•  $s", body, indent = 8f, gapAfter = 2f)

        fun bar(label: String, score: Double, color: Int) {
            ensure(22f)
            val c = canvas()
            c.drawText(label, margin, y + 10f, body)
            val x0 = margin + 200f
            val w = 220f
            fill.color = 0xFFE2E8F0.toInt()
            c.drawRoundRect(x0, y + 2f, x0 + w, y + 12f, 5f, 5f, fill)
            fill.color = color
            c.drawRoundRect(x0, y + 2f, x0 + (w * (score / 100.0).coerceIn(0.03, 1.0)).toFloat(), y + 12f, 5f, 5f, fill)
            c.drawText("${score.toInt()}", x0 + w + 10f, y + 11f, body)
            y += 20f
        }

        fun finish() {
            page?.let { doc.finishPage(it) }
        }
    }

    fun buildPdf(context: Context, r: AreaResult): File {
        val doc = PdfDocument()
        val w = Writer(doc)
        w.newPage()
        val date = SimpleDateFormat("d MMMM yyyy", Locale.US).format(Date())
        w.text("GeoMarket report", w.h2, gapAfter = 2f)
        w.text("${Engine.noun(r.category, 1).replaceFirstChar { it.uppercase() }} in ${r.area.name}", w.title, gapAfter = 2f)
        w.text("${r.area.city} · ${r.radiusM} m around the area centre · $date", w.small, gapAfter = 12f)

        val vColor = r.verdict.colorHex.toInt()
        w.ensure(40f)
        w.fill.color = vColor
        w.canvas().drawRoundRect(w.margin, w.y, w.margin + 150f, w.y + 26f, 13f, 13f, w.fill)
        val chip = Paint(w.body).apply { color = Color.WHITE; typeface = Typeface.DEFAULT_BOLD; textSize = 13f }
        w.canvas().drawText(r.verdict.label, w.margin + 14f, w.y + 18f, chip)
        w.canvas().drawText("${r.total.toInt()}/100", w.margin + 170f, w.y + 19f, Paint(w.title).apply { textSize = 18f })
        w.y += 36f
        w.text(r.verdict.meaning)

        w.heading("Why")
        r.reasons.forEach { w.bullet(it.text) }

        w.heading("Key numbers (within ${r.radiusM} m)")
        val customerPlaces = Engine.customerCategories(r.category).sumOf { r.count(it) }
        w.bullet("Competitors (${Engine.noun(r.category)}): ${r.nCompetitors}")
        w.bullet("Places that bring customers: $customerPlaces")
        w.bullet("Bus stops: ${r.count("Transit stop")} · Parking areas: ${r.count("Parking")}")
        w.bullet("All mapped places: ${r.places.size}")

        w.heading("How the rating is built")
        r.factors.forEach { w.bar("${it.label} (${it.weight.toInt()}%)", it.score, 0xFF0FA3B1.toInt()) }

        w.heading("Your best customers")
        Advisor.segments(r).forEach { s -> w.bullet("${s.name}: ${s.needs}. Reach them with ${s.tactics}.") }

        val p = Advisor.positioning(r)
        w.heading("How to stand out: ${p.name}")
        w.text(p.text)
        Advisor.differentiation(r).forEach { w.bullet(it) }

        w.heading("Marketing plan (7Ps)")
        Advisor.MIX[r.category].orEmpty().forEach { (k, v) -> w.bullet("$k: $v") }

        val near = r.competitors.take(8)
        if (near.isNotEmpty()) {
            w.heading("Nearest competitors")
            near.forEach { w.bullet("${it.name}: ${it.distanceM.toInt()} m from the centre") }
        }

        w.heading("Next steps")
        Engine.NEXT_STEPS.forEachIndexed { i, s -> w.text("${i + 1}.  $s", indent = 8f, gapAfter = 2f) }

        w.heading("About this report")
        w.text("Data: ${r.source}, dated ${r.retrievedAt.take(10)}. Data confidence: ${r.confidence}. " +
            "Source: OpenStreetMap contributors (ODbL). The rating is an illustrative guide based on mapped places, " +
            "not a guarantee of success. Some shops may be missing from the map; rent, footfall and income are not included.",
            w.small)
        w.finish()

        val dir = File(context.cacheDir, "reports").apply { mkdirs() }
        val file = File(dir, "GeoMarket_${r.category.replace(" ", "_")}_${r.area.shortName.replace(Regex("[^A-Za-z0-9]+"), "_")}.pdf")
        file.outputStream().use { doc.writeTo(it) }
        doc.close()
        return file
    }
}
