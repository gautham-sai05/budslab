# Prior Art: OPPO Enco / OnePlus Buds control protocol

Scope: now that the Buds 4 is confirmed to speak OPPO's in-house Enco TWS protocol over
**Bluetooth Classic RFCOMM** (service "enco link", UUID `0000079a-d102-11e1-9b23-00025b00a5a5`,
RFCOMM channel 15 — see the VERIFIED block in the task), this note hunts for the specific
Enco/OPO protocol reverse-engineering work and reads the actual source where it exists.

Status key:
- **VERIFIED** = read from our physical Buds 4 (only the GROUND TRUTH facts in the task).
- **THEORETICAL-for-Buds4** = found in prior art for a *different* Enco/OnePlus model. Different
  firmware, possibly different silicon. Hypotheses only, never confirmation.
- Everything below that is not explicitly VERIFIED is THEORETICAL-for-Buds4.

---

## 0. Headline finding (the strong one)

**Gadgetbridge already implements our exact protocol, over our exact transport, to our exact UUID.**

`OppoHeadphonesIoThread.java` in Gadgetbridge:
- extends `BtClassicIoThread` → **Bluetooth Classic RFCOMM (SPP)**, not BLE GATT, and
- connects with `getUuidToConnect()` returning the literal string
  `"0000079a-d102-11e1-9b23-00025b00a5a5"`.

That is byte-for-byte the "enco link" UUID our Buds 4 exposes on RFCOMM channel 15.
Source (AGPLv3):
https://codeberg.org/Freeyourgadget/Gadgetbridge/src/branch/master/app/src/main/java/nodomain/freeyourgadget/gadgetbridge/service/devices/oppo/OppoHeadphonesIoThread.java
(raw via GitHub mirror: `raw.githubusercontent.com/Freeyourgadget/Gadgetbridge/master/app/src/main/java/nodomain/freeyourgadget/gadgetbridge/service/devices/oppo/OppoHeadphonesIoThread.java`)

And the frame Gadgetbridge builds (`OppoHeadphonesProtocol.encodeMessage`) matches the VERIFIED
channel-15 framing field-for-field — see §2. This is the single most reusable piece of prior art
for this project. It is still THEORETICAL-for-Buds4 only in the sense that its device coverage is
Enco Air / Air2 / Realme, not the Buds 4 (see §4) — but the transport, UUID and framing are a
confirmed match to our live capture, so the shared protocol family is not in doubt.

---

## 1. Ranked reusable projects

### 1. Gadgetbridge — Oppo headphones support  — STRONGEST, directly reusable
- Repo / license: https://codeberg.org/Freeyourgadget/Gadgetbridge , **GNU AGPLv3**
  (GitHub mirror: github.com/Freeyourgadget/Gadgetbridge).
- Device coverage: `OppoEncoAirCoordinator` matches device name `"OPPO Enco Air"`;
  `OppoEncoAir2Coordinator` matches `"OPPO Enco Air2"`. Decode path also special-cases Realme
  ("0 on oppo, 4 on realme", see §2). **No OnePlus and no Buds 4 coordinator exists** — so Buds 4
  is unsupported today but the protocol stack is present.
- Transport: **Bluetooth Classic RFCOMM / SPP** to UUID `0000079a-d102-11e1-9b23-00025b00a5a5`
  (verbatim match to ours). Confirmed by `extends BtClassicIoThread`.
- Framing (quoted from `OppoHeadphonesProtocol.encodeMessage`, LITTLE_ENDIAN buffer):
  ```
  buf.put(CMD_PREAMBLE);               // 0xAA
  buf.put((byte)(buf.limit() - 2));    // length = all bytes AFTER the aa/len pair
  buf.put((byte)0); buf.put((byte)0);  // two zero bytes ("0 on oppo, 4 on realme")
  buf.putShort(command.getCode());     // 16-bit command code, little-endian
  buf.put((byte) seqNum++);            // sequence counter, increments by 1
  buf.putShort((short) payload.length);// payload length, little-endian
  buf.put(payload);
  ```
