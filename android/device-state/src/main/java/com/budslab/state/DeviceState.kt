package com.budslab.state

import com.budslab.protocol.VendorChannel

/** Transport-level connection status for the vendor RFCOMM link. */
enum class ConnectionStatus {
    DISCONNECTED,
    CONNECTING,
    CONNECTED,
    ERROR,
}

/**
 * Battery levels from the VERIFIED channel-17 op 0x03 telemetry frame. Each
 * value is null until the first battery frame arrives; none is ever synthesised.
 */
data class BatteryState(
    val leftPercent: Int? = null,
    val rightPercent: Int? = null,
    val casePercent: Int? = null,
)

/**
 * A connected host reported by the channel-15 ("enco link") multipoint frame.
 *
 * [name] is a best-effort ASCII candidate and [macLittleEndian] is not populated
 * yet because the body field offsets are unverified (see EncoLinkFrame). The
 * model carries them as nullable so the UI can show exactly what is known and
 * nothing more.
 */
data class PairedHost(
    val name: String?,
    val macLittleEndian: String? = null,
)

/**
 * Identity of the buds themselves. [mac] is populated from the VERIFIED
 * channel-17 op 0x02 frame; [name] from the Bluetooth device record supplied by
 * the transport layer.
 */
data class DeviceInfo(
    val name: String? = null,
    val mac: String? = null,
)

/** One line in the always-truthful protocol inspector. */
data class RawFrameLogEntry(
    val timestampMillis: Long,
    val channel: VendorChannel,
    /** Direction is inbound-only today; the write protocol is unverified. */
    val inbound: Boolean,
    val hex: String,
    val note: String? = null,
)

/**
 * The complete observable state of the device, assembled ONLY from verified
 * inbound data plus transport status. Unverified feature areas (ANC, EQ,
 * gestures, codec, spatial, firmware) deliberately have no fields here — the UI
 * renders them as explicit "not yet supported" cards instead. ANC IS verified
 * (SET 0x0404, EXP-0009), so it has real state in [anc].
 */
data class DeviceState(
    val connection: ConnectionStatus = ConnectionStatus.DISCONNECTED,
    val device: DeviceInfo = DeviceInfo(),
    val battery: BatteryState = BatteryState(),
    val pairedHosts: List<PairedHost> = emptyList(),
    val anc: AncControlState = AncControlState(),
    val frameLog: List<RawFrameLogEntry> = emptyList(),
    /** Human-readable last error, when [connection] is ERROR. */
    val errorMessage: String? = null,
)

/**
 * State of the VERIFIED ANC-mode control (EXP-0009, SET 0x0404).
 *
 * Honesty note: the device does NOT expose a reliable *live* mode read (0x010C
 * is a static info field, EXP-0009), so [lastSent] is what WE last commanded,
 * never a claimed current device mode. [acked] reflects the 0x8404 status byte.
 */
data class AncControlState(
    /** The mode value we last SET (0x01/0x02/0x04/0x08), or null if none sent. */
    val lastSent: Int? = null,
    /** True once the device ACKed the last SET with status 0x00. */
    val acked: Boolean = false,
    /** True while a SET is in flight (debounces repeats). */
    val pending: Boolean = false,
)
