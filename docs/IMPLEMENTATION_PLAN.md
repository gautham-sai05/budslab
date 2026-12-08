# IMPLEMENTATION_PLAN — what BudsLab can build, by verification status

Actionable build list after the live verification (EXP-0016/0017/0018/0019). Everything here is grounded
in opcodes confirmed **on the wire** or recovered from the app; nothing speculative is marked buildable.
Tiers: **Tier 1** = VERIFIED on the wire → build now with a real control; **Tier 2** = IMPLEMENTABLE
(opcode known, write not yet confirmed) → build behind an "unverified" gate; **Tier 3** = host-side
features on top of verified primitives; **Not here** = hardware-limited on the base Buds 4.
Enforcement: the Python encoder and the planned Kotlin `Confidence` gate emit only `verified` frames
(CLAUDE.md rule 5 + ENGINEERING_BACKLOG §3). Cross-refs: COMMAND_PAYLOADS, HIDDEN_FEATURES §0, registry.

## Tier 1 — VERIFIED on the wire → buildable now (real controls)
| Feature | Opcode(s) | What to build | Notes |
|---|---|---|---|
| **Battery dashboard** | ch17 telemetry (VERIFIED) + `0x0106` per-bud | per-bud + case %, live + history log | ch17 is authoritative (adds case); `0x0106` is per-bud cross-check |
| **ANC mode control** | `0x0404` SET / `0x010C` GET | off / transparency / ANC chips | mode byte values: reconcile our capture vs enum (COMMAND_PAYLOADS §1/§8) |
| **ANC intensity (hidden)** | `0x0404` level form | Low / Moderate / High / Auto selector | level enum verified: LOW=0x04, NORMAL=0x10, HIGH=0x08, DYNAMIC=0x20 (live=NORMAL) |
| **EQ preset select** | `0x0406` SET / `0x010F` GET | preset switcher | SET payload `[modeType,0x01]` (VERIFIED EXP-0017); preset→name mapping unknown (show index or capture labels) |
| **Find-my / locate tone** | `0x0400` SET | "ring my buds" button + stop | VERIFIED accept+ACK (EXP-0018); start/stop value semantics to refine |
| **Gesture map viewer** | `0x0108` GET | show current tap→action per slot | VERIFIED; function enum confirmed (play=01/next=06/prev=05/noise=08/off=00) |
| **Firmware / version** | `0x0105` GET | show firmware string | VERIFIED (ASCII CSV) |
| **Multipoint status** | `0x0112` GET / `0x0204` notify | list connected hosts | VERIFIED (per-device MAC+name) |
| **ZenMode status** | `0x0114` GET | show on/off | VERIFIED |
| **Fit / seal read** | `0x011C` GET | fit indicator | VERIFIED (structure EXPERIMENTAL) |
| **Hearing profile view** | `0x0115` GET | display per-freq profile (local only) | VERIFIED; privacy-sensitive — keep on-device, no upload |
| **Live event stream** | subscribe `0x0205` → notifies | wear/in-ear `0x02`, noise-mode `0x03`, fit `0x04`, personalized-ANC `0x0b` | subscribe + decode; powers Tier 3 automations |
| **Feature-switch / diagnostics** | `0x010D` GET | diagnostic/debug readout | VERIFIED (empty bitmap on this unit) |
| **Device identity / PID** | `0x0100` / `0x0103` GET | device info panel | VERIFIED |

## Tier 2 — IMPLEMENTABLE (opcode known; write not yet verified) → build behind an UNVERIFIED gate
Render as disabled "known-but-unverified" cards; promote to Tier 1 after a watched SET verification.
| Feature | Opcode | Blocker to Tier 1 |
|---|---|---|
| EQ custom bands | `0x0418` | per-band payload layout (freq-u16 endianness) — capture one change |
| Game / low-latency mode | `0x0420` | confirm on/off payload + ACK (probe pending) |
| Game sound profile | `0x0423` / `0x012B` GET | `0x012B` gave no reply — may be feature-absent |
| Gesture remap (write) | `0x0401` | confirm SET item format (vs the verified GET format) via a watched round-trip |
| Tap sensitivity | `0x042D` | value range unknown |
| Absolute volume | `0x0427` / getVolume GET | audible; confirm value scale |
| Bass engine | `0x041B` | needs a readback to set/restore within min..max |
| Hi-res codec select | `0x041A` | codec-id enum unknown |
| Personalized ANC / ear-scan flow | `0x0412` / `0x0415` / `0x011E` | multi-step sweep payloads |
| ZenMode set / tone transfer | `0x0410` / `0x0417` | file-transfer flow; reversible but intrusive |

## Tier 3 — host-side features on top of verified primitives (no new opcode needed)
- **Context-aware ANC auto-switch** (foreground app / geofence / time → `0x0404`).
- **Battery-threshold automations** (ch17 stream → notify / "charge left bud").
- **Wear-detection automations** (notify `0x02` → lock PC / pause / DND).
- **Fit coach** ("reseat until green", notify `0x04` + `0x011C`).
- **Multipoint auto-switch policy** (`0x0112`/`0x0204` + `0x0429`).
- **Per-context EQ profiles** (app/content → `0x0406`).
- **Find-my anti-loss tracker** (`0x0400` + last-seen battery/host log).
- **Telemetry dashboard + timeseries logger** (ch17 + notifies).
- Honesty rule: show ANC as *last-commanded* (GET `0x010C` doesn't track SET live) — ENGINEERING_BACKLOG §1D/§2.

## Not implementable on the base Buds 4 (hardware-limited — don't build)
- **Head-gesture control / head-tracked spatial** — no IMU (head-tracking is phone-side emulation). `0x041E`/`0x0422`/`0x012A` inert here.
- **Posture / "spine" coaching** — same no-IMU reason (`0x0126`/`0x0129`/`0x0421` gave no reply).
- **LE Audio / LC3 switch** — device lacks LE Audio (`0x0424`/`0x0433` cruft).
- **Mic/uplink DSP, wind-noise, beamform control** — no host lever (bud-side DSP only); don't ship a buds-based noise meter/recorder control.

## Suggested build order (value × safety)
1. **Tier 1 read surface first** — battery, firmware, multipoint, gesture-map viewer, event subscription, hearing/fit/ZenMode read. Pure reads; immediate, honest value; powers the dashboard + automations.
2. **Tier 1 controls** — ANC (mode + the hidden intensity axis), EQ preset, find-me button. These are verified writes; wire them live with ACK/timeout handling (fix ENGINEERING_BACKLOG §1D).
3. **Tier 3 automations** — context ANC, wear/battery automations, telemetry logger.
4. **Tier 2** — promote one opcode at a time via a watched reversible SET, then flip its card from UNVERIFIED to live.
5. Apply the ENGINEERING_BACKLOG fixes (registry↔Kotlin sync, stale docs, ANC-ACK timeout, confidence gate) alongside.

> All Android wiring needs JVM/Gradle (not available in-session); this plan is the spec. The Python
> lib + registry already encode the verified opcodes and refuse the unverified ones.
