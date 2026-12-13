package com.geomarket.ai.ui

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.drawable.BitmapDrawable
import android.graphics.drawable.Drawable
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.Bundle
import android.os.Looper
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.viewinterop.AndroidView
import com.geomarket.ai.engine.AreaResult
import com.geomarket.ai.engine.Engine
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withTimeoutOrNull
import org.osmdroid.config.Configuration
import org.osmdroid.events.MapEventsReceiver
import org.osmdroid.tileprovider.tilesource.TileSourceFactory
import org.osmdroid.util.GeoPoint
import org.osmdroid.views.CustomZoomButtonsController
import org.osmdroid.views.MapView
import org.osmdroid.views.overlay.CopyrightOverlay
import org.osmdroid.views.overlay.MapEventsOverlay
import org.osmdroid.views.overlay.Marker
import org.osmdroid.views.overlay.Polygon
import java.io.File
import kotlin.coroutines.resume

private fun dot(context: Context, color: Int, sizeDp: Int): Drawable {
    val px = (sizeDp * context.resources.displayMetrics.density).toInt().coerceAtLeast(8)
    val bmp = Bitmap.createBitmap(px, px, Bitmap.Config.ARGB_8888)
    val c = Canvas(bmp)
    val p = Paint(Paint.ANTI_ALIAS_FLAG)
    p.color = android.graphics.Color.WHITE
    c.drawCircle(px / 2f, px / 2f, px / 2f, p)
    p.color = color
    c.drawCircle(px / 2f, px / 2f, px / 2f - px * 0.16f, p)
    return BitmapDrawable(context.resources, bmp)
}

/**
 * OpenStreetMap map of one area: red = competitors, blue = places that bring customers.
 * interactive = false gives a still preview that doesn't fight with page scrolling.
 */
@SuppressLint("ClickableViewAccessibility")
@Composable
fun PlacesMap(
    result: AreaResult,
    interactive: Boolean,
    modifier: Modifier = Modifier,
    showCompetitors: Boolean = true,
    showCustomers: Boolean = true,
    onLongPress: ((Double, Double) -> Unit)? = null,
) {
    val context = LocalContext.current
    val map = remember {
        Configuration.getInstance().apply {
            userAgentValue = context.packageName
            osmdroidBasePath = File(context.cacheDir, "osmdroid")
            osmdroidTileCache = File(context.cacheDir, "osmdroid/tiles")
        }
        MapView(context).apply {
            setTileSource(TileSourceFactory.MAPNIK)
            setMultiTouchControls(interactive)
            zoomController.setVisibility(CustomZoomButtonsController.Visibility.NEVER)
            isTilesScaledToDpi = true
            if (!interactive) setOnTouchListener { _, _ -> true }
        }
    }

    DisposableEffect(Unit) {
        map.onResume()
        onDispose {
            map.onPause()
            map.onDetach()
        }
    }

    LaunchedEffect(result, showCompetitors, showCustomers) {
        val center = GeoPoint(result.area.lat, result.area.lon)
        map.overlays.clear()
        if (onLongPress != null) {
            map.overlays.add(MapEventsOverlay(object : MapEventsReceiver {
                override fun singleTapConfirmedHelper(p: GeoPoint?): Boolean = false
                override fun longPressHelper(p: GeoPoint?): Boolean {
                    if (p != null) onLongPress(p.latitude, p.longitude)
                    return true
                }
            }))
        }
        val circle = Polygon(map).apply {
            points = Polygon.pointsAsCircle(center, result.radiusM.toDouble())
            fillPaint.color = 0x180FA3B1
            outlinePaint.color = 0xFF0B1F3A.toInt()
            outlinePaint.strokeWidth = 4f
            setOnClickListener { _, _, _ -> false }
        }
        map.overlays.add(circle)

        val customerCats = Engine.customerCategories(result.category).toSet()
        val blue = dot(context, 0xFF2563EB.toInt(), 13)
        val red = dot(context, 0xFFDC2626.toInt(), 19)
        if (showCustomers) {
            result.places.filter { it.category in customerCats }.forEach { p ->
                map.overlays.add(Marker(map).apply {
                    position = GeoPoint(p.lat, p.lon)
                    icon = blue
                    setAnchor(Marker.ANCHOR_CENTER, Marker.ANCHOR_CENTER)
                    title = p.name
                    snippet = p.category
                    if (!interactive) setInfoWindow(null)
                })
            }
        }
        if (showCompetitors) {
            result.competitors.forEach { p ->
                map.overlays.add(Marker(map).apply {
                    position = GeoPoint(p.lat, p.lon)
                    icon = red
                    setAnchor(Marker.ANCHOR_CENTER, Marker.ANCHOR_CENTER)
                    title = p.name
                    snippet = "Competitor · ${p.distanceM.toInt()} m from centre"
                    if (!interactive) setInfoWindow(null)
                })
            }
        }
        map.overlays.add(Marker(map).apply {
            position = center
            icon = dot(context, 0xFF0B1F3A.toInt(), 24)
            setAnchor(Marker.ANCHOR_CENTER, Marker.ANCHOR_CENTER)
            title = result.area.shortName
            snippet = "Centre of the area checked"
            if (!interactive) setInfoWindow(null)
        })
        map.overlays.add(CopyrightOverlay(context))
        map.controller.setZoom(15.0)
        map.controller.setCenter(center)
        map.invalidate()
    }

    AndroidView(factory = { map }, modifier = modifier)
}

/** Best-effort current position (GPS or network), or null. */
@SuppressLint("MissingPermission")
suspend fun currentLocation(context: Context): Location? {
    val lm = context.getSystemService(Context.LOCATION_SERVICE) as LocationManager
    val providers = listOf(LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER)
        .filter { runCatching { lm.isProviderEnabled(it) }.getOrDefault(false) }
    val last = providers.mapNotNull { runCatching { lm.getLastKnownLocation(it) }.getOrNull() }.maxByOrNull { it.time }
    if (last != null && System.currentTimeMillis() - last.time < 10 * 60 * 1000) return last
    if (providers.isEmpty()) return last
    val fresh = withTimeoutOrNull(20_000) {
        suspendCancellableCoroutine<Location?> { cont ->
            val listener = object : LocationListener {
                override fun onLocationChanged(location: Location) {
                    lm.removeUpdates(this)
                    if (cont.isActive) cont.resume(location)
                }
                override fun onProviderEnabled(provider: String) {}
                override fun onProviderDisabled(provider: String) {}
                @Deprecated("Needed on Android 9 and older")
                override fun onStatusChanged(provider: String?, status: Int, extras: Bundle?) {}
            }
            val provider = if (LocationManager.NETWORK_PROVIDER in providers) LocationManager.NETWORK_PROVIDER else providers.first()
            lm.requestLocationUpdates(provider, 0L, 0f, listener, Looper.getMainLooper())
            cont.invokeOnCancellation { lm.removeUpdates(listener) }
        }
    }
    return fresh ?: last
}
