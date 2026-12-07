package com.budslab.protocol

/**
 * VERIFIED host->device commands. Only commands proven on the physical device
 * live here; the "no fabricated controls" rule means nothing speculative is
 * added. Each builder returns ready-to-write enco-link frame bytes (see
 * [EncoLinkReassembler.buildEncoLink]).
 */
object EncoCommands {

    /**
     * Active-noise-control mode. Byte values VERIFIED by ear on the Buds 4
     * (EXP-0009): SET 0x0404 payload `[0x01, 0x01, <value>]`.
     */
    enum class AncMode(val value: Int, val label: String) {
        OFF(0x01, "Off"),
        ANC(0x02, "Noise cancelling"),
        TRANSPARENCY(0x04, "Transparency"),
        ADAPTIVE(0x08, "Adaptive"),
    }

    /** Command number for the ANC-mode SET (group 0x0400 = settings). */
    const val CMD_SET_NOISE_MODE = 0x0404

    /** Response command the device sends back (request | 0x8000). */
    const val CMD_SET_NOISE_MODE_RSP = 0x8404

    /**
     * Build the VERIFIED ANC-mode SET frame. [seq] is the per-address sequence
     * the caller assigns; the device echoes it in the 0x8404 ACK.
     */
    fun setAncMode(mode: AncMode, seq: Int): ByteArray =
        EncoLinkReassembler.buildEncoLink(
            cmd = CMD_SET_NOISE_MODE,
            seq = seq,
            payload = byteArrayOf(0x01, 0x01, mode.value.toByte()),
        )

    /** True if [packet] is the ACK for an ANC SET, reporting success (status 0). */
    fun isAncAck(packet: EncoLinkPacket): Boolean =
        packet.cmd == CMD_SET_NOISE_MODE_RSP

    /** Status byte of an ANC ACK payload (0x00 = ok), or null if absent. */
    fun ancAckStatus(packet: EncoLinkPacket): Int? =
        packet.payload.firstOrNull()?.toInt()?.and(0xFF)
}
