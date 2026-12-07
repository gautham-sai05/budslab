package com.budslab.state

import com.budslab.protocol.EncoLinkReassembler
import com.budslab.protocol.TelemetryFrame
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class DeviceStateHolderTest {

    private fun holder() = DeviceStateHolder(clock = { 0L })

    @Test
    fun `battery frame updates battery state`() {
        val h = holder()
        h.onTelemetryFrame(
            TelemetryFrame.Battery(100, 100, 60, byteArrayOf(0x64, 0x64, 0x3c)),
        )
        assertEquals(BatteryState(100, 100, 60), h.state.value.battery)
    }

    @Test
    fun `own MAC frame updates device info`() {
        val h = holder()
        h.onTelemetryFrame(
            TelemetryFrame.OwnMac("88:92:cc:ef:90:33", byteArrayOf()),
        )
        assertEquals("88:92:cc:ef:90:33", h.state.value.device.mac)
    }

    @Test
    fun `unknown frame mutates no device state but is logged`() {
        val h = holder()
        h.onTelemetryFrame(TelemetryFrame.Unknown(0x01, byteArrayOf(0x75, 0x41, 0x0d)))
        assertNull(h.state.value.battery.leftPercent)
        assertEquals(1, h.state.value.frameLog.size)
    }

    @Test
    fun `log is capped at maxLogEntries`() {
        val h = DeviceStateHolder(clock = { 0L }, maxLogEntries = 3)
        repeat(5) { h.onTelemetryFrame(TelemetryFrame.Unknown(0x01, byteArrayOf())) }
        assertEquals(3, h.state.value.frameLog.size)
    }

    @Test
    fun `multipoint push populates paired hosts from payload ascii`() {
        val h = holder()
        // cmd 0x0204 payload: sub-op 06, count 02, then a name run.
        val payload = byteArrayOf(0x06, 0x02) +
            "Nord".toByteArray(Charsets.US_ASCII) + byteArrayOf(0x00)
        val frame = EncoLinkReassembler.buildEncoLink(0x0204, seq = 1, payload = payload)
        val packet = EncoLinkReassembler.parse(frame).single()
        h.onEncoLinkPacket(packet, frame.joinToString(" ") { "%02x".format(it) })
        assertTrue(h.state.value.pairedHosts.any { it.name == "Nord" })
    }

    @Test
    fun `non-multipoint enco command does not fabricate hosts`() {
        val h = holder()
        // A GET response (cmd 0x8100) must not populate the paired-host list.
        val frame = EncoLinkReassembler.buildEncoLink(0x8100, seq = 1, payload = byteArrayOf(0x00))
        val packet = EncoLinkReassembler.parse(frame).single()
        h.onEncoLinkPacket(packet, "aa")
        assertTrue(h.state.value.pairedHosts.isEmpty())
        assertEquals(1, h.state.value.frameLog.size)
    }
}
