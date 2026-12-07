# COMPLETE_HARDWARE_CAPABILITY_MAP

Evidence-based capability map for the **OnePlus Buds 4**. Every row is labelled with the
CLAUDE.md confidence vocabulary and cites where the evidence lives. An entry derived only
from a decompiled SDK class or an advertised capability bit is a **model of what the device
exposes**, not proof the feature works — those are `IMPLEMENTABLE`/`THEORETICAL`, never
`VERIFIED`. Only things observed on our physical device are `VERIFIED`.

Confidence: `VERIFIED · IMPLEMENTABLE · EXPERIMENTAL · THEORETICAL · HARDWARE-LIMITED ·
FIRMWARE-DEPENDENT · UNSUPPORTED`.

Transport for every control below (unless noted): OPPO **enco-link over Bluetooth Classic
RFCOMM**, two-layer framing (see [BLUETOOTH_PROTOCOL.md](BLUETOOTH_PROTOCOL.md)), command
groups `0x01xx` GET / `0x02xx` notify / `0x03xx` OTA / `0x04xx` SET, response = request | `0x8000`.

"Usable in BudsLab today?" means: backed by a frame the project's codec will actually emit/parse
right now (encoder refuses anything not `verified`).

---

## 1. Noise control

| Feature | Evidence | Opcode / SDK class | Required state | Test method | Observed | Repro | Confidence | In BudsLab today? |
|---|---|---|---|---|---|---|---|---|
| ANC mode: Off / ANC / Transparency / Adaptive | EXP-0009; `captures/raw/anc_map_2026-12-08.log` | SET `0x0404` payload `[01,01,mode]` (`01/02/04/08`) | Connected, buds in ears | Send SET, listen | Audible mode change, `0x8404` `00` ack | Yes (3 connections) | **VERIFIED** | **Yes** |
| Noise-mode readback (live) | EXP-0009 | GET `0x010C` returns a static info field, NOT live mode | Connected | GET sweep | `02 18 0c 20 1c`, does not track SET | Yes | **EXPERIMENTAL** | Read-only, meaning unconfirmed |
| ANC intensity / level (0..255) | SDK `CurrentNoiseModeInfo.mLevel`, `NoiseReductionInfo.mValue`; SET modeType `02` | `0x0404` modeType `0x02` | Connected | Capture stock app level slider, then replay | none | — | **IMPLEMENTABLE** | No |
| Per-ear noise reduction | SDK `mSwitchLeftEarNoiseReductionInfo` / `...RightEar...` | `0x04xx` (exact op uncaptured) | Connected | Capture stock app per-ear toggle | none | — | **THEORETICAL** | No |
| Intelligent / adaptive noise mode set | SDK `IntelligentNoiseModeInfo` (`mOpenNoiseReductionMode[]`) | notify + `0x04xx` | Connected | Capture auto-ANC toggle | Adaptive bit `0x08` works as a mode | partial | **EXPERIMENTAL** | Via mode `0x08` only |
| Personalized noise reduction (ear scan) | SDK `PersonalizedNoiseReductionResult*`, `HearingEnhanceEarScanStatusInfo` | `0x04xx`/`0x02xx` ear-scan flow | Connected, in ears | Static only — scan flow uncaptured | none | — | **THEORETICAL** | No |
| Wind-noise / call-noise DSP control | Searched whole SDK: **no** mic/beamform/wind/uplink command exists (EXP-0006) | — | — | grep of decompiled SDK | zero command hits | n/a | **HARDWARE-LIMITED** (bud-side firmware, no host lever) | No — see [MICROPHONE_INVESTIGATION.md](MICROPHONE_INVESTIGATION.md) |

## 2. Audio & codec

