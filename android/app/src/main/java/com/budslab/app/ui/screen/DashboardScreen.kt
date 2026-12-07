package com.budslab.app.ui.screen

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.item
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.budslab.state.ConnectionStatus
import com.budslab.state.DeviceState
import com.budslab.state.PairedHost

/**
 * Shows ONLY verified-backed data: connection status, battery (ch17 op3),
 * multipoint hosts (ch15), device name & MAC. Every unverified feature area is
 * an explicit [UnsupportedFeatureCard], never a fake control.
 */
@Composable
fun DashboardScreen(
    state: DeviceState,
    hasConnectPermission: Boolean,
    onConnectRequested: () -> Unit,
    onDisconnectRequested: () -> Unit,
) {
    LazyColumn(
        modifier = Modifier
            .fillMaxSize()
            .padding(horizontal = 16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
        contentPadding = androidx.compose.foundation.layout.PaddingValues(vertical = 12.dp),
    ) {
        item {
            ConnectionCard(
                state = state,
                hasConnectPermission = hasConnectPermission,
                onConnectRequested = onConnectRequested,
                onDisconnectRequested = onDisconnectRequested,
            )
        }
        item { BatteryCard(state) }
        item { MultipointCard(state.pairedHosts) }
        item { DeviceInfoCard(state) }

        // "No fake UI": these areas have no verified protocol yet.
        item {
            Text(
                text = "Not yet supported",
                style = MaterialTheme.typography.titleMedium,
                modifier = Modifier.padding(top = 8.dp),
            )
        }
        items(UNVERIFIED_FEATURES) { feature ->
            UnsupportedFeatureCard(feature = feature)
        }
    }
}

private val UNVERIFIED_FEATURES = listOf(
    "Active Noise Cancellation",
    "Equalizer",
    "Touch gestures",
    "Audio codec selection",
    "Spatial audio",
    "Firmware version & update",
)

@Composable
private fun ConnectionCard(
    state: DeviceState,
    hasConnectPermission: Boolean,
    onConnectRequested: () -> Unit,
    onDisconnectRequested: () -> Unit,
) {
    SectionCard(title = "Connection") {
        InfoRow("Status", state.connection.display())
        state.errorMessage?.let { InfoRow("Detail", it) }
        if (!hasConnectPermission) {
            InfoRow("Permission", "BLUETOOTH_CONNECT required")
        }
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(top = 12.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            val connected = state.connection == ConnectionStatus.CONNECTED
            Button(
                onClick = onConnectRequested,
                enabled = !connected && state.connection != ConnectionStatus.CONNECTING,
            ) { Text(if (hasConnectPermission) "Connect" else "Grant & connect") }
            OutlinedButton(
                onClick = onDisconnectRequested,
                enabled = connected || state.connection == ConnectionStatus.CONNECTING,
            ) { Text("Disconnect") }
        }
    }
}

@Composable
private fun BatteryCard(state: DeviceState) {
    SectionCard(title = "Battery") {
        InfoRow("Left", state.battery.leftPercent.percentOrDash())
        InfoRow("Right", state.battery.rightPercent.percentOrDash())
        InfoRow("Case", state.battery.casePercent.percentOrDash())
        Text(
            text = "Verified: channel 17 op 0x03 telemetry",
            style = MaterialTheme.typography.labelSmall,
            modifier = Modifier.padding(top = 4.dp),
        )
    }
}

@Composable
private fun MultipointCard(hosts: List<PairedHost>) {
    SectionCard(title = "Connected devices (multipoint)") {
        if (hosts.isEmpty()) {
            InfoRow("Hosts", "None reported yet")
        } else {
            hosts.forEachIndexed { index, host ->
                InfoRow("Host ${index + 1}", host.name ?: "(name offset unverified)")
            }
        }
        Text(
            text = "Verified channel: 15 \"enco link\". Names are best-effort ASCII; " +
                "field offsets not yet verified.",
            style = MaterialTheme.typography.labelSmall,
            modifier = Modifier.padding(top = 4.dp),
        )
    }
}

@Composable
private fun DeviceInfoCard(state: DeviceState) {
    SectionCard(title = "Device") {
        InfoRow("Name", state.device.name ?: "Unknown")
        InfoRow("MAC", state.device.mac ?: "Unknown")
    }
}

private fun ConnectionStatus.display(): String = when (this) {
    ConnectionStatus.DISCONNECTED -> "Disconnected"
    ConnectionStatus.CONNECTING -> "Connecting…"
    ConnectionStatus.CONNECTED -> "Connected"
    ConnectionStatus.ERROR -> "Error"
}

private fun Int?.percentOrDash(): String = this?.let { "$it%" } ?: "—"