- Files worth reading (all under `.../service/devices/oppo/`):
  `OppoHeadphonesProtocol.java` (framing + battery/firmware/touch parsers),
  `OppoHeadphonesIoThread.java` (RFCOMM + UUID + init sequence),
  `commands/OppoCommand.java` (command-code enum),
  `commands/TouchConfig{Side,Type,Value}.java` (gesture enums),
  and coordinators under `.../devices/oppo/`.
- Reusability: you can lift the opcode enum, the frame builder/parser and the init handshake
  almost verbatim as a *starting hypothesis*. Respect AGPLv3 if any code is reused.

### 2. `AasheeshLikePanner/cracked-oneplus-buds` — second source, different transport
- Repo: https://github.com/AasheeshLikePanner/cracked-oneplus-buds (README + `nordbuds.swift`).
  No license file observed → treat as all-rights-reserved; use as documentation, not copy source.
- Write-up: "Cracking OPOv1: Reverse Engineering the OnePlus Buds Protocol",
  https://aasheesh.vercel.app/blog/oneplus-buds
- Device coverage: **OnePlus Nord Buds 3 Pro** only.
- Transport: **BLE GATT** (CoreBluetooth / macOS). Uses the *same* vendor UUID as a GATT service
  rather than an RFCOMM SPP record:
  - service `0000079A-D102-11E1-9B23-00025B00A5A5`
  - write-without-response char `0100079A-D102-11E1-9B23-00025B00A5A5`
  - notify char `0200079A-D102-11E1-9B23-00025B00A5A5`
  - also subscribes a second telemetry service `FE2C123A-8366-4814-8EB0-01DE32100BEA`
    (README table writes it `FE2C1234-...`; the Swift code uses `FE2C123A-...`).
  - The author notes a classic-BT SPP record `00001107-D102-11E1-9B23-00025B00A5A5` exists but
    dismisses it as "not relevant" for his BLE work.
