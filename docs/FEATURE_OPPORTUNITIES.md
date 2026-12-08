# FEATURE_OPPORTUNITIES — OnePlus Buds 4

What can be built on this hardware beyond the stock app: capabilities that are **present but not exposed**,
ways to **repurpose** the buds, and the **full hardware-utilization** picture. Every item carries a
CLAUDE.md confidence label and names the primitive it rides. This is an opportunity map, not a promise:
only ANC `0x0404`, ch17 battery telemetry, and the `0x011E` framing are VERIFIED on this unit; everything
labelled IMPLEMENTABLE is a real opcode/field from the device's own app, not yet confirmed on its wire.

Cross-refs: [HIDDEN_FEATURES.md §0](HIDDEN_FEATURES.md) (65-opcode map), [COMMAND_PAYLOADS.md](COMMAND_PAYLOADS.md)
(payload layouts), [FEATURE_FEASIBILITY.md](FEATURE_FEASIBILITY.md), [HARDWARE_ARCHITECTURE.md](HARDWARE_ARCHITECTURE.md),
[MICROPHONE_INVESTIGATION.md](MICROPHONE_INVESTIGATION.md).

---

## 1. Hidden-but-present capabilities (in the hardware/SDK, not exposed or not reachable via the stock UI)

### Tier 1 — new, high-value, reachable via enco-link (IMPLEMENTABLE)
| Capability | Evidence it exists | Stock UI (Buds 4) | Host-reachable? | Confidence |
|---|---|---|---|---|
| **ANC intensity / level** | `[0x01,0x01,level]` level enum **LOW=0x04, NORMAL=0x10, HIGH=0x08, DYNAMIC/auto=0x20** (Gadgetbridge-confirmed; live `0x810C` readback = 0x10 NORMAL, EXP-0016) | only mode chips in UI | yes (verified channel) | **VERIFIED level encoding** (maps to Buds-4 "Low/Moderate/High+Auto") |
| **Per-ear ANC** | `mSwitchLeft/RightEarNoiseReductionInfo`, `NoiseReductionInfo [action,type,value]` | no | SET present | IMPLEMENTABLE |
| **Bass engine (adjustable)** | `setBassEngineValue 0x041B`, `BassEngineInfo{min,max,current}` | maybe | yes, within device min..max | IMPLEMENTABLE (bytes THEORETICAL) |
| **Custom EQ bands + game-EQ packages** | `setEqInfo 0x0418` (full per-band layout recovered), `eq_mode_get 0x010F`, `getGameEqPkgList`, `mSupportCustomEq` | presets only | yes | IMPLEMENTABLE (freq-u16 endianness UNKNOWN) |
| **Find-my locate tone** | `setFindMode 0x0400` (ack `0x8400`, Gadgetbridge-corroborated) | not on Buds 4 | yes | IMPLEMENTABLE |
| **Camera-shutter gesture hook** | `setSystemCameraStatus 0x040F`, `getClickTakePic` | gated | yes → remote shutter for any app | IMPLEMENTABLE |
| **Gesture/key remap + tap sensitivity** | `setKeyFunctions 0x0401`/`get 0x0108` (4-byte items), `setTapLevelSettingValue 0x042D` | partial | yes (action-id enum UNKNOWN → capture) | IMPLEMENTABLE |
| **Feature-switch firmware bitmap** | `getFeatureSwitchStatus 0x010D`, `mFeatureSwitchInfos` | internal | GET → reveals which features the bud firmware itself enables | IMPLEMENTABLE |
| ~~IMU head-motion stream~~ | `mHeadMotionType`, `HeadMotionTryResult`, `HEAD_MOTION_*` notifies | — | — | **HARDWARE-ABSENT** — the base Buds 4 has **no IMU** (GSMArena: "no head-tracking like Buds Pro 3"; wear detection is optical/IR). These SDK types are inherited Pro-model cruft. **Not a lever.** |
| ~~Spine / posture health subsystem~~ | `0x0126`/`0x0129`/`0x0421`, `SpineHealth*` DTOs | — | — | **HARDWARE-ABSENT** (same no-IMU reason). Cheap read-only probe `GET 0x0126` would likely return an empty stub. Not a lever. |

### Tier 2 — reachable, incremental / partly known
Fit/compactness seal detection (`0x0405` + notify `0x04`); wear/in-ear events (notify `0x02`); multipoint
control (`0x0429`/`get 0x0112`); absolute volume (`0x0427`); personalized-ANC + ear-scan profile
(`0x0412`/`0x0415`/`0x011E` framing VERIFIED, sweep payload EXPERIMENTAL); per-bud+case battery (ch17
VERIFIED; `0x0106` IMPLEMENTABLE); ZenMode + custom-tone transfer (`0x0410`/`0x0417`, reversible file
transfer — **not firmware**); OTA/firmware **state readout** (`0x0300` SYNC / `0x0107`, read-only — never
START/DATA/COMMIT).

### Tier 3 — present but gated / not a clean host lever
Spatial-audio render (`0x041E`/`0x0422`/`0x012A` IMPLEMENTABLE, but render is **phone-side**; device
honoring THEORETICAL); hi-res codec select (`setHighAudioCodecType 0x041A` IMPLEMENTABLE, **codec-id enum
UNKNOWN**); LE-Audio/LC3 switch (`0x0424`/`0x0433`, disruptive); AI summary / live translation (`0x0425`
etc. — **cloud/account/region-gated**, not bud-local); debug raw-dump channel (opcode **UNPINNED**).

