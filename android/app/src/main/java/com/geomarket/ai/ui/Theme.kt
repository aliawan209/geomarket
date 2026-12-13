package com.geomarket.ai.ui

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.foundation.shape.RoundedCornerShape

object Brand {
    val Navy = Color(0xFF0B1F3A)
    val Navy2 = Color(0xFF183B66)
    val Teal = Color(0xFF0FA3B1)
    val TealDark = Color(0xFF0B7C87)
    val Green = Color(0xFF16A34A)
    val Amber = Color(0xFFF59E0B)
    val Red = Color(0xFFDC2626)
    val Blue = Color(0xFF2563EB)
    val Slate = Color(0xFF64748B)
}

private val Light = lightColorScheme(
    primary = Brand.Teal,
    onPrimary = Color.White,
    primaryContainer = Color(0xFFCCF2F5),
    onPrimaryContainer = Brand.Navy,
    secondary = Brand.Navy,
    onSecondary = Color.White,
    secondaryContainer = Color(0xFFE3EAF4),
    onSecondaryContainer = Brand.Navy,
    background = Color(0xFFF5F7FA),
    onBackground = Color(0xFF0F172A),
    surface = Color.White,
    onSurface = Color(0xFF0F172A),
    surfaceVariant = Color(0xFFEEF2F7),
    onSurfaceVariant = Color(0xFF475569),
    outline = Color(0xFFCBD5E1),
)

private val Dark = darkColorScheme(
    primary = Color(0xFF2CC5D3),
    onPrimary = Color(0xFF00363C),
    primaryContainer = Color(0xFF0B4E57),
    onPrimaryContainer = Color(0xFFCCF2F5),
    secondary = Color(0xFF9DB7DA),
    onSecondary = Brand.Navy,
    secondaryContainer = Color(0xFF1E3554),
    onSecondaryContainer = Color(0xFFE3EAF4),
    background = Color(0xFF0B1220),
    onBackground = Color(0xFFE2E8F0),
    surface = Color(0xFF111A2B),
    onSurface = Color(0xFFE2E8F0),
    surfaceVariant = Color(0xFF1B2638),
    onSurfaceVariant = Color(0xFFA7B4C7),
    outline = Color(0xFF334155),
)

private val AppTypography = Typography(
    headlineMedium = TextStyle(fontSize = 26.sp, fontWeight = FontWeight.ExtraBold, lineHeight = 32.sp),
    headlineSmall = TextStyle(fontSize = 22.sp, fontWeight = FontWeight.Bold, lineHeight = 28.sp),
    titleLarge = TextStyle(fontSize = 20.sp, fontWeight = FontWeight.Bold, lineHeight = 26.sp),
    titleMedium = TextStyle(fontSize = 17.sp, fontWeight = FontWeight.SemiBold, lineHeight = 23.sp),
    bodyLarge = TextStyle(fontSize = 16.sp, lineHeight = 23.sp),
    bodyMedium = TextStyle(fontSize = 15.sp, lineHeight = 21.sp),
    labelLarge = TextStyle(fontSize = 15.sp, fontWeight = FontWeight.SemiBold),
)

private val AppShapes = Shapes(
    small = RoundedCornerShape(10.dp),
    medium = RoundedCornerShape(16.dp),
    large = RoundedCornerShape(22.dp),
)

@Composable
fun GeoMarketTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = if (isSystemInDarkTheme()) Dark else Light,
        typography = AppTypography,
        shapes = AppShapes,
        content = content,
    )
}
