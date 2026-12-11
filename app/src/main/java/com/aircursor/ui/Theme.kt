package com.aircursor.ui

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp

/** AirCursor brand colours (the same as the app icons). */
object Brand {
    val Indigo = Color(0xFFA33714)
    val Violet = Color(0xFFA4492D)
    val Sky = Color(0xFF236575)
    val Success = Color(0xFF16A34A)
    val Warning = Color(0xFFD97706)
    val Danger = Color(0xFFDC2626)
    val handGradient = Brush.linearGradient(listOf(Indigo, Violet))
    val pcGradient = Brush.linearGradient(listOf(Sky, Indigo))
}

private val LightColors = lightColorScheme(
    primary = Color(0xFFA93810),
    onPrimary = Color.White,
    primaryContainer = Color(0xFFFFE0CF),
    onPrimaryContainer = Color(0xFF361407),
    secondary = Color(0xFF236575),
    onSecondary = Color.White,
    secondaryContainer = Color(0xFFD5EFF0),
    onSecondaryContainer = Color(0xFF082F49),
    tertiary = Color(0xFFA4492D),
    onTertiary = Color.White,
    tertiaryContainer = Color(0xFFF9E4D7),
    onTertiaryContainer = Color(0xFF3D2114),
    background = Color(0xFFF5F2ED),
    onBackground = Color(0xFF1D211E),
    surface = Color.White,
    onSurface = Color(0xFF1D211E),
    surfaceVariant = Color(0xFFEBE8E2),
    onSurfaceVariant = Color(0xFF555D59),
    outline = Color(0xFF9D9F98),
    outlineVariant = Color(0xFFE7EBE7),
    error = Color(0xFFDC2626),
    onError = Color.White,
    errorContainer = Color(0xFFFEE2E2),
    onErrorContainer = Color(0xFF7F1D1D),
)

private val DarkColors = darkColorScheme(
    primary = Color(0xFFFF9963),
    onPrimary = Color(0xFF361407),
    primaryContainer = Color(0xFF62311D),
    onPrimaryContainer = Color(0xFFFFE0CF),
    secondary = Color(0xFF89DADD),
    onSecondary = Color(0xFF082F49),
    secondaryContainer = Color(0xFF25454B),
    onSecondaryContainer = Color(0xFFD5EFF0),
    tertiary = Color(0xFFE8BE92),
    onTertiary = Color(0xFF3D2114),
    tertiaryContainer = Color(0xFF4C3527),
    onTertiaryContainer = Color(0xFFF9E4D7),
    background = Color(0xFF101413),
    onBackground = Color(0xFFE7EBE7),
    surface = Color(0xFF191D1C),
    onSurface = Color(0xFFE7EBE7),
    surfaceVariant = Color(0xFF252C29),
    onSurfaceVariant = Color(0xFFB6BEB8),
    outline = Color(0xFF79827D),
    outlineVariant = Color(0xFF39423E),
    error = Color(0xFFF87171),
    onError = Color(0xFF450A0A),
    errorContainer = Color(0xFF7F1D1D),
    onErrorContainer = Color(0xFFFEE2E2),
)

private val AppShapes = Shapes(
    extraSmall = RoundedCornerShape(8.dp),
    small = RoundedCornerShape(12.dp),
    medium = RoundedCornerShape(16.dp),
    large = RoundedCornerShape(24.dp),
    extraLarge = RoundedCornerShape(28.dp),
)

@Composable
fun AirCursorTheme(content: @Composable () -> Unit) {
    val mode by UiPrefs.theme.collectAsState()
    val dark = when (mode) {
        UiPrefs.ThemeMode.LIGHT -> false
        UiPrefs.ThemeMode.DARK -> true
        UiPrefs.ThemeMode.SYSTEM -> isSystemInDarkTheme()
    }
    MaterialTheme(
        colorScheme = if (dark) DarkColors else LightColors,
        shapes = AppShapes,
        content = content,
    )
}