---

## 2. Repurposing / multipurpose concepts (ranked by impact × buildability)

### Buildable now on VERIFIED primitives (host-side logic)
1. **Context-aware ANC auto-switcher** — rides ANC `0x0404` (VERIFIED). Host policy (foreground app, geofence,
   time, calendar) flips off/anc/transparency/adaptive. Only the policy engine is new. **VERIFIED-buildable.**
2. **Live telemetry dashboard + timeseries logger** — ch17 battery L/R/case (VERIFIED), own MAC, multipoint
   host list (`0x0204`, EXPERIMENTAL). Passive read. **VERIFIED-buildable.** (Show ANC as *last-SET*, not a
   live read — GET `0x010C` doesn't track SET; see §3 of the engineering notes.)
3. **Battery-threshold automations** — per-bud thresholds off the ch17 push → notify / "charge left bud" /
   pause sync. **VERIFIED-buildable.**

### One HCI capture away (opcode known, payload to pin)
4. **Gestures as a scriptable macro-remote** *(biggest repurpose win)* — touch-event notify
   (`UserInteractionEventInfo` 5–6B) + remap `0x0401`/`0x0108` → map taps/holds to any host action
   (media, shortcut, smart-home). IMPLEMENTABLE; capture one tap + one remap to pin the id bytes.
5. **Per-context EQ / sound profiles** — `0x0406`/`0x0418`/`0x010F`; auto-switch by app/content.
6. **ANC intensity scheduler** — the hidden type-2 level axis; capture the stock slider to pin the range.
7. **Anti-loss tracker** — find-me `0x0400` + a "last connected, X% @ time" record.
8. **Game / low-latency auto-toggle by foreground app** — `0x0420`/`0x0423`/`0x012B`.
9. **Multipoint auto-switch policy** — `0x0204` + `operateMultiConnect 0x0429`.

### Needs subscribe + event capture
10. **Wear-detection automations** — remove-a-bud → lock PC / pause / DND / "away" (notify `0x02`).
11. **Real-time fit/seal coach** — "reseat until green" (notify `0x04` + `0x0405` + `getTriangleInfo 0x011C`).

### Hardware-gated / honest negatives (do not oversell)
12. **Head-gesture control (nod=answer)** — **NOT POSSIBLE on the base Buds 4 (HARDWARE-LIMITED).**
    EXP-0016b hardware research confirms **no IMU**; head-tracking/spatial is phone-side emulation only, and
    wear detection is optical/IR. The head-motion SDK types are inherited Pro-model cruft. Don't build it.
13. **Posture/neck coach** — **NOT POSSIBLE** (same no-IMU reason). The spine/`0x0126` opcodes have no sensor
    behind them on this model.
14. **Ambient-noise / hearing-exposure dosimeter from the buds — NOT POSSIBLE.** There is **no mic-level or
    uplink readout command anywhere in the SDK** (EXP-0006, HARDWARE-LIMITED); the mic feeds the bud DSP and is
    never exposed to the host. A buds-based noise meter would be a lie; only the phone mic could do it.

---

## 3. Full hardware-utilization summary

| Hardware block | Host lever today | Verdict |
|---|---|---|
| ANC/transparency DSP | `0x0404` modes + hidden level/per-ear | VERIFIED (modes) / IMPLEMENTABLE (level, per-ear) — **under-exposed** |
| EQ / bass DSP | `0x0406`/`0x0418`/`0x041B` | IMPLEMENTABLE — rich control available |
| Battery (L/R/case) gauges | ch17 telemetry + `0x0106` | VERIFIED — fully usable |
| Touch sensors | remap `0x0401` + event notify | IMPLEMENTABLE — repurposable |
| Fit / in-ear / seal sensing | `0x0405` + notify `0x02`/`0x04` | IMPLEMENTABLE — automation-ready |
| IMU / head-motion | — | **ABSENT** (EXP-0016b hardware research: no IMU on base Buds 4; head-tracking is phone-side emulation; wear detection optical/IR). Resolved. |
| Microphones (uplink) | none | **HARDWARE-LIMITED** — no host lever (bud-side DSP only); 3 ENC mics/bud, no bone-conduction |
| LE Audio / LC3 | `0x0424`/`0x0433` opcodes exist | **ABSENT** — Buds 4 lack LE Audio (BT 5.4 classic; SBC/AAC/LHDC 5.0, no LDAC/aptX). Those opcodes are cruft here. |
| Codec engine (SBC/AAC/LHDC) | `0x041A` select + Android dumpsys read | IMPLEMENTABLE (enum UNKNOWN); active codec read-only |
| Firmware / OTA | SYNC/GET read-only | read-only only — **no flashing, ever** (CLAUDE.md rule 6) |

---

## 4. The one experiment that unlocks the most

A single read-only **HCI snoop of the stock app** toggling, in sequence: ANC-level slider, one EQ change, one
gesture remap, one game-mode toggle, find-me, and a remove/insert + reseat — would promote concepts 4–11 and
most of §1 Tier 1 from IMPLEMENTABLE/EXPERIMENTAL to buildable **at once**, by pinning the unknown payload
bytes. The IMU question (§2.12–13) is resolved by that same capture plus a live GET `0x0126` probe: if no
sensor-stream opcode ever appears, head-motion is phone-side render only and head-gesture control is not
reachable on this hardware. See [EXPERIMENT_LOG.md](EXPERIMENT_LOG.md); tools: `scripts/capture_hci.sh` +
`tools/hci_enco_extract.py`.
