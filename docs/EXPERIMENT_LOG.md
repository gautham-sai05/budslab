# EXPERIMENT_LOG

Append-only. Newest last. Every entry records conditions and raw-data location so
anyone can re-run it. No entry may assert a result the stored data does not show.

---

## EXP-0001 — Workstation and phone environment inventory
- **Date:** 2026-12-07
- **Operator:** automated (Agent 0)
- **Phone:** OnePlus Nord 5 — Android build **unknown** (ADB unavailable)
- **Buds firmware:** unknown (not yet readable)
- **Conditions:** phone attached by USB; buds in charging case, not connected.
- **Method:** `adb devices -l`, `lsusb -v -d 22d9:2764`, `/etc/os-release`,
  `bluetoothctl show`, tool-presence sweep via `command -v`.
- **Observations:**
  - `adb devices` lists no device despite the phone enumerating on USB bus 007.
  - The phone presents a single USB interface, class 6 (Imaging/PTP/MTP). No ADB
    interface (class 0xFF / subclass 0x42) is present.
  - `sudo` requires a password; `l2ping` fails with `Operation not permitted`
    (no `CAP_NET_RAW`).
  - `sdptool`, `hcitool`, `rfcomm` are not present — removed from bluez-utils 5.86.
- **Conclusion:** USB debugging is **disabled on the phone**. All phone-side research
  (Android build, companion app inventory, `dumpsys`, HCI snoop log) is blocked until
  the user enables it. Workstation cannot install packages or use raw HCI sockets
  without an interactive password.
- **Confidence:** VERIFIED (negative result).
- **Raw data:** command output in session transcript; summarised in
  [`DEVICE_INVENTORY.md`](DEVICE_INVENTORY.md).

---

## EXP-0002 — Bluetooth neighbourhood scan and bond-store inspection
- **Date:** 2026-12-07
- **Operator:** automated (Agent 0)
- **Conditions:** 20-second active scan from the workstation; buds in case.
- **Method:** `bluetoothctl --timeout 20 scan on`, then `bluetoothctl devices`,
  then `bluetoothctl info 88:92:CC:EF:90:33`.
- **Observations:**
  - **`OnePlus Buds 4` is already bonded to the workstation**, MAC `88:92:CC:EF:90:33`.
  - It did **not** appear in the live scan results, consistent with being powered
    down inside the closed charging case.
  - Its stored SDP record advertises 12 service UUIDs, of which **three are
    vendor-specific**: `0000079a-d102-11e1-9b23-00025b00a5a5`,
    `df21fe2c-2515-4fdb-8886-f12c4d67927c`, and
    `99999999-9999-9999-9999-999999999999`.
  - Class of Device `0x00240404` = Audio/Video major, Headset minor.
  - `LegacyPairing: no` → bonded via Secure Simple Pairing.
  - The `OnePlus Nord 5` phone (`7C:F0:E5:EC:AB:B6`) is also bonded here and
    advertises A2DP Source + HFP Audio Gateway + PBAP.
  - A second OnePlus audio device, `OnePlus Nord Buds` (`8C:64:A2:2F:B8:9C`), is bonded —
    available as a contrast device.
- **Conclusion:** Bluetooth protocol research is **not blocked by ADB**. The buds can be
  investigated directly from the workstation. The presence of vendor services in a
  *Bluetooth Classic SDP record* is strong evidence that the proprietary control channel
  is RFCOMM/SPP rather than BLE GATT.
- **Confidence:** VERIFIED that these UUIDs are advertised. The function of each vendor
  UUID is UNKNOWN — no commands or framing have been observed.
- **Raw data:** [`captures/public/sdp/buds4_sdp_uuids_2026-12-07.txt`](../captures/public/sdp/buds4_sdp_uuids_2026-12-07.txt)

---

## EXP-0003 — SDP decoder validated offline
- **Date:** 2026-12-07
- **Operator:** automated (Agent 0)
- **Method:** built `tools/sdp_browse.py`, an unprivileged SDP client that speaks
  ServiceSearchAttributeRequest over L2CAP PSM `0x0001`, because `sdptool` no longer
  ships and raw HCI access is unavailable. Validated its data-element decoder against
  six hand-encoded records built from the Bluetooth Core spec (Vol 3 Part B §3.3),
  including 16-bit UUID base expansion, 128-bit UUIDs, nested sequences, the 16-bit
  length form, and RFCOMM-channel extraction from a ProtocolDescriptorList.
- **Observations:** 6/6 tests pass. One initial test assertion was wrong (expected 200
  elements from a 100-element sequence) and was corrected; the decoder was right.
- **Conclusion:** the tool is trustworthy before being pointed at hardware. It is ready
  to run and needs only the buds to be out of the case.
- **Confidence:** VERIFIED (tool correctness, not device facts).
- **Raw data:** [`tests/test_sdp_decode.py`](../tests/test_sdp_decode.py)

---

## PENDING — blocked on physical action
- **EXP-0004** resolve each vendor UUID to its RFCOMM server channel
  (`tools/sdp_browse.py 88:92:CC:EF:90:33`). Needs: buds out of the case.
  This is the highest-value next experiment — it converts three opaque UUIDs into
  connectable endpoints.
- **EXP-0005** phone-side inventory: Android build, companion packages, `dumpsys`
  bluetooth/audio state, active A2DP codec. Needs: USB debugging enabled.

---

## EXP-0004 — Vendor SDP fully resolved; two Enco framings decoded
- **Date:** 2026-12-07
- **Operator:** automated (Agent 0, live device)
- **Conditions:** Buds 4 connected to the workstation over BR/EDR; battery 100%.
- **Method:** `tools/sdp_browse.py` (ServiceSearchAttributeRequest per vendor UUID),
  then `tools/rfcomm_listen.py` passive read on channels 15, 17, 29.
- **Observations:**
  - Three vendor services resolved with names: **`enco link`** → RFCOMM **15**,
    **`RFCOMM COM`** → RFCOMM **17**, **`WATCH`** → RFCOMM **29** (silent while idle).
  - HFP-HF control is RFCOMM **3**; A2DP AVDTP PSM 25; AVRCP AVCTP PSM 23; GATT PSM 31.
  - ch15 push: `AA 36 00 00 04 02 <seq> …`, len field consistent (0x36=54, frame 56B),
    byte 6 increments 01→02 across pushes; body carried both paired hosts' names and
    the phone MAC → connected-device/multipoint state.
  - ch17 on connect emits a fixed 3-frame burst — `03 01 00 03 75 41 0d`,
    `03 02 00 06 <buds-MAC>`, `03 03 00 03 64 64 3c` — then goes quiet.
