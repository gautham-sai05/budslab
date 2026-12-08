# ROADMAP

Phases 2–8, updated for what the 2026-12-07 captures now establish. The two biggest
earlier unknowns are resolved: the control transport is **Bluetooth Classic RFCOMM**
(the OPPO **Enco** protocol), and we have working read-only telemetry framing. That
reshapes the plan — **BLE GATT protocol work is cut**, and the critical path now runs
through *command* capture.

Confidence labels: `VERIFIED · IMPLEMENTABLE · EXPERIMENTAL · THEORETICAL ·
HARDWARE-LIMITED · FIRMWARE-LOCKED · UNSUPPORTED`.

## Where we are

- **Phase 0 (environment):** complete. See [`DEVICE_INVENTORY.md`](DEVICE_INVENTORY.md).
- **Phase 1 (recon):** largely complete. SDP map, both vendor framings, battery and
  multipoint decode. See [`BLUETOOTH_PROTOCOL.md`](BLUETOOTH_PROTOCOL.md).
- **Phases 2–3 (command capture + opcode verification):** complete (update 2026-12-08). Full Melody app
  decompiled; **65-opcode map** (HIDDEN_FEATURES §0), payloads/enums (COMMAND_PAYLOADS), app architecture
  (APP_ARCHITECTURE). **~50 opcodes VERIFIED on the wire** via the workstation RFCOMM path — EXP-0016 GET
  sweep + EXP-0017/0018 ANC/EQ/find-me SET. The earlier "need HCI snoop / sole-host re-pair" blocker is
  resolved: a raw **unbonded** RFCOMM socket reaches ch15 directly. Feature map + engineering backlog done.
- **Security track:** VR-0001..0017 + a ready coordinated-disclosure package (private). Firmware: static
  trust-model only (no image obtainable in scope; no flashing).
- **Remaining:** owner files the disclosure; promote the rest of the IMPLEMENTABLE SETs via watched probes;
  wire verified controls into the Android app (needs JVM/Gradle, not in-session) per ENGINEERING_BACKLOG.

## What changed vs the original plan

| Was planned | Now |
|---|---|
| Investigate BLE GATT as a possible control path | **Cut.** Control is RFCOMM; GATT (PSM 31) carries no vendor control traffic. `UNSUPPORTED` for control. |
| Discover the control transport | **Done.** Classic RFCOMM/SPP, OPPO Enco, channels 15/17/29. `VERIFIED`. |
| Unknown whether any telemetry readable | **Battery + multipoint + MAC decode** in hand (ch17/ch15). |
| Mic path unknown | **HFP ch 3** identified as the call-audio/mic lever. |

## Critical path (the one ordering that unblocks everything downstream)

```
[P2] command-direction capture ─► [P3] ANC/EQ/gesture opcode capture ─► [P5] protocol/registry.yaml
         │                                   │                                   │
         └► battery/multipoint re-verify     └► HFP ch3 codec capture (P4 mic)   └► [P6] Android app controls
```

The single highest-value next action is a capture of the **host→device write** on a
vendor channel (direction is the one structural unknown that gates decoding every
command). It needs only the buds out of the case and the stock app driving one change.

## Phase 2 — Command direction & telemetry hardening  `IMPLEMENTABLE`

Goal: learn whether the host polls or the bud streams, and lock down the read-only
decode. No risky writes.

1. Connect each vendor RFCOMM channel (15, 17, 29) from Python
   (`AF_BLUETOOTH`/`BTPROTO_RFCOMM`) and log everything pushed unprompted.
2. Capture ch17 op `0x03` at several charge levels → promote battery to `VERIFIED`
   (field order L/R/case, units). One variable per capture.
3. Capture ch15 single-host vs dual-host (disconnect the phone) → resolve the per-host
   TLV grammar and the `00 00 04 02` header.
4. Observe the **WATCH** channel (29) under activity; record its purpose or confirm idle.
5. Determine command direction: does any host→device frame precede/ack a push?

Exit: battery `VERIFIED`; ch15/ch17 request/response direction known; WATCH characterised.

## Phase 3 — Control opcode capture (ANC / EQ / gestures)  `THEORETICAL → VERIFIED`

