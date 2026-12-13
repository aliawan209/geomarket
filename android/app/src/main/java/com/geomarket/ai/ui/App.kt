package com.geomarket.ai.ui

import android.app.Activity
import androidx.activity.compose.BackHandler
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.List
import androidx.compose.material.icons.filled.Menu
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Send
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import com.geomarket.ai.data.Repository

@Composable
fun GeoMarketApp() {
    val context = LocalContext.current
    val state = remember { AppState(Repository(context.applicationContext)) }

    BackHandler(enabled = true) {
        if (!state.back()) (context as? Activity)?.finish()
    }

    GeoMarketTheme {
        val screen = state.current
        Scaffold(
            containerColor = MaterialTheme.colorScheme.background,
            bottomBar = { if (screen !is Screen.FullMap) BottomBar(state) },
        ) { pad ->
            Box(Modifier.fillMaxSize().padding(pad)) {
                AnimatedContent(
                    targetState = screen,
                    transitionSpec = { fadeIn() togetherWith fadeOut() },
                    label = "screen",
                ) { s ->
                    when (s) {
                        Screen.Find -> FindScreen(state)
                        Screen.Results -> ResultsScreen(state)
                        is Screen.AreaDetail -> AreaScreen(state, s.area)
                        is Screen.FullMap -> FullMapScreen(state, s.area)
                        Screen.Compare -> CompareScreen(state)
                        Screen.Ask -> AskScreen(state)
                        Screen.More -> MoreScreen(state)
                    }
                }
            }
        }
    }
}

@Composable
private fun BottomBar(state: AppState) {
    NavigationBar(containerColor = MaterialTheme.colorScheme.surface) {
        Tab.entries.forEach { t ->
            NavigationBarItem(
                selected = state.tab == t,
                onClick = { state.selectTab(t) },
                icon = {
                    Icon(
                        when (t) {
                            Tab.FIND -> Icons.Filled.Search
                            Tab.COMPARE -> Icons.Filled.List
                            Tab.ASK -> Icons.Filled.Send
                            Tab.MORE -> Icons.Filled.Menu
                        },
                        contentDescription = t.label,
                    )
                },
                label = { Text(t.label) },
                colors = NavigationBarItemDefaults.colors(
                    selectedIconColor = MaterialTheme.colorScheme.onPrimary,
                    indicatorColor = MaterialTheme.colorScheme.primary,
                    selectedTextColor = MaterialTheme.colorScheme.primary,
                ),
            )
        }
    }
}
