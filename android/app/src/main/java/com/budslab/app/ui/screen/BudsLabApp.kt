package com.budslab.app.ui.screen

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.List
import androidx.compose.material.icons.filled.Speaker
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import com.budslab.app.BudsViewModel
import com.budslab.protocol.EncoCommands

private enum class Tab(val label: String) {
    DASHBOARD("Dashboard"),
    INSPECTOR("Protocol"),
}

/**
 * Top-level UI. Two destinations: the verified-data dashboard and the always-
 * truthful protocol inspector. Nothing here renders a control that is not backed
 * by a verified device interface.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun BudsLabApp(
    viewModel: BudsViewModel,
    hasConnectPermission: Boolean,
    onConnectRequested: () -> Unit,
    onDisconnectRequested: () -> Unit,
    onSetAncMode: (EncoCommands.AncMode) -> Unit,
) {
    val state by viewModel.state.collectAsState()
    var tab by remember { mutableStateOf(Tab.DASHBOARD) }

    Scaffold(
        topBar = {
            TopAppBar(title = { Text("BudsLab") })
        },
        bottomBar = {
            NavigationBar {
                NavigationBarItem(
                    selected = tab == Tab.DASHBOARD,
                    onClick = { tab = Tab.DASHBOARD },
                    icon = { Icon(Icons.Filled.Speaker, contentDescription = null) },
                    label = { Text(Tab.DASHBOARD.label) },
                )
                NavigationBarItem(
                    selected = tab == Tab.INSPECTOR,
                    onClick = { tab = Tab.INSPECTOR },
                    icon = { Icon(Icons.Filled.List, contentDescription = null) },
                    label = { Text(Tab.INSPECTOR.label) },
                )
            }
        },
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding),
        ) {
            when (tab) {
                Tab.DASHBOARD -> DashboardScreen(
                    state = state,
                    hasConnectPermission = hasConnectPermission,
                    onConnectRequested = onConnectRequested,
                    onDisconnectRequested = onDisconnectRequested,
                    onSetAncMode = onSetAncMode,
                )
                Tab.INSPECTOR -> ProtocolInspectorScreen(state = state)
            }
        }
    }
}
