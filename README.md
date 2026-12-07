# BudsLab

Open-source reverse engineering, firmware research and an independent Android
companion app for the **OnePlus Buds 4**.

> **Status: early. Phase 1 of 8.** This repository currently contains verified
> environment and Bluetooth-service reconnaissance, a working unprivileged SDP
> browser, and the research framework. There is **no protocol implementation yet**,
> because no device command has been captured yet. Nothing here is guessed.

## Why

The stock companion app exposes a fixed subset of what the hardware can do, and
offers no diagnostics. BudsLab aims to document the device properly and give users
and developers real control and visibility — a codec inspector, a microphone lab,
protocol tracing, and ANC/EQ/gesture control built only on interfaces that have been
verified against physical hardware.

The first concrete engineering target is a real problem with this device: **call
microphone quality degrades noticeably when ANC is enabled.** See
[`docs/MICROPHONE_INVESTIGATION.md`](docs/MICROPHONE_INVESTIGATION.md).

## The evidence rule

This project's only real asset is that you can trust it. So:

- Every protocol entry must cite a capture file. **No capture, not in the docs.**
- Every claim carries a confidence label:
  `VERIFIED` · `IMPLEMENTABLE` · `EXPERIMENTAL` · `THEORETICAL` · `HARDWARE-LIMITED` · `FIRMWARE-LOCKED` · `UNSUPPORTED`
- Only measurement on our own physical hardware earns `VERIFIED`. Marketing specs
  and findings from other earbud models never do.
- The app will never show a control that is not backed by a verified interface, and
  never displays simulated data as if it were live.

## What is verified so far

The OnePlus Buds 4 (`88:92:CC:EF:90:33`) advertises **three vendor-specific SDP
service UUIDs** alongside the standard A2DP/AVRCP/HFP set:

```
0000079a-d102-11e1-9b23-00025b00a5a5
df21fe2c-2515-4fdb-8886-f12c4d67927c
99999999-9999-9999-9999-999999999999
```

These are Bluetooth **Classic** SDP records, which is strong evidence that the
proprietary control channel is RFCOMM/SPP rather than BLE GATT. What each service
*does* is entirely unknown and will stay undocumented until captured.

Full detail: [`docs/DEVICE_INVENTORY.md`](docs/DEVICE_INVENTORY.md).

## Layout

| Path | Contents |
|---|---|
| `protocol/` | Packet codec and the command registry — the single source of truth. |
| `bluetooth/` | Transports: RFCOMM/SPP, BLE (bleak), HCI snoop log parsing. |
| `tools/` | Research CLI. `sdp_browse.py` works today. |
| `android/` | Kotlin / Jetpack Compose / Material 3 companion app. |
| `audio/` `microphone/` | Measurement rigs and analysis. |
| `firmware/` `hardware/` | Firmware and component research. |
| `captures/` | `public/` sanitised and committed; `raw/` and `private/` gitignored. |
| `docs/` | The living research documents. |
| `tests/` | Offline tests that do not need hardware. |

## Tools you can run now

```bash
# Resolve a device's vendor service UUIDs to RFCOMM server channels.
# No root required. The device must be powered on and in range.
python3 tools/sdp_browse.py 88:92:CC:EF:90:33 --json captures/public/sdp/buds4_rfcomm.json

# Validate the SDP decoder without any hardware
python3 tests/test_sdp_decode.py
```

`sdp_browse.py` exists because `sdptool` was dropped from `bluez-utils` 5.86; it speaks
SDP directly over L2CAP PSM 1 using unprivileged sockets.

## Privacy and legality

- Bluetooth HCI snoop logs capture **all** traffic on the link, including contacts,
  call metadata and notification content. Raw logs are never committed. Only
  hand-reviewed, sanitised captures go to `captures/public/`.
- No APKs, firmware blobs, decompiled proprietary source, or credentials are
  redistributed here.
- Call-audio recording for the microphone measurements is done on calls between the
  operator's own devices. Recording other parties without consent is illegal in many
  jurisdictions — don't.
- Nothing in this project circumvents DRM or device security. The goal is
  interoperability and diagnostics on hardware we own.

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md). The short version: findings need captures,
claims need confidence labels, and reports of *limitations* are as welcome as features.

## Licence

[Apache 2.0](LICENSE).

Not affiliated with, endorsed by, or connected to OnePlus, OPPO or Savitech.
"OnePlus" and "Buds" are trademarks of their respective owners.
