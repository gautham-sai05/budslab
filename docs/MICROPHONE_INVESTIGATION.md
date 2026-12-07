# MICROPHONE_INVESTIGATION

**Top-priority stream.** Why does the OnePlus Buds 4 call *uplink* (what the far end
hears) get worse with ANC on, and better in Transparency? This document ranks the
causal hypotheses, gives each a *discriminating* experiment, states honestly what a
phone-side app can and cannot do to the uplink, and specifies a measurement rig that
uses only a Linux box + the phone.

Read [`AUDIO_PIPELINE.md`](AUDIO_PIPELINE.md) first for the pipeline separation this
document depends on. Nothing here is a verified Buds-4 fact unless it carries a
`VERIFIED` label and a capture reference; everything else is a hypothesis.

---

## 0. The one thing that is VERIFIED about the call path

`VERIFIED` (from the device bond record / SDP browse, 2026-12-07):
- HFP Hands-Free (`0000111e`) resolves to **RFCOMM channel 3** — this is the
  *call-control* channel (AT command set), not the audio.
- The call *audio* rides a separate synchronous link (SCO/eSCO), negotiated by those
  AT commands. We have **not** captured an SCO stream and do **not** know the
  negotiated HFP codec on the Buds 4. See `AUDIO_PIPELINE.md` for CVSD/mSBC/LC3-SWB.
- Source: `captures/public/sdp/buds4_sdp_uuids_2026-12-07.txt`, decoded by
  `tools/sdp_browse.py`.

Everything about *where ANC and the voice DSP run* is `THEORETICAL` until a capture or
an ADB `dumpsys` shows otherwise. The strong prior (see hypotheses) is that both the
ANC filter and the uplink voice processing run **on the bud's own DSP**, upstream of
the SCO encoder, so the phone receives audio that is already processed and compressed.

---

## 1. Framing the problem precisely

- The symptom is on the **uplink** (bud microphone → far end), not the downlink.
- It correlates with **ANC mode**: ANC on = worse uplink; Transparency = better uplink.
- A TWS earbud carries multiple microphones per bud. Typically: one or more
  **outward/feedforward** mics (face the world, used for ANC and for beamforming voice
  pickup), one **inward/feedback** mic (faces the ear canal, used for ANC error
  sensing and sometimes as a bone-ish/occlusion voice mic), plus the **voice/talk**
  mic(s). `THEORETICAL (generic TWS architecture)` — the Buds 4 exact mic count and
  roles are not yet confirmed. TODO: capture a teardown or FCC internal-photos
  reference for the Buds 4 to confirm mic count and placement.
- Because the uplink is encoded on the bud, the far-end degradation is produced
  **before** the audio ever reaches the phone. This is the crux of the "what can an app
  do" section below.

---

## 2. Ranked causal hypotheses

Ranked by prior plausibility given how TWS ANC earbuds are built. Each hypothesis has a
**discriminating** experiment — one whose measured outcome is different *depending on
which hypothesis is true*, so it can rule hypotheses in or out rather than just
confirming a bias.

### H1 — Voice beamformer is reconfigured when the ANC mics are committed (HIGHEST)
**Claim:** With ANC on, the feedforward mics are dedicated to the anti-noise control
loop, so the uplink voice pickup falls back to a worse microphone set or a degraded
beamformer geometry. In Transparency the mics are shared differently, leaving a better
voice beam. `THEORETICAL`.
- **Discriminating experiment:** Record the *same scripted utterance* at the far end in
  a quiet room, cycling ANC-on / Transparency / ANC-off, with the wearer motionless.
  If H1 is dominant, the change is a **spectral/directivity** change (timbre, presence
  of a specific mic's coloration, change in direct-to-reverberant ratio) that persists
  **even in a quiet room with no background noise to cancel**.
- **Expected measurement:** Shift in the long-term average spectrum (LTAS) and in
  speech-band (300–3400 Hz) vs high-band (3400–8000 Hz) energy ratio between modes,
  *with the noise floor unchanged*. A directivity change shows up as a consistent
  per-mode spectral tilt, not as a noise-level change.

### H2 — Aggressive uplink noise suppression mistakes speech for noise (HIGH)
**Claim:** ANC mode raises the aggressiveness of the bud's uplink NS/NR (because the
product assumes "ANC on = noisy environment"), and the NS gates or musical-noise-distorts
the wearer's own speech, especially consonants and sibilants. `THEORETICAL`.
- **Discriminating experiment:** Compare **quiet room** vs **controlled pink-noise
  playback at a fixed SPL** from a separate speaker, each with ANC on vs Transparency.
  If H2 dominates, degradation is small in the quiet room and **grows with background
  noise level** and specifically **attacks speech onsets/sibilants** (time-gated
  dropouts), not steady tone.
