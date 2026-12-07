# FEATURE_FEASIBILITY

The master matrix: for each candidate feature of the independent companion app, where
its control most likely lives, how confident we are it can be built, the evidence, and
the next concrete step. This is the honest map — most rows are `THEORETICAL` or
`UNKNOWN` because almost nothing has been captured yet.

Confidence labels: `VERIFIED · IMPLEMENTABLE · EXPERIMENTAL · THEORETICAL ·
HARDWARE-LIMITED · FIRMWARE-LOCKED · UNSUPPORTED`.

- **VERIFIED** — observed on our physical device.
- **IMPLEMENTABLE** — enough is verified to write working code now.
- **EXPERIMENTAL** — decoded once, not yet re-verified across states.
- **THEORETICAL** — hypothesis (incl. all cross-model findings).
- **UNKNOWN** — no evidence either way yet.
- **HARDWARE-LIMITED / FIRMWARE-LOCKED / UNSUPPORTED** — reserved for proven negatives.

"Control location" is where the lever lives in the stack, and is itself a hypothesis
unless marked `VERIFIED`. Pipelines are kept distinct: BLE vs Classic-RFCOMM, A2DP
(playback) vs HFP (call audio), phone-side DSP vs bud-side DSP.

## Master matrix

| Feature | Control location (hypothesis) | Classification | Evidence | Next step |
|---|---|---|---|---|
| **Connection / bonding** | BR/EDR baseband + SDP | `VERIFIED` | Bonded to workstation; full SDP map read; device MAC echoed on ch17 | Already usable as a transport foundation |
| **Service/endpoint discovery** | SDP over L2CAP PSM 1 | `VERIFIED` | `tools/sdp_browse.py` resolved all vendor channels | Done; re-run if firmware changes |
| **Battery telemetry (L/R/case)** | Enco RFCOMM **ch 17** op `0x03`, **bud→host push** | `EXPERIMENTAL` | `64 64 3c` = 100/100/60 %; cross-checked vs `bluetoothctl` once | Capture at multiple charge levels to confirm field order/units → `VERIFIED` |
| **Multipoint / connected-host state** | Enco RFCOMM **ch 15** (`enco link`), **bud→host push** | `EXPERIMENTAL` | One frame decoded: two host descriptors (MAC + name) = workstation + phone | Capture single-host vs dual-host to resolve per-host TLV; find host→device control direction |
| **Own MAC / identity readout** | Enco RFCOMM **ch 17** op `0x02` | `VERIFIED` | Payload `88 92 cc ef 90 33` = device MAC, byte-exact | Usable for device identification |
| **Firmware version readout** | Enco RFCOMM (ch 17 op `0x01`?) | `UNKNOWN` | op `0x01` = `75 41 0d`, meaning unresolved | Capture across a firmware/state change to see what varies |
| **ANC on/off/transparency** | bud-side DSP, toggled via an Enco **command** (channel TBD) | `THEORETICAL` | No command captured; cross-model only | Capture stock app toggling ANC, one state change per capture |
| **ANC strength / adaptive mode** | bud-side DSP via Enco command | `THEORETICAL` | Marketing says adaptive 55 dB; no opcode | After ANC on/off is decoded, sweep the mode setting |
| **EQ / sound profile** | bud-side DSP (dual-DAC) via Enco command | `THEORETICAL` | Dual-DAC is a marketing spec; no opcode; unknown if on-bud or phone-side | Capture each EQ preset switch; determine on-bud vs phone-side by watching whether A2DP stream params change |
| **Gesture / tap mapping** | bud-side config via Enco command | `THEORETICAL` | AVRCP controller role present (`0000110e/f`), but gesture *mapping* config unseen | Capture remapping one gesture in the stock app |
| **Wear detection / auto-pause** | bud sensor → Enco push | `UNKNOWN` | No sensor confirmed; no event frame captured | Capture a remove/insert event; search for a push analogous to battery |
| **Spatial audio / head tracking** | IMU (unconfirmed) + DSP | `UNKNOWN` | No IMU confirmed on-device | See `HARDWARE_ARCHITECTURE.md` §5; capture toggle if feature exists |
| **Call-mic quality / ANC-vs-mic** | **HFP** (RFCOMM **ch 3**) + bud-side mic DSP | `THEORETICAL` | HF record present at ch 3; the flagship problem (`MICROPHONE_INVESTIGATION.md`) | Capture HFP codec negotiation on a call; A/B record ANC on/off |
| **A2DP codec / LHDC selection** | AVDTP (L2CAP PSM 25) capabilities | `UNKNOWN` | SDP advertises no codec; LHDC is marketing only | Capture AVDTP `GetCapabilities`/`SetConfiguration` on a music session |
| **WATCH channel features** | Enco RFCOMM **ch 29** | `UNKNOWN` | Advertised; silent when idle; name "WATCH" | Connect and observe; may be a wearable sidecar |
| **Find-my / ring buds** | Enco command (channel TBD) | `UNKNOWN` | No evidence | Capture if the stock app offers it |
| **Firmware update (OTA)** | Enco RFCOMM or a dedicated channel | `UNKNOWN` | No evidence; **do not attempt writes** (CLAUDE.md rule 6) | Out of scope until framing + safety understood |
| **BLE GATT control** | — | `UNSUPPORTED` (as a control path) | ATT exists at PSM 31 but carries **no** vendor control traffic; all vendor services are RFCOMM | Do not build GATT control; skip in roadmap |

