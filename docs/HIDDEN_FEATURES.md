# HIDDEN_FEATURES

Undocumented / unexplored leads for the OnePlus Buds 4. **Every item here is a RESEARCH LEAD,
not a proven feature.** An SDK class, an advertised capability bit, or an idle RFCOMM channel is
evidence that the device *models* something — it is not evidence the feature is reachable, enabled
on this firmware, or usable. Each lead names the single next capture/experiment that would resolve
it, and a confidence label.

Confidence (per CLAUDE.md): nothing below is `VERIFIED`. Leads are `IMPLEMENTABLE` (interface fully
recovered from code), `EXPERIMENTAL` (partial/observed-once), or `THEORETICAL` (named only).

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
are **enabled**. But the SDK's `setSpatialAudioType` logs `UNSUPPORTED cmd=0x…` in this build.

- **Confidence:** `THEORETICAL` — advertised at the Android layer, app-gated at the SDK layer.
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
`setAISummaryType` logs `UNSUPPORTED` in this build.

- **Confidence:** `THEORETICAL` — likely region/account-gated cloud features, probably not a bud-local
  capability.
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
