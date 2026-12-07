# Spatial Audio Research — OnePlus Buds 4

Evidence-based status of spatial / head-tracked audio on the Buds 4. Every claim carries a
CLAUDE.md confidence label. No device write was used to produce this; it is static synthesis
from the decompiled SDK class set, the phone's Bluetooth feature flags, and the read-only
capability sweep (EXP-0008). Nothing here is a fabricated feature.

## 1. What the evidence shows

| Signal | Source | Reading |
|---|---|---|
| Head-motion / head-tracking data types in the SDK | `com.oplus.melody.btsdk.api.data.HeadMotionTryResult` (class present) | The SDK models head-motion results → the product line supports head tracking. **IMPLEMENTABLE** interface, feature presence on *this* unit unconfirmed. |
| `headtrackerCodecCapability` enabled on the phone | Phone BT flags (see CLAUDE.md / `research/phone/`) | The phone stack advertises a head-tracker codec capability. **VERIFIED** (phone-side flag); says nothing on its own about the buds. |
| Spatial-audio SET commands exist in the app | Command dispatch (EXP-0012): `setSpatialAudioType 0x041E`, `setHeadsetSpatialType 0x0422`, `getHeadsetSpatialType 0x012A` | The opcodes are recovered. They print under an `UNSUPPORTED cmd=0x…` log, but that wording is a **code-path tag, not a device verdict** — the working ANC `0x0404` carries the identical wording (see HIDDEN_FEATURES §0). **IMPLEMENTABLE** opcode; device acceptance unverified. |
| No spatial field in any captured telemetry | EXP-0004/0008 captures | No spatial-audio state has been observed on the wire. |

## 2. Assessment

- **Head-tracking hardware/pipeline:** the SDK data model and the phone's `headtrackerCodecCapability`
  flag together make head-tracked spatial audio **IMPLEMENTABLE** at the platform level. This is a
  platform capability statement, NOT proof the Buds 4 render spatialized audio — that would need an
  on-device check.
- **Control opcode:** `setSpatialAudioType` (`0x041E`) and `setHeadsetSpatialType` (`0x0422`) are
  present in the dispatch. They print under an `UNSUPPORTED cmd=0x…` log, but that is an SDK code-path
  tag, **not** proof the device rejects them (the working ANC `0x0404` shares the wording — see
  HIDDEN_FEATURES §0). So the control is **IMPLEMENTABLE** at the opcode level; whether the Buds 4
  honour it is unverified and **FIRMWARE-DEPENDENT**. Do not expose it as a working control until
  captured or probed.
- **Rendering location:** spatial audio on TWS earbuds is typically a **phone-side** render (Android
  spatializer / Dolby) feeding a head-tracking stream, with the buds supplying head-pose. This is a
  distinct pipeline from on-bud DSP — per CLAUDE.md rule 3 we do not conflate them. Which side renders
  on the Buds 4 is **NOT TESTED**.

## 3. Confidence summary

- Head-tracking is a product capability of the line: **IMPLEMENTABLE**.
- Spatial-audio SET/GET opcodes exist in the app (`0x041E`/`0x0422`/`0x012A`): **IMPLEMENTABLE**
  (the `UNSUPPORTED` log is a code-path tag, not a device verdict).
- The Buds 4 actually producing spatialized output under our control: **THEORETICAL** — unverified.
- Usable through BudsLab today: **No.** The app correctly lists Spatial audio under "Not yet
  supported"; it is not wired to any control.

## 4. Next experiment to resolve it

Capture the stock Melody app toggling spatial / head-tracking (if the UI offers it on this unit)
over an HCI snoop, isolating that one change, to learn whether a real spatial opcode is emitted and
accepted — promoting this from THEORETICAL to a captured fact. Until then, no spatial control is
added to BudsLab. See also [HIDDEN_FEATURES.md](HIDDEN_FEATURES.md) and
[FEATURE_FEASIBILITY.md](FEATURE_FEASIBILITY.md).
