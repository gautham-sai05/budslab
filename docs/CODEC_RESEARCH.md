# CODEC_RESEARCH

LHDC on the OnePlus Buds 4: what is real vs marketing, how Android supports it, and the
**exact** ADB commands/fields to read the *active* codec — with the A2DP-vs-HFP pipeline
separation stated up front and kept throughout. Read [`AUDIO_PIPELINE.md`](AUDIO_PIPELINE.md)
for the full pipeline split; this document focuses on codecs.

Nothing here is confirmed on the Buds 4. Whether the Buds 4 negotiates LHDC at all, and at
what version/rate, is **UNKNOWN** until a capture or `dumpsys` shows it. All web-sourced
codec facts are `THEORETICAL / generic-standard`.

---

## 0. Pipeline separation (restate — do not blur)

- **A2DP** (music, phone→bud, AVDTP/L2CAP PSM 25) carries **SBC / AAC / LHDC**.
- **HFP** (calls, bidirectional, SCO/eSCO, AT control on RFCOMM ch 3) carries
  **CVSD / mSBC / LC3-SWB**.
- **LHDC is an A2DP codec only.** It has nothing to do with call audio. A call does not
  benefit from LHDC; it is bounded by the SCO codec. Do not report an LHDC reading as if
  it says anything about call quality.

---

## 1. LHDC 5.0: reality vs marketing (THEORETICAL / generic)

- **What it is:** LHDC = Low-Latency Hi-Definition audio Codec, by **Savitech**
  (盛微先进 / Savitech Corp.), built on the A2DP profile. `generic`.
