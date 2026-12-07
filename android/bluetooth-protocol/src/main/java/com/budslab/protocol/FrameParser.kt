package com.budslab.protocol

/**
 * Kotlin mirror of tools/enco_decode.py.
 *
 * Decodes ONLY inbound (device -> host) frames. There is intentionally no
 * encoder here: the request/command (host -> device) direction, opcodes for
 * ANC/EQ/gestures, and any checksum are NOT YET KNOWN, and the project rule is
 * to never fabricate them. This class therefore reads; it does not write.
 */
object FrameParser {

    private const val ENCO_SYNC = 0xAA
    private const val TELEMETRY_SYNC = 0x03

    /** Minimum run of printable bytes to treat as a candidate ASCII string. */
    private const val MIN_ASCII_RUN = 2

    /**
     * Decode a channel 17 ("RFCOMM COM") byte stream into its concatenated
     * frames. Framing: `03 <op> 00 <len> <payload[len]>`.
     *
     * A frame whose leading byte is not 0x03 is still emitted (as
     * [TelemetryFrame.Unknown] with [TelemetryFrame.Unknown.framingSuspect]) so
     * nothing is silently dropped, but parsing then stops because the frame
     * boundaries can no longer be trusted.
     */
    fun decodeTelemetryStream(stream: ByteArray): List<TelemetryFrame> {
        val frames = mutableListOf<TelemetryFrame>()
        var i = 0
        while (i + 4 <= stream.size) {
            val prefix = stream[i].toInt() and 0xFF
            val op = stream[i + 1].toInt() and 0xFF
            // stream[i + 2] is an observed constant 0x00; kept raw, not asserted.
            val length = stream[i + 3].toInt() and 0xFF

            val payloadStart = i + 4
            val payloadEnd = payloadStart + length
            if (payloadEnd > stream.size) break // truncated trailing frame

            val payload = stream.copyOfRange(payloadStart, payloadEnd)

            if (prefix != TELEMETRY_SYNC) {
                // Framing guess may be wrong; record and stop advancing blindly.
                frames += TelemetryFrame.Unknown(op, payload, framingSuspect = true)
                break
            }

            frames += decodeTelemetryFrame(op, length, payload)
            i = payloadEnd
        }
        return frames
    }

    private fun decodeTelemetryFrame(op: Int, length: Int, payload: ByteArray): TelemetryFrame =
        when {
            op == 0x03 && length == 3 -> TelemetryFrame.Battery(
                leftPercent = payload[0].toInt() and 0xFF,
                rightPercent = payload[1].toInt() and 0xFF,
                casePercent = payload[2].toInt() and 0xFF,
                payload = payload,
            )

            op == 0x02 && length == 6 -> TelemetryFrame.OwnMac(
                mac = payload.toHex(separator = ":"),
                payload = payload,
            )

            else -> TelemetryFrame.Unknown(op, payload)
        }

    /**
     * Decode a single channel 15 ("enco link") frame envelope.
     * Framing: `AA <len> 00 00 04 02 <seq> <body...>`.
     *
     * Only the envelope is a verified decode; the body is returned raw plus a
     * heuristic ASCII extraction (see [EncoLinkFrame]).
     */
    fun decodeEncoLink(frame: ByteArray): EncoLinkFrame {
        val hasSync = frame.isNotEmpty() && (frame[0].toInt() and 0xFF) == ENCO_SYNC
        val lengthField = if (frame.size >= 2) frame[1].toInt() and 0xFF else 0
        val lengthConsistent = hasSync && frame.size == 2 + lengthField

        val headerBytes =
            if (frame.size >= 7) frame.copyOfRange(2, 7) else ByteArray(0)
        val sequence = if (frame.size >= 7) frame[6].toInt() and 0xFF else -1
        val body = if (frame.size >= 7) frame.copyOfRange(7, frame.size) else ByteArray(0)

        return EncoLinkFrame(
            hasSync = hasSync,
            lengthField = lengthField,
            lengthConsistent = lengthConsistent,
            headerBytes = headerBytes,
            sequence = sequence,
            body = body,
            asciiCandidates = extractAsciiRuns(body),
        )
    }

    /** Printable-ASCII runs (0x20..0x7E) of at least [MIN_ASCII_RUN] bytes. */
    internal fun extractAsciiRuns(bytes: ByteArray): List<String> {
        val runs = mutableListOf<String>()
        val current = StringBuilder()
        fun flush() {
            if (current.length >= MIN_ASCII_RUN) runs += current.toString()
            current.setLength(0)
        }
        for (b in bytes) {
            val v = b.toInt() and 0xFF
            if (v in 0x20..0x7E) current.append(v.toChar()) else flush()
        }
        flush()
        return runs
    }
}
