package com.geomarket.ai.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowBack
import androidx.compose.material.icons.filled.Share
import androidx.compose.material3.Button
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.FilterChip
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.geomarket.ai.engine.Advisor
import com.geomarket.ai.engine.Area
import com.geomarket.ai.engine.AreaResult
import com.geomarket.ai.engine.Config
import com.geomarket.ai.engine.Engine
import com.geomarket.ai.report.Share
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.util.Locale

sealed class Load<out T> {
    data object Loading : Load<Nothing>()
    data class Ok<T>(val value: T) : Load<T>()
    data class Error(val message: String) : Load<Nothing>()
}

// =====================================================================================
// Results: all areas ranked
// =====================================================================================
@Composable
fun ResultsScreen(state: AppState) {
    val cat = state.category ?: state.compareCategory
    var retry by remember { mutableIntStateOf(0) }
    val load by produceState<Load<Pair<List<AreaResult>, Int>>>(Load.Loading, cat, state.city, state.dataVersion, retry) {
        value = Load.Loading
        value = try {
            Load.Ok(withContext(Dispatchers.IO) { state.repo.analyzeAll(state.areasForCity(), cat) })
        } catch (e: Exception) {
            Load.Error(e.message ?: "Something went wrong.")
        }
    }

    Column(Modifier.fillMaxSize()) {
        GmTopBar("Best places for a ${Engine.noun(cat, 1)}", state.city, onBack = { state.back() })
        when (val l = load) {
            is Load.Loading -> LoadingBox("Checking ${state.areasForCity().size} areas…")
            is Load.Error -> ErrorBox(l.message) { retry++ }
            is Load.Ok -> {
                val (results, failed) = l.value
                if (results.isEmpty()) {
                    ErrorBox("Couldn't load map data. Connect to the internet and try again.") { retry++ }
                    return@Column
                }
                val ranked = results.sortedByDescending { it.total }
                val best = ranked.first()
                LazyColumn(contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    item {
                        Column(
                            Modifier.fillMaxWidth().clip(MaterialTheme.shapes.medium).background(heroBrush).padding(18.dp),
                        ) {
                            Text("${Config.BUSINESS_ICONS[cat] ?: ""}  YOUR ANSWER", color = Color(0xFF5EEAD4), fontWeight = FontWeight.Bold, fontSize = 12.sp)
                            Spacer(Modifier.height(6.dp))
                            Text("The best area for a ${Engine.noun(cat, 1)} is ${best.area.shortName}",
                                color = Color.White, style = MaterialTheme.typography.headlineSmall)
                            Spacer(Modifier.height(6.dp))
                            Text(best.verdict.meaning, color = Color(0xFFCBD5E1), style = MaterialTheme.typography.bodyMedium)
                        }
                    }
                    item {
                        Text("Tap any area for its map, customers and marketing plan.",
                            style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    itemsIndexed(ranked) { i, r ->
                        AreaCard(i + 1, r) { state.open(Screen.AreaDetail(r.area)) }
                    }
                    item {
                        if (failed > 0) {
                            Text("$failed area(s) couldn't be loaded. Connect to the internet and refresh in More.",
                                color = Brand.Amber, style = MaterialTheme.typography.bodyMedium)
                        }
                        Text("Ratings are a guide based on public map data (© OpenStreetMap contributors), not a guarantee. " +
                            "Some shops may be missing from the map, and rent or footfall are not included. Always visit before you decide.",
                            style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(top = 8.dp, bottom = 16.dp))
                    }
                }
            }
        }
    }
}

@Composable
private fun AreaCard(rank: Int, r: AreaResult, onClick: () -> Unit) {
    GmCard(Modifier.clickable(onClick = onClick)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(
                Modifier.size(34.dp).clip(CircleShape)
                    .background(if (rank <= 3) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.surfaceVariant),
                contentAlignment = Alignment.Center,
            ) {
                Text("$rank", fontWeight = FontWeight.Bold,
                    color = if (rank <= 3) Color.White else MaterialTheme.colorScheme.onSurfaceVariant)
            }
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Text(r.area.shortName, style = MaterialTheme.typography.titleLarge)
                Text(r.area.city, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            VerdictChip(r.verdict)
        }
        Spacer(Modifier.height(10.dp))
        RatingBar(r.total, verdictColor(r.verdict))
        Spacer(Modifier.height(6.dp))
        r.reasons.forEach { ReasonRow(it) }
        Text("See details  →", color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.SemiBold,
            modifier = Modifier.padding(top = 6.dp))
    }
}

// =====================================================================================
// One area in detail
// =====================================================================================
@Composable
private fun rememberAreaResult(state: AppState, area: Area, cat: String, retry: Int): Load<AreaResult> {
    val load by produceState<Load<AreaResult>>(Load.Loading, area, cat, state.dataVersion, retry) {
        value = Load.Loading
        value = try {
            Load.Ok(withContext(Dispatchers.IO) { state.repo.analyze(area, cat) })
        } catch (e: Exception) {
            Load.Error(e.message ?: "Something went wrong.")
        }
    }
    return load
}

@Composable
fun AreaScreen(state: AppState, area: Area) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val cat = state.category ?: state.compareCategory
    var retry by remember { mutableIntStateOf(0) }
    val load = rememberAreaResult(state, area, cat, retry)
    val result = (load as? Load.Ok)?.value

    Column(Modifier.fillMaxSize()) {
        GmTopBar(area.shortName, "${Config.BUSINESS_ICONS[cat] ?: ""} $cat · ${area.city}", onBack = { state.back() }) {
            if (result != null) {
                IconButton(onClick = {
                    scope.launch {
                        val file = withContext(Dispatchers.IO) { Share.buildPdf(context, result) }
                        Share.shareFile(context, result, file)
                    }
                }) { Icon(Icons.Filled.Share, contentDescription = "Share report") }
            }
        }
        when (load) {
            is Load.Loading -> LoadingBox(if (area.custom) "Downloading map data for this spot…\nThis needs internet." else "Analysing ${area.shortName}…")
            is Load.Error -> ErrorBox(load.message) { retry++ }
            is Load.Ok -> AreaContent(state, load.value)
        }
    }
}

@Composable
private fun AreaContent(state: AppState, r: AreaResult) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var sharing by remember { mutableStateOf(false) }
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
        Box(Modifier.fillMaxWidth().height(230.dp)) {
            PlacesMap(r, interactive = false, modifier = Modifier.fillMaxSize())
            FilledTonalButton(
                onClick = { state.open(Screen.FullMap(r.area)) },
                modifier = Modifier.align(Alignment.BottomEnd).padding(10.dp),
            ) { Text("Open full map") }
        }
        Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            LegendDot(Brand.Red, "Competitors")
            Spacer(Modifier.width(14.dp))
            LegendDot(Brand.Blue, "Places that bring customers")
        }

        Column(Modifier.padding(horizontal = 16.dp)) {
            GmCard {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    VerdictChip(r.verdict, big = true)
                    Spacer(Modifier.width(12.dp))
                    Text("${r.total.toInt()}/100", style = MaterialTheme.typography.headlineMedium)
                }
                Spacer(Modifier.height(10.dp))
                RatingBar(r.total, verdictColor(r.verdict))
                Spacer(Modifier.height(8.dp))
                Text(r.verdict.meaning, style = MaterialTheme.typography.bodyLarge)
                if (r.area.custom) {
                    Text("Checked ${String.format(Locale.US, "%.4f, %.4f", r.area.lat, r.area.lon)} · ${r.radiusM} m around it",
                        style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(top = 6.dp))
                }
            }

            SectionTitle("Key numbers within ${r.radiusM / 1000.0} km")
            val customerPlaces = Engine.customerCategories(r.category).sumOf { r.count(it) }
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                StatTile("🏪", "${r.nCompetitors}", "Competitors", Modifier.weight(1f))
                StatTile("👥", "$customerPlaces", "Customer places", Modifier.weight(1f))
            }
            Spacer(Modifier.height(10.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                StatTile("🚌", "${r.count("Transit stop")}", "Bus stops", Modifier.weight(1f))
                StatTile("🅿️", "${r.count("Parking")}", "Parking areas", Modifier.weight(1f))
            }

            SectionTitle("Why")
            GmCard { r.reasons.forEach { ReasonRow(it) } }

            SectionTitle("Your best customers")
            Advisor.segments(r).forEachIndexed { i, s ->
                GmCard(Modifier.padding(bottom = 10.dp)) {
                    Text("${i + 1}. ${s.name}", style = MaterialTheme.typography.titleMedium)
                    Text("Because nearby: ${s.drivers}", style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Spacer(Modifier.height(6.dp))
                    Bullet("**What they want:** ${s.needs}")
                    Bullet("**How to reach them:** ${s.tactics}")
                }
            }

            val p = Advisor.positioning(r)
            SectionTitle("How to stand out")
            GmCard {
                Text(p.name, style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.primary)
                Spacer(Modifier.height(4.dp))
                Text(p.text, style = MaterialTheme.typography.bodyMedium)
                Spacer(Modifier.height(6.dp))
                Advisor.differentiation(r).forEach { Bullet(it) }
            }

            SectionTitle("Marketing plan")
            GmCard { Advisor.MIX[r.category].orEmpty().forEach { (k, v) -> Bullet("**$k:** $v") } }

            if (r.competitors.isNotEmpty()) {
                SectionTitle("Nearest competitors")
                GmCard {
                    r.competitors.take(6).forEach { c ->
                        Row(Modifier.fillMaxWidth().padding(vertical = 5.dp)) {
                            Text(c.name, modifier = Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium)
                            Text("${c.distanceM.toInt()} m", fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                    Text("Visit them: check prices, how busy they are and their reviews.",
                        style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }

            SectionTitle("How the rating is built")
            GmCard {
                r.factors.forEach { f ->
                    Text("${f.label} · ${f.weight.toInt()}%", style = MaterialTheme.typography.bodyMedium)
                    RatingBar(f.score, MaterialTheme.colorScheme.primary, Modifier.padding(bottom = 8.dp))
                }
                Text("Data confidence: ${r.confidence} (${r.places.size} mapped places).",
                    style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }

            SectionTitle("What to do next")
            GmCard { Engine.NEXT_STEPS.forEachIndexed { i, s -> Bullet("**${i + 1}.** $s") } }

            Spacer(Modifier.height(18.dp))
            Button(
                onClick = {
                    sharing = true
                    scope.launch {
                        val file = withContext(Dispatchers.IO) { Share.buildPdf(context, r) }
                        Share.shareFile(context, r, file)
                        sharing = false
                    }
                },
                enabled = !sharing,
                modifier = Modifier.fillMaxWidth().height(54.dp),
            ) { Text(if (sharing) "Preparing report…" else "📄  Share PDF report") }
            Spacer(Modifier.height(10.dp))
            OutlinedButton(onClick = { Share.shareText(context, Share.summaryText(r)) }, modifier = Modifier.fillMaxWidth().height(50.dp)) {
                Text("💬  Send summary (WhatsApp, SMS…)")
            }
            Spacer(Modifier.height(10.dp))
            OutlinedButton(onClick = { Share.openInMaps(context, r.area.lat, r.area.lon, r.area.shortName) },
                modifier = Modifier.fillMaxWidth().height(50.dp)) { Text("🧭  Directions in Google Maps") }
            if (!r.area.custom) {
                Spacer(Modifier.height(10.dp))
                OutlinedButton(onClick = {
                    if (r.area !in state.compare) {
                        if (state.compare.size >= 3) state.compare.removeAt(0)
                        state.compare.add(r.area)
                    }
                    state.compareCategory = r.category
                    state.selectTab(Tab.COMPARE)
                }, modifier = Modifier.fillMaxWidth().height(50.dp)) { Text("⚖️  Compare with other areas") }
            }
            Text("Data: ${r.source}, dated ${r.retrievedAt.take(10)} · © OpenStreetMap contributors",
                style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(top = 16.dp, bottom = 24.dp))
        }
    }
}

@Composable
private fun LegendDot(color: Color, label: String) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.size(12.dp).clip(CircleShape).background(color))
        Spacer(Modifier.width(6.dp))
        Text(label, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

// =====================================================================================
// Full-screen map
// =====================================================================================
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun FullMapScreen(state: AppState, area: Area) {
    val cat = state.category ?: state.compareCategory
    val load = rememberAreaResult(state, area, cat, 0)
    var showCompetitors by remember { mutableStateOf(true) }
    var showCustomers by remember { mutableStateOf(true) }

    Box(Modifier.fillMaxSize()) {
        when (load) {
            is Load.Loading -> LoadingBox("Loading map…")
            is Load.Error -> ErrorBox(load.message)
            is Load.Ok -> PlacesMap(
                load.value, interactive = true, modifier = Modifier.fillMaxSize(),
                showCompetitors = showCompetitors, showCustomers = showCustomers,
                onLongPress = { lat, lon ->
                    state.open(Screen.AreaDetail(Area(String.format(Locale.US, "Spot %.4f, %.4f", lat, lon),
                        "Chosen on the map", lat, lon, custom = true)))
                },
            )
        }
        Surface(
            modifier = Modifier.align(Alignment.TopStart).padding(12.dp).fillMaxWidth(),
            shape = MaterialTheme.shapes.medium,
            shadowElevation = 6.dp,
            color = MaterialTheme.colorScheme.surface.copy(alpha = 0.96f),
        ) {
            Column(Modifier.padding(start = 4.dp, end = 12.dp, top = 4.dp, bottom = 10.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    IconButton(onClick = { state.back() }) { Icon(Icons.Filled.ArrowBack, contentDescription = "Back") }
                    Column {
                        Text(area.shortName, style = MaterialTheme.typography.titleMedium)
                        Text("Tap a dot for its name · press and hold to check any spot",
                            style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
                Row(Modifier.padding(start = 8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(selected = showCompetitors, onClick = { showCompetitors = !showCompetitors },
                        label = { Text("🔴 Competitors") })
                    FilterChip(selected = showCustomers, onClick = { showCustomers = !showCustomers },
                        label = { Text("🔵 Customer places") })
                }
            }
        }
    }
}
