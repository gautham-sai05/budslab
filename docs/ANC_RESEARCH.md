# ANC_RESEARCH

Where ANC control *likely* lives on the OnePlus Buds 4, and the exact capture that would
turn "likely" into a `VERIFIED` opcode. Per CLAUDE.md rule 1, **no ANC opcode is written
here** — none has been observed. This document is a hypothesis plus a capture plan, not a
protocol spec.

---

## 1. ANC modes (what the product exposes)

The OnePlus Buds 4 / Enco-family products typically expose three listening modes in the
stock app: **ANC (noise cancelling)**, **Transparency (ambient/pass-through)**, and
**Off/Normal**, often with sub-levels or an adaptive/auto ANC setting. `THEORETICAL
(generic / cross-model)` — this is the usual OPPO/OnePlus mode set and marketing, **not**
confirmed by a Buds-4 capture. The exact mode list, sub-levels, and whether an adaptive
mode exists must be read from the device, not assumed.

Crucially for the mic investigation: switching ANC ↔ Transparency measurably changes the
**call uplink** (the far end hears better in Transparency). That behavior is the subject
of [`MICROPHONE_INVESTIGATION.md`](MICROPHONE_INVESTIGATION.md); this document only covers
the *control channel* for ANC, not its acoustic effect.

---

## 2. Where ANC control likely lives (hypothesis)

`THEORETICAL`. The strong prior, consistent with everything VERIFIED so far:

- ANC is almost certainly controlled over the **Enco vendor RFCOMM channels**, not over
  BLE GATT and not over any standard profile. Rationale:
  - The buds advertise their vendor control as **Bluetooth Classic SDP** services, which
    resolve to **RFCOMM** channels (`VERIFIED`: three vendor UUIDs in the SDP bond
    record; the "enco link" service → RFCOMM ch 15, "RFCOMM COM" → ch 17; see
    `DEVICE_INVENTORY.md` and the task's SDP map). A GATT/ATT endpoint exists at L2CAP
    PSM 31 but the vendor *control* channels are RFCOMM.
  - ANC mode is a device setting, not a media-transport or AVRCP function, so it would
    not ride A2DP/AVDTP or HFP AT commands.
- **Which** Enco channel carries ANC is **UNKNOWN**. Channel 15 ("enco link") has so far
  been observed reporting multipoint/connected-host state, and channel 17 ("RFCOMM COM")
  reporting telemetry (battery, MAC). Neither has been observed carrying an ANC command,
  and the **request/command direction of both channels is still unknown** (task
  "NOT YET KNOWN"). Do not assume ANC is on ch 15 vs ch 17.

### What is VERIFIED about the candidate channels (context, not ANC proof)
From captures (per the task GROUND TRUTH block; `VERIFIED`):
- **Channel 15 "enco link"** framing: `AA <len> 00 00 04 02 <seq> <body...>` where
  `0xAA` is a sync byte, `<len>` counts bytes after the aa/len pair, byte index 6 is a
  sequence counter; body carried connected-host name(s) + an embedded little-endian
  6-byte MAC + a second device name ⇒ multipoint/connected-device reporting.
- **Channel 17 "RFCOMM COM"** framing: concatenated `03 <op> 00 <len> <payload[len]>`
  frames; observed op `0x03` len 3 payload `64 64 3c` ⇒ battery L=100 R=100 case=60
  (independently corroborated by bluetoothctl Battery 100%).

These are the frame shapes an ANC command would most plausibly reuse — but **nothing
about ANC has been observed in either**. Writing an ANC opcode now would violate rule 1.

---

## 3. The capture that would reveal the ANC opcode

Goal: observe the exact bytes that change on the vendor channel when ANC mode is toggled
in the stock app, giving us a `VERIFIED` opcode and its channel.

### 3.1 Method (for the MAIN THREAD / live device — this stream does NOT run it)
This stream does not touch the device (rule: do not touch the live device). The procedure
below is the plan for whoever holds the single Bluetooth connection:

1. With the buds connected and the stock OnePlus/HeyMelody-style app on the phone, start
   an HCI snoop capture (phone-side btsnoop log once ADB is available, **or** a
   workstation-side RFCOMM capture if the buds are connected to the workstation) covering
   vendor RFCOMM channels **15 and 17** (and, to be safe, ch 29 "WATCH").
2. Establish a **quiet baseline**: both channels push periodic telemetry/state unprompted,
   so record ~30 s of idle traffic first to learn the background frames.
3. **Toggle exactly one thing at a time**, with timestamps logged against the capture:
   - Off → ANC, wait, ANC → Transparency, wait, Transparency → Off, repeat each toggle
     several times. Only change ANC mode; change nothing else (no EQ, no volume).
4. Diff the traffic around each timestamped toggle against the idle baseline. The ANC
   command is the frame (new op / new body byte) that appears **only** at the toggle and
   whose payload value **tracks the mode** (e.g. one byte taking three distinct values
   for Off / ANC / Transparency). Repetition across toggles separates the real opcode
   from coincidental telemetry.
5. Confirm **direction**: is the mode-changing frame **phone → bud** (a command we could
   replay) or **bud → phone** (a state notification)? This is one of the task's
   explicitly-unknown items and must be read off the capture, not assumed.
6. Only once the frame is reproduced across ≥3 toggles, with a payload that maps cleanly
   to the three modes, does it become an entry — and it goes in `protocol/registry.yaml`
   with its capture path, **not** invented here.

### 3.2 Controls and discipline
- Keep EQ, volume, gesture, and multipoint changes out of the capture window — those
  would add confounding frames on the same channels.
- Record firmware version, phone build, and conditions in `EXPERIMENT_LOG.md`.
- A single observation is not enough; the mode→byte mapping must be stable across
  repetitions and ideally across a connect/disconnect cycle.
- Cross-model Enco/OnePlus ANC opcodes (if found online) are `THEORETICAL (cross-model)`
  hypotheses to *guide the diff*, never a substitute for the Buds-4 capture (rule 4).

### 3.3 Same method reveals EQ and the WATCH channel
The identical "baseline, toggle one thing, diff, repeat" method applies to EQ
(toggle presets), to confirming whether EQ is on-bud vs phone-side (if toggling EQ in the
app produces vendor-channel frames, EQ is on-bud), and to probing the ch 29 "WATCH"
service (silent when idle — needs a trigger to be found). Each is a separate capture with
one variable.

---

## 4. Open items / TODO (do not invent)
- ANC opcode and its channel (15 vs 17): **UNKNOWN** — needs the §3 capture.
- Command vs notification direction of ch 15 and ch 17: **UNKNOWN** (task-stated).
- Checksum/trailer on either frame format: **UNKNOWN**.
- Whether EQ is on-bud or phone-side: **UNKNOWN** — resolvable by the §3.3 method.
- Full ANC mode list and any adaptive/auto mode: **UNKNOWN** — read from device.
- "WATCH" channel (ch 29) purpose: **UNKNOWN** — silent when idle.

---

## Sources
- Vendor-channel framing, battery decode, SDP channel map: project GROUND TRUTH and
  `captures/public/sdp/buds4_sdp_uuids_2026-12-07.txt` (VERIFIED, device-read).
- ANC-is-a-listening-feature / fit affects mic (generic, marketing-influenced) —
  https://www.soundcore.com/blogs/earbuds/anc-vs-mic-noise-cancellation-phone-calls
  (treat as THEORETICAL/generic; cross-model, never Buds-4 confirmation per CLAUDE.md rule 4).