- **Conclusion:** control plane = **OPPO Enco protocol over Bluetooth Classic RFCOMM**
  (NOT BLE GATT). ch17 op3 = battery L/R/case; `64 64 3c` = 100/100/60, **CONFIRMED**
  against bluetoothctl's independent 100% reading. The vendor channels are
  request/response: they emit a greeting then await commands, so the host→device command
  framing cannot be learned by passive listening alone.
- **Confidence:** VERIFIED (channels, framings, battery decode). Host→device opcodes UNKNOWN.
- **Raw data:** `captures/raw/enco_link_idle_2026-12-07.bin`, `captures/raw/ch17_idle_2026-12-07.bin`,
  `captures/public/sdp/buds4_vendor_sdp_2026-12-07.json`.

---

## PENDING — now the critical path
- **EXP-0005 (needs YOU, physical):** correlation capture. Run
  `tools/enco_monitor.py 88:92:CC:EF:90:33 --channels 15 17 --seconds 60` and perform ONE
  action (tap a bud / remove a bud / open-close case). Reveals which channel reports
  wear/gesture events — read-only.
- **EXP-0006 (needs ADB):** sniff the stock app ↔ buds traffic via the phone's HCI snoop
  log while toggling ANC/EQ. This is the ONLY way to learn the host→device command opcodes
  without blind fuzzing, and is now the single highest-value unblock.

---

## EXP-0005 — Physical-event correlation on vendor channels (negative result)
- **Date:** 2026-12-07
- **Operator:** user performed physical actions (bud removed, tapped, reinserted);
  Agent 0 monitored.
- **Conditions:** Buds 4 connected to workstation (secondary host); passive monitor on
  RFCOMM ch15 + ch17 for 75 s via `tools/enco_monitor.py`. Nothing written to the device.
- **Observations:** the ONLY pushes in the window were (a) the one-time greeting burst at
  t=0 (ch15 multipoint descriptor with seq now `03`, confirming the per-push sequence
  counter; ch17 handshake + battery) and (b) a lone periodic battery frame at t=66.5 s
  (`03 03 00 03 64 64 3c`). **No wear-detection, gesture, or in-ear event appeared on
  either vendor channel.**