| Feature | Evidence | Opcode / SDK class | Required state | Test method | Observed | Repro | Confidence | In BudsLab today? |
|---|---|---|---|---|---|---|---|---|
| Active codec readback | EXP-0007 Fast Pair `optional codec(support=1\|enabled=1)`; SDK `mCodecType`,`mCodecList` | GET `0x01xx` codec | Connected | `dumpsys`, GET | LHDC active (optional codec enabled) | Yes | **EXPERIMENTAL** | Read-only (via dumpsys) |
| Supported-codec list | SDK `DeviceInfo.mCodecList`; see [CODEC_RESEARCH.md](CODEC_RESEARCH.md) | GET | Connected | GET sweep + A2DP caps | advertised set recovered once | partial | **EXPERIMENTAL** | No |
| EQ presets + custom EQ | SDK `EqInfo` (mEqId,mName,mFrequency[],mDbValue[],mMinValue,mMaxValue), `EqualizerModeInfo.mEqualizerModeType`, `DeviceInfo.mSupportCustomEq` | SET `0x04xx` EQ (see apk_analysis 03) | Connected | Capture stock EQ change, replay | none on wire | — | **IMPLEMENTABLE** | No |
| Bass enhancement ("Bass Engine") | SDK `BassEngineInfo` (mCurrentValue,mMin,mMax) | `0x04xx` | Connected | Capture bass slider | none | — | **IMPLEMENTABLE** | No |
| Spatial audio / head tracking | SDK `mHeadsetSpatialType`,`mRequestedPhoneSpatialMode`,`mHeadMotionType`,`HeadMotionTryResult`; Android flag `headtrackerCodecCapability`,`leaudioDynamicSpatialAudio` | `setSpatialAudioType` (UNSUPPORTED-logged op), `0x04xx` | Connected | Capture spatial toggle | none; `setSpatialAudioType` present but app-gated | — | **THEORETICAL** | No — see [SPATIAL_AUDIO_RESEARCH.md](SPATIAL_AUDIO_RESEARCH.md) |
| Game / low-latency mode | SDK `GameSoundInfo` (mSelectType,mSupportTypes[]), `DeviceInfo.mGameMode` | `0x04xx` | Connected | Capture game-mode toggle | none | — | **IMPLEMENTABLE** | No |
| Golden/personalised sound, hearing enhance | SDK `HearingEnhancement*`,`HearingDetectingInfo`,`HearingStatusInfo` | `0x02xx`/`0x04xx` hearing flow | Connected | Static only | none | — | **THEORETICAL** | No |
| Volume readout/set | SDK `DeviceInfo.mVolumeValueInfo`, `setVolumeValueInfo` (UNSUPPORTED-logged) | `0x04xx` | Connected | Capture | app-gated | — | **THEORETICAL** | No |

## 3. Controls & gestures

| Feature | Evidence | Opcode / SDK class | Required state | Test method | Observed | Repro | Confidence | In BudsLab today? |
|---|---|---|---|---|---|---|---|---|
| Key/gesture mapping (per button + action) | SDK `KeyFunctionInfo` (OFFSET_BUTTON/BUTTON_ACTION/DEVICE_TYPE/FUNCTION, `convertToData`), `DeviceInfo.mKeyFunctionList` | SET `0x04xx` key-function (apk_analysis 04) | Connected | Capture stock remap, replay | none | — | **IMPLEMENTABLE** | No |
| Tap-sensitivity level | SDK `DeviceInfo.mTapLevelSettingValue`,`mTapLevelDefaultValue`, `TapLevelSettingInfo` | `0x04xx` | Connected | Capture | none | — | **IMPLEMENTABLE** | No |
| Touch/user-interaction events | SDK `UserInteractionEventInfo` | notify `0x02xx` | Subscribed | Subscribe + tap | not yet captured | — | **THEORETICAL** | No |
| Wear detection / in-ear | SDK `CompactnessDetectionInfo` (mCompactStatus,mDeviceType), auto-pause | notify `0x02xx` | Subscribed | Subscribe + remove bud | no event seen pre-subscribe (EXP-0005) | — | **THEORETICAL** | No |
| Multipoint / connected-host state | EXP-0004/0008; `enco_link_idle_2026-12-07.bin` | notify cmd `0x0204` sub-op `0x06`; SDK `MultiConnectInformations` | Subscribed/idle push | Passive capture | two host records decoded (MAC+name) | Yes | **EXPERIMENTAL** (payload offsets) | Parse-only |
| Dual-device auto-switch ("Triangle") | SDK `TriangleInfo`, `DeviceInfo.mSupportTriangle` | `0x01xx`/`0x04xx` | Connected | Static only | none | — | **THEORETICAL** | No |