- **Expected measurement:** Non-stationary suppression signature — reduced
  high-frequency (3.4–8 kHz) energy during speech, "pumping" of the noise floor between
  words, and lower short-time SNR variance. Compare consonant energy (e.g. /s/ in a
  carrier phrase) across modes.

### H3 — ANC anti-noise leaks into the voice mic (MEDIUM)
**Claim:** The anti-noise the bud injects acoustically (and/or electrically couples)
reaches the voice mic, so the uplink carries a residual of the inverted-noise signal /
control artifacts. `THEORETICAL`.
- **Discriminating experiment:** Play a **known deterministic test signal** (swept
  sine or a repeating noise burst) from an external speaker and look at the far-end
  recording for **correlated anti-phase content or control-loop artifacts** that appear
  only with ANC on. Cross-correlate far-end audio against the known stimulus.
- **Expected measurement:** With ANC on, a residual component correlated (or
  anti-correlated) with the external stimulus appears in the uplink that is absent in
  Transparency. If no such correlated residual appears, H3 is disfavored.

### H4 — Occlusion changes the inner/feedback mic's contribution (MEDIUM)
**Claim:** ANC uses a sealed-fit model; if the bud blends the inner (ear-canal) mic
into the voice pickup for low frequencies, the occlusion effect boosts boomy low-end and
muffles clarity, worse when ANC's sealed assumption is active. `THEORETICAL`. (Fit
genuinely affects mic placement and perceived distance — a generic vendor caveat, see
sources.)
- **Discriminating experiment:** Repeat the quiet-room recording at **two deliberate
  fit depths** (well-seated vs loosely seated) across ANC modes. If H4 dominates, the
  ANC-on penalty **shrinks dramatically with a looser/leakier fit** (breaking the
  occlusion), and the spectral signature is a **low-frequency boom + HF roll-off**.
- **Expected measurement:** Rising low-band (sub-300 Hz to ~500 Hz) energy and falling
  HF energy with ANC-on + tight fit; the effect weakens with a leaky fit.

### H5 — Shared DSP MIPS budget starves the voice processing (LOWEST / hardest to prove)
**Claim:** Running the ANC filter consumes DSP cycles, so the uplink NS/beamformer runs
a cheaper configuration (shorter filters, lower internal rate), degrading uplink.
`THEORETICAL`. Ranked last because it is the hardest to distinguish from H1/H2 by
acoustic measurement alone and we have no visibility into the bud's DSP scheduler.
- **Discriminating experiment:** This is **not cleanly discriminable acoustically**;
  it would need firmware-level evidence (DSP load counters) we cannot get without the
  bud firmware. The closest proxy: if degradation appears **only** when ANC *and* a
  high-effort codec (mSBC/LC3-SWB) are both active, that hints at a compute ceiling.
- **Expected measurement:** Interaction effect — uplink quality drop is larger when the
  HFP codec is wideband/super-wideband AND ANC is on, than the sum of each alone. Weak
  evidence at best. TODO: revisit only if firmware analysis yields DSP telemetry.

### Note on confounds
H1 and H2 produce overlapping spectral signatures; the **quiet-room vs controlled-noise**
axis is the key separator (H1 persists in quiet; H2 scales with noise). Run every
condition at a fixed, logged SPL and script the utterance so the only variables are
ANC mode, fit, and background noise. Log firmware version and phone build each run
(`EXPERIMENT_LOG.md`).

