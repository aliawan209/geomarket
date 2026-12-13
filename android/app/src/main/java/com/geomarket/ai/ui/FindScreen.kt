package com.geomarket.ai.ui

import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import com.geomarket.ai.engine.Area
import com.geomarket.ai.engine.Config
import kotlinx.coroutines.launch

@Composable
fun FindScreen(state: AppState) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var locating by remember { mutableStateOf(false) }
    var message by remember { mutableStateOf<String?>(null) }

    fun locateNow() {
        scope.launch {
            locating = true
            val loc = currentLocation(context)
            locating = false
            if (loc == null) {
                message = "Couldn't find your location. Turn on Location in your phone settings, step outside or near a window, and try again."
            } else {
                state.open(Screen.AreaDetail(Area("My location", "Your current location", loc.latitude, loc.longitude, custom = true)))
            }
        }
    }

    val permissionLauncher = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { granted ->
        if (granted.values.any { it }) locateNow()
        else message = "GeoMarket needs location permission only to check the spot where you are standing. You can still use everything else."
    }

    fun onCheckHere() {
        if (state.category == null) {
            message = "First tap the type of business you want to open (step 1), then check your location."
            return
        }
        val fine = ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED
        val coarse = ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED
        if (fine || coarse) locateNow()
        else permissionLauncher.launch(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION))
    }

    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
        // Hero
        Column(Modifier.fillMaxWidth().background(heroBrush).padding(start = 20.dp, end = 20.dp, top = 28.dp, bottom = 26.dp)) {
            Text("📍 GEOMARKET · ISLAMABAD & RAWALPINDI", color = Color(0xFF5EEAD4), fontWeight = FontWeight.Bold, fontSize = 12.sp, letterSpacing = 1.2.sp)
            Spacer(Modifier.height(10.dp))
            Text("Where should I open my business?", color = Color.White, style = MaterialTheme.typography.headlineMedium)
            Spacer(Modifier.height(8.dp))
            Text("Answer 2 quick questions. GeoMarket checks competitors, customers and transport in 12 areas and shows you the best places.",
                color = Color(0xFFCBD5E1), style = MaterialTheme.typography.bodyLarge)
        }

        Column(Modifier.padding(16.dp)) {
            StepLabel("1", "What business do you want to open?")
            Config.BUSINESS.keys.chunked(2).forEach { row ->
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    row.forEach { cat ->
                        BusinessCard(cat, selected = state.category == cat, modifier = Modifier.weight(1f)) {
                            state.category = cat
                            state.compareCategory = cat
                        }
                    }
                }
                Spacer(Modifier.height(10.dp))
            }

            StepLabel("2", "Where are you looking?")
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                CITY_CHOICES.forEach { c ->
                    Pill(c, selected = state.city == c, modifier = Modifier.weight(1f)) { state.city = c }
                }
            }

            Spacer(Modifier.height(20.dp))
            Button(
                onClick = { state.open(Screen.Results) },
                enabled = state.category != null,
                modifier = Modifier.fillMaxWidth().height(58.dp),
                shape = MaterialTheme.shapes.medium,
            ) {
                Text(if (state.category == null) "Choose a business first" else "Show me the best places  →", fontSize = 17.sp)
            }

            Spacer(Modifier.height(22.dp))
            GmCard {
                Text("📍 Already have a shop in mind?", style = MaterialTheme.typography.titleMedium)
                Spacer(Modifier.height(4.dp))
                Text("Stand at the spot and check how it rates. Needs location on and internet.",
                    style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Spacer(Modifier.height(12.dp))
                OutlinedButton(onClick = { onCheckHere() }, enabled = !locating, modifier = Modifier.fillMaxWidth().height(50.dp)) {
                    if (locating) {
                        CircularProgressIndicator(Modifier.size(20.dp), strokeWidth = 2.dp)
                        Spacer(Modifier.width(10.dp))
                        Text("Finding your location…")
                    } else {
                        Text("Check where I am now")
                    }
                }
            }
            Spacer(Modifier.height(12.dp))
            Text("Tip: on the full map you can also press and hold any spot to check it.",
                style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
                textAlign = TextAlign.Center, modifier = Modifier.fillMaxWidth())
            Spacer(Modifier.height(24.dp))
        }
    }

    message?.let { m ->
        AlertDialog(
            onDismissRequest = { message = null },
            confirmButton = { TextButton(onClick = { message = null }) { Text("OK") } },
            text = { Text(m, style = MaterialTheme.typography.bodyLarge) },
        )
    }
}

@Composable
private fun StepLabel(n: String, text: String) {
    Row(Modifier.padding(top = 8.dp, bottom = 12.dp), verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.size(28.dp).clip(CircleShape).background(MaterialTheme.colorScheme.primary), contentAlignment = Alignment.Center) {
            Text(n, color = Color.White, fontWeight = FontWeight.Bold)
        }
        Spacer(Modifier.width(10.dp))
        Text(text, style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.onBackground)
    }
}

@Composable
private fun BusinessCard(cat: String, selected: Boolean, modifier: Modifier, onClick: () -> Unit) {
    val border = if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outline.copy(alpha = 0.5f)
    Column(
        modifier
            .clip(MaterialTheme.shapes.medium)
            .background(if (selected) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surface)
            .border(if (selected) 2.dp else 1.dp, border, MaterialTheme.shapes.medium)
            .clickable(onClick = onClick)
            .padding(vertical = 16.dp, horizontal = 12.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text(Config.BUSINESS_ICONS[cat] ?: "🏪", fontSize = 30.sp)
        Spacer(Modifier.height(6.dp))
        Text(cat, style = MaterialTheme.typography.titleMedium,
            color = if (selected) MaterialTheme.colorScheme.onPrimaryContainer else MaterialTheme.colorScheme.onSurface,
            textAlign = TextAlign.Center)
        if (selected) Text("✓ Selected", color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.Bold, fontSize = 12.sp)
    }
}

@Composable
fun Pill(text: String, selected: Boolean, modifier: Modifier = Modifier, onClick: () -> Unit) {
    Button(
        onClick = onClick,
        modifier = modifier.height(48.dp),
        shape = MaterialTheme.shapes.large,
        colors = if (selected) ButtonDefaults.buttonColors()
        else ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.surface, contentColor = MaterialTheme.colorScheme.onSurface),
        border = if (selected) null else androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outline),
        contentPadding = androidx.compose.foundation.layout.PaddingValues(horizontal = 6.dp),
    ) { Text(text, maxLines = 1, fontSize = 14.sp) }
}