- Same 0xAA framing as Gadgetbridge (payloads below), **no checksum** ("There is no CRC. There is
  no checksum at all." — the length byte accounts for everything).
- Value: it is the only public source with **ANC and EQ** opcodes and a **Hello/Register handshake**
  (Gadgetbridge has neither). But the command numbering diverges from Enco — see the conflict in §3.

### 3. Gadgetbridge Realme headphones — sibling family, cross-check only
- https://gadgetbridge.org/gadgets/headphones/realme/ and the "0 on oppo, 4 on realme" branch in
  `OppoHeadphonesProtocol`. Same protocol family, useful only to understand the `zero` field.

### Not reusable
- **OpenFreebuds** (github.com/melianmiko/OpenFreebuds): Huawei/Honor FreeBuds only. No OPPO / Enco /
  OnePlus support. Irrelevant to this protocol. (Confirmed: its own description is a Huawei FreeBuds
  desktop controller.)
- **HeyMelody / "oplus melody"**: this is OPPO/OnePlus's own closed companion app (publisher
  Guangdong Heytap). It *is* the app that speaks this protocol, but there is no open protocol doc;
  the only public knowledge comes from captures/teardowns. Android Authority has done APK teardowns
  (feature strings, not wire protocol). Decompiling it is the vendor source of truth but is a
  separate, heavier effort and may raise legal issues (Gadgetbridge's own docs advise against it).

---

## 2. How the prior art maps onto our VERIFIED channel-15 capture

Our VERIFIED channel-15 frame: `AA 36 00 00 04 02 <seq> <body...>`

Overlay Gadgetbridge's field layout:
| bytes | field (Gadgetbridge) | our capture |
|---|---|---|
| `AA` | preamble `CMD_PREAMBLE` | `AA` ✓ |
| `36` | length = bytes after aa/len (0x36=54) | matches our 56-byte frame ✓ (VERIFIED) |
| `00 00` | the "zero" field (0 = oppo) | `00 00` ✓ |
| `04 02` | 16-bit command code, **little-endian** → `0x0204` | `04 02` ✓ |
| `<seq>` | sequence counter (`seqNum++`, +1) | our push went 0x01→0x02, i.e. +1 ✓ |
| next 2 | payload length (LE) | (in body) |
| rest | payload | host names + 6-byte MAC + 2nd name |

`0x0204` is exactly `OppoCommand.DEVICE_INFO` in Gadgetbridge. In Gadgetbridge's decoder, a
DEVICE_INFO response with `payload[0]==1` is battery and `payload[0]==2` is "status" (left as
`// TODO handle`). Our channel-15 push carried connected-host/multipoint data — i.e. a **status
(payload type 2) variant that Gadgetbridge does not yet decode**. So: the command *code* is a
VERIFIED structural match to a known command; the multipoint *content* is a Buds-4 extension beyond
current prior art. Treat the multipoint body layout as still-unknown (do not invent it).

Note the seq increment: **Gadgetbridge increments by 1** and **our device was observed +1**; the
aasheesh blog claims +2 on Nord Buds. Our data agrees with the Gadgetbridge convention.

**Channel 17 ("RFCOMM COM", `03 <op> 00 <len> <payload>`) does NOT match the 0xAA OPO framing.**
No prior-art source found uses that frame shape. It is a *separate, simpler* telemetry stream.
Hypothesis (THEORETICAL): it may be a lower-level/legacy OPPO telemetry or an SoC-vendor (BES)
standard push channel. No source to confirm — leave as unknown; a capture is needed. Notably,
Gadgetbridge pulls battery/firmware over the *0xAA channel* (its `initialize()` sends battery,
firmware and gesture queries on UUID 0000079a), whereas our Buds 4 also pushes battery on the
`03`-framed channel 17 — so on Buds 4 there appear to be two telemetry paths.

---

## 3. Opcode tables found (tagged by source model — all THEORETICAL-for-Buds4)

### Table A — Gadgetbridge `OppoCommand` enum  (source model: OPPO Enco Air / Air2, Realme; transport RFCOMM, same as ours)
Quoted verbatim from `commands/OppoCommand.java` (codes are 16-bit, stored LE on the wire):
```
BATTERY_REQ       0x0106      BATTERY_RET      0x8106
DEVICE_INFO       0x0204      (payload[0]=1 → battery, =2 → status)
FIRMWARE_GET      0x0105      FIRMWARE_RET     0x8105
TOUCH_CONFIG_REQ  0x0108      TOUCH_CONFIG_RET 0x8108
TOUCH_CONFIG_SET  0x0401      TOUCH_CONFIG_ACK 0x8401
FIND_DEVICE_REQ   0x0400      FIND_DEVICE_ACK  0x8400
```
Observations: request codes have high byte 0x00/0x04; responses set the top bit of the *second*
byte (0x81.. / 0x84..). **No ANC and no EQ command exist in Gadgetbridge's enum** — those models
(Enco Air) have no ANC, so the codes are simply absent, not hidden.

Gesture (touch) config sub-enums, verbatim:
```
TouchConfigSide : LEFT 0x01, RIGHT 0x02, BOTH 0x04
TouchConfigType : UNK_1 0x0101, TAP_2 0x0201, TAP_3 0x0301, HOLD 0x0401   (16-bit, LE on wire)
TouchConfigValue: OFF 0x00, PLAY_PAUSE 0x01, VOICE_ASSISTANT 0x03 (oppo),
                  VOICE_ASSISTANT_REALME 0x04, PREVIOUS 0x05, NEXT 0x06,
                  VOLUME_UP 0x0B, VOLUME_DOWN 0x0C, GAME_MODE 0x11
```
A TOUCH_CONFIG_SET payload is `01 <side> <type:2 LE> <value>` (from `encodeSendConfiguration`).

Battery payload parse (from `parseBattery`): `payload = [status, numBatteries, (idx, level)...]` where
`level = b & 0x7f` and bit 0x80 = charging; `idx-1` ∈ {0,1,2} = {left? , right?, case?}. This is
consistent with our VERIFIED channel-17 reading `64 64 3c` = 100/100/60, though note that reading
came from the *03-framed* channel, not this 0xAA parser — so the mapping is suggestive, not proven.

### Table B — aasheesh / `nordbuds.swift` (source model: OnePlus Nord Buds 3 Pro; transport BLE GATT)
Verbatim packets from the Swift source / blog (CAT = byte[4], SUB = byte[5]; i.e. the two bytes of
the LE command code):
```
HELLO       : AA 07 00 00 00 01 23 00 00 12
REGISTER    : AA 0C 00 00 00 85 41 05 00 00 B5 50 A0 69   (token B5 50 A0 69)
ANC QUERY   : AA 09 00 00 04 82 44 02 00 00 F2
ANC SET     : AA 0A 00 00 04 04 <seq> 03 00 01 01 <mode>  (mode 01=ANC on, 02=transparency, 04=off)
BATTERY QRY : AA 07 00 00 06 01 25 00 00
DEVICE INFO : AA 07 00 00 03 01 28 00 00
EQ QUERY    : AA 07 00 00 05 01 2B 00 00
```
RX dispatch in the Swift code keys on (byte4,byte5): battery resp `06 81`, device-info resp `03 81`,
EQ resp `05 02`.

**CRITICAL CONFLICT — command codes are model-specific, do NOT assume they carry to Buds 4:**
- Code `0x0105` (bytes `05 01`) = **FIRMWARE_GET** on Enco (Gadgetbridge) but **EQ QUERY** on Nord
  Buds (Swift).
- "Device info" is `0x0204` on Enco (our VERIFIED code) but `0x0103` (bytes `03 01`) on Nord Buds.
- ANC (`0x0404`/`0x8204`) and the Hello/Register handshake exist only in the Nord Buds BLE source.

So the **framing is shared** across the whole Enco/OPO family (0xAA + len + 00/00 + LE code + seq +
LE len + payload, no checksum), but the **opcode numbering is per-model/per-firmware**. For Buds 4,
only `0x0204 = device-info/status` is VERIFIED. Every other code above is a hypothesis to probe.

---

## 4. SoC family — strongest available evidence (THEORETICAL)

No teardown, FCC filing or internal photo for the OnePlus Buds 4 was found; chipset is unconfirmed.
Best circumstantial evidence points to **Bestechnic (BES)** for the Enco line:
- OPPO Enco Air2 teardown (2022): **BES2500-series** Bluetooth audio SoC reported.
- OPPO Enco X3: reported **BES2700** chipset.
- BES2500-series parts are reported across Xiaomi/Samsung/OPPO/Honor earbuds (Bluetooth 5.2 era).
- The only Airoha reference found in OPPO/OnePlus context was unrelated (a Fairphone AB1562 teardown).

Buds 4 official specs (oneplus.com): Bluetooth 5.4, LHDC 5.0, dual-driver (11 mm + 6 mm) with two
DACs. BT 5.4 + LHDC implies a newer BES generation (BES2600/2700-class) **if** the Enco→BES lineage
holds, but this is an inference, not a datasheet fact.

> TODO (capture/filing needed): pull the Buds 4 FCC grant (search fccid.io / fcc.gov for the Buds 4
> model number) for internal photos / block diagram to identify the SoC. Our Class of Device is
> 0x00240404 (audio/headset) — no chip info there.

If it is BES, the 0xAA TLV very likely originates from OPPO's app-layer "melody" protocol riding on
top of a BES SPP/BLE link, not from a BES ROM primitive — so BES SDK docs would not directly give
the opcodes.

---

## 5. "What to try first" — candidate probes for the MAIN THREAD (hypotheses, not facts)

These are **hypotheses only**, derived from Gadgetbridge's Enco implementation, to be sent by the
main thread over **RFCOMM channel 15 (UUID 0000079a)** — the channel where our VERIFIED 0x0204
frame already lives, and the channel Gadgetbridge uses for all of these. **I did not touch the
device; these bytes are untested on Buds 4.** `<seq>` = your running counter (+1 each frame).
Byte strings computed from Gadgetbridge's `encodeMessage` (length = total−2; code LE; payload-len LE):

```
Firmware version query (Enco FIRMWARE_GET 0x0105):
    AA 07 00 00 05 01 <seq> 00 00
    → expect reply code 0x8105 (bytes 05 81); payload is CSV-ish version string (see parser).

Battery query (Enco BATTERY_REQ 0x0106):
    AA 07 00 00 06 01 <seq> 00 00
    → expect 0x8106 (06 81); payload [status,numBat,(idx,level&0x7f|charge)...].
    Cross-check against the channel-17 03-framed battery (64 64 3c) we already VERIFIED.

Gesture/touch config query (Enco TOUCH_CONFIG_REQ 0x0108, payload 02 03 01):
    AA 0A 00 00 08 01 <seq> 03 00 02 03 01
    → expect 0x8108 (08 81); payload 4-byte records (side, type:2, value) per Table A.

Find-device / ring (Enco FIND_DEVICE_REQ 0x0400, start=01):
    AA 08 00 00 00 04 <seq> 01 00 01     (stop = trailing 00)
    → expect ack 0x8400 (00 84). Good low-risk liveness probe.
```

Lower-confidence probes (from the Nord Buds BLE source; numbering may differ on Buds 4 — expect
these to be wrong or no-ops, and watch for whether Buds 4 needs a Hello/Register first):
```
ANC query (Nord Buds): AA 09 00 00 04 82 <seq> 02 00 00 F2    (trailing F2 meaning unknown)
ANC set   (Nord Buds): AA 0A 00 00 04 04 <seq> 03 00 01 01 <01=on|02=transp|04=off>
EQ query  (Nord Buds): AA 07 00 00 05 01 <seq> 00 00   ← WARNING: 0x0105 = firmware on Enco!
Hello     (Nord Buds): AA 07 00 00 00 01 <seq?> 00 00 12   then Register with a token.
```

Priority order for the main thread to confirm the Buds 4 opcode map safely:
1. **Firmware query 0x0105** and **battery query 0x0106** — read-only, named in Gadgetbridge's own
   `initialize()` for Enco, lowest risk, and give immediate validation that the request direction
   and our seq handling are right.
2. **Touch config query 0x0108** — read-only, reveals the gesture table.
3. **Find-device 0x0400** — safe actuator to confirm write/ack round-trip.
4. Only after request/response direction is nailed down: attempt ANC/EQ codes, treating the Nord
   Buds numbers as guesses and logging every unknown reply code rather than assuming meaning.

Open questions still requiring captures (do NOT invent answers): request-vs-response direction on
channels 15/17; whether Buds 4 requires the Hello/Register handshake before accepting commands;
the channel-17 `03`-frame opcode set; the WATCH channel (UUID 99999999-…, channel 29) purpose; the
multipoint/status payload layout of the 0x0204 push; ANC/EQ codes; whether ANC/EQ DSP is on-bud or
phone-side; HFP codec.

---

## 6. Sources
- Gadgetbridge (AGPLv3), Oppo service + devices packages:
  https://codeberg.org/Freeyourgadget/Gadgetbridge  (files under
  `app/src/main/java/nodomain/freeyourgadget/gadgetbridge/{service/devices,devices}/oppo/`;
  read via `raw.githubusercontent.com/Freeyourgadget/Gadgetbridge/master/...`)
- Gadgetbridge Oppo device support: https://gadgetbridge.org/gadgets/headphones/oppo/
- Gadgetbridge Realme device support: https://gadgetbridge.org/gadgets/headphones/realme/
- aasheesh, "Cracking OPOv1": https://aasheesh.vercel.app/blog/oneplus-buds
- aasheesh repo: https://github.com/AasheeshLikePanner/cracked-oneplus-buds (`nordbuds.swift`, README)
- OpenFreebuds (Huawei-only, not reusable): https://github.com/melianmiko/OpenFreebuds
- HeyMelody background: https://www.gsmarena.com/heymelody_app_lets_you_update_the_firmware_on_your_oneplus_and_oppo_tws_headset-news-46026.php ;
  https://www.androidauthority.com/oneplus-audio-products-leak-apk-teardown-3542117
- SoC circumstantial evidence (BES): Enco Air2 teardown (BES2500-series) and Enco X3 (BES2700),
  via search results on ifixit.com / techradar.com; OnePlus Buds 4 specs: oneplus.com/oneplus-buds-4
- OnePlus Buds 4 / FCC: no Buds 4 FCC filing or teardown found (only prior Nord Buds E505A filing).
