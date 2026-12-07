# Enco-link protocol specification (OnePlus Buds 4)

Derived from (a) live captures in `captures/` and (b) reverse engineering of the stock
companion `com.oplus.melody` v17.6.6. Opcode *values* and framing are interface facts;
no proprietary source is reproduced here. Confidence labels per `CLAUDE.md`.

## Transport
- Bluetooth **Classic RFCOMM/SPP**, opened by SDP UUID `0000079a-d102-11e1-9b23-00025b00a5a5`
  ("enco link"). Server channel is SDP-assigned (observed **15**). RFCOMM is **insecure**
  (`createRfcommSocketToServiceRecord`, no link-level auth beyond the existing bond). — VERIFIED

## Frame: two layers

### Link layer
```
offset  field
0       0xAA                      sync
1       length                    LEB128 varint = number of bytes AFTER this field
2       control                   low 2 bits = fragmentation FSN (0=single, 3=last fragment)
3       0x00                      reserved
4..     packet                    (offset 5 when fragmented: one extra fragment-index byte)
```
No checksum/CRC (relies on RFCOMM reliability). — VERIFIED against ch15 capture.

### Packet layer (inside the link payload)
```
0..1    command   u16 LE         bit15 (0x8000) set = response to a request
2       sequence  u8             increments per TX, wraps at 255
3..4    payloadLen u16 LE
5..     payload
```
Dispatch key = `(command & 0x7FFF) | (seq<<16)`; module group = `command & 0x7F00`
(0x0100 GET/poll, 0x0200 notify/subscribe, 0x0300 OTA, 0x0400 SET/settings);
response = `request | 0x8000`. — VERIFIED

Worked example (captured): `AA 36 00 00 04 02 01 2F 00 06 02 …`
= link{sync, len 0x36, control 0, rsvd} + packet{cmd **0x0204** notify multi-connect,
seq 1, len 0x2F, payload `06`=sub-op multi-connect `02`=device-count 2, then 2 device records}.

## Connect handshake (required before the device streams events) — CONFIRMED-IN-CODE
1. `0x0100` get earphone identity (empty) → device `0x8100` (+ info burst)
2. `0x0200` get capability → device `0x8200` (event-ID set)
3. `0x0205` register-notification-multi `[count, id…]` → device `0x8205`
4. device now pushes notifications (e.g. `0x0204`)

This explains why passive listening (EXP-0005) saw only a greeting: no subscribe was sent.

## Opcodes — IMPLEMENTABLE unless marked (not yet replayed on device)
| Op | Dir | Meaning | Payload | Source |
|---|---|---|---|---|
| 0x0100 | GET | earphone identity | — | **VERIFIED round-trip, EXP-0008** |
| 0x0200 | GET | notification capability | — | **VERIFIED, EXP-0008** (reply ids {01,02,03,04,08,0b,f1,f2,f3}) |
| 0x0205 | SET | register notifications | `[count, ids…]` | **VERIFIED ack 0x8205, EXP-0009** |
| 0x010C | GET | noise-cancellation info | — | **VERIFIED, EXP-0008** (static field, NOT live mode) |
| 0x011E | GET | hearing-enhancement / ear-scan data | — | **VERIFIED framing, EXP-0011** (reply 0x811E, 176-byte block; semantics EXPERIMENTAL) |
| 0x0404 | SET | noise-cancellation mode | `[0x01, 0x01, mode]` mode: **01 Off / 02 ANC / 04 Transparency / 08 Adaptive** | **VERIFIED by ear, EXP-0009** |
| 0x0412 | SET | personalized ANC | `[ctrl]` | Melody |
| 0x0415 | SET | ear-scan data | blob | Melody |
| 0x8xxx | RSP | response to request `0xxxxx` | — | framing |

ANC mode byte values are **VERIFIED** (EXP-0009): SET `0x0404` payload `[01, 01, mode]` where
mode = `01` Off, `02` ANC, `04` Transparency, `08` Adaptive. Device ACKs with `0x8404` `00`.
Note `0x010C` GET returns a static info field, not the live mode — read live mode via notification.

## ch17 — a separate service (NOT enco-link)
Framing `[0x03][index][length u16 BE][payload]` (big-endian, unlike enco-link). The enco-link
parser rejects any non-0xAA first byte, so ch17 is a distinct channel. `03 03 00 03 64 64 3c`
= index 3, battery Left/Right/case = 100/100/60. — VERIFIED (battery triple-confirmed, EXP-0007)

## Microphone — scope limit (honest)
The Melody SDK exposes **no** microphone/call/codec/beamforming command. The only host control
over noise behaviour is the ANC mode/level (`0x0404`). The ANC→call-uplink degradation is
therefore **firmware behaviour keyed on the ANC mode**, not phone-side-fixable. See
`docs/MICROPHONE_INVESTIGATION.md`.
