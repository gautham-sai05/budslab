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
6. **Device safety first — testing posture (updated 2026-12-08, owner-authorized).**
   The owner has given standing authorization to test anything on their own phone (CPH2707)
   and Buds 4 "that can be done." Testing is therefore gated by *reversibility and damage
   risk*, not by a blanket write ban:
   - **Freely allowed (no per-action approval):** all read-only probing (GET sweeps, event
     subscription, passive capture, channel observation); VERIFIED writes (e.g. ANC SET 0x0404);
     reversible host-side actions (unbond/re-pair, HCI snoop toggle); phone-side ADB inspection;
     and capturing the stock app over HCI snoop to learn opcodes.
   - **Allowed, but only as a bounded single deliberate probe with a written hypothesis +
     recovery step** (per `docs/SECURITY_TESTING_METHODOLOGY.md` gate): sending a *specific*
     not-yet-verified vendor command whose effect is predicted and reasoned-reversible. Record
     it in `EXPERIMENT_LOG.md`. This is how unknown SET opcodes get promoted — one at a time,
     watched, restored — NOT by guessing.
   - **Still never (irreversible / brick risk, regardless of authorization):** firmware
     flashing/patching/partition writes/bootloader changes; disabling firmware protections;
     and open-ended / automated *fuzzing* of unknown opcodes ("spray writes to see what breaks").
     These can permanently destroy the hardware and no re-pair recovers them.
   Understand and have the recovery step ready before any write. Stop on instability/overheat/
   repeated disconnects.
7. **Privacy.** Raw HCI snoop logs contain all Bluetooth traffic including personal data.
   Never commit `captures/raw/`. Only sanitised captures reviewed by hand go to `captures/public/`.
   Never commit APKs, firmware blobs, tokens, or decompiled proprietary source.

## Verified device & protocol facts (2026-12-08)
- **Buds 4 = OPPO Enco protocol over Bluetooth Classic RFCOMM.** Vendor UUID
  `0000079a-d102-11e1-9b23-00025b00a5a5` = "enco link" on RFCOMM ch 15; also
  ch 17 "RFCOMM COM" (telemetry), ch 29 "WATCH" (idle-silent). HFP-HF on ch 3.
- **Framing** (confirmed by capture AND by Gadgetbridge's open AGPLv3 impl):
  `AA <len=total-2> 00 00 <code:u16 LE> <seq++> <payloadLen:u16 LE> <payload>`, no checksum.
  Our captured `AA 36 00 00 04 02 01 2F 00 …` = code `0x0204` DEVICE_INFO, seq 1, payloadLen 0x2F.
- ch17 telemetry framing: concatenated `03 <op> 00 <len> <payload>`; op3 = battery L/R/case
  (`64 64 3c` = 100/100/60, confirmed vs bluetoothctl).
- **Phone: OnePlus Nord 5 `CPH2707`, Android 16 (SDK 36), Snapdragon SM8635 (Qualcomm).**
  Companion app `com.oplus.melody` v17.6.6 (decompiled, pure-Java SDK in `com.oplus.melody.btsdk`).
  BT flags: `hfpCodecAptxVoice` (wideband call codec), `a2dpOffloadCodecExtensibility`,
  `headtrackerCodecCapability` all enabled.
- Opcodes beyond `0x0204` are IMPLEMENTABLE at best (from app/Gadgetbridge), not VERIFIED,
  until confirmed by an HCI capture of the stock app or our own replay.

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
Phases 0-3 done; Phase 4+ (app wiring, disclosure) underway. ADB live (Nord 5, serial 3C159J001X200000).
Protocol transport + framing VERIFIED; ~50 opcodes VERIFIED on the wire (EXP-0016/0017/0018). Full Melody
app decompiled; protocol lib + registry + 24 passing tests; Android scaffold; research docs.
- **Opcode map (EXP-0012):** 49-opcode command map mined from the Melody dispatch — IMPLEMENTABLE;
  see docs/HIDDEN_FEATURES.md §0. "UNSUPPORTED cmd=0x" in the app is a code-path tag, NOT device
  rejection (ANC 0x0404 proves it). Gadgetbridge AGPL corroborates frame/UUID/grouping/0x0404.
- **Payloads + enums (EXP-0013/0016):** docs/COMMAND_PAYLOADS.md — universal envelope [0x01,len,value];
  ANC level enum (LOW=0x04/NORMAL=0x10/HIGH=0x08/DYNAMIC=0x20, live=NORMAL); gesture remap SET 0x0401/GET
  0x0108 + action enum; EQ SET 0x0406 = [modeType,0x01]; ear-scan/game/spatial layouts.
- **Live verification DONE (EXP-0016/0017/0018):** the workstation reaches ch15 via a raw RFCOMM socket
  **unbonded** (even while the phone is connected). ~50 opcodes now VERIFIED on the wire (GET sweep +
  ANC/EQ/find-me SET+ACK+restore). New: command group 0x05xx (notifies), 0x0204 JSON notifies.
- **Hardware (EXP-0016b):** base Buds 4 has NO IMU (head-tracking is phone-side emulation; wear detection
  optical) and NO LE Audio — spine/head-motion/spatial-head-track + 0x0424/0x0433 opcodes are inherited
  Pro-model cruft. SBC/AAC/LHDC 5.0; FCC 2ABZ2-E513AR; chipset unresolved (GAIA vs no-aptX/LDAC conflict).
- **Security finding (private):** VR-0001/VR-0017 CONFIRMED — ch15 control channel needs **no bonding and
  no app-layer auth** (unauthenticated read+write+actuation reproduced). CWE-306, CVSS ~7.1. A coordinated-
  disclosure package is ready in research/security/disclosure/ (owner submits; not pushed). Eavesdropping
  (Oneshot mic-audio path) documented as a vendor-verify escalation, NOT live-tested by design.
- **Firmware:** image not obtainable in scope (no local cache, parser not in APK, no vendor-server/PII
  contact); trust model (SHA-256+CRC32, on-device signature) + GAIA OTA state machine documented. No flashing.
- **Next:** owner files the disclosure; optional watched SET promotions for the remaining IMPLEMENTABLE
  opcodes; wire the verified controls into the Android app per docs/ENGINEERING_BACKLOG.md (needs JVM/Gradle).
