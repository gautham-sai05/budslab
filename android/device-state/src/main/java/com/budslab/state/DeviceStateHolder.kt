package com.budslab.state

import com.budslab.protocol.EncoLinkFrame
import com.budslab.protocol.TelemetryFrame
import com.budslab.protocol.VendorChannel
import com.budslab.protocol.toHex
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

/**
 * Single source of truth for [DeviceState]. The repository feeds it decoded
 * frames and transport events; the ViewModel observes [state]. It applies only
 * verified decodings — unknown frames update nothing but the raw log.
 *
 * Thread-safe via [MutableStateFlow.update]'s atomic compare-and-set.
 *
 * @param clock supplies log timestamps; injectable for tests.
 * @param maxLogEntries cap on the in-memory frame log (oldest dropped).
 */
class DeviceStateHolder(
    private val clock: () -> Long = System::currentTimeMillis,
    private val maxLogEntries: Int = 500,
) {
    private val _state = MutableStateFlow(DeviceState())
    val state: StateFlow<DeviceState> = _state.asStateFlow()

    fun setConnection(status: ConnectionStatus, errorMessage: String? = null) {
        _state.update { it.copy(connection = status, errorMessage = errorMessage) }
    }

    /** Set the device identity from the Bluetooth record (name is OS-supplied). */
    fun setDeviceRecord(name: String?, mac: String?) {
        _state.update { it.copy(device = it.device.copy(name = name ?: it.device.name, mac = mac ?: it.device.mac)) }
    }

    fun reset() {
        _state.value = DeviceState()
    }

    /**
     * Apply one decoded channel-17 telemetry frame and log its raw bytes.
     * Only Battery and OwnMac mutate device state; Unknown frames are logged
     * verbatim and nothing is inferred from them.
     */
    fun onTelemetryFrame(frame: TelemetryFrame) {
        val note = when (frame) {
            is TelemetryFrame.Battery ->
                "battery L=${frame.leftPercent} R=${frame.rightPercent} case=${frame.casePercent}"
            is TelemetryFrame.OwnMac -> "own MAC ${frame.mac}"
            is TelemetryFrame.Unknown ->
                "op 0x%02x unknown%s".format(frame.op, if (frame.framingSuspect) " (framing suspect)" else "")
        }
        val hex = "03 %02x 00 %02x %s".format(frame.op, frame.payload.size, frame.payload.toHex())

        _state.update { current ->
            val next = when (frame) {
                is TelemetryFrame.Battery -> current.copy(
                    battery = BatteryState(frame.leftPercent, frame.rightPercent, frame.casePercent),
                )
                is TelemetryFrame.OwnMac -> current.copy(
                    device = current.device.copy(mac = frame.mac),
                )
                is TelemetryFrame.Unknown -> current
            }
            next.appendLog(VendorChannel.RFCOMM_COM, hex, note)
        }
    }

    /**
     * Apply one decoded channel-15 "enco link" frame. The envelope is verified;
     * host identities are populated only from best-effort ASCII candidates and
     * marked as such (no fabricated MAC offsets).
     */
    fun onEncoLinkFrame(frame: EncoLinkFrame, rawHex: String) {
        val hosts = frame.asciiCandidates.map { PairedHost(name = it) }
        val note = buildString {
            append("enco link seq=${frame.sequence}")
            if (!frame.lengthConsistent) append(" (length mismatch)")
            if (hosts.isNotEmpty()) append(" hosts=${frame.asciiCandidates}")
        }
        _state.update { current ->
            current.copy(pairedHosts = hosts).appendLog(VendorChannel.ENCO_LINK, rawHex, note)
        }
    }

    /** Log a raw inbound chunk that could not be framed, so nothing is hidden. */
    fun logRaw(channel: VendorChannel, hex: String, note: String? = null) {
        _state.update { it.appendLog(channel, hex, note) }
    }

    private fun DeviceState.appendLog(
        channel: VendorChannel,
        hex: String,
        note: String?,
    ): DeviceState {
        val entry = RawFrameLogEntry(
            timestampMillis = clock(),
            channel = channel,
            inbound = true,
            hex = hex,
            note = note,
        )
        val trimmed = (frameLog + entry).takeLast(maxLogEntries)
        return copy(frameLog = trimmed)
    }
}
