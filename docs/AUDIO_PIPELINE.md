# AUDIO_PIPELINE

The two audio pipelines of the OnePlus Buds 4 kept **strictly separate**, per CLAUDE.md
rule 3. Conflating A2DP playback with HFP call audio is the single most common way to get
this wrong, so this document draws the line hard and keeps it drawn.

Confidence labels are mandatory. `VERIFIED` here means read from the device on
2026-12-07 (SDP bond record, decoded by `tools/sdp_browse.py`). `generic-standard` means
from the Bluetooth A2DP/AVDTP/HFP specifications, not from a Buds-4 capture.

---

## 0. One-paragraph summary

The buds expose **two completely different audio transports**. Music/media playback uses
**A2DP** — an asynchronous, high-bandwidth, phone→bud *one-way* stream over an L2CAP
channel (AVDTP), carrying SBC/AAC/LHDC. Calls use **HFP** — a low-latency, *bidirectional*
synchronous voice link (SCO/eSCO) carrying CVSD/mSBC/LC3-SWB, set up by AT commands on an
RFCOMM channel. They use different transports, different codecs, different bandwidths, and
different DSP paths. The microphone (uplink) exists **only** on the HFP side. There is no
"mic over A2DP".

---

## 1. Playback path — A2DP

### 1.1 What the device advertises (VERIFIED)
- A2DP **Sink** profile, UUID `0000110b` — the bud is a sink (receives audio).
- AVRCP Target `0000110c` and A/V Remote Control / Controller `0000110e` / `0000110f` —
  transport controls (play/pause/next), separate from the audio itself.
