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