---

## 3. What a phone-side app CAN and CANNOT do to call uplink

This section is deliberately blunt. The project must not ship a control that promises to
"fix call quality" if the lever does not reach the far end.

### 3.1 The hard architectural fact
On HFP the uplink is captured by the **bud's** microphone, processed by the **bud's**
DSP (NS/beamformer/AGC/ANC interaction), and encoded into the **SCO/eSCO** stream by the
bud before it ever reaches the phone. The phone receives *already-processed, already-
compressed* voice. `THEORETICAL` for the Buds 4 specifically (not yet captured), but it
is the standard HFP architecture and the strong prior. Consequence: **no phone-side
software can un-ring that bell** — it cannot recover detail the bud's NS already removed,
and it cannot reconfigure the bud's beamformer except through the vendor (Enco) control
channel, whose ANC/voice opcodes are **not yet known** (see `ANC_RESEARCH.md`).

### 3.2 Carrier (cellular / VoLTE) calls — essentially zero app access
- A regular carrier call's uplink is owned by the modem/telephony stack. A normal
  Android app has **no API** to intercept, re-process, or replace the HFP uplink of a
  carrier call. `VERIFIED (platform design)` — there is no public AudioRecord path that
  taps the live cellular uplink.
- Therefore, for carrier calls, the **only** phone-side lever is indirect: whether the
  phone requests wideband (mSBC/LC3) vs narrowband (CVSD) for the HFP link, which is a
  platform/HAL negotiation, not an app setting. An app cannot force it.
- **Honest conclusion:** for carrier calls the app's role is *diagnostic/advisory only*
  (detect and report the negotiated codec and recommend Transparency for calls). It
  cannot process the uplink.

### 3.3 VoIP apps (the app controls its own capture) — real but limited levers
When *our own app* (or any VoIP app) does the capture with `AudioRecord`/
`MediaRecorder`, these levers exist. Which ones actually reach the far end:

| Lever | What it is | Reaches far end? |
|---|---|---|
| **AudioSource choice** (`VOICE_COMMUNICATION` / `VOICE_RECOGNITION` / `UNPROCESSED` / `MIC`) | Selects the platform capture tuning/preset. `VOICE_COMMUNICATION` is tuned for VoIP and may apply AEC/NS/AGC; `UNPROCESSED` requests raw if the device supports it, else behaves like `DEFAULT`; `VOICE_RECOGNITION` typically applies less aggressive NS. | **Yes** — this changes the bytes your app captures and then transmits, so it reaches the far end. |
| **Platform `android.media.audiofx` effects** (`AcousticEchoCanceler`, `NoiseSuppressor`, `AutomaticGainControl`) | Attachable to the capture session on supported devices (`isAvailable()` must be checked). | **Yes, but only for VoIP capture** — they modify your app's captured signal before you send it. They do **nothing** to a carrier call, and nothing to audio the bud already processed; they are additive phone-side DSP on top. |
| **HFP codec selection** | Narrowband CVSD vs wideband mSBC vs LC3-SWB for the SCO link. | **Indirectly / usually not app-controllable.** The negotiated codec sets the uplink bandwidth ceiling (see §4 and `AUDIO_PIPELINE.md`). An app generally cannot force it; it is a BluetoothHeadset/HAL decision. |

Critical caveat that must not be fudged: these levers operate on **what the phone
captures from whatever mic is routed**. If the VoIP call is routed over HFP to the buds,
the phone is capturing the *bud's already-processed SCO uplink* — so phone-side NS/AEC
act on the degraded signal, they do not restore it. If instead the app captures from the
**phone's own mics** (not routed to the bud mic), then these levers fully apply but you
are no longer using the bud microphone at all. The app must make this routing explicit.

Also: some AudioEffects (notably `UNPROCESSED` capture, and certain effects) are known to
modify **recording only** — but on Android the capture session feeds whatever the app
sends, so for a VoIP app "local recording" *is* the far-end source. The dangerous
confusion to avoid is assuming a *carrier-call* enhancement API exists. It does not.

