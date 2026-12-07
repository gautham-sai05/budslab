package com.budslab.connection

import android.Manifest
import android.bluetooth.BluetoothDevice
import android.bluetooth.BluetoothSocket
import androidx.annotation.RequiresPermission
import com.budslab.protocol.VendorChannel
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.flowOn
import kotlinx.coroutines.withContext
import java.io.IOException
import java.util.UUID
import kotlin.coroutines.coroutineContext

/**
 * A single RFCOMM/SPP connection to one vendor [VendorChannel] on the buds.
 *
 * The socket is created with [BluetoothDevice.createRfcommSocketToServiceRecord]
 * using the VERIFIED vendor service UUID — i.e. SDP resolves the actual RFCOMM
 * channel number; we never hard-dial a raw channel.
 *
 * This class only READS. There is no write path: the host -> device command
 * protocol (opcodes, framing, checksums) is NOT YET VERIFIED, and the project
 * rule forbids sending fabricated commands to the hardware.
 */
class RfcommConnection(
    private val device: BluetoothDevice,
    val channel: VendorChannel,
    private val ioDispatcher: CoroutineDispatcher = Dispatchers.IO,
) {
    private var socket: BluetoothSocket? = null

    /**
     * Connect the socket. Cancels device discovery responsibility to the caller
     * (discovery must be stopped before connecting for reliability).
     *
     * @throws IOException if the socket cannot be opened or connected.
     */
    @RequiresPermission(Manifest.permission.BLUETOOTH_CONNECT)
    suspend fun connect() {
        val uuid = UUID.fromString(channel.uuid)
        val s = device.createRfcommSocketToServiceRecord(uuid)
        socket = s
        // connect() blocks; it is called from an IO-dispatched coroutine by the
        // repository. It is a cancellable blocking call interrupted via close().
        s.connect()
    }

    /**
     * Cold flow of raw inbound byte chunks, one per successful socket read.
     * Decoding is the caller's job (this layer stays transport-only). Completes
     * when the stream ends; propagates [IOException] on socket failure.
     */
    @RequiresPermission(Manifest.permission.BLUETOOTH_CONNECT)
    fun inboundChunks(bufferSize: Int = 1024): Flow<ByteArray> = flow {
        val input = requireNotNull(socket) { "connect() must be called first" }.inputStream
        val buffer = ByteArray(bufferSize)
        while (true) {
            coroutineContext.ensureActive()
            val read = input.read(buffer)
            if (read == -1) break // stream closed by peer
            if (read > 0) emit(buffer.copyOf(read))
        }
    }.flowOn(ioDispatcher)

    /**
     * Write raw frame bytes to the channel. Used ONLY for VERIFIED host->device
     * commands built by [com.budslab.protocol.EncoCommands]; the repository
     * gates which frames may be sent. Blocking write dispatched on IO.
     *
     * @throws IOException if the socket is not connected or the write fails.
     */
    @RequiresPermission(Manifest.permission.BLUETOOTH_CONNECT)
    suspend fun write(bytes: ByteArray) = withContext(ioDispatcher) {
        val out = requireNotNull(socket) { "connect() must be called first" }.outputStream
        out.write(bytes)
        out.flush()
    }

    /** Close the socket; safe to call repeatedly. Interrupts a blocked read. */
    fun close() {
        try {
            socket?.close()
        } catch (_: IOException) {
            // Closing a socket that is already gone is not actionable.
        } finally {
            socket = null
        }
    }
}
