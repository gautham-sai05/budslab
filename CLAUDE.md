# CLAUDE.md — BudsLab

## Project
Reverse engineering and open-source companion ecosystem for **OnePlus Buds 4**.
Goal: an independent Android app + Python protocol library giving more control,
transparency and diagnostics than the stock companion app.

## Hard rules (non-negotiable)
1. **Never fabricate** UUIDs, opcodes, packet structures or device capabilities.
   Every protocol entry needs a capture file path in `captures/` or it is not real.
2. **Confidence labels are mandatory** on every claim:
   `VERIFIED | IMPLEMENTABLE | EXPERIMENTAL | THEORETICAL | HARDWARE-LIMITED | FIRMWARE-LOCKED | UNSUPPORTED`
3. **Do not conflate**: BLE vs Bluetooth Classic (RFCOMM/SPP); A2DP playback vs HFP call audio;
   Android-side DSP vs earbud-side DSP. These are distinct pipelines with distinct controls.
4. **Other models are not evidence.** OnePlus Buds 3 / Oppo Enco findings are *hypotheses*
   for Buds 4, never confirmations. Label them `THEORETICAL (cross-model)` until captured.
5. **No fake UI.** The app must never render a control that is not backed by a verified
   device interface. Unsupported features show an explicit "not supported / unverified" state.
6. **Device safety first.** No firmware flashing, no partition writes, no factory reset
   without explicit written user approval in-conversation. Understand recovery before writing.
7. **Privacy.** Raw HCI snoop logs contain all Bluetooth traffic including personal data.
   Never commit `captures/raw/`. Only sanitised captures reviewed by hand go to `captures/public/`.
   Never commit APKs, firmware blobs, tokens, or decompiled proprietary source.

## Verified environment (2026-12-07)
- Workstation: EndeavourOS (Arch), kernel 6.18.35-1-lts, pacman/yay.
- Phone: **OnePlus Nord 5** (USB 22d9:2764, confirmed via lsusb iProduct string).
- Workstation BT: Realtek `0bda:4853`, controller `C0:35:32:4E:C7:84`, BlueZ, role central.
- ADB installed (1.0.41 / android-tools 35.0.2). **ADB not yet authorised** — phone exposes
  only an MTP interface (bNumInterfaces=1, class 6 Imaging/PTP). USB debugging is OFF.

## Architecture
- `protocol/` — device-agnostic packet codec + command registry (Python, source of truth).
- `bluetooth/` — transport layers: BlueZ BLE (bleak), RFCOMM/SPP, HCI log parsing.
- `tools/` — CLI: capture parsing, protocol fuzz-free probing, codec inspection.
- `android/` — Kotlin/Compose app. Modules mirror `protocol/` command registry.
- `research/` — per-agent findings, each with sources.
- `captures/` — `raw/` (gitignored), `public/` (sanitised, committed), `index.md`.
- `docs/` — the 14 living research documents. Update as evidence arrives, never retro-fit.

## Conventions
- Python: 3.14, stdlib + bleak/numpy/scipy. `ruff` style, type hints, no bare except.
- Kotlin: Compose + Material 3, coroutines/Flow, DataStore. Modular Gradle.
- Protocol entries live in `protocol/registry.yaml` — single source consumed by both
  the Python lib and (via codegen) the Android app. Never hand-duplicate opcodes.
- Experiments get an `EXPERIMENT_LOG.md` entry: date, firmware, phone build, conditions,
  raw data path, reproduction steps, confidence.

## Current status
Phase 0 complete (environment discovered). Phase 1 recon in progress.
**Blocked on**: USB debugging enablement on the Nord 5 — gates all device-side research.
