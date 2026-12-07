package com.budslab.connection

import android.Manifest
import android.bluetooth.BluetoothAdapter
import android.bluetooth.BluetoothDevice
import androidx.annotation.RequiresPermission
import com.budslab.protocol.EncoLinkReassembler
import com.budslab.protocol.FrameParser
import com.budslab.protocol.VendorChannel
import com.budslab.protocol.toHex
import com.budslab.state.ConnectionStatus
import com.budslab.state.DeviceState
import com.budslab.state.DeviceStateHolder
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.onEach
import kotlinx.coroutines.launch

/**
 * Connects the verified vendor RFCOMM channels, reads inbound frames, decodes
 * them with [FrameParser], and publishes the result as [DeviceState].
 *
 * Read-only by design: it opens the two decodable channels ([VendorChannel.ENCO_LINK]
 * and [VendorChannel.RFCOMM_COM]) and consumes their telemetry. No commands are
 * ever written, because the write protocol is unverified.
 *
 * @param adapter the system Bluetooth adapter.
 * @param holder the state holder this repository drives.
 * @param scope the scope the read loops run in (injected and owned by the caller).
 */
class BudsRepository(
    private val adapter: BluetoothAdapter?,
    private val holder: DeviceStateHolder = DeviceStateHolder(),
    private val scope: CoroutineScope,
) {
    val state: StateFlow<DeviceState> get() = holder.state

    private val connections = mutableListOf<RfcommConnection>()
    private val readJobs = mutableListOf<Job>()

    // Persist across reads so an enco-link packet split over several socket
    // reads (or fragmented by the device) is reassembled, not truncated
    // (EXP-0010/0011). One reassembler per connection session.
    private var encoReassembler = EncoLinkReassembler()

    /**
     * Connect to the bonded buds identified by [macAddress] and start reading.
     *
     * Requires BLUETOOTH_CONNECT at runtime (API 31+). The caller is responsible
     * for having been granted it; without it [BluetoothAdapter.getRemoteDevice]
     * access and socket connect throw [SecurityException], surfaced as ERROR.
     */
    @RequiresPermission(Manifest.permission.BLUETOOTH_CONNECT)
    fun connect(macAddress: String) {
        val currentAdapter = adapter
        if (currentAdapter == null || !currentAdapter.isEnabled) {
            holder.setConnection(ConnectionStatus.ERROR, "Bluetooth adapter unavailable or off")
            return
        }

        holder.setConnection(ConnectionStatus.CONNECTING)
        encoReassembler = EncoLinkReassembler()   // fresh buffer per session
        scope.launch {
            try {
                val device: BluetoothDevice = currentAdapter.getRemoteDevice(macAddress)
                holder.setDeviceRecord(name = device.name, mac = device.address)

                // Discovery must be stopped before RFCOMM connect for reliability.
                if (currentAdapter.isDiscovering) currentAdapter.cancelDiscovery()

                VendorChannel.decodable.forEach { channel ->
                    val connection = RfcommConnection(device, channel)
                    connections += connection
                    connection.connect()
                    readJobs += launch { pump(channel, connection) }
                }
                holder.setConnection(ConnectionStatus.CONNECTED)
            } catch (e: CancellationException) {
                throw e
            } catch (e: SecurityException) {
                holder.setConnection(ConnectionStatus.ERROR, "Missing BLUETOOTH_CONNECT: ${e.message}")
                disconnect()
            } catch (e: Exception) {
                holder.setConnection(ConnectionStatus.ERROR, e.message ?: "Connection failed")
                disconnect()
            }
        }
    }

    @RequiresPermission(Manifest.permission.BLUETOOTH_CONNECT)
    private suspend fun pump(channel: VendorChannel, connection: RfcommConnection) {
        connection.inboundChunks()
            .catch { cause ->
                holder.setConnection(ConnectionStatus.ERROR, cause.message ?: "Read error on ${channel.serviceName}")
            }
            .onEach { chunk -> dispatch(channel, chunk) }
            .collect { /* side effects handled in onEach */ }
    }

    /**
     * Route one raw inbound chunk to the right decoder.
     *
     * The enco-link channel is fed through a persistent [EncoLinkReassembler]
     * (EXP-0010/0011): the device sends frames whose two-byte LEB128 length and
     * MTU-fragmentation span socket reads, so per-chunk parsing truncated them.
     * Each call emits only the packets now complete; the partial tail is held.
     */
    private fun dispatch(channel: VendorChannel, chunk: ByteArray) {
        when (channel) {
            VendorChannel.RFCOMM_COM -> {
                val frames = FrameParser.decodeTelemetryStream(chunk)
                if (frames.isEmpty()) {
                    holder.logRaw(channel, chunk.toHex(), note = "undecoded telemetry chunk")
                } else {
                    frames.forEach(holder::onTelemetryFrame)
                }
            }

            VendorChannel.ENCO_LINK -> {
                val packets = encoReassembler.feed(chunk)
                if (packets.isEmpty()) {
                    // Not an error: bytes were buffered awaiting the rest of a frame.
                    holder.logRaw(channel, chunk.toHex(), note = "buffered (awaiting full frame)")
                } else {
                    packets.forEach { holder.onEncoLinkPacket(it, chunk.toHex()) }
                }
            }

            VendorChannel.WATCH -> holder.logRaw(channel, chunk.toHex(), note = "WATCH channel (purpose unknown)")
        }
    }

    /** Tear down all read loops and sockets, and reset to DISCONNECTED. */
    fun disconnect() {
        readJobs.forEach(Job::cancel)
        readJobs.clear()
        connections.forEach(RfcommConnection::close)
        connections.clear()
        if (holder.state.value.connection != ConnectionStatus.ERROR) {
            holder.setConnection(ConnectionStatus.DISCONNECTED)
        }
    }
}
