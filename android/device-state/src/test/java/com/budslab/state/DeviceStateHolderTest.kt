package com.budslab.state

import com.budslab.protocol.TelemetryFrame
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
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
}
