@file:OptIn(ExperimentalMaterial3Api::class)

package com.geomarket.ai.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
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
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Send
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilledIconButton
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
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
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.geomarket.ai.BuildConfig
import com.geomarket.ai.engine.Advisor
import com.geomarket.ai.engine.AreaResult
import com.geomarket.ai.engine.Config
import com.geomarket.ai.engine.Engine
import com.geomarket.ai.report.Share
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

// =====================================================================================
// Compare
// =====================================================================================
@Composable
fun CompareScreen(state: AppState) {
    val cat = state.compareCategory
    val chosen = state.compare.toList()
    val load by produceState<Load<List<AreaResult>>>(Load.Loading, cat, chosen, state.dataVersion) {
        value = Load.Loading
        value = try {
            Load.Ok(withContext(Dispatchers.IO) { state.repo.analyzeAll(chosen, cat).first })
        } catch (e: Exception) {
            Load.Error(e.message ?: "Something went wrong.")
        }
    }

    Column(Modifier.fillMaxSize()) {
        GmTopBar("Compare areas", "Pick a business and up to 3 areas")
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp)) {
            Text("Business", style = MaterialTheme.typography.titleMedium)
            Row(Modifier.horizontalScroll(rememberScrollState()).padding(vertical = 8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Config.BUSINESS.keys.forEach { c ->
                    FilterChip(selected = c == cat, onClick = { state.compareCategory = c },
                        label = { Text("${Config.BUSINESS_ICONS[c]} $c") })
                }
            }
            Text("Areas (tap to add or remove, up to 3)", style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(top = 6.dp))
            listOf("Islamabad", "Rawalpindi").forEach { city ->
                Row(Modifier.horizontalScroll(rememberScrollState()).padding(vertical = 6.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Config.AREAS.filter { it.city == city }.forEach { a ->
                        FilterChip(
                            selected = a in chosen,
                            onClick = {
                                if (a in state.compare) state.compare.remove(a)
                                else {
                                    if (state.compare.size >= 3) state.compare.removeAt(0)
                                    state.compare.add(a)
                                }
                            },
                            label = { Text(a.shortName) },
                        )
                    }
                }
            }
            Spacer(Modifier.height(12.dp))
            when (val l = load) {
                is Load.Loading -> Box(Modifier.fillMaxWidth().padding(30.dp), contentAlignment = Alignment.Center) { CircularProgressIndicator() }
                is Load.Error -> Text(l.message, color = Brand.Red)
                is Load.Ok -> {
                    val rs = l.value
                    if (rs.isEmpty()) {
                        Text("Choose at least one area above.", color = MaterialTheme.colorScheme.onSurfaceVariant)
                    } else {
                        val best = rs.maxByOrNull { it.total }!!
                        GmCard {
                            Text("Best of these for a ${Engine.noun(cat, 1)}", style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant)
                            Text(best.area.shortName, style = MaterialTheme.typography.headlineSmall)
                            Spacer(Modifier.height(4.dp))
                            VerdictChip(best.verdict)
                        }
                        Spacer(Modifier.height(12.dp))
                        CompareTable(rs) { state.open(Screen.AreaDetail(it.area)) }
                    }
                }
            }
            Spacer(Modifier.height(24.dp))
        }
    }
}