- **Conclusion / interpretation:** vendor-channel event notifications are almost certainly
  **gated behind an app-level subscribe/handshake command** that we have not sent — the
  buds emit a fixed greeting, then only unsolicited periodic battery, and withhold event
  streams until a host registers for them. Consistent with the channels being
  request/response (EXP-0004). Also: tap→media and in-ear→auto-pause may be routed via
  AVRCP/HFP rather than the Enco channel. This makes learning the host→device command
  framing (EXP-0006, via the stock app's HCI snoop) the hard dependency for all event and
  control features — passive listening has now reached its ceiling.
- **Confidence:** VERIFIED (negative: no vendor-channel event on ch15/17 without a subscribe).
  The seq-counter-per-push behaviour is now VERIFIED across three connections (01, 02, 03).
- **Raw data:** `captures/raw/correlation_2026-12-07.log`.

---

## EXP-0006 — Full protocol recovered from Melody v17.6.6 SDK (static)
- **Date:** 2026-12-08
- **Operator:** automated (APK-mining agents over the decompiled com.oplus.melody.btsdk)
- **Method:** androguard decompile of the stock companion app (pure-Java SDK); read the
  encoder/decoder/dispatch classes; reconciled every claim against the live captures.
- **Observations (confidence as noted):**
  - **Two-layer enco-link framing, VERIFIED against the ch15 capture:**
    - Link layer: `[0]=0xAA sync | [1]=length (LEB128 varint = #bytes after the length field)
      | [2]=control (low 2 bits = fragmentation FSN: 0 single, 3 last) | [3]=reserved 0 |
      payload@4` (or @5 when fragmented).
    - Packet layer (5-byte header): `[0..1]=command u16 LE (bit15 0x8000 = response flag) |
      [2]=sequence counter (++ per TX, wraps 255) | [3..4]=payload length u16 LE | [5..]=payload`.
    - **No checksum/CRC anywhere** (relies on RFCOMM reliability).
    - Our `AA 36 00 00 04 02 01 2F 00 06 02 …` = command **0x0204** (notify / multi-connect
      status), seq 1, payloadLen 0x2F; payload `[06]=sub-op multi-connect, [02]=device count 2`,
      then two device records → the multipoint state. (So the earlier "TLV" reading was wrong;
      corrected.)
  - **Transport:** insecure RFCOMM via SDP UUID `0000079A-…` (`createRfcommSocketToServiceRecord`).
    Channels 15/17/29 are SDP-assigned, not hard-coded.
  - **Handshake / subscribe (explains EXP-0005's silence), CONFIRMED-IN-CODE:**
    1. on connect → send `0x0100` (get earphone identity), empty payload; device replies `0x8100`.
    2. send `0x0200` (get capability) → device replies `0x8200` with its event-ID set.
    3. send `0x0205` REGISTER_NOTIFICATION_MULTI `[count, ids…]` → device acks `0x8205`.
    4. **only then** does the device push notifications such as `0x0204`.
  - **Opcode scheme:** `0x01xx`=GET, `0x04xx`=SET, `0x02xx`=notify/subscribe, `0x03xx`=OTA;
    response = request | `0x8000`. ANC: **GET `0x010C`**, **SET `0x0404`**, SET payload
    `[0x01, modeType, value]` (modeType 1/5 = mode bitmask; 2 = intensity level byte 0..255).
  - **ch17 `0x03` framing is a DIFFERENT, separate service** — the enco-link parser hard-rejects
    any non-0xAA first byte. ch17 = `[0x03][index][length u16 BE][payload]` (note BIG-endian,
    opposite of enco-link). `03 03 00 03 64 64 3c` = index 3, len 3, battery L/R/case 100/100/60.
  - **MICROPHONE — key negative finding:** grepping the entire decompiled SDK for
    mic/microphone/beamform/vpu/bone/uplink/cvsd/msbc/swb/aptx/wind returns **zero** command hits.
    The app exposes **no** microphone/call/codec control — the only host lever over noise behaviour
    is the ANC mode/level on `0x0404`. Therefore the ANC→call-uplink degradation is **firmware
    behaviour tied to the ANC mode value**, not something a phone-side app can re-route or fix.
    (Independently consistent with the SCO/eSCO architecture.)
- **Confidence:** framing VERIFIED (code + capture agree); opcodes IMPLEMENTABLE (code only, not yet
  replayed on the device); ANC mode→byte enum still THEORETICAL (not in code; needs capture/probe).
- **Raw data:** research/apk_analysis/ (gitignored; quotes decompiled proprietary code).

---

## EXP-0007 — Battery decode triple-confirmed via Android Fast Pair metadata
- **Date:** 2026-12-08
- **Method:** `adb shell dumpsys bluetooth_manager` custom-metadata for 88:92:CC:EF:90:33.
- **Observations:** `untethered_left_battery=100 | untethered_right_battery=100 | case=60`;
  `manufacturer_name=OnePlus Electronics (Shenzhen) Co., Ltd.`; `model_name=OnePlus Buds 4`;
  `optional codec(support=1|enabled=1)` (LHDC active); low-battery thresholds L/R=15, case=19;
  `is_preferred_microphone_for_calls=true`.
- **Conclusion:** our ch17 battery decode (100/100/60) now agrees with THREE independent sources
  (our frame decode, `bluetoothctl`, Android Fast Pair metadata) → VERIFIED.
- **Confidence:** VERIFIED.

---

## EXP-0008 — First bidirectional comms; framing VERIFIED by round-trip
- **Date:** 2026-12-08
- **Operator:** Agent 0 (active, read-only), buds connected to workstation (pairing mode).
- **Method:** `tools/enco_probe.py` sent three read-only requests on enco-link RFCOMM ch15 and
  read the responses. Frames built from the reverse-engineered framing (link `AA <leb128 len>
  00 00` + packet `<cmd u16 LE><seq><plen u16 LE><payload>`).
- **Observations (all VERIFIED — device accepted our frames and answered correctly):**
  - TX `AA 07 00 00 00 01 01 00 00` (cmd 0x0100 identity) → RX cmd **0x8100**, seq 1, payload
    `00 ff 77 5a ea 67 0e 20 07` (status 0x00 = OK; remaining = identity/version block).
  - TX cmd 0x0200 (capability) → RX **0x8200**, payload `00 09 01 02 03 04 08 0b f1 f2 f3`
    = status OK, **count 9, event IDs {01,02,03,04,08,0b,f1,f2,f3}** (the subscribable set).
  - TX cmd 0x010C (noise mode) → RX **0x810C**, payload `02 18 0c 20 1c` (current ANC state;
    byte semantics being mapped in EXP-0009).
  - The greeting push was again cmd 0x0204 (multipoint), seq now 2.
- **Conclusion:** the enco-link framing, opcode scheme and `response = request|0x8000` rule are
  **VERIFIED on the physical device** by successful round-trip. The connect handshake works. The
  device exposed its 9-entry notification capability set, so event subscription (0x0205) is now
  possible — removing the EXP-0005 limitation. No device state was changed (read-only opcodes only).
- **Confidence:** VERIFIED (framing, handshake, these opcodes).
- **Raw data:** `captures/raw/probe_readonly_2026-12-08.log`.

---

## EXP-0009 — ANC mode SET verified on device; mode enum mapped by ear
- **Date:** 2026-12-08
- **Operator:** Agent 0 sent SETs; user (buds in ears) reported the audible mode for each value.
- **Method:** `tools/enco_probe.py --allow-set`, enco-link ch15, SET cmd **0x0404** with payload
  `[0x01, 0x01, <value>]` (subtype 0x01 CurrentNoiseMode, modeType 0x01 bitmask, value = mode bit).
  Each SET returned `0x8404` payload `00` (ACK/success) and produced an audible mode change.
- **Observations (VERIFIED by ear on the physical Buds 4):**
  | value | audible mode |
  |---|---|
  | `0x01` | Off (no active effect) |
  | `0x02` | ANC (noise cancelling) |
  | `0x04` | Transparency |
  | `0x08` | Adaptive |
  - `0x010C` GET is a static info field (`02 18 0c 20 1c`), NOT the live mode — it does not change
    when the mode is set, so live mode must be read via notification, not this GET.
- **Conclusion:** **BudsLab can set ANC mode on the Buds 4** — first VERIFIED device control.
  SET `0x0404` payload `[01, 01, {01 off | 02 ANC | 04 transparency | 08 adaptive}]`. This is also the
  only host lever over noise/mic behaviour (EXP-0006), so it is the control the microphone
  experiment will toggle while measuring call uplink.
- **Confidence:** VERIFIED (SET opcode, payload structure, and the four mode byte values).
- **Raw data:** `captures/raw/anc_map_2026-12-08.log`, `captures/raw/probe_readonly_2026-12-08.log`.
- **Note:** device state was changed (noise mode) and restored to ANC (0x02) after mapping; fully
  reversible, and changeable from the stock app at any time.

---

## EXP-0010 — Enco-link parser corrected to the two-layer model; fragment reassembly added
- **Date:** 2026-12-08
- **Operator:** automated (Agent 1, host-side only — NO device interaction)
- **Context:** the promoted/tested codec (`protocol/codec.py` `decode_ch15`, Android
  `FrameParser.decodeEncoLink`, and the `connected_hosts` registry entry) still modelled the
  enco-link frame as a FIXED header `AA <len> 00 00 04 02 <seq>`. That was the pre-EXP-0006
  reading: it hard-codes the bytes `04 02` as a static header when they are in fact the packet
  **command 0x0204** (little-endian), and treats the packet sequence byte as a frame-level field.
  The only code implementing the verified two-layer model was `tools/enco_probe.py`, whose private
  `parse()` assumed a 1-byte LEB128 length and did not buffer across socket reads — so a 2-byte
  length or a response split over multiple `recv()`s (or an FSN-fragmented response) would be
  mis-parsed or silently truncated. This is the real, in-repo instance of the "oversized /
  mis-reassembled response" class of bug.
- **Method (host-side, offline):**
  - Added `EncoLinkReassembler` + `EncoLinkPacket` to `protocol/codec.py`: a stateful link reader
    that (a) decodes multi-byte unsigned LEB128 lengths, (b) buffers across reads and emits only
    complete packets, (c) reassembles FSN fragments (control `&3`: 0 single, 1/2 first/middle,
    3 last; fragment-index byte present only when fragmented), (d) resyncs on leading garbage
    without silently dropping the real frame, and (e) flags short/truncated packets instead of
    fabricating fields. No checksum is expected or added (verified: none exists).
  - Mirrored it in Kotlin: `EncoLinkReassembler` + `EncoLinkPacket` in the
    `bluetooth-protocol` module.
  - Pointed `tools/enco_probe.py` at the authoritative `EncoLinkReassembler` (one persistent
    instance across recvs), removing its buggy local `parse()`.
  - Corrected the `registry.yaml` channel-15 model: new `enco_link_framing` entry documenting the
    link + packet layers; `connected_hosts` re-scoped to "command 0x0204 carried over that framing".
  - Added regression tests pinning: the verified ch15 capture re-read as cmd 0x0204; the response
    bit (0x8100←0x0100); two packets in one buffer; a packet split across two reads; a 2-byte
    LEB128 length; two-fragment FSN reassembly; resync past garbage; and short-packet rejection.
    (Python `tests/test_protocol.py`, Kotlin `FrameParserTest`.)
- **Before/after:**
  - BEFORE: `decode_ch15` reports a fixed `header=[00 00 04 02]` and `seq=frame[6]`; any frame with
    a different command, a 2-byte length, or arriving in fragments is mis-modelled; `enco_probe`'s
    reader truncates on a multi-recv or multi-byte-length response.
  - AFTER: the exact same captured bytes decode to `cmd=0x0204, seq=1, plen=47`; split, multi-frame,
    multi-byte-length and fragmented inputs all reconstruct to the correct packet, verified by the
    reconstructed payload length matching the declared `plen`.
- **Observations:** Python suite **21/21 pass** (was 13; +8 new reassembly/boundary tests), SDP
  suite 6/6. Kotlin tests written and mirror the Python cases.
- **Confidence:** VERIFIED (host-side parser correctness, against the stored ch15 capture and
  synthetic boundary vectors). The FSN fragment-index position is CONFIRMED-IN-CODE
  (research/apk_analysis/01_FRAMING.md §1.1), not yet observed on a live multi-fragment capture —
  a real fragmented response is the next capture that would promote it to VERIFIED-on-wire.
- **Limitations:** the Kotlin module could not be compiled/tested here (no JVM/Gradle in this
  environment); the Kotlin change is reviewed by hand and mirrors the verified Python. No device
  interaction occurred — this is a pure host-side parser fix.
- **Raw data:** code + tests in this commit; existing capture `enco_link_idle_2026-12-07.bin` is the
  ground-truth vector.

---

## EXP-0011 — 0x011E "oversized response" proven to be a host parser artifact, not a device defect
- **Date:** 2026-12-08
- **Operator:** Agent 0 (lead, main thread), live device, READ-ONLY (GET opcodes only).
- **Conditions:** Buds 4 connected to the workstation over BR/EDR; battery 90%. One RFCOMM ch15
  session. No SET (0x04xx), no OTA (0x03xx) — only identity 0x0100 and the ear-scan GET 0x011E.
- **Background:** `captures/raw/probe_getsweep_2026-12-08.log` recorded a 0x011E request whose
  response the THEN-CURRENT `enco_probe.py` parser decoded as `cmd=0x1e00, plen=45064` plus a
  stray `trailing d1` — the "oversized / mis-reassembled response" the continuation brief flagged.
  The raw bytes had not been saved, only that lossy parse.
- **Method:** re-ran the identical 0x011E GET with the corrected `EncoLinkReassembler`
  (EXP-0010), this time saving the raw RX bytes (`--raw`). Then re-parsed the raw capture offline.
- **Observations (VERIFIED on device + against saved raw bytes):**
  - The 0x811E response's link header is **`aa b7 01 00 00 1e 81 02 b0 00 …`** — i.e. a **2-byte
    LEB128 length = 183** (0xb7 has its continuation bit set; `0x37 | (0x01<<7) = 183`).
  - The OLD parser assumed a 1-byte length, read `0xb7 = 183` as the whole length, and thereby
    misaligned every packet-layer field → phantom `cmd=0x1e00`, `plen=45064`, and a "trailing"
    byte. **Pure host-side misparse.**
  - The CORRECTED parser decodes it as `cmd=0x811E (response of 0x011E), seq=2, plen=176,
    payload=176 bytes, fragments=1, valid=True` — `got == plen`, zero slack, no trailing.
  - The response is a **single frame** (not fragmented); the defect was the multi-byte LEB128
    length alone, which is one of the two bug classes EXP-0010 fixed.
- **Conclusion:** the 0x011E "oversized response" is **NOT a device defect** — it was the host
  tool's single-byte-length assumption. Classified FALSE POSITIVE as a device/security issue;
  CONFIRMED as a (now-fixed) host parser bug. 0x011E/0x811E is a valid read-only GET whose response
  is a 176-byte hearing-enhancement / ear-scan data block (payload semantics EXPERIMENTAL — the
  bytes look like IEEE-754 floats + a trailing tag, not yet decoded).
- **Confidence:** VERIFIED (framing, the multi-byte-LEB128 root cause, and the corrected decode,
  all against saved raw device bytes).
- **Limitations:** the live multi-FRAGMENT (FSN) path is still only CONFIRMED-IN-CODE — this
  response fit in one link frame, so it exercised multi-byte LEB128 but not reassembly across
  fragments. A response larger than the device MTU is the capture that would promote FSN
  reassembly to VERIFIED-on-wire.
- **Raw data:** `captures/raw/ear_scan_011e_2026-12-08.bin` (gitignored — contains the ch15
  connected-hosts frame with host names/MACs, and ear-scan data; do NOT commit),
  `captures/raw/probe_011e_2026-12-08.log`. Regression test (dummy payload, no personal bytes):
  `test_enco_link_0x811e_regression_the_old_parser_misread` in `tests/test_protocol.py`.

---

## EXP-0012 — Full command opcode map mined from the stock-app command dispatch
- **Date:** 2026-12-08
- **Operator:** Agent 0 (lead, main thread). STATIC analysis of the already-decompiled Melody SDK
  (`research/decompiled/`, gitignored). No device interaction; no writes.
- **Method:** the SDK's command-dispatch classes (`…/protocol/commands/{h,i,j,k,…}.txt`) embed one
  lazy-log `Supplier` per command, each returning a string `"<method> UNSUPPORTED cmd=0x" +
  Integer.toHexString(N)`. Parsed every `"<name> … cmd=0x"` paired with its following
  `com.google.gson.internal.a.i(N, sb)` across all dispatch files and converted N (decimal) → hex.
- **Observations:** **49 distinct command opcodes** recovered (GET group `0x01xx`, SET group
  `0x04xx`). Full table in `docs/HIDDEN_FEATURES.md §0` and the headline SETs in
  `protocol/registry.yaml` (confidence: implementable). Highlights: `setFindMode 0x0400`,
  `setEqMode 0x0406`, `switchCompactnessDetectionStatus 0x0405` (fit/in-ear), `setEqInfo 0x0418`
  (custom EQ), `setHighAudioCodecType 0x041A`, `setBassEngineValue 0x041B`,
  `setSpatialAudioType 0x041E`, `setGameStatus 0x0420`, `setHeadsetSpatialType 0x0422`,
  `setVolumeValueInfo 0x0427`, `setTapLevelSettingValue 0x042D`.
- **Two cross-checks that validate the decode:**
  1. `setSupportNoiseReduction / setCurrentNoiseReduction = 1028 = 0x0404` — identical to our
     independently **VERIFIED** ANC SET (`anc_set`, EXP-0009/0010). Same opcode, two independent
     sources → the decimal→hex reading and the "these are real command codes" claim both hold.
  2. `getEarScanData = 0x011E` — matches the ear-scan GET whose framing we VERIFIED in EXP-0011.
- **Key correction (propagated to HIDDEN_FEATURES §0, SPATIAL_AUDIO_RESEARCH):** the `"UNSUPPORTED
  cmd=0x…"` wording is a **code-dispatch-path log tag, NOT a device-rejection verdict** — proven by
  the fact that the working, VERIFIED ANC `0x0404` prints the exact same wording. Earlier notes that
  read spatial/AI "UNSUPPORTED" as evidence the device refuses those commands are **withdrawn**; the
  log says nothing about device acceptance. Only a capture or a watched probe decides that.
- **Gap:** gesture *action* remap (`setKeyFunctions`/`KeyFunctionInfo`) has **no standalone opcode**
  in the dispatch log — it rides a more general function/feature command (candidate
  `setSwitchFeature 0x0403`). Pinning it is the top HCI-capture target.
- **Confidence:** IMPLEMENTABLE for every opcode (interface fact recovered from app code; NOT seen
  on the wire to this unit). The encoder still REFUSES to emit all of them (confidence != verified);
  test `test_encoder_refuses_implementable_mined_opcodes` enforces this.
- **Promotion path:** per feature — read-only HCI snoop of the stock app toggling it →
  `EncoLinkReassembler` decode of the ch15 frame → confirm cmd + payload → one watched host→device
  replay (CLAUDE.md rule 6 gate). `0x0404` has completed this loop; the rest are next.
- **Source location:** `research/decompiled/…/protocol/commands/` (gitignored; proprietary source
  NOT committed). Only the derived opcode→name facts are published, consistent with the existing
  public registry entries and CLAUDE.md rule 7.

---

## EXP-0013 — Live laptop dual-connect attempt; SDK payload synthesis; 0x811E container correction
- **Date:** 2026-12-08
- **Operator:** Agent 0 (lead, main thread), owner offline with standing full authorization
  (phone ADB + own-device testing). Parallel fork agents did READ-ONLY static SDK analysis; all
  device/host actions were on the main thread.
- **Goal:** with the owner offline, obtain a live RFCOMM path to the buds to promote mined opcodes
  (EXP-0012) from IMPLEMENTABLE to VERIFIED. Owner physically put the buds in pairing mode and asked
  for a laptop multipoint ("dual") connection.
- **What worked:** the workstation successfully paired + trusted + connected to the Buds 4
  (`88:92:CC:EF:90:33`); the enco-link vendor UUID `0000079a-…` was present on the laptop link while
  the phone also held the buds (true multipoint).
- **What blocked live verification (two independent walls):**
  1. **Stock app is not ADB-drivable.** Every Melody entry point (SpringBoardActivity,
     DetailMainActivity, deeplink) requires OEM system permissions (`oplus.permission.safe.IOT` /
     `OPLUS_COMPONENT_SAFE`) that the adb shell (uid 2000) cannot hold → `SecurityException`. So the
     phone-side "drive the app + HCI-snoop" plan is not automatable; it needs the owner's hands.
  2. **Multipoint enco-link is single-owner.** With the phone connected, opening RFCOMM ch15 from the
     laptop returned `OSError 16 EBUSY` (or hung): the buds expose exactly one enco-link control
     channel and the phone held it. Disabling phone Bluetooth (`adb cmd bluetooth_manager disable`,
     reversible) to free it caused the buds to drop the laptop link too, and the laptop bond then
     failed with `br-connection-key-missing`; the buds would not re-enter discoverable pairing mode
     without the physical case button (owner offline). Phone BT was re-enabled and the buds
     reconnected to the phone — **device restored to the owner's known-good state.**
- **Conclusion:** fully-autonomous live command verification is **not reachable while the phone is
  the primary and the owner is offline.** It needs one of: owner toggling Melody by hand during an
  HCI snoop, OR the buds bonded to the workstation *as sole host* (laptop-only), OR root HCI on the
  phone. Recorded so the next session starts from the right setup.
- **0x811E container correction (important, no device needed):** the ear-scan agent recovered a
  `parseEarScanResult` container `[action u8][dataLen u16 LE][data][uid u32 BE]` (`d.txt:342-356`).
  Tested against our saved EXP-0011 176-byte `0x811E` payload it **does NOT fit** (dataLen → 43011).
  Therefore that container belongs to a different path (action-14 notify / `sendProcessEarScanData
  0x0415` result), NOT the `getEarScanData 0x011E` GET reply. The 176-byte block stays **EXPERIMENTAL**
  — no field layout asserted. (Prevented a false VERIFIED promotion.)
- **Static yield (IMPLEMENTABLE, from the device's own app code — see docs/COMMAND_PAYLOADS.md):**
  universal payload envelope `[0x01, len, value]` + builder `b.a(addr,cmd,payload)`; ANC `0x0404`
  refined with a hidden **level/intensity** variant (type 2) beyond the 4 modes; key-function remap
  resolved to **SET 0x0401 / GET 0x0108** with a 4-byte-per-item struct `[deviceType,button,
  buttonAction,function]`; full EQ entry layout (0x0406/0x0418, freq-u16 endianness UNKNOWN);
  ear-scan/hearing flow + 3-byte HearingDetectingInfo record; simple-value SETs for game/spatial/
  find/codec/bass/volume/fit.
- **Independent corroboration (Gadgetbridge AGPLv3, cross-model → THEORETICAL unless matched):**
  confirms our exact frame, the vendor UUID, the `0x01xx GET / 0x04xx SET / 0x8xxx response` grouping,
  and `ANC=0x0404`; confirms key-function `0x0401/0x0108`; adds fw `0x0105` / battery `0x0106` /
  status `0x0109` to verify on Buds 4. Relabel adopted: `0x02xx` = SUBSCRIPTION (0x0205/0x0204/0x8205),
  not generic "notify"; `0x03xx` OTA remains uncorroborated.
- **Confidence:** pairing/multipoint behaviour VERIFIED (observed live); payload layouts IMPLEMENTABLE;
  Gadgetbridge opcodes THEORETICAL (cross-model) unless matched. No command was emitted to the buds
  (handshake connect only; every ch15 send attempt failed at connect). No writes occurred.
- **Raw data:** no new device bytes captured (connect blocked). Analysis over the existing
  `captures/raw/ear_scan_011e_2026-12-08.bin` (gitignored). New tool
  `tools/hci_enco_extract.py` (btsnoop→enco-link decoder with the opcode-name map) added for the
  next capture session.

---

## EXP-0014 — Full-app decompile: protocol completeness (49→65), notify decode, OTA trust model
- **Date:** 2026-12-08
- **Operator:** Agent 0 (lead) + parallel READ-ONLY static fork agents. Owner authorized full RE of
  their own app ("reverse all of it; only constraint = no firmware change to the buds"). No device
  interaction, no network, no vendor contact.
- **Method:** decompiled the full first-party `com.oplus.melody` base APK with androguard
  (`tools/decompile_pkg.py` → `research/decompiled/melody_full/`, gitignored): model, common, account,
  health, app, onespace, alive, track, ui, diagnosis (~2000 classes). Extracted all 89,856 DEX
  strings and the manifest. Three fork agents analysed protocol completeness, the OTA/firmware trust
  model, and app security. Lead spot-verified every promoted opcode against `k.txt` send sites.
- **Protocol (VERIFIED-against-source):** the command map grows **49 → 65 opcodes**, mined from
  authoritative send sites (`c.c(op,addr)` capability gate + `b.a(addr,op,P6.b.b)` sender) rather than
  the log table. New GETs: 0x0102, **0x0105 firmware**, **0x0106 battery**, 0x010B,
  **0x010F getEqualizerModeInfo**, **0x0112 multipoint-info**, **0x0114 getZenModeSwitchStatus**,
  **0x011C getTriangleInfo**, 0x011D/0x0121/0x0122/0x0123/0x0125/0x012E (obfuscated), **0x012B
  getGameSoundInfo**; new SET 0x041C (obfuscated). Verified at k.txt:100-101 (0x0105), 1456-1458
  (0x0106), 1483-1484 + 617 (0x010F), 141-142 (0x011C). **Corrected** the EXP-0012-era note that
  Melody doesn't use 0x0105/0x0106 — it does (I'd searched only the log table, not send sites).
  Gadgetbridge independently corroborates 0x0105/0x0106/0x0112. See docs/HIDDEN_FEATURES.md §0.
- **Notify event IDs decoded** (from `NotificationCommandManager` f.txt): 0x01 battery, 0x02 earbud
  status (wear/in-ear), 0x03 noise mode, 0x04 compactness/fit, 0x0b personalized-ANC result; 0x08 is
  one of head-motion/voice-assist/le-br/ai-translation (not 1:1 pinned, THEORETICAL). **0xf1/f2/f3
  have NO app-side handler** — downgraded from "most interesting" to UNKNOWN. See HIDDEN_FEATURES §A.
- **Debug surface:** `DebugCommandManager` (obfuscated `M6.a`) is a raw per-module internal-state dump
  channel (`DebugDataInfo{type,status,dataLength,byte[]}`, multi-packet reassembly) — **mechanism
  CONFIRMED, opcode still UNPINNED** (class not in the decompiled tree). Flagged to the security track.
- **IPC≠opcode rule confirmed:** the app's AIDL IPC `case N` numbers are a separate, offset namespace
  from BT opcodes (IPC 1069=setHostTriangleInfo vs BT 0x042D=setTapLevelSettingValue). Only
  `c.c/b.a/t()` send-site constants are real opcodes — enforced project-wide.
- **OTA/firmware trust model (static):** endpoints `v1/earphone/firmwareInfo` (check) /
  `firmwareImage` (download), auth via `/identity/v1/ticket/generate` + `authorization/v1/token/refresh`;
  host runtime-resolved from a server `domain-config` (not a static literal). Integrity = server-asserted
  **SHA-256** (`common/util/q.txt`) + **CRC32** per OTA block; **NO in-app firmware signature** (the
  only Signature logic is an APK self-repackaging detector). On-wire OTA = Qualcomm **GAIA VM-Upgrade**
  over enco-link, opcodes 0x0300–0x030B / 0x83xx (SYNC/START/DATA/BLOCK-VERIFY(CRC32)/VALIDATE/
  TRANSFER-COMPLETE/COMMIT/ABORT/ERROR/SWITCH/GET-MTU; MTU 6000, resume supported).
- **Firmware acquisition verdict:** image **NOT obtainable within scope** — no package cached on
  phone-accessible storage; the parser class `FirmwareFileDO$HeaderDO/$SectionDO` is **referenced but
  not defined** in this APK (confirmed by enumerating all 14,567 classes); the only routes are querying
  OnePlus's OTA server (transmits device IDs + auth ticket → out-of-scope vendor contact + PII) or
  dumping the buds (no read-flash opcode; firmware writes prohibited). Firmware *internals* remain
  **NOT TESTED**, consistent with FIRMWARE_SECURITY_ANALYSIS §0; this pass hardened the trust model.
- **App security audit:** a full static audit was performed; findings (TLS pinning, request-signing,
  exported-component, telemetry, data-at-rest) are recorded **PRIVATELY** in `research/security/`
  (gitignored, never disclosed) per the public/private split — not enumerated here.
- **Confidence:** opcode additions IMPLEMENTABLE (verified against source, not yet on wire); OTA model
  CONFIRMED-IN-CODE; firmware internals NOT TESTED. No device write, no network, no vendor contact.
- **Source:** `research/decompiled/melody_full/` (gitignored, proprietary — NOT committed). Only derived
  interface facts are published.

---

## EXP-0015 — Phone-side HCI opcode capture is NOT feasible on this OxygenOS build (adb/no-root)
- **Date:** 2026-12-08
- **Operator:** Agent 0 (lead), owner-authorized, read-only ADB. Reversible BT cycle only.
- **Goal:** capture the stock app's enco-link frames on the wire by pulling the phone's HCI snoop via
  `adb bugreport` (the long-recommended path to promote opcodes IMPLEMENTABLE → VERIFIED).
- **Method:** confirmed `settings get secure bluetooth_hci_log = 1`; triggered a clean reconnect
  (reversible `cmd bluetooth_manager disable`/`enable`) so the full handshake + app sync would be in the
  snoop; pulled `adb bugreport` (40 MB) and inspected the Bluetooth logs it bundles.
- **Findings (definitive for this device):**
  - The bugreport contains **no standard `btsnoop_hci.log`** (only `nfcsnoop_nci_logs` matched "snoop").
  - OxygenOS instead bundles proprietary **`FS/data/misc/bluetooth/logs/bluetooth_<ts>_<pid>.log`** files —
    these are **Fluoride verbose *text* debug logs** (`rfc_l2cap_if.cc`, `interop_oplus.cc`, …), NOT
    Wireshark-readable btsnoop. `tshark` rejects them ("appears to be damaged").
  - Those text logs record RFCOMM events and **buffer lengths** (e.g. `RFCOMM_BufDataInd: Handling UIH
    event, buf_len=15`) and the buds MAC, but **do NOT dump the RFCOMM payload bytes** — so enco-link
    opcodes/payloads cannot be recovered from them.
  - The newest bundled log predated the 12:48 reconnect by hours: the **live** snoop buffer is not flushed
    into a bugreport, and the live file under `/data/misc/bluetooth/logs/` is **root-only** (the device is
    not rooted; `run-as com.oplus.melody` is denied — app not debuggable).
- **Conclusion:** **phone-side passive HCI payload capture is unavailable on this phone without root.**
  The `scripts/capture_hci.sh` bugreport approach does not yield a parseable HCI snoop here. Therefore the
  "capture the stock app over HCI snoop" promotion path (recommended in HIDDEN_FEATURES / FEATURE_OPPORTUNITIES)
  is **not reachable via ADB on this device** — opcode verification must instead go through the **workstation
  RFCOMM path** (buds bonded to the laptop as sole host; needs the physical pairing-mode button) or a rooted
  phone. Updated guidance accordingly.
- **Confidence:** VERIFIED (observed directly from the bugreport contents and tshark behaviour).
- **Scope/safety:** read-only; the only state change was a reversible Bluetooth off/on cycle; no device
  write, no firmware, no vendor contact. Bugreport stored under `captures/raw/hci/` (gitignored — it
  contains full device logs/PII; never committed).

---

## EXP-0016 — UNBONDED access CONFIRMED + live on-wire verification of ~15 opcodes
- **Date:** 2026-12-08. Operator: Agent 0 (lead), owner full consent for reversible tests on own devices.
  READ-ONLY (GET opcodes only); no SET, no OTA, no firmware. Workstation RFCOMM to the buds.
- **Headline (security):** from a workstation **completely unbonded** to the buds (`bluetoothctl info` →
  `Paired: no, Bonded: no, Trusted: no`, "device not known"), a plain `socket.connect((mac, 15))`
  **succeeded** and the buds served a valid enco-link `0x8100` identity reply — bond state **unchanged**
  after (no silent pairing). The vendor control/telemetry channel requires **neither BT bonding nor
  app-layer auth**. The buds page-accept new hosts while already connected to the phone (multipoint). See
  VR-0001 (CONFIRMED) + VR-0017. Public prior art for the class: ERNW 2025 Airoha earbud CVEs
  (CVE-2025-20700/20701 "missing authentication"), and the GAIA VM-Upgrade flow is unauthenticated by
  design (fwupd `qc-s5gen2`). This is the realistic device-compromise vector: unauthorized control + data
  readout by any device in radio range that knows the MAC — not demonstrated code-exec.
- **Live verification (promotes IMPLEMENTABLE → VERIFIED-on-wire).** The GETs below were sent with the
  `[0x01,0x01]` envelope and returned well-formed `0x81xx` responses (structures; personal values redacted,
  raw in gitignored `captures/raw/getsweep_unbonded_2026-12-08_*.bin`):

  | GET | resp | decoded structure |
  |---|---|---|
  | 0x0100 | 0x8100 | `[status, 8-byte device/version id]` |
  | 0x0200 | 0x8200 | `[status, count=9, event-ids 01 02 03 04 08 0b f1 f2 f3]` (matches EXP-0008) |
  | 0x0103 | 0x8103 | `[status, PID bytes 14 54 06]` |
  | **0x0105** | 0x8105 | `[status, count, ASCII-CSV firmware/version components]` — **firmware GET VERIFIED** (ASCII `"n,n,nnn,…"`) |
  | **0x0106** | 0x8106 | `[status, count=2, {01,pct}{02,pct}]` — **per-bud battery VERIFIED** (both 100%); distinct from ch17 (which adds case) |
  | 0x0107 | 0x8107 | `[status, 01 03, 02 00]` upgrade capability |
  | 0x010C | 0x810C | `[status, ANC-state bytes]` (readback; structure EXPERIMENTAL) |
  | 0x010D | 0x810D | `[status, empty bitmap]` feature-switch (none set) |
  | **0x010F** | 0x810F | `[status, eqModeIndex]` — **EQ-preset readback VERIFIED** (current preset index observed = 4) |
  | **0x0112** | 0x8112 | `[status, count, {MAC(6 LE), type, len8-ASCII name}×n]` — **multipoint device list VERIFIED** (returned the OTHER paired host's MAC+name — redacted) |
  | 0x0114 | 0x8114 | `[status, zenModeOn]` — ZenMode status VERIFIED (=1) |
  | 0x0115 | 0x8115 | `[status, count, {ear, freqId, dB}×n]` — **hearing-enhancement 3-byte records VERIFIED** (dB values redacted — health data) |
  | 0x011C | 0x811C | `[status, fit bytes]` triangle/fit VERIFIED |
  | 0x011E | 0x811E | 176-byte ear-scan block (still EXPERIMENTAL; not field-decoded) |

- **New discoveries on the wire:**
  - **Command group `0x05xx` exists** — unsolicited `0x0500` and `0x0501` notifies (plen 0) arrived after the
    multipoint query. Not in the prior 65-opcode map (which spanned 0x01/0x02/0x03/0x04). Meaning UNKNOWN.
  - **`0x0204` notify can carry JSON** — one push payload began `{"cmd":"sco_caton","earsid…` (an SCO
    audio-stutter telemetry event). So some device→host notifies are JSON, not just binary TLV.
  - `0x0105` firmware is an **ASCII CSV** version string; `0x0106` battery is **per-bud** `[id,pct]`.
- **Not answered in this window** (no reply before the 0x0204 JSON push / timeout): 0x0126 spine, 0x0129,
  0x012A spatial, 0x012B game-sound, 0x0136 LE/BR — likely crowded out; and per EXP-0016b-hardware several
  of these (spine/spatial/head-motion, LE-Audio) are **HARDWARE-ABSENT** on the base Buds 4 (no IMU; no LE
  Audio) so their opcodes are inherited SDK cruft, not live levers.
- **Confidence:** unbonded access CONFIRMED; the ~12 decoded GET structures VERIFIED-on-wire; 0x05xx group
  and JSON-notify CONFIRMED-observed (meanings UNKNOWN). **Raw capture gitignored** (peer MAC/name + hearing
  values = PII; never committed). No SET/OTA/firmware; only read-only GETs; fully reversible.

---

## EXP-0017 — Watched reversible SET campaign: unauthenticated WRITE confirmed; ANC/EQ SET verified
- **Date:** 2026-12-08. Operator: Agent 0, owner full consent for reversible tests. Each SET was a
  bounded, watched probe with a written restore step (CLAUDE.md rule 6). From the **unbonded** workstation
  socket (VR-0001). No firmware, no fuzzing.
- **Unauthenticated WRITE confirmed (the strong PoC):** from a host with `Paired: no`, an ANC SET
  (`0x0404 [01,01,01]`) was **accepted** — the buds returned ACK `0x8404=00` (success), pushed a
  state-change notify `0x0204 [03,01,01,08,00]` (eventId 0x03 = noise-mode), and the readback `0x810C`
  changed from `00 01 01 10 00` to `00 01 01 08 00`. So an unpaired device in range can not only READ but
  **CHANGE device state**. Restored cleanly: SET `0x0404 [01,01,10]` → readback back to `…10 00`.
- **ANC SET 0x0404 VERIFIED on the wire** (ACK + observable state change + notify + clean restore). Value
  semantics: setting value `0x01` resulted in state `0x08`; `0x10` = NORMAL (stable). The set-value →
  resulting-state mapping is NOT a direct echo (level/mode interaction) — recorded as observed, not
  over-interpreted. The `0x810C` readback shape is `[status, 0x01(MODE subType), 0x01(len), value, 0x00]`.
- **EQ SET 0x0406 VERIFIED + payload structure CORRECTED.** Initial probe assumed the ANC-style
  `[0x01,0x01,value]` envelope; the device set its EQ mode-type from **byte[1]** (always 0x01 in those
  frames), so EQ went to mode 1 regardless — and the naive restore left it wrong. The restore probe found
  the real structure: **`0x0406` payload = `[modeType, 0x01]`** (mode-type FIRST). `04 01` set mode-type 4;
  readback `0x810F` returned to the owner's original `00 04`. **EQ fully restored.** Lesson logged: not all
  SETs share one envelope — ANC is `[0x01,0x01,value]`, EQ is `[modeType,0x01]`; verify structure per
  opcode, and the "watched + restore" discipline is what caught and fixed the drift.
- **Change-notify groups observed:** `0x0204 [eventId,...]` (noise-mode change pushed eventId 0x03);
  **group `0x0504`** pushed on EQ change (payload `01`) — concrete use of the new `0x05xx` group
  (EXP-0016). `0x0500/0x0501` also re-observed.
- **Reachability note:** the unbonded page-accept is **intermittent** (classic BT page-scan windows);
  connects sometimes return `EHOSTDOWN` and succeed on retry within a few seconds. Both devices left in
  their original state (ANC NORMAL/0x10, EQ modeType 0x04).
- **Confidence:** unauthenticated WRITE CONFIRMED; ANC-SET and EQ-SET VERIFIED-on-wire; EQ payload
  structure `[modeType,0x01]` VERIFIED. Raw `captures/raw/setprobe_2026-12-08_*.bin` (gitignored).

---

## EXP-0018 — Unauthenticated actuation: find-me locate command accepted from an unbonded host
- **Date:** 2026-12-08. Operator: Agent 0, owner consent. Content-free actuation PoC (no audio captured).
- **Test:** from the UNBONDED workstation socket (VR-0001), sent find-me `0x0400` START then STOP.
- **Result:** the buds **ACKed every one** (`0x8400` status `0x00`) — START `[01,01,01]`, STOP `[01,01,00]`,
  STOP `[01,01,02]`. An unpaired, unbonded peer can invoke a device physical/actuation function. Two STOP
  variants sent so any locate tone ends; reversible.
- **Significance:** reinforces VR-0001/VR-0017 — unauthenticated *actuation* (not just settings/data),
  demonstrated without capturing any audio content. find_mode `0x0400` promoted to VERIFIED (ACK on wire).
- **Confidence:** VERIFIED (ACK observed). Raw `captures/raw/findtone_2026-12-08_*.bin` (gitignored).

---

## EXP-0019 — Read-only verify sweep: gesture map VERIFIED + enum cross-check + feature-absent corroboration
- **Date:** 2026-12-08. Operator: Agent 0, owner consent. READ-ONLY (GETs only); no writes.
- **From the UNBONDED host (VR-0001):**
  - **`0x0108` key-functions (gesture map) VERIFIED** → `[status, count, {deviceType, 0x01, slot, function}...]`
    (18-byte-ish record set). The function ids cross-validate the Gadgetbridge enum **on this device**:
    slot→function `01→0x01 PLAY_PAUSE, 02→0x06 NEXT, 03→0x05 PREVIOUS, 04→0x08 NOISE_CONTROL, 06→0x00 OFF`.
    So the gesture action-id enum is confirmed on the Buds 4 (read-only; no gesture was changed).
  - **`0x010D` feature-switch** re-confirmed `00 00` (empty bitmap).
  - **`0x012A` spatial, `0x0126`/`0x0129` spine, `0x012B` game-sound, `0x0136` LE-BR: NO reply** in-window.
    Consistent with the hardware finding (EXP-0016b): no IMU (spine/spatial inert) and no LE Audio on the
    base Buds 4 — these opcodes exist in the SDK but have no live backing here. (Absence-in-window, not a
    hard proof of rejection; corroborates, does not alone establish.)
- **Confidence:** `0x0108` VERIFIED-on-wire + function enum confirmed; feature-absent reads corroborate
  the no-IMU/no-LE-Audio conclusion. Raw `captures/raw/getsweep2_2026-12-08_*.bin` (gitignored). No writes.
