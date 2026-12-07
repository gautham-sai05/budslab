package com.budslab.app

import android.Manifest
import android.app.Application
import android.bluetooth.BluetoothManager
import android.content.Context
import androidx.annotation.RequiresPermission
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.budslab.connection.BudsRepository
import com.budslab.protocol.EncoCommands
import com.budslab.state.DeviceState
import kotlinx.coroutines.flow.StateFlow

/**
 * Holds the [BudsRepository] for the UI and exposes device [state].
 *
 * The buds' MAC is the VERIFIED address read from the physical device; it is the
 * default connection target. The ViewModel does not request permissions — the UI
 * does — and only calls [connect] once BLUETOOTH_CONNECT is granted.
 */
class BudsViewModel(application: Application) : AndroidViewModel(application) {

    private val adapter =
        (application.getSystemService(Context.BLUETOOTH_SERVICE) as? BluetoothManager)?.adapter

    private val repository = BudsRepository(
        adapter = adapter,
        scope = viewModelScope,
    )

    val state: StateFlow<DeviceState> = repository.state

    @RequiresPermission(Manifest.permission.BLUETOOTH_CONNECT)
    fun connect(macAddress: String = VERIFIED_BUDS_MAC) {
        repository.connect(macAddress)
    }

    fun disconnect() {
        repository.disconnect()
    }

    /** Send the VERIFIED ANC-mode SET (0x0404). Requires BLUETOOTH_CONNECT. */
    @RequiresPermission(Manifest.permission.BLUETOOTH_CONNECT)
    fun setAncMode(mode: EncoCommands.AncMode) {
        repository.setAncMode(mode)
    }

    override fun onCleared() {
        super.onCleared()
        repository.disconnect()
    }

    companion object {
        /** VERIFIED: OnePlus Buds 4 BT MAC read from the device on 2026-12-07. */
        const val VERIFIED_BUDS_MAC = "88:92:CC:EF:90:33"
    }
}
