package com.budslab.app.ui.screen

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.item
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.dp
import com.budslab.state.DeviceState
import com.budslab.state.RawFrameLogEntry
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/**
 * The always-truthful protocol inspector: a reverse-chronological log of raw
 * inbound RFCOMM frames with the service, raw hex, and any decoded note. It
 * shows exactly what came off the wire and nothing more.
 */
@Composable
fun ProtocolInspectorScreen(state: DeviceState) {
    val entries = state.frameLog.asReversed()
    LazyColumn(
        modifier = Modifier
            .fillMaxSize()
            .padding(horizontal = 16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
        contentPadding = androidx.compose.foundation.layout.PaddingValues(vertical = 12.dp),
    ) {
        if (entries.isEmpty()) {
            item {
                Text(
                    text = "No frames captured yet. Connect to begin reading " +
                        "inbound telemetry.",
                    style = MaterialTheme.typography.bodyMedium,
                )
            }
        } else {
            items(entries) { entry -> FrameLogRow(entry) }
        }
    }
}

private val TIME_FORMAT = SimpleDateFormat("HH:mm:ss.SSS", Locale.US)

@Composable
private fun FrameLogRow(entry: RawFrameLogEntry) {
    Column(modifier = Modifier.fillMaxWidth()) {
        Text(
            text = "${TIME_FORMAT.format(Date(entry.timestampMillis))}  " +
                "ch${entry.channel.rfcommChannel} ${entry.channel.serviceName}  " +
                if (entry.inbound) "IN" else "OUT",
            style = MaterialTheme.typography.labelMedium,
        )
        Text(
            text = entry.hex,
            style = MaterialTheme.typography.bodySmall.copy(fontFamily = FontFamily.Monospace),
        )
        entry.note?.let {
            Text(text = it, style = MaterialTheme.typography.labelSmall)
        }
        HorizontalDivider(modifier = Modifier.padding(top = 8.dp))
    }
}
