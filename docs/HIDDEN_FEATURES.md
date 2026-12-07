# HIDDEN_FEATURES

Undocumented / unexplored leads for the OnePlus Buds 4. **Every item here is a RESEARCH LEAD,
not a proven feature.** An SDK class, an advertised capability bit, or an idle RFCOMM channel is
evidence that the device *models* something — it is not evidence the feature is reachable, enabled
on this firmware, or usable. Each lead names the single next capture/experiment that would resolve
it, and a confidence label.

Confidence (per CLAUDE.md): nothing below is `VERIFIED`. Leads are `IMPLEMENTABLE` (interface fully
recovered from code), `EXPERIMENTAL` (partial/observed-once), or `THEORETICAL` (named only).

---

## 0. Command opcode map — mined from the stock-app command dispatch (EXP-0012)

The stock Melody SDK's command-dispatch classes embed a `cmd=0x<hex>` log string per command.
Decoding every one gives the command's opcode and name. This is the backbone of the feature list
below. Confidence: **`IMPLEMENTABLE`** for every row — the opcode/name is recovered from the app, but
NOT yet seen on the wire to *this* unit, so none is `VERIFIED` (CLAUDE.md rule 1 & the §55 opcode
rule). Source: derived interface fact, not quoted source (the decompiled tree stays private, rule 7).

> **Important reading of the "UNSUPPORTED" log.** Each opcode is printed by a line worded
> `"<method> UNSUPPORTED cmd=0x…"`. That wording is a **lazy-log supplier on a code-dispatch branch —
> it is NOT evidence the device rejects the command.** Proof: `setSupportNoiseReduction = 0x0404`
> carries the exact same "UNSUPPORTED" wording, yet `0x0404` is our independently **VERIFIED, working**
> ANC SET (registry `anc_set`, EXP-0010). So "UNSUPPORTED" marks an SDK dispatch path on this build,
> not a device capability verdict. Earlier notes that read spatial/AI "UNSUPPORTED" as *device*
> rejection are **corrected by this**: the log says nothing about what the buds accept. Only a capture
> or a careful host→device probe decides that. The same `0x0404` match also cross-validates the whole
> decimal→hex decode and confirms these are real command codes.

**GET group `0x01xx`** (request; device replies `0x81xx`):

| cmd | name | feature |
|---|---|---|
| `0x0100` | getRemoteCapability | handshake capability set |
| `0x0101` | getRemoteMTU | link MTU |
| `0x0103` | getRemotePID | product id |
| `0x0107` | getUpgradeCapability | OTA capability (read-only) |
| `0x010C` | getIntelligentNoiseReductionMode / getNoiseReductionSwitchMode | ANC state |
| `0x010D` | getFeatureSwitchStatus | per-feature enable bits |
| `0x0115` | getHearingEnhancementData | personalised-audio profile |
| `0x0118` | getEarRestoreData | ear-scan restore blob |
| `0x011E` | getEarScanData | ear-scan data **(framing VERIFIED, EXP-0011)** |
| `0x0126` | getSpineHistoryData | posture/"spine" history |
| `0x0127` | getScreenOffBroadcastDelayTime | power/broadcast timing |
| `0x0129` | getSpineCalibratedState | posture calibration state |
| `0x012A` | getHeadsetSpatialType | spatial-audio state |
| `0x0136` | getLeBrSwitchStateInfo | LE-Audio ↔ BR/EDR switch state |

**SET group `0x04xx`** (command; device replies `0x84xx`):

