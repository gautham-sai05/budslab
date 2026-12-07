# BLUETOOTH_PROTOCOL

The OnePlus Buds 4 control protocol. This is the headline protocol document; it
contains **only** what has been read off the physical device (`88:92:CC:EF:90:33`)
on **2026-12-07** and decoded from the stored captures. Every unknown is listed as
an explicit backlog item, never guessed.

Confidence labels (project-wide): `VERIFIED` · `IMPLEMENTABLE` · `EXPERIMENTAL` ·
`THEORETICAL` · `HARDWARE-LIMITED` · `FIRMWARE-LOCKED` · `UNSUPPORTED`. Only
measurement on our own hardware earns `VERIFIED`.

## 0. Headline: this is OPPO's Enco TWS protocol over Bluetooth Classic RFCOMM

`VERIFIED.` The buds' own SDP record names its primary vendor service **`enco link`**.
OnePlus is owned by OPPO, and *Enco* is OPPO's earbud brand, so the Buds 4 speak
OPPO's in-house **Enco** TWS control protocol. The control transport is **Bluetooth
Classic RFCOMM/SPP**, not BLE GATT:

- All three vendor services are advertised in a **BR/EDR SDP** record, resolve to
  RFCOMM server channels, and carry an SPP profile descriptor
  (`00001101 … 0x0102`). SDP service records are a BR/EDR construct.
- A GATT/ATT endpoint *does* exist (GAP `0x1800` / GATT `0x1801` at **L2CAP PSM 31**),
  but it carries no observed vendor control traffic. The vendor channels are RFCOMM.

This closes the biggest Phase-1 open question (BLE GATT vs Classic). It is decided:
**Classic RFCOMM.** Consequence for the roadmap: skip BLE-GATT protocol work entirely
(see [`ROADMAP.md`](ROADMAP.md)).

Capture refs:
[`captures/public/sdp/buds4_vendor_sdp_2026-12-07.json`](../captures/public/sdp/buds4_vendor_sdp_2026-12-07.json),
[`captures/public/sdp/buds4_rfcomm_2026-12-07.json`](../captures/public/sdp/buds4_rfcomm_2026-12-07.json),
[`captures/public/sdp/buds4_sdp_uuids_2026-12-07.txt`](../captures/public/sdp/buds4_sdp_uuids_2026-12-07.txt).

## 1. SDP service map — `VERIFIED`

Read with [`tools/sdp_browse.py`](../tools/sdp_browse.py) (an unprivileged SDP client
over L2CAP PSM 1; `sdptool` no longer ships in bluez-utils 5.86). Channel/PSM values
are extracted from each record's `ProtocolDescriptorList`.

| Service name | Service-class UUID | Transport | Endpoint | Role |
|---|---|---|---|---|
| **enco link** | `0000079a-d102-11e1-9b23-00025b00a5a5` | L2CAP → RFCOMM (SPP) | **RFCOMM ch 15** | Vendor: connected-host / multipoint state |
| **RFCOMM COM** | `df21fe2c-2515-4fdb-8886-f12c4d67927c` | L2CAP → RFCOMM (SPP) | **RFCOMM ch 17** | Vendor: device telemetry (battery, MAC) |
| **WATCH** | `99999999-9999-9999-9999-999999999999` | L2CAP → RFCOMM (SPP) | **RFCOMM ch 29** | Vendor: purpose UNKNOWN (silent when idle) |
| Handsfree (HF) | `0000111e` (+ `00001203` Generic Audio) | L2CAP → RFCOMM | **RFCOMM ch 3** | HFP — **call-audio control (the mic lever)** |
| Audio Sink | `0000110b` | L2CAP → AVDTP | **L2CAP PSM 25** | A2DP sink — music playback |
| AVRCP Target | `0000110c` | L2CAP → AVCTP | **L2CAP PSM 23** | Bud accepts AVRCP commands |
| Advanced Audio | `0000110e` / `0000110f` | L2CAP → AVCTP | **L2CAP PSM 23** | AVRCP controller (tap → play/pause) |
| GAP / GATT | `0x1800` / `0x1801` | L2CAP → ATT | **L2CAP PSM 31** | ATT database exists; **no vendor control traffic observed** |
| SDP | `0x00000001` | — | — | SDP itself |

