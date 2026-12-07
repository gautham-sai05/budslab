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
    fun extractAsciiRuns(bytes: ByteArray): List<String> {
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

/**
 * Stateful link-layer reader for enco-link RFCOMM (channel 15).
 *
 * Feed it whatever bytes arrive from each socket read with [feed]; it buffers
 * across reads, so a packet split over several reads, several packets in one
 * read, and a multi-fragment (FSN) packet are all handled. It emits only
 * COMPLETE [EncoLinkPacket]s and keeps any partial tail for the next feed.
 *
 * Link framing (verified):
 * ```
 * [0]        0xAA sync
 * [1..]      LEB128 length = count of bytes AFTER the length field
 * [+0]       control byte; low 2 bits (and 3) = FSN fragmentation
 *            (0 = single/complete, 1/2 = first/middle, 3 = last)
 * [+1]       reserved (0)
 * [+2]       fragment index, PRESENT ONLY when (ctrl and 3) != 0
 * [..]       packet chunk (reassembled across fragments)
 * ```
 * There is no checksum anywhere; RFCOMM provides reliability.
 */
class EncoLinkReassembler {

    private val buf = ArrayDeque<Byte>()
    private val frag = mutableListOf<Byte>()
    private var fragCount = 0

    /** Add received bytes; return every packet now complete. */
    fun feed(data: ByteArray): List<EncoLinkPacket> {
        for (b in data) buf.addLast(b)
        val out = mutableListOf<EncoLinkPacket>()
        while (step(out)) { /* keep draining until NEED_MORE */ }
        return out
    }

    /** @return true if more may be parsed now, false when waiting for bytes. */
    private fun step(out: MutableList<EncoLinkPacket>): Boolean {
        if (buf.isEmpty()) return false

        // Resync: drop leading bytes until a 0xAA sync, recording the loss once.
        if ((buf.first().toInt() and 0xFF) != SYNC) {
            val lost = mutableListOf<Byte>()
            while (buf.isNotEmpty() && (buf.first().toInt() and 0xFF) != SYNC) {
                lost += buf.removeFirst()
            }
            out += invalid(lost.toByteArray(), "resync: dropped ${lost.size} non-sync byte(s)")
            return buf.isNotEmpty()
        }

        val snapshot = buf.toByteArray()
        val (length, lenBytes) = readLeb128(snapshot, 1)
        if (length < 0) return false                 // varint not fully arrived
        val frameSize = 1 + lenBytes + length
        if (snapshot.size < frameSize) return false  // whole frame not arrived

        val frame = snapshot.copyOfRange(0, frameSize)
        repeat(frameSize) { buf.removeFirst() }

        val hdr = 1 + lenBytes
        if (length < 2) {
            out += invalid(frame, "link frame too short for control+reserved")
            return true
        }
        val ctrl = frame[hdr].toInt() and 0xFF
        val fsn = ctrl and 0x03
        val chunkStart = hdr + 2 + if (fsn != 0) 1 else 0
        val chunk = frame.copyOfRange(chunkStart.coerceAtMost(frame.size), frame.size)

        when (fsn) {
            0 -> out += packet(chunk, fragments = 1)
            3 -> {
                frag += chunk.toList()
                fragCount++
                out += packet(frag.toByteArray(), fragments = fragCount)
                frag.clear(); fragCount = 0
            }
            else -> {                                 // 1/2: keep accumulating
                frag += chunk.toList()
                fragCount++
            }
        }
        return true
    }

    private fun packet(chunk: ByteArray, fragments: Int): EncoLinkPacket {
        if (chunk.size < 5) {
            return EncoLinkPacket(
                cmd = -1, seq = -1, plen = 0, payload = chunk,
                isResponse = false, requestCmd = -1, group = -1,
                fragments = fragments, valid = false,
                note = "packet shorter than 5-byte header",
            )
        }
        val cmd = (chunk[0].toInt() and 0xFF) or ((chunk[1].toInt() and 0xFF) shl 8)
        val seq = chunk[2].toInt() and 0xFF
        val plen = (chunk[3].toInt() and 0xFF) or ((chunk[4].toInt() and 0xFF) shl 8)
        val end = (5 + plen).coerceAtMost(chunk.size)
        val payload = chunk.copyOfRange(5, end)
        val note = if (payload.size != plen) {
            "payload truncated: declared $plen, got ${payload.size}"
        } else ""
        return EncoLinkPacket(
            cmd = cmd, seq = seq, plen = plen, payload = payload,
            isResponse = (cmd and 0x8000) != 0,
            requestCmd = cmd and 0x7FFF,
            group = cmd and 0x7F00,
            fragments = fragments,
            valid = note.isEmpty(),
            note = note,
        )
    }

    private fun invalid(payload: ByteArray, note: String) = EncoLinkPacket(
        cmd = -1, seq = -1, plen = 0, payload = payload,
        isResponse = false, requestCmd = -1, group = -1,
        valid = false, note = note,
    )

    companion object {
        private const val SYNC = 0xAA

        /**
         * Decode an unsigned LEB128 starting at [start].
         * @return (value, byteCount), or (-1, 0) if the varint is not yet
         *   complete in [src] (continuation bit set on the last available byte).
         */
        internal fun readLeb128(src: ByteArray, start: Int): Pair<Int, Int> {
            var value = 0
            var shift = 0
            var i = start
            while (i < src.size) {
                val b = src[i].toInt() and 0xFF
                value = value or ((b and 0x7F) shl shift)
                i++
                if ((b and 0x80) == 0) return value to (i - start)
                shift += 7
            }
            return -1 to 0
        }

        /** One-shot parse of a complete buffer (no cross-read state). */
        fun parse(buf: ByteArray): List<EncoLinkPacket> = EncoLinkReassembler().feed(buf)

        /** Unsigned LEB128 encode (mirror of [readLeb128]). */
        internal fun encodeLeb128(value: Int): ByteArray {
            val out = mutableListOf<Byte>()
            var n = value
            while (true) {
                val b = n and 0x7F
                n = n ushr 7
                out += (b or if (n != 0) 0x80 else 0).toByte()
                if (n == 0) break
            }
            return out.toByteArray()
        }

        /**
         * Build one single (unfragmented) enco-link frame for channel 15.
         * This is the VERIFIED host->device framing (EXP-0008/0009): the device
         * accepted frames of exactly this shape and answered correctly.
         * Round-trips with [EncoLinkReassembler].
         */
        fun buildEncoLink(cmd: Int, seq: Int, payload: ByteArray = ByteArray(0)): ByteArray {
            require(cmd in 0..0xFFFF) { "cmd out of u16 range" }
            require(payload.size <= 0xFFFF) { "payload too long for u16 length" }
            val packet = byteArrayOf(
                (cmd and 0xFF).toByte(), ((cmd ushr 8) and 0xFF).toByte(),
                (seq and 0xFF).toByte(),
                (payload.size and 0xFF).toByte(), ((payload.size ushr 8) and 0xFF).toByte(),
            ) + payload
            val body = byteArrayOf(0x00, 0x00) + packet   // control=0, reserved=0
            return byteArrayOf(SYNC.toByte()) + encodeLeb128(body.size) + body
        }
    }
}
