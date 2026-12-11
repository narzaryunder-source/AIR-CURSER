package com.aircursor.ui

import android.content.Intent
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.aircursor.R
import com.aircursor.cloudpc.CloudPcDesktop
import com.aircursor.cloudpc.CloudPcDesktopActivity
import com.aircursor.cloudpc.CloudPcEngine
import kotlin.math.abs
import kotlin.math.sin

@Composable
internal fun StudioCard(onSetup: () -> Unit) {
    val context = LocalContext.current
    val installed = CloudPcEngine.isReady(context) && CloudPcDesktop.isInstalled(context)
    val copper = Color(0xFFFF965E)
    Box(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(18.dp)).background(Color(0xFF151B19))
            .clickable(role = Role.Button, onClickLabel = if (installed) "Open Audacity" else "Set up AirCursor PC") {
                if (installed) context.startActivity(Intent(context, CloudPcDesktopActivity::class.java)
                    .setAction(CloudPcDesktopActivity.OPEN_AUDACITY)) else onSetup()
            },
    ) {
        Canvas(Modifier.matchParentSize()) {
            val left = size.width * .68f
            val width = size.width - left
            val mid = size.height * .46f
            for (i in 0..42) {
                val x = left + width * i / 42
                val phase = i / 42f
                val envelope = sin(phase * Math.PI).toFloat()
                val peak = size.height * (.025f + .31f * envelope * abs(sin(i * .69f) * .72f + sin(i * .23f) * .28f))
                drawLine(copper.copy(alpha = .83f), Offset(x, mid - peak), Offset(x, mid + peak), width / 72)
            }
        }
        Column(Modifier.fillMaxWidth(.67f).padding(start = 22.dp, top = 23.dp, bottom = 21.dp)) {
            Text("Audacity", style = MaterialTheme.typography.headlineLarge, fontWeight = FontWeight.Black, color = Color.White)
            Text("Multitrack audio editor", style = MaterialTheme.typography.bodyMedium, color = Color(0xFFC3CFC6))
            Spacer(Modifier.height(21.dp))
            Row(verticalAlignment = Alignment.CenterVertically) {
                UiIcon(R.drawable.ic_ui_play, tint = copper, size = 17.dp)
                Spacer(Modifier.width(8.dp))
                Text(if (installed) "Open studio" else "Set up AirCursor PC", style = MaterialTheme.typography.labelLarge, color = copper)
            }
        }
    }
}