### 3.4 Bottom line for the app design
- Do **not** render a "boost call microphone" toggle for carrier calls. It is a lie.
- For VoIP capture the app may expose AudioSource + effect toggles and **measure**
  their effect with the rig in §5.
- The one honest, high-value user-facing recommendation we can make today:
  **use Transparency during calls** (empirically better uplink) until a capture reveals
  the Enco ANC/voice opcode and lets us do better. Label this `EXPERIMENTAL` and back it
  with §5 measurements before shipping it as advice.

---

## 4. Why the HFP codec matters to the measurement (quick reference)

The negotiated HFP codec caps the uplink audio bandwidth, so a spectral measurement can
*infer* the codec even without ADB:

| Codec | Status | Audio bandwidth (approx) | Implied sampling |
|---|---|---|---|
| CVSD | narrowband fallback | ~300 Hz – 3.4 kHz | 8 kHz `generic-standard` |
| mSBC (HFP Wideband Speech) | wideband | ~50 Hz – 7 kHz | 16 kHz `generic-standard` |
| LC3-SWB (HFP 1.9) | super-wideband | up to ~14 kHz | 32 kHz `generic-standard`, **TODO verify exact rate against Bluetooth SIG HFP 1.9 spec** |

`generic-standard` = from the HFP / codec specifications, not from a Buds-4 capture. The
exact LC3-SWB sampling rate figure should be confirmed against the SIG HFP 1.9 document
before it is treated as fact. See `AUDIO_PIPELINE.md` and `CODEC_RESEARCH.md`.
Bandwidth figures for wideband/SWB are from reporting of Android's HFP support (see
sources); treat as generic, not Buds-4-specific.

---

## 5. Measurement rig (Linux box + phone only)

Goal: capture the *actual far-end signal* and compute objective metrics across ANC
modes, without touching the live BT connection the main thread owns, and without any
special hardware.

### 5.1 Topology
Place a call **from the phone (using the buds as the headset) to the Linux desktop**, so
the desktop is the "far end" and can record the uplink losslessly:

```
[Wearer speaks] -> OnePlus Buds 4 mic -> (bud DSP + ANC) -> SCO/HFP -> Phone
   -> VoIP/SIP app on phone -> IP network (Wi-Fi/LAN) -> Linux desktop softphone
   -> PipeWire/PulseAudio monitor -> ffmpeg records WAV
```

- **Softphone on the desktop:** `linphone` (SIP) is the cleanest for a controlled
  P2P/SIP call; a WebRTC page in a browser also works. Either way the desktop is the
  receiving end and records what the far end hears.
- **Phone side:** use the same VoIP app for every run, routed to the buds over HFP.
  (A carrier call cannot be recorded this way and is not needed — the uplink *path*
  through the bud is what we are characterizing.)
- Keep the **main Bluetooth capture thread untouched**: this rig records at the
  *desktop audio layer*, not via any second BT connection to the buds.

### 5.2 Recording with PipeWire/ffmpeg
Record the softphone's received stream from its monitor/source:

```bash
# list sources/monitors
pactl list short sources
# record the far-end (received) audio to a mono 48k WAV
ffmpeg -f pulse -i <linphone_or_browser_source_or_monitor> \
       -ac 1 -ar 48000 far_end_ANCon_run01.wav
```

Record one file per condition. Conditions (full factorial, each repeated ≥3×):
`{ANC on, Transparency, ANC off} × {quiet, pink-noise@fixedSPL} × {tight fit, loose fit}`.
Use a **scripted utterance** (e.g. the Harvard sentences or a fixed carrier phrase with
an /s/ sibilant) played/spoken identically each run; log SPL, firmware, phone build in
`EXPERIMENT_LOG.md`.

### 5.3 Metrics to compute in Python (numpy/scipy; stdlib + project deps)
All of these are implementable with numpy/scipy already in the environment:

