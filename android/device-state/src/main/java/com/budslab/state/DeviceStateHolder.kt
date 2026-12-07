package com.budslab.state

import com.budslab.protocol.EncoCommands
import com.budslab.protocol.EncoLinkFrame
import com.budslab.protocol.EncoLinkPacket
import com.budslab.protocol.FrameParser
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
     * Apply one reassembled channel-15 enco-link packet (the two-layer model,
     * EXP-0010/0011). Only the multipoint-status push (cmd 0x0204) updates the
     * paired-host list, and only from best-effort ASCII name runs in its payload
     * (field offsets are still EXPERIMENTAL, so no MACs are fabricated). All
     * other commands, and any invalid packet, update nothing but the raw log.
     */
    fun onEncoLinkPacket(packet: EncoLinkPacket, rawHex: String) {
        if (!packet.valid) {
            logRaw(VendorChannel.ENCO_LINK, rawHex, note = "invalid enco-link packet: ${packet.note}")
            return
        }
        if (EncoCommands.isAncAck(packet)) {
            val ok = EncoCommands.ancAckStatus(packet) == 0x00
            _state.update { current ->
                current.copy(anc = current.anc.copy(acked = ok, pending = false))
                    .appendLog(
                        VendorChannel.ENCO_LINK, rawHex,
                        "ANC SET ack 0x8404 status=${EncoCommands.ancAckStatus(packet)}",
                    )
            }
            return
        }
        val isMultipoint = packet.cmd == 0x0204
        val hosts = if (isMultipoint) {
            FrameParser.extractAsciiRuns(packet.payload).map { PairedHost(name = it) }
        } else {
            emptyList()
        }
        val note = buildString {
            append("cmd=0x%04x seq=%d".format(packet.cmd, packet.seq))
            if (packet.isResponse) append(" (response)")
            if (packet.fragments > 1) append(" frags=${packet.fragments}")
            if (hosts.isNotEmpty()) append(" hosts=${hosts.map { it.name }}")
        }
        _state.update { current ->
            val next = if (isMultipoint) current.copy(pairedHosts = hosts) else current
            next.appendLog(VendorChannel.ENCO_LINK, rawHex, note)
        }
    }

    /**
     * Legacy single-frame envelope path (pre-EXP-0010 model). Retained for the
     * [EncoLinkFrame] unit test; the live repository now uses [onEncoLinkPacket]
     * via [FrameParser.EncoLinkReassembler]. Do not add new callers.
     */
    @Deprecated("Use onEncoLinkPacket with EncoLinkReassembler", ReplaceWith("onEncoLinkPacket"))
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

    /** Mark an ANC SET as in-flight for [modeValue] (debounces repeats). */
    fun onAncSetSent(modeValue: Int) {
        _state.update { it.copy(anc = it.anc.copy(lastSent = modeValue, acked = false, pending = true)) }
    }

    /** Clear the in-flight flag if a SET failed to go out (e.g. write error). */
    fun onAncSetFailed() {
        _state.update { it.copy(anc = it.anc.copy(pending = false)) }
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
