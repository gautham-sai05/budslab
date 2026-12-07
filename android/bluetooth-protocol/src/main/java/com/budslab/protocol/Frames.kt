package com.budslab.protocol

/**
 * Decoded representations of the two inbound vendor framings. These model ONLY
 * what has been verified from captured bytes; every unknown field is preserved
 * as raw hex rather than invented.
 */

/** Render a byte range as space-separated lowercase hex (mirrors `hexs`). */
fun ByteArray.toHex(separator: String = " "): String =
    joinToString(separator) { "%02x".format(it) }

/**
 * One telemetry frame from channel 17 ("RFCOMM COM").
 *
 * Observed framing: `03 <op> 00 <len> <payload[len]>`, frames concatenated.
 */
sealed interface TelemetryFrame {
    /** The raw opcode byte, for logging/inspection. */
    val op: Int
    /** The raw payload bytes. */
    val payload: ByteArray

    /**
     * op 0x03, len 3: `L R case` as integer percentages.
     *
     * Confidence: VERIFIED — payload `64 64 3c` decoded to L=100 R=100 case=60,
     * cross-checked against bluetoothctl reporting 100% at the same moment.
     */
    data class Battery(
        val leftPercent: Int,
        val rightPercent: Int,
        val casePercent: Int,
        override val payload: ByteArray,
    ) : TelemetryFrame {
        override val op: Int get() = 0x03
    }

    /**
     * op 0x02, len 6: the buds' own Bluetooth MAC.
     *
     * Confidence: VERIFIED — payload decoded to 88:92:cc:ef:90:33, the device's
     * known MAC. Stored big-endian as transmitted (colon-joined per byte).
     */
    data class OwnMac(
        val mac: String,
        override val payload: ByteArray,
    ) : TelemetryFrame {
        override val op: Int get() = 0x02
    }

    /**
     * Any frame whose opcode is not yet decoded (e.g. op 0x01, payload
     * `75 41 0d`, meaning unknown). Preserved verbatim — never interpreted.
     */
    data class Unknown(
        override val op: Int,
        override val payload: ByteArray,
        /** Set when the leading byte was not the expected 0x03 sync. */
        val framingSuspect: Boolean = false,
    ) : TelemetryFrame
}

/**
 * The decoded channel 15 ("enco link") envelope.
 *
 * Observed framing: `AA <len> 00 00 04 02 <seq> <body...>` where `<len>` counts
 * the bytes after the AA/len pair.
 *
 * Confidence of the ENVELOPE (sync, length, header bytes, seq): VERIFIED.
 * The body is KNOWN to carry an ASCII host name, an embedded 6-byte little-endian
 * MAC and a second ASCII device name — but the exact field OFFSETS are NOT yet
 * verified. We therefore expose the raw body plus a best-effort, clearly-labelled
 * ASCII extraction, and never fabricate positions.
 */
data class EncoLinkFrame(
    val hasSync: Boolean,
    val lengthField: Int,
    val lengthConsistent: Boolean,
    /** Bytes 2..6 inclusive: the observed `00 00 04 02 <seq>` header. */
    val headerBytes: ByteArray,
    /** Byte index 6: increments per push. */
    val sequence: Int,
    /** Everything after the header — carries the multipoint descriptor(s). */
    val body: ByteArray,
    /**
     * Best-effort printable-ASCII runs found in [body]. Heuristic, NOT a verified
     * decode: offsets of the host/device names are unknown, so these are
     * candidates to display, not an authoritative parse.
     */
    val asciiCandidates: List<String>,
)

/**
 * One reassembled enco-link packet (the layer ABOVE link framing).
 *
 * Verified structure (EXP-0006/0008): `<cmd u16 LE> <seq u8> <plen u16 LE>
 * <payload[plen]>`. The command's bit15 (0x8000) marks a response and bits
 * 8..14 the module group. The link layer (0xAA sync, LEB128 length, FSN
 * fragmentation) has already been stripped and, if fragmented, reassembled.
 *
 * This replaces the earlier model that mistook the command bytes `04 02` for a
 * fixed header; that value is really command 0x0204 in little-endian.
 */
data class EncoLinkPacket(
    val cmd: Int,
    val seq: Int,
    val plen: Int,
    val payload: ByteArray,
    val isResponse: Boolean,
    /** [cmd] with the response bit cleared — matches a response to its request. */
    val requestCmd: Int,
    /** `cmd and 0x7F00`: 0x0100 GET, 0x0200 notify, 0x0300 OTA, 0x0400 SET. */
    val group: Int,
    /** How many link frames were reassembled into this packet. */
    val fragments: Int = 1,
    val valid: Boolean = true,
    val note: String = "",
)