## 4. Sensors & telemetry

| Feature | Evidence | Opcode / SDK class | Required state | Test method | Observed | Repro | Confidence | In BudsLab today? |
|---|---|---|---|---|---|---|---|---|
| Battery L / R / case | EXP-0004/0007; `ch17_idle_2026-12-07.bin`; Fast Pair metadata | ch17 op `0x03` push; also GET `0x01xx` | Connected | Passive ch17 read | `64 64 3c` = 100/100/60, triple-confirmed | Yes | **VERIFIED** | **Yes (parse)** |
| Charging state | Fast Pair `untethered_*_charging` fields; SDK `BatteryInfo` | ch17 / GET | Connected | Capture during charge | not isolated yet | — | **EXPERIMENTAL** | No |
| Own MAC / identity | EXP-0004/0008; `0x8100` reply | ch17 op `0x02`; GET `0x0100` | Connected | Read | `88:92:cc:ef:90:33` byte-exact | Yes | **VERIFIED** | **Yes** |
| Capability set (subscribable event IDs) | EXP-0008 `0x8200` reply | GET `0x0200` | Connected | GET | 9 IDs `{01,02,03,04,08,0b,f1,f2,f3}` | Yes | **VERIFIED** | **Yes** |
| Firmware / HW version | SDK `VersionInfo` (mVersion,mDeviceType,mVersionType), `DeviceInfo.mVersionInfoList` | GET `0x01xx` version | Connected | GET sweep | build-date-like `2026/04/12` seen once | partial | **EXPERIMENTAL** | No |
| Head-motion / cervical-spine posture | SDK `SpineHistoryDataInfo`,`mSpineCalibrationState`, `HeadMotionTryResult` | notify/GET | Subscribed | Static only | none | — | **THEORETICAL** | No |
| Temperature | No field found in SDK scan | — | — | — | — | — | **UNSUPPORTED** (no evidence of exposure) | No |

## 5. Platform-level audio (not an enco-link control)

| Feature | Evidence | Where | Confidence | Note |
|---|---|---|---|---|
| HFP call audio (SCO/eSCO) | Fast Pair `is_preferred_microphone_for_calls=true`; SDP HFP ch3 | Android HFP, not enco-link | **VERIFIED** (routing) | Mic DSP is bud-side; no host lever — [MICROPHONE_INVESTIGATION.md](MICROPHONE_INVESTIGATION.md) |
| Android codec flags | EXP-0007 `hfpCodecAptxVoice`, `a2dpOffloadCodecExtensibility`, `headtrackerCodecCapability` enabled | Android BT stack | **VERIFIED** (flags present) | Capability advertised ≠ negotiated playback |

---

## Reading guide

- **VERIFIED and usable today:** ANC mode set, battery L/R/case, own-MAC/identity, capability-set
  read, connected-host push parsing. These are the honest feature surface of BudsLab right now.
- **IMPLEMENTABLE (code understood, not on wire):** EQ, bass, game mode, key-function/gesture remap,
  tap level, ANC level. Each needs an HCI capture of the stock app performing the action (to pin the
  exact opcode + payload offsets) or a careful read-first replay, before it is promoted.
- **THEORETICAL:** spatial audio, hearing enhancement, personalised NR, posture/spine, triangle
  auto-switch, wear/touch events. These are modelled by SDK classes but several are app-gated
  (`setSpatialAudioType`/`setVolumeValueInfo` log `UNSUPPORTED` in this build).
- **HARDWARE-LIMITED / UNSUPPORTED:** call-mic DSP (bud-side, no host command exists), temperature
  (no exposed field found).

Sources: `docs/EXPERIMENT_LOG.md` (EXP-0004..0010), `protocol/registry.yaml`,
`research/apk_analysis/02..05`, `research/decompiled/.../api/data/*`, `research/phone/*/dumpsys_*`.