## What is implementable *today*

Only read-only telemetry, and only partially:

- **IMPLEMENTABLE now:** SDP enumeration; reading the device's own MAC (ch17 op `0x02`,
  `VERIFIED`); passively displaying battery (ch17 op `0x03`) and multipoint state (ch15)
  **as EXPERIMENTAL / unverified** in the UI, labelled as such per CLAUDE.md rule 5.
- **Not implementable yet:** every *control* (ANC, EQ, gestures, spatial, find-my). No
  command opcode has been captured, so per the evidence rule none may be shipped. The app
  must render these as an explicit "not supported / unverified" state until captured.

## Pipeline separation (so features are not mis-attributed)

- **Playback DSP (A2DP, PSM 25)** ≠ **call DSP (HFP, ch 3)**. EQ likely rides playback;
  mic/ANC-vs-voice rides the call path. A capture on the wrong pipeline proves nothing.
- **bud-side DSP ≠ phone-side DSP.** Whether EQ/ANC are computed on the bud or on the phone
  is UNKNOWN and determines whether a lever even exists over Bluetooth. The test: does the
  A2DP stream configuration change when the setting changes (phone-side), or only an Enco
  control frame fire (bud-side)?
- **Classic RFCOMM ≠ BLE GATT.** Control is RFCOMM (`VERIFIED`). GATT is not a control path
  here (`UNSUPPORTED` for control).

## Rule reminder

No row graduates to `VERIFIED`/`IMPLEMENTABLE` for a *control* without a capture of the
command and its effect, isolating one variable. Cross-model evidence keeps a row at
`THEORETICAL` only.

---

## Update 2026-12-08 (EXP-0006 → EXP-0010) — several rows have moved

The matrix above was written before the Melody SDK was mined and before bidirectional comms.
Corrections, newest evidence wins (originals left in place, not retro-fitted):

| Feature | Was | Now | Why |
|---|---|---|---|
| **ANC on/off/transparency/adaptive** | `THEORETICAL` | **`VERIFIED`** | EXP-0009: SET `0x0404` `[01,01,mode]`, audible on device, `0x8404 00` ack. First working control. |
| **Own MAC / capability set / connect handshake** | partial | **`VERIFIED`** | EXP-0008: round-trip `0x0100`/`0x0200`/`0x010C`; 9-event capability set read. |
| **EQ / bass / game / key-function / tap-level** | `THEORETICAL` | **`IMPLEMENTABLE`** | apk_analysis 03/04: opcode + payload layout recovered from SDK (`EqInfo`,`BassEngineInfo`,`GameSoundInfo`,`KeyFunctionInfo`). Needs one stock-app HCI capture each to reach the wire. |
| **ANC strength / level** | `THEORETICAL` | **`IMPLEMENTABLE`** | `0x0404` modeType `0x02` + `CurrentNoiseModeInfo.mLevel` (0..255). |
| **Call-mic quality (ANC-vs-mic)** | `THEORETICAL` | **`HARDWARE-LIMITED`** | EXP-0006: whole-SDK grep finds NO mic/beamform/wind/uplink command. Only host lever is ANC mode. Mic DSP is bud-side firmware. See [MICROPHONE_INVESTIGATION.md](MICROPHONE_INVESTIGATION.md). |
| **Firmware update (OTA)** | `UNKNOWN` | **`IMPLEMENTABLE` but OUT OF SCOPE** | apk_analysis 05: full GAIA VM-Upgrade state machine recovered. Flashing prohibited (rule 6); read-only version/sync query only. |

**Protocol-reliability enabler (EXP-0010):** the enco-link parser is now the correct two-layer
model with multi-byte LEB128 and FSN fragment reassembly (`EncoLinkReassembler`). This is what makes
the longer `IMPLEMENTABLE` exchanges (EQ curves, ear-scan, OTA version query) parseable at all — the
old fixed-header decoder would have mis-read any multi-fragment response.

Full current picture: [COMPLETE_HARDWARE_CAPABILITY_MAP.md](COMPLETE_HARDWARE_CAPABILITY_MAP.md) and
[HIDDEN_FEATURES.md](HIDDEN_FEATURES.md).