| cmd | name | user-facing feature |
|---|---|---|
| `0x0400` | setFindMode | **Find-my / locate buds** (play tone) |
| `0x0403` | setSwitchFeature | generic per-feature toggle |
| `0x0404` | setCurrentNoiseReduction / setSupportNoiseReduction | **ANC mode — VERIFIED** |
| `0x0405` | switchCompactnessDetectionStatus | **in-ear / fit-seal detection** |
| `0x0406` | setEqMode | **EQ preset select** |
| `0x0408` | setRelatedDeviceInfo | paired-device metadata |
| `0x040D` | processHearingEnhancementDetection | hearing-test step |
| `0x040E` | sendProcessHearingDetectionData / switchProcessHearingDetectionParams | hearing-test data |
| `0x040F` | setSystemCameraStatus | **camera-shutter gesture hook** |
| `0x0410` | setZenModeCheckInformation | **Zen Mode** |
| `0x0411` | setEarRestoreData | ear-scan restore |
| `0x0412` | setPersonalizedNoiseReduction | **personalised ANC** |
| `0x0413` | setHostTriangleInfo | fit "triangle" calibration |
| `0x0414` | setFreeDialogRecoveryTime | translate/dialog timing |
| `0x0415` | sendProcessEarScanData | **ear-scan measurement** |
| `0x0417` | setTone | custom tone / zen sound |
| `0x0418` | setEqInfo | **custom EQ bands** |
| `0x0419` | sendHostCapabilitiesToDevice | handshake (host→device caps) |
| `0x041A` | setHighAudioCodecType | **hi-res codec select (LHDC/LDAC tier)** |
| `0x041B` | setBassEngineValue | **bass boost level** |
| `0x041E` | setSpatialAudioType | **spatial audio** |
| `0x041F` | setDeviceBuildModel | device model string |
| `0x0420` | setGameStatus | **game / low-latency mode** |
| `0x0421` | setSpineRangeDetection | posture detection |
| `0x0422` | setHeadsetSpatialType | **spatial head-tracking type** |
| `0x0423` | setGameSoundTypeEnable | **game sound profile** |
| `0x0424` | setLeAudioAction | **LE Audio switch** |
| `0x0425` | setAISummaryType | AI summary (cloud/account-gated) |
| `0x0426` | syncAIPromptSound | AI prompt sound |
| `0x0427` | setVolumeValueInfo | **absolute volume set** |
| `0x0428` | setTranslationAppStatus | live-translate app state |
| `0x0429` | operateMultiConnectHandheldDevice | **multipoint device control** |
| `0x042D` | setTapLevelSettingValue | **tap sensitivity (gesture)** |
| `0x042E` | setVoiceMultiConversationStatus | multi-conversation voice |
| `0x0433` | setLeBrSwitchState | LE-Audio ↔ BR/EDR switch |

Gesture *action* remap (`setKeyFunctions` / `KeyFunctionInfo`) has **no standalone opcode** in the
dispatch log — it is carried on a more general function/feature command (candidate `0x0403`
setSwitchFeature). Pinning it is a top target for the HCI capture.

Promotion path for any row: capture the stock app toggling that feature (read-only HCI snoop), decode
the ch15 enco-link frame with `EncoLinkReassembler`, confirm cmd + payload, THEN a single watched
host→device replay (CLAUDE.md rule 6 gate). `0x0404` has completed this; the rest are next.

---

## A. Unused subscribable event IDs (highest confidence lead)

EXP-0008 read the device's own notification-capability set from the `0x8200` reply:
**`{01, 02, 03, 04, 08, 0b, f1, f2, f3}`** — 9 event IDs the buds will push once subscribed.
Only the multi-connect push (`0x0204` sub-op `0x06`) and ch17 battery have been seen. The other
IDs are concrete, device-advertised capabilities we have simply never subscribed to.

- **Confidence:** `EXPERIMENTAL` (the set is VERIFIED-from-device; the meaning of each ID is unknown).
- **Next experiment:** send `0x0205 REGISTER_NOTIFICATION_MULTI [count, 01,02,03,04,08,0b,f1,f2,f3]`
  (read-first handshake, already validated in EXP-0008), then passively log every unsolicited
  `0x02xx`/`0x0204` push while performing ONE physical action at a time (tap, remove bud, open case,
  start a call). Map each event ID to the action that triggers it. The `f1/f2/f3` IDs (vendor/private
  range) are the most interesting — they are above the normal event space.

## B. Channel 29 "WATCH"

Advertised in SDP (`99999999-9999-9999-9999-999999999999`), silent when idle (EXP-0004). The name
and the Fast Pair `device_type=Watch` seen on a *different* bonded device suggest a wearable/companion
sidecar, not a Buds-4 feature — but that is a guess.

- **Confidence:** `THEORETICAL`.
- **Next experiment:** connect RFCOMM ch29 and run the same read-only greeting/handshake the enco-link
  channel uses (`0x0100`/`0x0200`); capture whatever greeting or capability reply it emits. Do **not**
  send writes. If it stays silent and rejects the enco-link handshake, document it as unexplored and
  move on.

## C. OTA / firmware-update surface (0x03xx group)

The SDK implements a full **Qualcomm GAIA VM-Upgrade** state machine over enco-link
(SYNC/START/DATA/BLOCK_VERIFY/VALIDATION/TRANSFER_COMPLETE/COMMIT/ABORT, opcodes `0x0300`–`0x030b`,
responses `0x83xx`). Firmware images are server-fetched with a SHA-256 in the DTO and CRC32 per block.
This is a large, fully-recovered interface that BudsLab deliberately does **not** touch.

- **Confidence:** `IMPLEMENTABLE` (interface recovered), but **out of scope** — flashing is prohibited
  by CLAUDE.md rule 6. Value here is read-only: the `CMD_UPGRADE_SYNC_REQ` reply reports current
  firmware/version/resume state without transferring anything.
