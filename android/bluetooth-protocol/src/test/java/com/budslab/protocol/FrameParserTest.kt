package com.budslab.protocol

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * All inputs here are the exact bytes read from the physical OnePlus Buds 4 on
 * 2026-12-07. The tests pin the parser to VERIFIED captures only.
 */
class FrameParserTest {

    private fun bytes(vararg v: Int) = ByteArray(v.size) { v[it].toByte() }

    @Test
    fun `telemetry op3 decodes verified battery 100-100-60`() {
        // 03 03 00 03 64 64 3c
        val stream = bytes(0x03, 0x03, 0x00, 0x03, 0x64, 0x64, 0x3c)
        val frames = FrameParser.decodeTelemetryStream(stream)
        assertEquals(1, frames.size)
        val battery = frames[0] as TelemetryFrame.Battery
        assertEquals(100, battery.leftPercent)
        assertEquals(100, battery.rightPercent)
        assertEquals(60, battery.casePercent)
    }

    @Test
    fun `telemetry op2 decodes verified own MAC`() {
        // 03 02 00 06 88 92 cc ef 90 33
        val stream = bytes(0x03, 0x02, 0x00, 0x06, 0x88, 0x92, 0xcc, 0xef, 0x90, 0x33)
        val frames = FrameParser.decodeTelemetryStream(stream)
        assertEquals(1, frames.size)
        val mac = frames[0] as TelemetryFrame.OwnMac
        assertEquals("88:92:cc:ef:90:33", mac.mac)
    }

    @Test
    fun `telemetry op1 is left unknown not invented`() {
        // 03 01 00 03 75 41 0d  -> meaning unknown, must not be interpreted
        val stream = bytes(0x03, 0x01, 0x00, 0x03, 0x75, 0x41, 0x0d)
        val frames = FrameParser.decodeTelemetryStream(stream)
        val unknown = frames[0] as TelemetryFrame.Unknown
        assertEquals(0x01, unknown.op)
        assertEquals("75 41 0d", unknown.payload.toHex())
        assertFalse(unknown.framingSuspect)
    }

    @Test
    fun `telemetry decodes three concatenated frames in order`() {
        val stream = bytes(
            0x03, 0x01, 0x00, 0x03, 0x75, 0x41, 0x0d,
            0x03, 0x02, 0x00, 0x06, 0x88, 0x92, 0xcc, 0xef, 0x90, 0x33,
            0x03, 0x03, 0x00, 0x03, 0x64, 0x64, 0x3c,
        )
        val frames = FrameParser.decodeTelemetryStream(stream)
        assertEquals(3, frames.size)
        assertTrue(frames[0] is TelemetryFrame.Unknown)
        assertTrue(frames[1] is TelemetryFrame.OwnMac)
        assertTrue(frames[2] is TelemetryFrame.Battery)
    }

    @Test
    fun `encoLink envelope fields are decoded and length consistency holds`() {
        // AA 36 00 00 04 02 01 <body> => total 56 bytes.
        // len field 0x36 = 54 means 54 bytes follow the AA/len pair: total 56.
        // Header occupies bytes 2..6 (5 bytes), so body is 56 - 7 = 49 bytes.
        val frame = ByteArray(56)
        frame[0] = 0xAA.toByte()
        frame[1] = 0x36
        frame[2] = 0x00; frame[3] = 0x00; frame[4] = 0x04; frame[5] = 0x02
        frame[6] = 0x01 // sequence
        // leave remaining bytes as zero body
        val decoded = FrameParser.decodeEncoLink(frame)
        assertTrue(decoded.hasSync)
        assertEquals(0x36, decoded.lengthField)
        assertTrue(decoded.lengthConsistent)
        assertEquals(0x01, decoded.sequence)
        assertEquals(49, decoded.body.size)
    }

    @Test
    fun `ascii extraction finds embedded name runs`() {
        val runs = FrameParser.extractAsciiRuns(
            bytes(0x00, 'N'.code, 'o'.code, 'r'.code, 'd'.code, 0x00, 0x01),
        )
        assertEquals(listOf("Nord"), runs)
    }

    // --- enco-link two-layer parser + fragment reassembly ------------------

    @Test
    fun `encoLink parses the verified ch15 capture as command 0x0204`() {
        // AA 36 00 00 | 04 02 01 2f 00 <47 payload> — the old codec mistook
        // 04 02 for a static header; it is really command 0x0204 (LE).
        val frame = ByteArray(56)
        frame[0] = 0xAA.toByte(); frame[1] = 0x36
        frame[2] = 0x00; frame[3] = 0x00                 // ctrl, reserved
        frame[4] = 0x04; frame[5] = 0x02                 // cmd 0x0204 LE
        frame[6] = 0x01                                  // seq
        frame[7] = 0x2f; frame[8] = 0x00                 // plen = 47
        frame[9] = 0x06; frame[10] = 0x02                // payload[0..1]
        val pkts = EncoLinkReassembler.parse(frame)
        assertEquals(1, pkts.size)
        val p = pkts[0]
        assertTrue(p.valid)
        assertEquals(0x0204, p.cmd)
        assertEquals(0x01, p.seq)
        assertEquals(47, p.plen)
        assertEquals(47, p.payload.size)
        assertFalse(p.isResponse)
        assertEquals(0x0200, p.group)
    }