Notes that are themselves evidence:

- **UUID base of `enco link`.** `0000079a-d102-11e1-9b23-00025b00a5a5` is a structured
  128-bit base: the trailing `…00025b…` is an IEEE OUI, with a 16-bit service id
  `0x079A` (1946) slotted into the `0000xxxx` prefix — the same construction Bluetooth
  uses for its own base UUID. This is a vendor-derived base; its owner is treated as
  OPPO/Enco by the service *name*, not by the OUI (the OUI itself is not yet attributed —
  backlog item).
- **`99999999-…-9999` (WATCH)** is a placeholder-looking UUID, a strong fingerprint of an
  SDK default left in shipping firmware. Useful for chipset-SDK identification
  (see [`HARDWARE_ARCHITECTURE.md`](HARDWARE_ARCHITECTURE.md)). Function UNKNOWN.
- **A2DP/AVRCP `ProviderName = "MtView"`** appears in the standard-profile records — an
  additional firmware-stack fingerprint, not yet attributed. `THEORETICAL` as an
  identifier; `VERIFIED` only as a string present in the record.
- **Absent and significant:** no A2DP *Source*, no HFP *Audio Gateway* (correct for a
  headset), no LE Audio / ASHA / Auracast service UUIDs. SDP advertises no vendor codec —
  codec support (incl. LHDC) is negotiated in AVDTP capabilities, not SDP, so SDP says
  nothing about LHDC either way.

## 2. Channel 15 "enco link" framing — `VERIFIED` (two-layer framing)

> **Corrected 2026-12-08 (EXP-0010).** An earlier draft of this section read the frame as a
> fixed header `AA <len> 00 00 04 02 <seq>`. That was wrong: `04 02` is not a header — it is the
> packet **command 0x0204** in little-endian, and the byte after it is the packet sequence. The
> frame is two layers (link + packet), confirmed against both the live capture and the Melody SDK
> (research/apk_analysis/01_FRAMING.md) and round-tripped on the device (EXP-0008).

Two layers:

```
LINK:   AA <len:LEB128> <ctrl> <rsvd=0> [<fragIdx> if ctrl&3 != 0] <packet-chunk>
PACKET: <cmd:u16 LE> <seq:u8> <plen:u16 LE> <payload[plen]>
```

- `0xAA` = sync byte.
- `<len>` = unsigned **LEB128 varint** = count of bytes **after** the length field. 1 byte when
  ≤127, 2+ bytes otherwise. `VERIFIED`: observed `0x36` (54) for a 56-byte frame (56 − 2 = 54).
- `<ctrl>` low 2 bits (`&3`) = **FSN fragmentation**: 0 single/complete, 1/2 first/middle, 3 last.
  When non-zero, one `<fragIdx>` byte precedes the packet chunk and chunks are reassembled.
- `<cmd>` little-endian u16; **bit15 (0x8000) = response** flag; bits 8..14 (`&0x7F00`) = module
  group (0x0100 GET, 0x0200 notify, 0x0300 OTA, 0x0400 SET). `<seq>` increments per TX, wraps 0..255;
  a response echoes its request's sequence.
- **No checksum** anywhere — integrity delegated to RFCOMM reliability.

The authoritative parser is `EncoLinkReassembler` (Python `protocol/codec.py`, Kotlin
`bluetooth-protocol` module): it decodes multi-byte LEB128, buffers across socket reads, and
reassembles FSN fragments.

Annotated hex of the actual captured frame (from
[`captures/raw/enco_link_idle_2026-12-07.bin`](../captures/raw) — raw is gitignored for
privacy; the host identifiers below are already inventoried in
[`DEVICE_INVENTORY.md`](DEVICE_INVENTORY.md)):

