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
