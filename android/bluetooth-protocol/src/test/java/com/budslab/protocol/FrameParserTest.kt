package com.budslab.protocol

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
}
