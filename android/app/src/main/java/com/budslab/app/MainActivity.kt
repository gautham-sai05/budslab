package com.budslab.app

import android.Manifest
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.core.content.ContextCompat
import com.budslab.app.ui.screen.BudsLabApp
import com.budslab.app.ui.theme.BudsLabTheme
import com.budslab.protocol.EncoCommands

class MainActivity : ComponentActivity() {

    private val viewModel: BudsViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        setContent {
            // Tracks whether BLUETOOTH_CONNECT is held, so the UI can gate the
            // connect action behind an explicit grant.
            var hasConnectPermission by rememberMutableConnectState()

            val permissionLauncher = androidx.activity.compose.rememberLauncherForActivityResult(
                ActivityResultContracts.RequestMultiplePermissions(),
            ) { grants ->
                hasConnectPermission = grants[Manifest.permission.BLUETOOTH_CONNECT] ?: hasConnectPermission
                if (hasConnectPermission) safeConnect()
            }

            BudsLabTheme {
                BudsLabApp(
                    viewModel = viewModel,
                    hasConnectPermission = hasConnectPermission,
                    onConnectRequested = {
                        if (hasConnectPermission) {
                            safeConnect()
                        } else {
                            permissionLauncher.launch(requiredPermissions())
                        }
                    },
                    onDisconnectRequested = viewModel::disconnect,
                    onSetAncMode = ::safeSetAncMode,
                )
            }
        }
    }

    // Permission is re-checked rather than asserted; the annotated call is only
    // reached when the grant is present.
    @androidx.annotation.RequiresPermission(Manifest.permission.BLUETOOTH_CONNECT)
    private fun connectNow() = viewModel.connect()

    @androidx.annotation.RequiresPermission(Manifest.permission.BLUETOOTH_CONNECT)
    private fun setAncNow(mode: EncoCommands.AncMode) = viewModel.setAncMode(mode)

    // ANC controls are only enabled once connected (which required the grant),
    // but re-check defensively so the annotated call is only reached when held.
    private fun safeSetAncMode(mode: EncoCommands.AncMode) {
        val granted = Build.VERSION.SDK_INT < Build.VERSION_CODES.S ||
            ContextCompat.checkSelfPermission(this, Manifest.permission.BLUETOOTH_CONNECT) ==
            PackageManager.PERMISSION_GRANTED
        if (granted) setAncNow(mode)
    }

    private fun safeConnect() {
        // On API < 31 the Bluetooth permissions are install-time (legacy
        // BLUETOOTH), so BLUETOOTH_CONNECT is not a runtime permission to check.
        val granted = Build.VERSION.SDK_INT < Build.VERSION_CODES.S ||
            ContextCompat.checkSelfPermission(this, Manifest.permission.BLUETOOTH_CONNECT) ==
            PackageManager.PERMISSION_GRANTED
        if (granted) connectNow()
    }

    @androidx.compose.runtime.Composable
    private fun rememberMutableConnectState() =
        androidx.compose.runtime.remember { mutableStateOf(initialConnectGranted()) }

    private fun initialConnectGranted(): Boolean =
        // Before API 31 the permission is install-time and always considered held.
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.S) {
            true
        } else {
            ContextCompat.checkSelfPermission(this, Manifest.permission.BLUETOOTH_CONNECT) ==
                PackageManager.PERMISSION_GRANTED
        }

    private fun requiredPermissions(): Array<String> =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            arrayOf(Manifest.permission.BLUETOOTH_CONNECT, Manifest.permission.BLUETOOTH_SCAN)
        } else {
            emptyArray()
        }
}