    @Test
    fun `encoLink decodes the response bit`() {
        // AA 07 00 00 | 00 81 03 00 00  -> cmd 0x8100, response of 0x0100
        val frame = bytes(0xAA, 0x07, 0x00, 0x00, 0x00, 0x81, 0x03, 0x00, 0x00)
        val p = EncoLinkReassembler.parse(frame)[0]
        assertEquals(0x8100, p.cmd)
        assertTrue(p.isResponse)
        assertEquals(0x0100, p.requestCmd)
        assertEquals(0x03, p.seq)
        assertEquals(0, p.plen)
    }

    @Test
    fun `encoLink reassembles a packet split across two reads`() {
        val frame = bytes(0xAA, 0x07, 0x00, 0x00, 0x00, 0x01, 0x01, 0x00, 0x00)
        val r = EncoLinkReassembler()
        assertTrue(r.feed(frame.copyOfRange(0, 4)).isEmpty())
        val out = r.feed(frame.copyOfRange(4, frame.size))
        assertEquals(1, out.size)
        assertEquals(0x0100, out[0].cmd)
    }

    @Test
    fun `encoLink parses two packets from one buffer`() {
        val a = bytes(0xAA, 0x07, 0x00, 0x00, 0x00, 0x01, 0x01, 0x00, 0x00)
        val b = bytes(0xAA, 0x07, 0x00, 0x00, 0x00, 0x02, 0x02, 0x00, 0x00)
        val out = EncoLinkReassembler.parse(a + b)
        assertEquals(listOf(0x0100, 0x0200), out.map { it.cmd })
        assertEquals(listOf(1, 2), out.map { it.seq })
    }

    @Test
    fun `encoLink handles a two-byte LEB128 length`() {
        // 200-byte payload -> packet 205 -> body 207 -> LEB128 = cf 01
        val payload = ByteArray(200) { it.toByte() }
        val packet = bytes(0x0c, 0x01, 0x05, 200 and 0xFF, 200 shr 8) + payload
        val body = bytes(0x00, 0x00) + packet
        assertEquals(207, body.size)
        val frame = bytes(0xAA, (207 and 0x7F) or 0x80, 207 shr 7) + body
        val p = EncoLinkReassembler.parse(frame)[0]
        assertEquals(0x010C, p.cmd)
        assertEquals(200, p.plen)
        assertEquals(1, p.fragments)
        assertArrayEquals(payload, p.payload)
    }

    @Test
    fun `encoLink reassembles two FSN fragments into one packet`() {
        // 10-byte packet split first(ctrl=1)/last(ctrl=3), each with frag index.
        val packet = bytes(0x0c, 0x01, 0x05, 0x05, 0x00, 0x01, 0x02, 0x03, 0x04, 0x05)
        val half1 = packet.copyOfRange(0, 6)
        val half2 = packet.copyOfRange(6, packet.size)
        val body1 = bytes(0x01, 0x00, 0x00) + half1
        val f1 = bytes(0xAA, body1.size) + body1
        val body2 = bytes(0x03, 0x00, 0x01) + half2
        val f2 = bytes(0xAA, body2.size) + body2
        val r = EncoLinkReassembler()
        assertTrue(r.feed(f1).isEmpty())
        val out = r.feed(f2)
        assertEquals(1, out.size)
        val p = out[0]
        assertEquals(2, p.fragments)
        assertEquals(0x010C, p.cmd)
        assertEquals(5, p.plen)
        assertArrayEquals(bytes(0x01, 0x02, 0x03, 0x04, 0x05), p.payload)
    }

    @Test
    fun `encoLink resyncs past leading garbage without dropping the real frame`() {
        val frame = bytes(0xAA, 0x07, 0x00, 0x00, 0x00, 0x01, 0x01, 0x00, 0x00)
        val out = EncoLinkReassembler.parse(bytes(0xDE, 0xAD) + frame)
        assertFalse(out[0].valid)
        assertTrue(out[0].note.contains("resync"))
        assertEquals(0x0100, out[1].cmd)
    }

    @Test
    fun `encoLink flags a short packet instead of fabricating fields`() {
        val body = bytes(0x00, 0x00, 0x01, 0x02)   // 2-byte chunk < 5-byte header
        val frame = bytes(0xAA, body.size) + body
        val p = EncoLinkReassembler.parse(frame)[0]
        assertFalse(p.valid)
        assertTrue(p.note.contains("header"))
    }

    @Test
    fun `buildEncoLink produces the verified ANC SET and round-trips`() {
        // EXP-0009 ANC SET 0x0404, payload [01,01,mode]; must match the wire bytes.
        val frame = EncoLinkReassembler.buildEncoLink(0x0404, seq = 1, payload = bytes(0x01, 0x01, 0x02))
        assertEquals("aa 0a 00 00 04 04 01 03 00 01 01 02", frame.toHex())
        val p = EncoLinkReassembler.parse(frame).single()
        assertTrue(p.valid)
        assertEquals(0x0404, p.cmd)
        assertEquals(1, p.seq)
        assertArrayEquals(bytes(0x01, 0x01, 0x02), p.payload)
    }

    @Test
    fun `buildEncoLink encodes a two-byte LEB128 length for large payloads`() {
        val payload = ByteArray(200) { 0 }
        val frame = EncoLinkReassembler.buildEncoLink(0x010C, seq = 5, payload = payload)
        // body = 2 (ctrl+rsvd) + 5 (packet header) + 200 = 207 -> LEB128 cf 01
        assertEquals(0xAA, frame[0].toInt() and 0xFF)
        assertEquals(0xcf, frame[1].toInt() and 0xFF)
        assertEquals(0x01, frame[2].toInt() and 0xFF)
        val p = EncoLinkReassembler.parse(frame).single()
        assertEquals(0x010C, p.cmd)
        assertEquals(200, p.plen)
    }
}