1. **Speech-band vs high-band energy ratio** — integrate PSD over 300–3400 Hz vs
   3400–8000 Hz. A sharp cliff near 3.4 kHz ⇒ narrowband **CVSD**; energy out to ~7 kHz
   ⇒ **mSBC**; beyond ⇒ LC3-SWB. This detects codec *and* H1/H2 HF loss.
2. **Band-limited SNR** — in the pink-noise conditions, segment speech vs silence (VAD
   or energy threshold), compute per-band SNR; compare across ANC modes. H2 shows as
   lower in-speech HF SNR + noise-floor "pumping".
3. **Spectrogram + LTAS** — `scipy.signal.spectrogram`; overlay per-mode LTAS. H1 shows
   a consistent spectral-tilt change in quiet; H4 shows LF boom + HF roll-off that
   tracks fit.
4. **Short-time energy / gating analysis** — detect time-gated dropouts on consonants
   (H2 signature) by tracking HF envelope during sibilants.
5. **Stimulus cross-correlation** (H3) — cross-correlate far-end audio with the known
   external stimulus; look for an ANC-on-only correlated residual.
6. **Perceptual scores if available** — PESQ (ITU-T P.862; narrowband P.862 via
   `pypesq`/`vBaiCai`, or wideband P.862.2 via the `audiolabs` wrapper `pip install
   pesqc2` / `ludlows` wrapper) and/or **ViSQOL** (Google, open, designed to be robust
   for VoIP). POLQA (ITU-T P.863, narrow/wide/super-wideband) is **licensed** — do not
   assume availability. PESQ needs a clean reference aligned to the degraded recording,
   so record the reference utterance once over a near-ideal path. Note PESQ was withdrawn
   by the ITU (2018) in favor of POLQA but remains widely used; label results
   accordingly. (See sources.)

### 5.4 What a positive result looks like
A publishable finding is: *across N repetitions, ANC-on uplink shows a statistically
significant drop in metric X relative to Transparency, under condition Y*, with the
per-mode spectral/temporal signature matching exactly one hypothesis in §2. That
result is still `EXPERIMENTAL` (phone + desktop measurement, not a bud-firmware proof)
and must be logged with its raw WAVs and analysis script path.

---

## 6. Open items / TODO (do not invent answers)
- SCO/eSCO HFP codec actually negotiated by the Buds 4: **unknown** — needs ADB
  `dumpsys` (see `AUDIO_PIPELINE.md`) or an HCI capture of the codec-negotiation AT
  commands on RFCOMM ch 3.
- Buds 4 microphone count/placement: **unknown** — needs teardown / FCC internal photos.
- Whether ANC and uplink voice DSP are on-bud (assumed) vs any phone-side component:
  **unknown** — would be settled by seeing uplink change with phone-side effects, which
  §5 can test.
- Enco ANC/voice opcodes: **unknown** — see `ANC_RESEARCH.md`; needs a ch15/ch17 capture
  while toggling ANC in the stock app.

---

## Sources (web; all THEORETICAL / generic-standard, not Buds-4 facts)
- Android `MediaRecorder.AudioSource` reference —
  https://developer.android.com/reference/android/media/MediaRecorder.AudioSource
- AOSP audio pre-processing (AEC/NS/AGC per source, VOICE_COMMUNICATION) —
  https://source.android.com/docs/core/audio/implement-pre-processing
- Android sharing audio input (route changes, AudioRecordingCallback) —
  https://developer.android.com/media/platform/sharing-audio-input
- ANC vs call mic noise cancellation (vendor, marketing-influenced) —
  https://www.soundcore.com/blogs/earbuds/anc-vs-mic-noise-cancellation-phone-calls
- Android super-wideband HFP reporting —
  https://mobilesyrup.com/2023/04/17/android-bluetooth-calls-improved-super-wideband-speech/
- PESQ versions/implementations survey (ITU-T P.862 / P.862.2, python wrappers) —
  https://arxiv.org/html/2505.19760v2 and https://github.com/audiolabs/PESQ
- ViSQOL (Google, VoIP-robust speech quality) — https://research.google/pubs/pub43990/