- **Headline numbers (marketing):** LHDC 5.0 is advertised at up to **24-bit/192 kHz**
  with a **maximum ~1 Mbps** data rate (vs AAC's 16-bit/44.1 kHz at ~256 kbps). `generic`.
- **The reality check:** uncompressed 24-bit/192 kHz stereo is ≈ 9.2 Mbps, so ~1 Mbps
  LHDC transmission of "hi-res" content is **lossy compression, not lossless** — the
  "hi-res"/"hi-def" label is about the input format it accepts, not a lossless link. When
  the source exceeds the available Bluetooth bandwidth, the stream is dynamically
  compressed/downsampled. `generic` (Japanese technical analysis; see sources).
- **Practical consequence:** the Buds 4 supporting "LHDC 5.0" (if it does) means a
  higher-bitrate lossy A2DP path than SBC/AAC, not transparent studio audio. Bitrate is
  also adaptive to RF conditions.
- **Buds 4 status:** whether the Buds 4 actually negotiates LHDC, and which version
  (V3/V4/V5), is **UNKNOWN**. Marketing for the product line is not a device capture.
  TODO: confirm via `dumpsys` (§3) or AVDTP capture.

---

## 2. Android LHDC support path (THEORETICAL / generic)

- LHDC codec **constants** (and the low-latency LLAC variant) have been in **AOSP since
  Android 10**; `CODEC_ID_LHDCV5` exists in the Bluetooth API. `generic`.
- BUT "constants in AOSP" ≠ "works on your phone." The actual codec library is a
  **Savitech vendor A2DP port** (LHDC V3/V4/V5), maintained out-of-tree on GitLab, and it
  must be present in the device's Bluetooth stack. Google **Pixel** devices reportedly
  lacked working LHDC until **Android 17**, which added native LHDC v5. `generic`.
- Vendor OEMs (OPPO/OnePlus, vivo, Xiaomi, etc.) have long shipped their own LHDC
  integration ahead of Pixel — so a OnePlus phone + OnePlus buds is the *most likely*
  place LHDC actually negotiates. Still `THEORETICAL` until read from the device.
- **Receiving side needs licensing:** LHDC-capable headphones need a licensing/partnership
  agreement with Savitech; and version-skew bugs are real (e.g. an LHDC v5 headset
  defaulting to **AAC** on an AOSP-13 fork because the vendor code lagged upstream
  Bluetooth changes). So even when both ends "support LHDC," the negotiated codec can
  silently fall back — which is exactly why you must read the **active** codec, not trust
  the spec sheet. `generic`.

---

## 3. Reading the ACTIVE codec on Android 15/16 (exact commands)

ADB is currently **unavailable** (USB debugging off — see `DEVICE_INVENTORY.md`). These
are the exact steps for when it is enabled. The codec config only populates while the
relevant pipeline is **active**, so stream first.

### 3.1 A2DP active codec (this is where LHDC shows up)
```bash
# 1. Start music playback to the buds so A2DP is active.
# 2. Dump the Bluetooth manager state and isolate the A2DP section:
adb shell dumpsys bluetooth_manager | sed -n '/A2DP/,/^$/p'
```
Fields to read in the A2DP codec config block (AOSP-added; see sources):
- **codec type/name** — SBC / AAC / aptX / LDAC / **LHDC** / LC3 …
- **sample rate** — rendered from a bitmask; values like 44100 / 48000 / 88200 / 96000;
  `0` or `NONE` = unset/invalid.
- **bits per sample** — e.g. 16 / 24 / 32.
- **channel mode** — mono / stereo.
These correspond to `android.bluetooth.BluetoothCodecConfig`:
`getCodecType()`, `getSampleRate()`, `getBitsPerSample()`, `getChannelMode()`
(note `getSampleRate()` deprecated API 35 → `getExtendedCodecType()`).

Also useful:
```bash
adb shell dumpsys bluetooth_manager | grep -iE 'lhdc|ldac|aptx|aac|codec|sample'
```

The dumpsys **text format is not a stable API** and shifts between Android/vendor builds.
On the Android 15/16 build actually on the phone, read the literal block and record it
verbatim in `EXPERIMENT_LOG.md`; **do not** assume the wording. **TODO: confirm exact
Android-15/16 field strings on the device.** `generic / needs-device-confirmation`.

### 3.2 HFP/SCO call codec (NOT LHDC — do not confuse)
The A2DP block says nothing about calls. For the call codec:
```bash
# With an active call routed to the buds:
adb shell dumpsys bluetooth_manager | sed -n '/Headset/,/^$/p'
adb shell dumpsys audio | grep -iE 'sco|wbs|codec|input|comm'
```
Look for the HeadsetService/HFP state and whether WBS (wideband, mSBC) / LC3-SWB is up vs
CVSD (narrowband). The exact SCO-codec field name varies by version/HAL — **do not guess
the string; read it and log it.** See `AUDIO_PIPELINE.md` §4.2. `generic / needs-device-
confirmation`.

### 3.3 Cross-checks
- `adb shell dumpsys media.audio_flinger` shows the output/input thread sample rates the
  mixer actually runs — a useful cross-check on what rate reached the audio HAL, though it
  describes the HAL mixer, not the BT codec directly. Field layout is version-specific;
  log verbatim. `generic`.
- Developer-options "Bluetooth Audio Codec" menu also shows/forces the A2DP codec and is a
  quick UI cross-check (A2DP only).

### 3.4 Discipline
Record A2DP-codec and HFP-codec readings as **separate** `EXPERIMENT_LOG.md` entries,
each noting which pipeline was active. A reading taken during music tells you nothing
about the call codec, and vice versa (CLAUDE.md rule 3).

---

## 4. Open items / TODO (do not invent)
- Does the Buds 4 actually negotiate LHDC? Which version (V3/V4/V5)? **UNKNOWN** —
  needs `dumpsys` (§3.1) or AVDTP `SetConfiguration` capture.
- Actual A2DP sample rate / bit depth negotiated: **UNKNOWN**.
- Actual HFP/SCO codec negotiated (CVSD vs mSBC vs LC3-SWB): **UNKNOWN** (see
  `AUDIO_PIPELINE.md`).
- Exact LC3-SWB sampling rate: verify against Bluetooth SIG HFP 1.9 spec before asserting
  32 kHz.
- Exact Android-15/16 dumpsys field wording on the device: confirm on first live ADB run.

---

## Read-only ADB observation (2026-12-08, buds idle/in-case, no active A2DP)
- Phone `dumpsys bluetooth_manager`: `a2dp_source_offload_capability_mask: 31`
  (0b11111) — the phone's A2DP hardware-offload path advertises the 5 standard
  offload codecs (SBC/AAC/aptX/aptX-HD/LDAC). LHDC is a vendor/software codec,
  not in this offload mask. Confidence: VERIFIED (phone-side capability only).
- `optional codec(support=1 | enabled=1)` for the Buds 4 (Fast Pair metadata,
  EXP-0007) → LHDC available and enabled for this pairing.
- The **actually negotiated** codec cannot be read right now: `mA2dpConnectedDeviceNum: 0`,
  `active_acl_num 0` (buds disconnected). Reading the live `BluetoothCodecConfig`
  (sample rate / bit depth / bitrate) requires an active A2DP stream — deferred to
  the next session with the buds connected and audio playing. Until then the
  negotiated-codec claim is NOT TESTED.

---

## Sources (web; THEORETICAL / generic-standard, not Buds-4 facts)
- LHDC (codec) overview, AOSP-since-10, versions —
  https://en.wikipedia.org/wiki/LHDC_(codec)
- LHDC 5.0 24/192 @ ~1 Mbps is lossy vs ~9.2 Mbps uncompressed (technical analysis) —
  https://av.watch.impress.co.jp/docs/series/dal/2143562.html
- Android 17 native LHDC v5 support, OEM landscape —
  https://www.androidauthority.com/android-17-lhdc-audio-support-3679757/ and
  https://www.soundguys.com/android-17-pixel-lhdc-bluetooth-codec-support-159085/
- Savitech LHDC AOSP vendor port / v5-falls-back-to-AAC version skew —
  https://gitlab.com/savitech-lhdc/savitech-lhdc-codec-aosp-13.0.0_r2/-/issues/1
- A2DP codec info in `dumpsys bluetooth_manager` (AOSP commit) —
  https://gitlab.e.foundation/e/os/android_packages_modules_bluetooth/-/commit/8eecf85ef03223823f9d9e1db87d74d683f3adbc
- `android.bluetooth.BluetoothCodecConfig` fields —
  https://developer.android.com/reference/android/bluetooth/BluetoothCodecConfig