```
aa                              LINK sync
36                              LINK len = 54 (LEB128, 1 byte); 2+54 = 56 = frame size ✓
00                              LINK ctrl (ctrl&3 = 0 -> single, unfragmented)
00                              LINK reserved
04 02                           PACKET cmd = 0x0204 (LE); group 0x0200 (notify), not a response
01                              PACKET seq = 1 (observed incrementing 0x01 -> 0x02)
2f 00                           PACKET plen = 47 (LE)
06 02                           PAYLOAD: sub-opcode 0x06 (multi-connect), device count 0x02
84 c7 4e 32 35 c0               host record 1: BT MAC, little-endian -> C0:35:32:4E:C7:84 (workstation)
0e 02 01                        record 1 lenHint/type/status
0b                              name length = 11
67 61 75 74 68 61 6d 2d 6c 6f 71   ascii "gautham-loq"  (workstation BT alias, 11 chars ✓)
b6 ab ec e5 f0 7c               host record 2: BT MAC, little-endian -> 7C:F0:E5:EC:AB:B6 (phone)
11 00 00                        record 2 lenHint/type/status
0e                              name length = 14
4f 6e 65 50 6c 75 73 20 4e 6f 72 64 20 35   ascii "OnePlus Nord 5"  (phone name, 14 chars ✓)
```

What is decoded (`EXPERIMENTAL` — decoded once, not re-verified across state changes):
this frame carries **two connected-host descriptors**, each = an embedded little-endian
6-byte BT MAC + an ascii name preceded by a 1-byte length. The two hosts are exactly the
workstation and the phone that the buds are bonded to. **This channel reports the
connected-device / multipoint state**, and the buds reported *both* paired hosts, which
is direct evidence the Buds 4 track multipoint connections.

Direction of the observed traffic: **Buds → Host** (device push). The host→device
*request* direction (does the host poll, or does the bud push autonomously?) is UNKNOWN.

## 3. Channel 17 "RFCOMM COM" framing — `VERIFIED` (framing); battery `EXPERIMENTAL`

Observed as unprompted, periodic pushes from the buds. Multiple frames concatenated in
one read, each:

```
03 <op> 00 <len> <payload[len]>
```

Annotated hex of the actual captured bytes (from
[`captures/raw/ch17_idle_2026-12-07.bin`](../captures/raw)):

```
03 01 00 03  75 41 0d                 op 0x01, len 3, payload 75 41 0d          -> meaning UNKNOWN
03 02 00 06  88 92 cc ef 90 33        op 0x02, len 6, payload = 88:92:CC:EF:90:33 -> the buds' OWN MAC ✓
03 03 00 03  64 64 3c                 op 0x03, len 3, payload 64 64 3c          -> battery L=0x64 R=0x64 case=0x3c
03 03 00 03  64 64 3c                 op 0x03, repeated
```

Decoding:

| op | len | payload | Decode | Confidence |
|---|---|---|---|---|
| `0x01` | 3 | `75 41 0d` | unknown | `UNKNOWN` |
| `0x02` | 6 | `88 92 cc ef 90 33` | the buds' own Bluetooth MAC (byte-for-byte match) | `VERIFIED` |
| `0x03` | 3 | `64 64 3c` | **battery**: Left = 0x64 = 100 %, Right = 0x64 = 100 %, case = 0x3c = 60 % | `EXPERIMENTAL` |

The battery decode is corroborated: `bluetoothctl` independently reported **Battery 100 %**
for the buds at the same instant. It is `EXPERIMENTAL` rather than `VERIFIED` because the
three-field mapping (L/R/case order) has been seen at a single state (100/100/60) and not
yet re-verified against a changing charge level — the experiment that would promote it is
in the backlog below.

Direction of observed traffic: **Buds → Host** (device telemetry push). The host→device
request/poll direction is UNKNOWN.

## 4. Protocol table (project columns) — populated with VERIFIED/EXPERIMENTAL rows only

