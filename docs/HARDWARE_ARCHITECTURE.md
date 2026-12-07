# HARDWARE_ARCHITECTURE

What the OnePlus Buds 4 is built from. This document separates the **few verified
facts** from **hypotheses**, and for every open hardware question names the concrete
experiment that would settle it. **No part numbers are invented.** Where a specific
chip is named below it is flagged as a hypothesis with its reasoning and source, or it
is marked UNKNOWN.

Confidence labels: `VERIFIED · IMPLEMENTABLE · EXPERIMENTAL · THEORETICAL ·
HARDWARE-LIMITED · FIRMWARE-LOCKED · UNSUPPORTED`.

## 1. Verified device facts (the only VERIFIED hardware facts we have)

| Fact | Value | Source | Confidence |
|---|---|---|---|
| Product | OnePlus Buds 4 | bond record | `VERIFIED` |
| Bluetooth MAC | `88:92:CC:EF:90:33` | bond record; echoed by device on ch17 op `0x02` | `VERIFIED` |
| Class of Device | `0x00240404` — Audio/Video major, **Headset** minor, services Audio + Rendering | SDP / `bluetoothctl` | `VERIFIED` |
| Vendor identity | OPPO **Enco** (service name `enco link`) | SDP vendor record | `VERIFIED` |
| Firmware-stack strings | `ProviderName = "MtView"` on A2DP/AVRCP records; SDK-default UUID `99999999-…-9999` | SDP | `VERIFIED` (strings present); attribution `THEORETICAL` |
| Battery topology | three cells reported independently: Left, Right, case | ch17 op `0x03` = `64 64 3c` | `EXPERIMENTAL` |

Everything below this line is inference, not measurement.

## 2. SoC family — `THEORETICAL` hypotheses, ranked

We have **not** read a chip marking. We cannot (no teardown, and no on-device
chip-ID register has been read). The following is reasoning from the Enco identity and
from the OPPO Enco product line, to be confirmed only by a teardown photo or a firmware
chip-ID string.