@Composable
private fun CompareTable(rs: List<AreaResult>, onOpen: (AreaResult) -> Unit) {
    val rows: List<Pair<String, (AreaResult) -> String>> = listOf(
        "Rating" to { r: AreaResult -> "${r.total.toInt()}/100" },
        "Competitors" to { r: AreaResult -> "${r.nCompetitors}" },
        "Customer places" to { r: AreaResult -> "${Engine.customerCategories(r.category).sumOf { r.count(it) }}" },
        "Universities" to { r: AreaResult -> "${r.count("University")}" },
        "Offices" to { r: AreaResult -> "${r.count("Office")}" },
        "Bus stops" to { r: AreaResult -> "${r.count("Transit stop")}" },
        "Parking" to { r: AreaResult -> "${r.count("Parking")}" },
        "Best customers" to { r: AreaResult -> Advisor.segments(r).first().name },
    )
    GmCard {
        Row(Modifier.fillMaxWidth().padding(bottom = 8.dp)) {
            Spacer(Modifier.weight(1.2f))
            rs.forEach { r ->
                Column(Modifier.weight(1f), horizontalAlignment = Alignment.CenterHorizontally) {
                    Text(r.area.shortName, fontWeight = FontWeight.Bold, textAlign = TextAlign.Center, maxLines = 2,
                        overflow = TextOverflow.Ellipsis, style = MaterialTheme.typography.bodyMedium)
                    Spacer(Modifier.height(4.dp))
                    VerdictChip(r.verdict)
                }
            }
        }
        rows.forEach { (label, f) ->
            HorizontalDivider(color = MaterialTheme.colorScheme.outline.copy(alpha = 0.4f))
            Row(Modifier.fillMaxWidth().padding(vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(label, modifier = Modifier.weight(1.2f), style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant)
                rs.forEach { r ->
                    Text(f(r), modifier = Modifier.weight(1f), textAlign = TextAlign.Center, fontWeight = FontWeight.SemiBold,
                        style = MaterialTheme.typography.bodyMedium)
                }
            }
        }
        HorizontalDivider(color = MaterialTheme.colorScheme.outline.copy(alpha = 0.4f))
        Row(Modifier.fillMaxWidth().padding(top = 8.dp)) {
            Spacer(Modifier.weight(1.2f))
            rs.forEach { r ->
                OutlinedButton(onClick = { onOpen(r) }, modifier = Modifier.weight(1f).padding(2.dp),
                    contentPadding = PaddingValues(2.dp)) { Text("Open", fontSize = 13.sp) }
            }
        }
    }
}

// =====================================================================================
// Ask for advice
// =====================================================================================
@Composable
fun AskScreen(state: AppState) {
    val scope = rememberCoroutineScope()
    var input by remember { mutableStateOf("") }
    var thinking by remember { mutableStateOf(false) }
    val listState = rememberLazyListState()

    fun ask(q: String) {
        val question = q.trim()
        if (question.isEmpty() || thinking) return
        state.chat.add(ChatMessage(true, question))
        input = ""
        thinking = true
        scope.launch {
            val answer = withContext(Dispatchers.IO) {
                try {
                    Advisor.answer(question, state.category ?: "Café", state.lastArea) { c ->
                        state.repo.analyzeAll(Config.AREAS, c).first
                    }
                } catch (e: Exception) {
                    "Sorry, I couldn't load the map data. Check your internet connection and try again."
                }
            }
            state.chat.add(ChatMessage(false, answer))
            thinking = false
        }
    }

    LaunchedEffect(state.chat.size, thinking) {
        val n = state.chat.size + (if (thinking) 1 else 0) + 1
        if (n > 0) listState.animateScrollToItem(n - 1)
    }

    Column(Modifier.fillMaxSize()) {
        GmTopBar("Ask for advice", "Answers come only from GeoMarket's map data")
        LazyColumn(Modifier.weight(1f), state = listState, contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)) {
            item {
                GmCard {
                    Text("💬 Ask anything about where to open your business and how to attract customers.",
                        style = MaterialTheme.typography.bodyLarge)
                    Spacer(Modifier.height(10.dp))
                    Text("Try one:", style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Advisor.SAMPLE_QUESTIONS.forEach { q ->
                        AssistChip(onClick = { ask(q) }, label = { Text(q) }, modifier = Modifier.padding(top = 4.dp))
                    }
                }
            }
            items(state.chat) { m -> ChatBubble(m) }
            if (thinking) item {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    CircularProgressIndicator(Modifier.size(18.dp), strokeWidth = 2.dp)
                    Spacer(Modifier.width(10.dp))
                    Text("Looking at the data…", color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
        Row(
            Modifier.fillMaxWidth().background(MaterialTheme.colorScheme.surface).padding(10.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            OutlinedTextField(
                value = input,
                onValueChange = { input = it },
                modifier = Modifier.weight(1f),
                placeholder = { Text("e.g. Best area for a pharmacy?") },
                shape = RoundedCornerShape(24.dp),
                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Send),
                keyboardActions = KeyboardActions(onSend = { ask(input) }),
                maxLines = 3,
            )
            Spacer(Modifier.width(8.dp))
            FilledIconButton(onClick = { ask(input) }, enabled = input.isNotBlank() && !thinking, modifier = Modifier.size(52.dp)) {
                Icon(Icons.Filled.Send, contentDescription = "Send")
            }
        }
    }
}

@Composable
private fun ChatBubble(m: ChatMessage) {
    Box(Modifier.fillMaxWidth(), contentAlignment = if (m.fromUser) Alignment.CenterEnd else Alignment.CenterStart) {
        Text(
            rich(m.text),
            modifier = Modifier
                .widthIn(max = 320.dp)
                .clip(RoundedCornerShape(18.dp))
                .background(if (m.fromUser) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.surface)
                .padding(14.dp),
            color = if (m.fromUser) Color.White else MaterialTheme.colorScheme.onSurface,
            style = MaterialTheme.typography.bodyMedium,
        )
    }
}

// =====================================================================================
// More: help, data, about
// =====================================================================================
@Composable
fun MoreScreen(state: AppState) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var refreshing by remember { mutableStateOf(false) }
    var progress by remember { mutableStateOf("") }
    val summary by produceState("Checking…", state.dataVersion) {
        value = withContext(Dispatchers.IO) { runCatching { state.repo.sourceSummary() }.getOrDefault("No data loaded yet.") }
    }

    Column(Modifier.fillMaxSize()) {
        GmTopBar("More", "Help, data and about")
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp)) {
            SectionTitle("How to use GeoMarket")
            GmCard {
                Bullet("**1.** On **Find**, tap the business you want to open and the city.")
                Bullet("**2.** Tap **Show me the best places**: areas are ranked with simple reasons.")
                Bullet("**3.** Tap an area for its map, best customers, marketing plan and next steps.")
                Bullet("**4.** Share a **PDF report** or a WhatsApp summary from the area page.")
                Bullet("**5.** Use **Check where I am now**, or press and hold on the full map, to rate any spot.")
                Bullet("**6.** **Compare** puts up to 3 areas side by side; **Ask** answers your questions.")
            }

            SectionTitle("What the ratings mean")
            GmCard {
                Engine.VERDICT_LIST.forEach { v ->
                    Row(Modifier.padding(vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                        VerdictChip(v)
                        Spacer(Modifier.width(10.dp))
                        Text(v.meaning, style = MaterialTheme.typography.bodyMedium)
                    }
                }
                Text("Great spot is 70+, Good spot 55-69, Think twice 40-54, Not recommended below 40.",
                    style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(top = 6.dp))
            }

            SectionTitle("How the rating works")
            GmCard {
                Text("GeoMarket looks at everything on the map within 1 km of each area's centre and scores five things:",
                    style = MaterialTheme.typography.bodyMedium)
                Config.FACTOR_LABELS.forEach { (k, label) -> Bullet("$label: ${Config.DEFAULT_WEIGHTS.getValue(k).toInt()}%") }
                Text("The first few offices or colleges nearby count the most; extra ones add less. If no competitors are on the map, " +
                    "the rating is capped, because that can also mean no demand.", style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant)
            }

            SectionTitle("Map data")
            GmCard {
                Text(summary, style = MaterialTheme.typography.bodyMedium)
                Spacer(Modifier.height(4.dp))
                Text("The app has real OpenStreetMap data built in, so it works without internet. Refresh to download the latest map data.",
                    style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Spacer(Modifier.height(10.dp))
                Button(
                    onClick = {
                        refreshing = true
                        scope.launch {
                            val (ok, failed) = withContext(Dispatchers.IO) {
                                state.repo.refreshAll { i, n -> scope.launch { progress = "Downloading $i of $n areas…" } }
                            }
                            state.repo.clearMemory()
                            state.dataVersion++
                            progress = if (failed == 0) "Updated all $ok areas." else "Updated $ok areas; $failed failed. Check your internet and try again."
                            refreshing = false
                        }
                    },
                    enabled = !refreshing,
                    modifier = Modifier.fillMaxWidth().height(50.dp),
                ) { Text(if (refreshing) "Refreshing…" else "🔄  Refresh map data") }
                if (progress.isNotEmpty()) Text(progress, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(top = 8.dp))
            }

            SectionTitle("Good to know")
            GmCard {
                Bullet("Map data comes from OpenStreetMap, a free public map. Some small shops are missing, so treat results as a guide.")
                Bullet("GeoMarket does not know rent, footfall or income, and never guesses them.")
                Bullet("Always visit an area, count passers-by and ask about rent before you decide.")
                Bullet("Area centres are approximate.")
            }

            SectionTitle("Website")
            OutlinedButton(onClick = { Share.openUrl(context, "https://geomarket-pk.streamlit.app") },
                modifier = Modifier.fillMaxWidth().height(50.dp)) { Text("🌐  Open the GeoMarket website") }

            Text("GeoMarket ${BuildConfig.VERSION_NAME}\nMap data © OpenStreetMap contributors (ODbL) · Map tiles © OpenStreetMap",
                style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
                textAlign = TextAlign.Center, modifier = Modifier.fillMaxWidth().padding(vertical = 24.dp))
        }
    }
}