| Channel/Opcode | Direction | Payload hex | Operation | Response | Confidence | Capture ref |
|---|---|---|---|---|---|---|
| SDP (all) | Host→Dev query | — | Service enumeration | service records | `VERIFIED` | `buds4_vendor_sdp_2026-12-07.json`, `buds4_rfcomm_2026-12-07.json` |
| ch15 cmd `0x0204` | Buds→Host push | `aa 36 00 00` + `04 02 01 2f 00 …` | Report connected-host / multipoint descriptors (notify group 0x0200) | n/a (push) | `VERIFIED` framing / `EXPERIMENTAL` payload offsets | `enco_link_idle_2026-12-07.bin` |
| ch17 op `0x02` | Buds→Host push | `03 02 00 06 88 92 cc ef 90 33` | Report own BT MAC | n/a (push) | `VERIFIED` | `ch17_idle_2026-12-07.bin` |
| ch17 op `0x03` | Buds→Host push | `03 03 00 03 64 64 3c` | Report battery L/R/case | n/a (push) | `EXPERIMENTAL` | `ch17_idle_2026-12-07.bin` |
| ch17 op `0x01` | Buds→Host push | `03 01 00 03 75 41 0d` | unknown | n/a | `UNKNOWN` | `ch17_idle_2026-12-07.bin` |

Authoritative parser (two-layer enco-link framing: LEB128 length + FSN fragment reassembly):
`EncoLinkReassembler` in [`protocol/codec.py`](../protocol/codec.py), mirrored in the Android
`bluetooth-protocol` module. The older [`tools/enco_decode.py`](../tools/enco_decode.py) is a
first-look field extractor kept for the ch17 telemetry stream only.

## 5. To-be-captured backlog (nothing below is written until a capture supplies it)

Each item names the capture that would supply the missing bytes. Isolate **one variable
per capture** (toggle one setting, nothing else) so differing bytes are attributable.

1. **Command/request direction** of ch15 and ch17. Capture a host→device write (if any)
   that precedes or acknowledges a push. Supplies: whether the host polls or the bud
   streams autonomously.
2. **Battery re-verification.** Capture ch17 op `0x03` at several distinct charge levels
   (e.g. drain one bud) to confirm the L/R/case field order and units. Promotes op `0x03`
   from `EXPERIMENTAL` → `VERIFIED`.
3. **ch17 op `0x01` meaning** (`75 41 0d`). Capture across firmware/state changes to find
   what varies. Candidate: a firmware/version or model tag; do **not** assume.
4. **ch15 cmd 0x0204 per-host record grammar** (`0e 02 01` / `11 00 00` lenHint/type/status
   fields, and the exact byte offset of the second host MAC). Capture single-host vs dual-host
   (disconnect one host) to confirm the per-record field layout. The two-layer *framing* is
   resolved (EXP-0010); only the payload record offsets remain `EXPERIMENTAL`.
5. **WATCH channel (ch 29).** Connect and observe; it is silent when idle. Supplies its
   purpose — possibly a wearable/companion sidecar (name is literally "WATCH").
6. **ANC / EQ / gesture opcodes.** Capture the stock app toggling exactly one of: ANC
   on↔off↔transparency, each EQ preset, each gesture mapping. Supplies the command opcodes
   and whether they ride ch15, ch17, or a channel not yet exercised. **None exist in the
   docs until captured.**
7. **Checksums/CRC.** Only determinable once multiple same-type frames with differing
   payloads exist; diff the trailing bytes. Currently neither framing shows an obvious
   trailer, but absence is not proven.
8. **HFP codec in use (ch 3).** Capture the AT handshake / codec-negotiation on an active
   call (mSBC vs CVSD vs a vendor wideband codec). Feeds
   [`MICROPHONE_INVESTIGATION.md`](MICROPHONE_INVESTIGATION.md).

## 6. Hard constraints on this document

- No opcode, UUID, packet layout or checksum is written here unless it is in a capture in
  [`captures/`](../captures). No capture → not in the docs.
- Cross-model findings (Buds 3, OPPO Enco2/Free, Nord Buds, BES/Airoha SDK docs) are
  `THEORETICAL` hypotheses that generate experiments, never evidence about the Buds 4.
- BLE vs Classic, A2DP vs HFP, phone-DSP vs bud-DSP are kept distinct throughout.