**Reasoning chain.** The device is an OPPO Enco product (`VERIFIED` from the service
name). Published teardowns and spec sheets of the OPPO Enco line consistently show
**Bestechnic (BES)** SoCs: the Enco X3 lists a **BES2700**, the Enco Free 3 teardown
identifies a **BES2600YUC**, and the Enco Air2 teardown identifies a BES2500-series part
([Enco X3 spec](https://www.yugatech.com/spec/oppo-enco-x3/)). BES explicitly markets
its TWS SoCs to OPPO. This makes a **BES SoC the leading hypothesis** for the Buds 4.

| Rank | Hypothesis | For | Against / caveat | Confidence |
|---|---|---|---|---|
| 1 | **Bestechnic (BES) 27xx-class** SoC | Entire OPPO Enco line observed on BES; BES2700 already in Enco X3; dual-DAC + LHDC-5 + ~800 Hz adaptive ANC is in BES's higher tier | No Buds-4 teardown seen; generation/part unknown; OPPO may have moved parts | `THEORETICAL` (cross-model) |
| 2 | Airoha / Mediatek TWS SoC | Common in TWS generally | **No** OPPO Enco model found on Airoha in search; Airoha seen on Fairphone, not OPPO | `THEORETICAL`, weaker |
| 3 | Qualcomm (QCC) | OnePlus phones are Qualcomm | OPPO Enco audio is historically **not** Qualcomm; aptX Adaptive not advertised (LHDC is) | `THEORETICAL`, weakest |

**Do not record a part number anywhere else in the repo from this section.** It is a
hypothesis. The codec advertised is **LHDC 5.0** (Savitech), not aptX — a data point
that leans away from a Qualcomm audio SoC, since Qualcomm pushes aptX, but this is
suggestive, not decisive ([OnePlus Buds 4 product page](https://www.oneplus.com/us/oneplus-buds-4)).

### Experiment to settle the SoC — `IMPLEMENTABLE` once unblocked

1. **Firmware chip-ID string.** Once a firmware image is obtained (Phase 4) and extracted,
   `strings | grep -iE 'bes|bestechnic|airoha|qcc|best[0-9]'` plus SDK-path artefacts
   usually name the SoC family directly. The SDK-default `99999999` UUID and the `MtView`
   provider string are the two fingerprints to chase against known SDKs.
2. **Teardown photo of the main PCB** (physically destructive; requires owner approval per
   CLAUDE.md rule 6) — reads the chip marking directly. This is the only path to `VERIFIED`.

Until one of these lands, the SoC is **UNKNOWN / THEORETICAL**.

## 3. Transducers and DACs — vendor spec, `THEORETICAL` for our unit

OnePlus's own regional pages describe the Buds 4 as a **dual-driver** design (an 11 mm +
6 mm coaxial arrangement in the comparison tables) with **dual DACs**, Hi-Res **LHDC 5.0**
(up to 1 Mbps, 24-bit, 96/192 kHz), and adaptive ANC quoted at up to **55 dB** over a
~5.5 kHz range with real-time adjustment ~800×/s, over **Bluetooth 5.4**
([OnePlus Buds 4](https://www.oneplus.com/us/oneplus-buds-4)).

These are **marketing specs, `THEORETICAL` for our physical unit** — they are not read
from the device and per CLAUDE.md never earn `VERIFIED`. They are useful only as
hypotheses about what controls *might* exist (two drivers + two DACs ⇒ a crossover/tuning
control surface *may* be exposed over the Enco protocol — to be confirmed only by capture).

The one transducer-related fact we can *infer* on-device is the Class-of-Device
`0x00240404` (Headset, Audio+Rendering) — consistent with a playback+mic headset, nothing
finer.

## 4. Microphone array — `OPEN`

Call-mic quality is the flagship engineering problem (mic quality drops with ANC on; see
[`MICROPHONE_INVESTIGATION.md`](MICROPHONE_INVESTIGATION.md)). The hardware questions:

| Question | Status | Experiment that settles it |
|---|---|---|
| How many mics per bud (beamforming array vs single)? | OPEN | Teardown photo; or HFP wideband behaviour analysis on an active call |
| Are mics shared between ANC feedback and voice pickup? | OPEN | A/B capture: record a call with ANC on vs off (own devices only), compare spectra — feeds the mic investigation |
| Is call-audio uplink mSBC/CVSD/vendor-wideband? | OPEN | Capture HFP codec negotiation on **RFCOMM ch 3** (the HF record) during a call |

The microphone pipeline is **HFP (call audio), distinct from A2DP** — kept rigorously
separate from playback DSP per CLAUDE.md rule 3. The mic lever lives on ch 3 and the
bud-side ANC DSP, not on the A2DP path.

## 5. IMU / wear-detection — `OPEN`

In-ear detection and head-gesture/spatial features imply a sensor (capacitive/optical
wear sensor, possibly an IMU for head tracking). **No sensor is confirmed on-device.**

| Question | Status | Experiment |
|---|---|---|
| Is there an IMU (spatial audio / head tracking)? | OPEN | Watch for a sensor-stream opcode when head-tracking is toggled in the stock app; or firmware string search |
| Wear-detection sensor type (IR optical vs capacitive)? | OPEN | Capture the auto-pause event frame (remove one bud) on a vendor channel; teardown for sensor part |
| Where is wear-state reported? | OPEN | Likely a vendor-channel push analogous to battery (ch17-style); capture a remove/insert toggle |

## 6. Power / battery — partially decoded

The device reports **three independent battery figures** (Left/Right/case) on **ch17 op
`0x03`** — `EXPERIMENTAL`, one state observed (`64 64 3c` = 100/100/60 %), cross-checked
against `bluetoothctl` once. This tells us the case reports its own charge separately from
the buds, i.e. a three-cell telemetry model. Cell chemistry, capacities (mAh) and the
charger IC are **UNKNOWN** and will not be guessed; a teardown or firmware fuel-gauge
strings would supply them.

## 7. What we explicitly will not claim

- No SoC part number, no DAC part number, no mic/IMU part number — none has been read.
- No codec claim beyond "SDP advertises no vendor codec; LHDC is a marketing spec."
  A2DP codec support is negotiated in **AVDTP capabilities** (L2CAP PSM 25), not SDP, and
  has not been captured.
- Cross-model BES/Airoha findings are hypotheses for the Buds 4, never confirmations —
  different firmware, possibly different silicon.

## Sources

- [OnePlus Buds 4 — official product page (specs: dual driver/DAC, LHDC 5.0, 55 dB ANC, BT 5.4)](https://www.oneplus.com/us/oneplus-buds-4)
- [OPPO Enco X3 spec sheet — BES2700 processor (Enco-line SoC precedent)](https://www.yugatech.com/spec/oppo-enco-x3/)