Goal: turn the stock-app controls into captured opcodes. This is the product-defining
phase. Requires HCI snoop or a sniffer while the stock companion app toggles settings.

1. **ANC**: capture on↔off, off↔transparency, transparency↔on as *separate* single-change
   captures. Identify the command channel (likely ch15 or ch17; possibly a channel not yet
   exercised) and opcode.
2. **EQ**: capture each preset switch; determine on-bud vs phone-side DSP by whether A2DP
   stream config changes (phone-side) or only an Enco frame fires (bud-side).
3. **Gestures**: capture remapping one gesture.
4. Diff same-type frames with differing payloads to expose any **checksum/CRC** trailer.
5. Replay a captured frame (acceptable) before attempting any synthesised write; **no blind
   opcode sweeping** until framing + checksum are understood (CLAUDE.md safety).

Exit: ANC/EQ/gesture commands in captures and `BLUETOOTH_PROTOCOL.md`, each citing a file.

## Phase 4 — Microphone & call-audio investigation  (parallel with P3)

Goal: the flagship problem — mic quality drops with ANC on. HFP path, distinct from A2DP.

1. Capture HFP codec negotiation on **RFCOMM ch 3** during a call (mSBC/CVSD/vendor
   wideband).
2. A/B record a call (own devices only, per privacy/legal rules) with ANC on vs off;
   compare uplink spectra.
3. Decide whether the mic/ANC trade-off is controllable over the Enco protocol or is
   `HARDWARE-LIMITED` / `FIRMWARE-LOCKED`.
   See [`MICROPHONE_INVESTIGATION.md`](MICROPHONE_INVESTIGATION.md).

Exit: call codec identified; the ANC-vs-mic coupling characterised and classified.

## Phase 5 — Protocol library & registry  `IMPLEMENTABLE as captures land`

1. Encode every `VERIFIED`/`EXPERIMENTAL` frame into `protocol/registry.yaml` (single
   source of truth), each row citing a capture.
2. Build the codec in `protocol/` on top of `tools/enco_decode.py`; round-trip tests in
   `tests/` that run without hardware.
3. Transport layer in `bluetooth/` (RFCOMM/SPP; HCI-log parser for offline capture review).

Exit: a Python library that parses and (for verified commands) emits Enco frames.

## Phase 6 — Android companion app  `IMPLEMENTABLE as registry fills`

1. Compose/Material-3 app; modules mirror `protocol/registry.yaml` via codegen (no
   hand-duplicated opcodes).
2. Ship **only** verified controls; everything else renders an explicit "not supported /
   unverified" state (CLAUDE.md rule 5). Live telemetry only — never simulated.
3. First shippable surface: read-only battery + multipoint + device identity (mark battery
   EXPERIMENTAL in UI until P2 promotes it).

## Phase 7 — Firmware analysis (for SoC ID & deeper features)  `blocked`

1. Obtain a firmware image (OTA capture or vendor source); extract with
   `unblob`/`binwalk` (not yet installed — see `DEVICE_INVENTORY.md`).
2. `strings` sweep for SoC family (`bes|airoha|qcc…`) to confirm/deny the BES hypothesis
   in [`HARDWARE_ARCHITECTURE.md`](HARDWARE_ARCHITECTURE.md), and for fuel-gauge/codec IDs.
3. Never flash or write partitions without explicit written approval (CLAUDE.md rule 6).

## Phase 8 — Hardening, docs, release

1. Re-verify the full protocol against a firmware update to catch drift.
2. Finalise all 14 living docs; publish sanitised captures only.
3. Diagnostics suite: codec inspector, mic lab, protocol tracer.

## Standing blockers

- **USB debugging OFF on the Nord 5** — gates all phone-side work (HCI snoop log, `dumpsys`,
  companion-app inventory, active-codec readout). Phase 3/4 capture is far easier with it;
  until then, workstation-side RFCOMM observation carries Phase 2.
- **No `CAP_NET_RAW`, `sudo` needs a password** — blocks raw HCI sockets and package installs
  unattended (`binwalk`/`unblob`/sniffer tooling).
- **No teardown** — SoC/mic/IMU stay `THEORETICAL`/`UNKNOWN` until firmware strings or a
  teardown photo.
