package com.budslab.protocol

/**
 * The vendor RFCOMM endpoints exposed by the OnePlus Buds 4, as read from the
 * physical device's SDP record on 2026-12-07 (tools/sdp_browse.py).
 *
 * Confidence: VERIFIED — every UUID and channel number below was browsed off
 * the real device. Nothing here is guessed.
 *
 * OnePlus is owned by OPPO; the vendor service is literally named "enco link"
 * (Enco is OPPO's earbud brand). Control therefore runs over Bluetooth CLASSIC
 * RFCOMM / SPP — NOT BLE GATT. A GATT/ATT endpoint exists (L2CAP PSM 31) but it
 * is not the vendor control path.
 */
enum class VendorChannel(
    val serviceName: String,
    /** 128-bit SDP service-class UUID. */
    val uuid: String,
    /** RFCOMM server channel the service is bound to. */
    val rfcommChannel: Int,
    val description: String,
) {
    /**
     * "enco link" — the vendor control plane. Carries the connected-device /
     * multipoint push (cmd 0x0204) and all GET/SET/notify commands. Framing:
     * two-layer enco-link, decoded by [EncoLinkReassembler] (stateful: handles
     * multi-byte LEB128 length and MTU fragmentation).
     */
    ENCO_LINK(
        serviceName = "enco link",
        uuid = "0000079a-d102-11e1-9b23-00025b00a5a5",
        rfcommChannel = 15,
        description = "Vendor control plane (multipoint push + commands)",
    ),

    /**
     * "RFCOMM COM" — device telemetry (battery, own MAC), pushed unprompted and
     * periodically. Framing: [FrameParser.decodeTelemetryStream].
     */
    RFCOMM_COM(
        serviceName = "RFCOMM COM",
        uuid = "df21fe2c-2515-4fdb-8886-f12c4d67927c",
        rfcommChannel = 17,
        description = "Device telemetry (battery, own MAC)",
    ),

    /**
     * "WATCH" — purpose NOT YET KNOWN; silent when idle. Present in SDP only.
     * Do not assume behaviour until captured.
     */
    WATCH(
        serviceName = "WATCH",
        uuid = "99999999-9999-9999-9999-999999999999",
        rfcommChannel = 29,
        description = "Unknown; silent when idle (NOT YET VERIFIED)",
    );

    companion object {
        /** Channels whose inbound framing is decoded by [FrameParser]. */
        val decodable: List<VendorChannel> = listOf(ENCO_LINK, RFCOMM_COM)
    }
}
