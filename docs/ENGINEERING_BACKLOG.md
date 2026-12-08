# ENGINEERING_BACKLOG — BudsLab

Prioritized engineering work for the BudsLab codebase, from the EXP-0014 review + the EXP-0016 live
verification. Nothing here sends an unverified frame to the buds; new controls stay non-interactive until
a capture promotes them. Kotlin can't be built in-session — items are specified for a human to apply.

## 1. Current issues / inconsistencies
- **A. Registry↔Kotlin opcode drift (highest impact).** `protocol/registry.yaml` is now rich (65-opcode
  map, verified GETs, ANC/EQ/gesture/etc.), but Kotlin `bluetooth-protocol/.../EncoCommands.kt` knows
  **only ANC 0x0404**. CLAUDE.md claims registry is consumed "via codegen" by the app — **there is no
  codegen**; Kotlin is hand-maintained and stale. Core drift to fix.
- **B. Stale doc comments now contradict the code:** `FrameParser.kt:1-9` ("no encoder here… opcodes NOT
  KNOWN") — false (EncoCommands encodes ANC; `buildEncoLink` is an encoder). `RfcommConnection.kt` class
  doc ("only READS, no write path") — false (`write()` exists). `DeviceState.kt` ANC comment
  self-contradicts.
- **C. Dead/duplicated legacy path:** `FrameParser.decodeEncoLink()` + `Frames.kt EncoLinkFrame`
  (@Deprecated) + `DeviceStateHolder.onEncoLinkFrame()` exist only for one legacy test; superseded by
  `EncoLinkReassembler`. Remove all three + the legacy test.
- **D. ANC ACK can hang the UI (real bug):** `BudsRepository.setAncMode()` sets `anc.pending=true` and
  waits for the `0x8404` ACK to clear it; if no ACK arrives, `pending` sticks forever → AncCard stuck on
  "Sending…", chips disabled. **No timeout.** Add a ~1.5s timeout → `onAncSetFailed()`.
- **E. Notify events decoded but dropped:** `DeviceStateHolder.onEncoLinkPacket` only handles `0x0204` +
  the ANC ACK; the documented notify IDs (wear `0x02`, noise `0x03`, fit `0x04`, personalized-ANC `0x0b`)
  hit the `else` branch — wear/fit/battery state is on the wire but never surfaced.
- **F. Two battery sources unreconciled:** ch17 telemetry (VERIFIED, incl. case) vs enco-link `0x0106`
  (now VERIFIED per-bud, EXP-0016). Label which is authoritative; don't wire as duplicates.
- **G. Kotlin test gaps:** no test for the ANC ACK path, no byte-equality test for `EncoCommands.setAncMode`
  (Python asserts `aa 0a 00 00 04 04 01 03 00 01 01 02`), and no **cross-impl parity** test that Kotlin
  `buildEncoLink` == Python `build_enco_link`. The two encoders can silently drift.
- **H. ANC modelled as mutually-exclusive radio buttons** (`selected = lastSent == mode.value`) — but the
  byte is a sub-type+value (COMMAND_PAYLOADS §8) with a **level axis** (LOW/NORMAL/HIGH/DYNAMIC). The model
  can't express the (now-verified) intensity axis.

## 2. Improve existing features
- **ANC level axis (verified).** EXP-0016 confirmed the level enum (LOW=0x04, NORMAL=0x10, HIGH=0x08,
  DYNAMIC=0x20; live readback = NORMAL). Add `setAncLevel(level,seq)` building `[0x01,0x01,level]` and an
  AncCard Low/Moderate/High/Auto selector. Document that the mode byte is a bitmask/level (not a radio id).
- **Surface wear/fit/noise notify events (E).** Add `DeviceState` fields (wearState L/R, fitResult,
  noiseModeReported); decode notify `0x02/0x03/0x04/0x0b` in `onEncoLinkPacket`; add Wear/Fit cards —
  labelled "observed, not yet verified on this unit".
- **Honest ANC status + timeout (D).** On `onAncSetSent`, start a timeout that flips `pending=false`
  with a "sent, no acknowledgement" status if `0x8404` doesn't arrive.
- **Protocol-inspector opcode labels.** Annotate each logged `cmd` with its name from the registry /
  `tools/hci_enco_extract.py OPCODE_NAMES` (e.g. `0x0406 setEqMode`) so the raw log is readable.
- **Battery source clarity (F).** Label the ch17 source ("VERIFIED"); treat `0x0106` as the per-bud
  cross-check, not a second independent reading.

## 3. Wire-in plan for new controls (behind an UNVERIFIED gate)
**Principle (enforces CLAUDE.md rule 5 + the Python encoder's verified-only rule):** add a first-class
`Confidence` to the Kotlin command model so the **encoder and UI both** refuse to emit non-verified frames.

```kotlin
enum class Confidence { VERIFIED, IMPLEMENTABLE }
data class EncoCommandSpec(val name:String, val cmd:Int, val responseCmd:Int,
                           val confidence:Confidence, val build:(IntArray,Int)->ByteArray)
```
- Register ANC + the verified GETs (firmware/battery/eq-mode/triangle, 0x0112/0x0114/0x0115) as `VERIFIED`;
  register `eqMode 0x0406`, `eqCustom 0x0418`, `gameMode 0x0420`, `findMe 0x0400`, `spatial 0x041E`,
  `keyFunctions 0x0401/0x0108` as `IMPLEMENTABLE`, each using `buildEncoLink` + the `[0x01,len,value]`
  envelope and the enum values in COMMAND_PAYLOADS §8.
- **Enforce in the write path:** `BudsRepository.send(spec,args)` **no-ops/throws unless
  `spec.confidence == VERIFIED`** (the Kotlin mirror of Python `EncoderRefused`), so an accidental UI
  wire-up cannot emit an unverified frame.
- **UI:** render IMPLEMENTABLE controls as **disabled** cards with an "UNVERIFIED — opcode known, not yet
  confirmed on this device" badge (extend `UnsupportedFeatureCard`). Upgrades the "Not yet supported"
  strings from "unknown" to "known-but-unverified" honestly.
- **Promotion:** when a capture confirms a control, flip `confidence: verified` + add `capture_ref` in
  `registry.yaml`, change the Kotlin spec to `VERIFIED`; the card goes live — one toggle, both layers.

## 4. Priority order (value × safety)
1. D (ANC timeout) + B/C (stale docs, dead legacy path) — pure safety/cleanup, no new device writes.
2. E (surface notify events) — read-only, high value.
3. The confidence-gated Kotlin command model + inspector opcode labels — infra for everything.
4. ANC level axis + render the IMPLEMENTABLE controls as disabled UNVERIFIED cards.
5. Tests: ANC-ACK path, `setAncMode` byte-equality, and Kotlin↔Python `buildEncoLink` parity (G).
