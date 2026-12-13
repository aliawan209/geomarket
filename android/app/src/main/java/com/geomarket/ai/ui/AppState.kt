package com.geomarket.ai.ui

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import com.geomarket.ai.data.Repository
import com.geomarket.ai.engine.Area
import com.geomarket.ai.engine.Config

enum class Tab(val label: String) { FIND("Find"), COMPARE("Compare"), ASK("Ask"), MORE("More") }

sealed class Screen {
    data object Find : Screen()
    data object Results : Screen()
    data class AreaDetail(val area: Area) : Screen()
    data class FullMap(val area: Area) : Screen()
    data object Compare : Screen()
    data object Ask : Screen()
    data object More : Screen()
}

data class ChatMessage(val fromUser: Boolean, val text: String)

val CITY_CHOICES = listOf("Both cities", "Islamabad", "Rawalpindi")

/** Everything the screens share. Survives tab switches. */
class AppState(val repo: Repository) {
    var category by mutableStateOf<String?>(null)
    var city by mutableStateOf(CITY_CHOICES[0])
    var tab by mutableStateOf(Tab.FIND)
        private set
    val stack = mutableStateListOf<Screen>(Screen.Find)
    val chat = mutableStateListOf<ChatMessage>()
    val compare = mutableStateListOf(Config.AREAS[3], Config.AREAS[0], Config.AREAS[7]) // Blue Area, F-6, Saddar
    var compareCategory by mutableStateOf("Café")
    var lastArea by mutableStateOf<Area?>(null)
    var dataVersion by mutableIntStateOf(0)

    val current: Screen get() = stack.last()

    fun areasForCity(): List<Area> = when (city) {
        "Islamabad" -> Config.AREAS.filter { it.city == "Islamabad" }
        "Rawalpindi" -> Config.AREAS.filter { it.city == "Rawalpindi" }
        else -> Config.AREAS
    }

    fun open(screen: Screen) {
        if (screen is Screen.AreaDetail) lastArea = screen.area
        stack.add(screen)
    }

    /** Returns false when there is nothing to go back to (the app should close). */
    fun back(): Boolean {
        if (stack.size > 1) {
            stack.removeAt(stack.lastIndex)
            return true
        }
        if (tab != Tab.FIND) {
            selectTab(Tab.FIND)
            return true
        }
        return false
    }

    fun selectTab(t: Tab) {
        tab = t
        stack.clear()
        stack.add(
            when (t) {
                Tab.FIND -> Screen.Find
                Tab.COMPARE -> Screen.Compare
                Tab.ASK -> Screen.Ask
                Tab.MORE -> Screen.More
            }
        )
    }
}