- The audio media transport is **AVDTP over L2CAP PSM 25** `generic-standard` (AVDTP's
  assigned PSM is 0x0019 = 25; this is the standard, consistent with the task's SDP map).
  AVRCP's control transport (AVCTP) is **L2CAP PSM 23** `generic-standard`.
- Source: `captures/public/sdp/buds4_sdp_uuids_2026-12-07.txt`.

### 1.2 Codecs (negotiated in AVDTP capabilities, NOT in SDP)
`VERIFIED`: SDP does **not** list the A2DP codec — codec support is exchanged in AVDTP
`GetCapabilities`/`SetConfiguration`, so the SDP record tells us nothing about LHDC either
way (noted already in `DEVICE_INVENTORY.md`).

`generic-standard` A2DP codec ladder (what *could* be negotiated; not confirmed on Buds 4):
- **SBC** — mandatory A2DP baseline, always present.
- **AAC** — common optional codec.
- **LHDC** — OPPO/OnePlus high-res vendor codec; marketed on this product line. Whether
  the Buds 4 actually negotiates LHDC, and at what version, is **UNKNOWN** until a
  capture or ADB `dumpsys` confirms it. See `CODEC_RESEARCH.md`.

TODO: capture AVDTP `SetConfiguration` (or read `dumpsys bluetooth_manager`) to learn the
actual negotiated A2DP codec, sample rate, and bit depth on the Buds 4.

### 1.3 Direction and DSP
- A2DP is **phone → bud, one direction**. No microphone is involved.
- EQ applied to playback could be phone-side (system/app equalizer) **or** on-bud
  (vendor DSP). Which one the Buds 4 uses is **UNKNOWN** — do not assume. If EQ is an
  Enco vendor-channel control it lives on RFCOMM ch 15/17 (see `ANC_RESEARCH.md` method).

---

## 2. Call path — HFP

### 2.1 What the device advertises (VERIFIED)
- Handsfree **HF role**, UUID `0000111e` → **RFCOMM channel 3** (decoded by
  `tools/sdp_browse.py`). This channel carries the **HFP AT command set** — the control
  plane that sets up and tears down the call-audio link and negotiates the voice codec.
  It is **not** the audio itself.
- Source: `captures/public/sdp/buds4_sdp_uuids_2026-12-07.txt`.

### 2.2 The audio link: SCO / eSCO (generic-standard)
- Call audio rides a **synchronous connection** — SCO or the enhanced eSCO — set up over
  the HCI/baseband after the AT command handshake on RFCOMM ch 3. It is **bidirectional**
  (uplink mic + downlink speaker) and **low-latency / low-bandwidth** by design.
- We have **not** captured an SCO stream for the Buds 4. The negotiated codec is
  **UNKNOWN**.

### 2.3 HFP voice codecs (generic-standard)
| Codec | Role | Audio bandwidth (approx) | Sampling |
|---|---|---|---|
| **CVSD** | narrowband, mandatory fallback | ~300 Hz–3.4 kHz | 8 kHz |
| **mSBC** | Wideband Speech (HFP 1.6+) | ~50 Hz–7 kHz | 16 kHz |
| **LC3-SWB** | super-wideband (HFP 1.9) | up to ~14 kHz | 32 kHz (**TODO verify exact rate vs SIG HFP 1.9 spec**) |

These three codec IDs are the ones named in the HFP spec (confirmed present in open HFP
implementations such as Bumble and ESP-IDF; see sources). The bandwidth numbers for
WB/SWB are from reporting on Android HFP support, not a Buds-4 capture — `generic-standard`.
CVSD is the fallback when wideband is unsupported/disabled or the link downgrades.

### 2.4 Direction and DSP — why the mic investigation lives here
- The **uplink microphone** path exists only on HFP. The bud captures voice, runs its own
  NS/beamformer/AGC (and interacts with ANC), encodes to the SCO codec, and sends it. The
  phone receives already-processed, already-compressed voice. `THEORETICAL` for the Buds 4
  (not captured) but the standard HFP architecture. This is the whole basis of
  [`MICROPHONE_INVESTIGATION.md`](MICROPHONE_INVESTIGATION.md) §3.

### 2.5 Hard consequences of HFP vs A2DP
- When a call is active and audio routes to the buds over HFP, the **downlink** is the
  narrow SCO link, **not** A2DP — so call audio quality (both directions) is bounded by
  the SCO codec, not by LHDC/AAC. Music fidelity claims do not apply to calls.
- You cannot be on A2DP and SCO *for the same audio* simultaneously; the stack switches
  the bud's active audio to the call link for the duration of the call. `generic-standard`.

---

## 3. The separation, as a table

| Aspect | A2DP (playback) | HFP (call) |
|---|---|---|
| Purpose | music/media | voice calls |
| Direction | phone → bud (one-way) | bidirectional (mic + speaker) |
| Transport | AVDTP / L2CAP PSM 25 | SCO/eSCO (synchronous link) |
| Control plane | AVRCP (AVCTP / PSM 23) | HFP AT commands (RFCOMM ch 3) |
| Codecs | SBC / AAC / LHDC | CVSD / mSBC / LC3-SWB |
| Bandwidth | high (hundreds of kbps to ~1 Mbps for LHDC) | low (narrow/wide/super-wide voice) |
| Microphone | none | the uplink lives here |
| Latency target | moderate | low |

`VERIFIED`: PSM 25 / PSM 23 / RFCOMM ch 3 assignments and the profile UUIDs.
`generic-standard`: codec lists, transport mechanics, direction.

---

## 4. Observing the negotiated codec with ADB (once ADB is available)

ADB is currently **unavailable** (USB debugging off on the Nord 5 — see
`DEVICE_INVENTORY.md`). These are the exact fields to read *once it is enabled*.

### 4.1 A2DP active codec — `dumpsys bluetooth_manager`
Stream music to the buds first (the codec config only populates while A2DP is active),
then:

```bash
adb shell dumpsys bluetooth_manager | sed -n '/A2DP/,/^$/p'
```

Look for the A2DP codec block (added to the dumpsys output by AOSP; see sources). The
relevant fields in the codec config string are:
- the **codec name/type** (SBC / AAC / aptX / LDAC / **LHDC** / LC3 …),
- **sample rate** (rendered from a bitmask; values such as 44100, 48000, 88200, 96000;
  `0`/`NONE` means unset/invalid),
- **bits per sample** (bit depth),
- **channel mode** (mono/stereo).

These map to the public `android.bluetooth.BluetoothCodecConfig` fields
(`getCodecType()`, `getSampleRate()`, `getBitsPerSample()`, `getChannelMode()`).
Note `getSampleRate()` is deprecated in API 35 in favor of `getExtendedCodecType()`
— verify field names against the Android 15/16 build actually on the phone, since the
dumpsys text format is not a stable API. `generic-standard` / **TODO confirm exact
Android-15/16 dumpsys wording on the device**.

### 4.2 HFP (SCO) codec — different place, do not confuse
The A2DP codec block above says **nothing** about the call codec. For the HFP/SCO voice
codec during a call:
- Place/keep an active call routed to the buds, then inspect the headset/HFP service
  state in `dumpsys bluetooth_manager` (HeadsetService / HFP section) and the audio HAL
  routing. The field names for the selected SCO codec (CVSD vs mSBC/WBS vs LC3-SWB) vary
  by Android version and vendor HAL. **TODO: confirm the exact field on the device once
  ADB is live — do not guess the string.**
- `dumpsys audio` (AudioService) and the audio HAL logs also show the active input/output
  device and whether the SCO/WBS path is up. Capture the literal output and record it in
  `EXPERIMENT_LOG.md` rather than paraphrasing.

### 4.3 Discipline
Record A2DP-codec and HFP-codec observations in **separate** log entries. A single
`dumpsys` snapshot taken while music is playing tells you nothing about the call codec,
and vice versa. Always note which pipeline was active when the snapshot was taken.

---

## 5. Open items / TODO
- Actual A2DP codec/rate/depth negotiated by the Buds 4 — needs ADB `dumpsys` or AVDTP
  capture.
- Actual HFP/SCO codec negotiated — needs ADB `dumpsys` during a call or an RFCOMM-ch-3
  AT-command capture of the codec negotiation.
- Whether playback EQ is phone-side or on-bud — unknown; see `ANC_RESEARCH.md` capture
  method.
- Exact LC3-SWB sampling rate — verify against Bluetooth SIG HFP 1.9 before asserting.

---

## Sources (web; generic-standard, not Buds-4 facts)
- AOSP A2DP codec info in `dumpsys bluetooth_manager` (Pavlin Radoslavov commit) —
  https://gitlab.e.foundation/e/os/android_packages_modules_bluetooth/-/commit/8eecf85ef03223823f9d9e1db87d74d683f3adbc
- `android.bluetooth.BluetoothCodecConfig` (sample rate / bits / channel mode, API 33;
  getSampleRate deprecated API 35) —
  https://developer.android.com/reference/android/bluetooth/BluetoothCodecConfig
- HFP codec IDs CVSD/mSBC/LC3-SWB (Bumble HFP, HFP v1.9 Appendix B) —
  https://sources.debian.org/data/main/p/python-bumble/0.0.225-1/bumble/hfp.py
- ESP-IDF HFP codec negotiation (CVSD fallback behavior) —
  https://docs.espressif.com/projects/esp-idf/en/latest/esp32/migration-guides/release-6.x/6.2/bluetooth-classic.html
- Android super-wideband / wideband HFP bandwidth reporting —
  https://mobilesyrup.com/2023/04/17/android-bluetooth-calls-improved-super-wideband-speech/