- **Next experiment (read-only only):** none proposed that changes device state. A version/sync *query*
  could be captured from the stock app's update-check to learn the current firmware string, but no
  START/DATA opcode is ever to be sent. See [FIRMWARE_SECURITY_ANALYSIS.md](FIRMWARE_SECURITY_ANALYSIS.md).

## D. ZenMode / tone transfer

SDK `ZenModeOTAManager`, `ZenModeFileInformation`, `ToneFileVertifyInformation`, `EarTone`,
`DeviceInfo.mZenModeSwitchStatus` — a second file-transfer path (custom ringtones / zen sounds) that
reuses the OTA transport.

- **Confidence:** `THEORETICAL`.
- **Next experiment:** capture the stock app uploading a zen tone (file-transfer handshake). Static
  only unless explicitly authorised, since it writes a file to the device.

## E. Spatial audio & head tracking

`DeviceInfo.mHeadsetSpatialType`, `mRequestedPhoneSpatialMode`, `mHeadMotionType`,
`HeadMotionTryResult`; Android flags `headtrackerCodecCapability` and `leaudioDynamicSpatialAudio`
are **enabled**. Opcodes (§0): `setSpatialAudioType 0x041E`, `setHeadsetSpatialType 0x0422`,
`getHeadsetSpatialType 0x012A`. The SDK prints these under the `UNSUPPORTED cmd=0x…` log — but per
§0 that wording is a code-path tag, **not** a device-rejection verdict (same wording appears on the
working ANC `0x0404`), so it does **not** establish that the buds refuse spatial.

- **Confidence:** `IMPLEMENTABLE` (opcodes recovered) — reachability on this unit is `THEORETICAL`
  until captured, not "app-gated" as previously stated.
- **Next experiment:** capture whether the stock app ever sends a spatial SET on this hardware; if it
  only toggles an Android-side head-tracker (not an enco-link command), the lever is in AOSP, not the
  buds. Distinguish bud-side spatial from phone-side head-tracking. See
  [SPATIAL_AUDIO_RESEARCH.md](SPATIAL_AUDIO_RESEARCH.md).

## F. Hearing enhancement / ear-scan ("personalised" audio)

A rich cluster of SDK classes: `HearingEnhancementInfo`, `HearingDetectingInfo`,
`HearingEnhanceEarScanStatusInfo`, `HearingEnhanceFreqPacket(Info)`, `HearingEnhancementEarScanResult`,
`PersonalizedNoiseReductionResult(Exist)`. This is a multi-step guided measurement (frequency sweep →
per-ear result → stored profile).

- **Confidence:** `THEORETICAL`.
- **Next experiment:** capture one full stock-app hearing/ear-scan run end-to-end (it is a long
  multi-frame exchange — a good test of the new fragment reassembler). Read-only capture; do not replay
  a scan blind.

## G. Diagnostics / debug interface

`DebugDataInfo`, `DebugFeatureInfo`, `DebugModuleInfo`, `DiagnosisJsonDataInfo`, plus a diagnosis
UI package (audio/battery/button/cover checks). Suggests a device self-test / debug-dump command set.

- **Confidence:** `THEORETICAL` (a debug command surface is a notable attack/interop lead — flagged
  for the security track, see research/security/).
- **Next experiment:** capture the stock app's "diagnostics" run; identify the debug GET opcodes and
  whether any return raw internal state. Read-only.

## H. GmnVoiceAssist / AI features

`GmnVoiceAssistConfig`, `DeviceInfo.mAISummaryType`, `mAITranslationAppStatus`, `mTranslateAudioFocus`;
opcodes `setAISummaryType 0x0425`, `syncAIPromptSound 0x0426`, `setTranslationAppStatus 0x0428`. These
print under the `UNSUPPORTED` log, which per §0 is a code-path tag, not a device verdict.

- **Confidence:** `THEORETICAL` — likely region/account-gated cloud features, probably not a bud-local
  capability (the cloud-gating, not the log wording, is the reason).
- **Next experiment:** none on-device; note as app/cloud-side and deprioritise for a local companion.

---

## Top 3 highest-confidence leads (where to spend effort first)

1. **Subscribe to the 9-event capability set (A).** The IDs are device-advertised and the subscribe
   handshake is already VERIFIED — this is the lowest-risk, highest-yield next capture, and it directly
   unblocks wear/touch/battery-change events the companion app wants.
2. **EQ + key-function/gesture SET (capability map §2/§3).** Interfaces are `IMPLEMENTABLE` from code;
   one stock-app HCI capture each promotes them to the wire and gives BudsLab real user-facing controls.
3. **Ear-scan / hearing-enhancement capture (F).** The longest multi-fragment exchange on the device —
   both a feature lead and the real-world validation vector for the EXP-0010 fragment reassembler.
