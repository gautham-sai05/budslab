# COMMAND_PAYLOADS — OnePlus Buds 4 enco-link payload structures

Payload layouts for the enco-link command set, recovered by static analysis of the decompiled
Melody SDK (EXP-0012/0013) and cross-checked against Gadgetbridge's independent AGPLv3 OPPO Enco
implementation. This complements [HIDDEN_FEATURES.md §0](HIDDEN_FEATURES.md) (the opcode map) and
`protocol/registry.yaml` (the machine-readable framing).

**Confidence discipline (CLAUDE.md):** every payload layout here is **IMPLEMENTABLE** at best —
recovered from the device's *own app code*, but NOT yet observed on the wire to *this* Buds-4 unit.
The only VERIFIED command remains ANC `0x0404` (EXP-0009/0010). Cross-model facts from Gadgetbridge
are **THEORETICAL (cross-model)** per rule 4 unless they coincide with a Melody-sourced fact, in
which case they *corroborate* the IMPLEMENTABLE label. Byte order marked UNKNOWN is exactly that —
not guessed. File:line citations are into the private decompiled tree (not committed).

---

## 0. Universal payload envelope (high-value)

Most enco-link payloads are themselves a short TLV, built by a single sender `b.a(address, cmd,
payload)`:

```
GET request :  [0x01, 0x01]                 # tag=0x01, len=1, no value
SET request :  [0x01, 0x01, <value byte(s)>]  # tag, len, value
```

Evidence: `protocol/commands/k.txt:1497-1500` builds `{1,1}` for cmd `0x010C` and dispatches via
`b.a(addr, 268, …)`. This **generalises the VERIFIED ANC `[0x01,0x01,mode]`** to the command set.
Confidence: IMPLEMENTABLE. Caveat: some commands carry a longer/structured value (EQ, key-function,
noise-info below) rather than a single byte; the `[0x01,0x01,…]` form is the common case, not a law.

Gadgetbridge corroborates the *frame* exactly (`OppoHeadphonesSupport.encodeCommand`): `0xAA` +
LEB128 len + two bytes (ctrl,rsvd) + cmd u16 LE + seq u8 + plen u16 LE + payload, **no checksum**;
and notes the ctrl byte is a device-family discriminator (**`0x00` on OPPO/OnePlus**, 4/8 on Realme).

---

## 1. ANC `0x0404` setCurrentNoiseReduction — REFINED (hidden level variant)

Source: `api/data/CurrentNoiseModeInfo.txt:85-92,116-160`. The value after `[0x01, type]` depends on
`type`:

| type | form | payload | meaning |
|---|---|---|---|
| 1 (and 5) | **bitmask** | `[0x01, 0x01, <bitmask u8>]` | modes are one-hot **bits**: off=bit0 `0x01`, anc=bit1 `0x02`, transparency=bit2 `0x04`, adaptive=bit3 `0x08` — our VERIFIED values are the bitmask. Multiple bits can be set at once; type 5 is a second bitmask namespace. |
| 2 | **level** | `[0x01, 0x02, <level u8>]` | a numeric **ANC intensity/level** — a capability *beyond* the 4 discrete modes. Level range UNKNOWN. |

`getCurrentNoiseReductionModeIndex()` returns the index of the first set bit (the "current mode"
readback from `0x010C`). Confidence: bitmask form VERIFIED (matches EXP-0010); **level form (type 2)
IMPLEMENTABLE, range UNKNOWN** — a top capture target. Gadgetbridge independently has an ANC *Level*
enum alongside its mode enum, corroborating that a level axis exists.

> Note the cross-source ANC value discrepancy (do not hardcode blind): the public blog RE (BLE path,
> different model) reports on=0x01/transparency=0x02/off=0x04; Gadgetbridge (Enco Air/Air2/Buds2) uses
> off=0x01/transparency=0x02/on=0x08. **Our Buds-4 VERIFIED values (off=0x01,anc=0x02,tr=0x04,
> adaptive=0x08) came from our own capture and take precedence for this device.**

## 2. Per-ear / switch noise reduction

`api/data/NoiseReductionInfo.txt:50-73`: payload `[action u8, type u8, <value big-endian, 1–4 bytes,
high-zero-trimmed>]` (used by setSwitchNoiseReductionInfo / left / right). Value big-endian, minimal
length. Confidence: IMPLEMENTABLE.

---

## 3. Equalizer — `0x0406` setEqMode (preset) and `0x0418` setEqInfo (custom)

**Per-EQ-entry wire format** (from the response parser `parseAllEqData`, `protocol/commands/d.txt:30-150`;
SET is the symmetric inverse, confirmed by `EqInfo.getSetCommandByteLength()`, `api/data/EqInfo.txt:85-106`):

```
off+0   u8    isSelected
off+1   s8    minValue        # signed dB floor
off+2   s8    maxValue        # signed dB ceil
off+3   u8    eqId
off+4   u8    nameLength
off+5   ..    name[nameLength]# UTF-8, omitted if len<=0
+next   u8    bandCount       # >=1
then bandCount × 3-byte band records (stride 3):
        u16   frequency(Hz)   # 2 bytes — ENDIANNESS UNKNOWN (c.D helper not in tree)
        s8    dbValue         # signed, within min..max
```

Fixed length = `5 + nameLength + 2*bandCount + bandCount` (`EqInfo.txt:4,85-106`). **setEqInfo 0x0418**
request = one or more such entries; whether a leading sub-op/TLV byte precedes them is UNKNOWN.
Confidence: IMPLEMENTABLE (layout + sizes); **frequency u16 endianness UNKNOWN** — one captured custom
band resolves it instantly.

**setEqMode 0x0406 (preset select):** `EqualizerModeInfo` carries one `equalizerModeType` int
(`api/data/EqualizerModeInfo.txt:5,13-23`); GET response parsed at **payload offset 1**
(`k.txt:617` → `new EqualizerModeInfo(1, buf)`), i.e. `payload[1] = modeType u8`. SET by symmetry
carries the mode-type byte (`[0x01,0x01,modeType]` plausible). **Preset enum (name→index) is NOT in
the SDK** — labels live in UI resources; do not invent, capture them. Response `0x8418` ack shape
UNKNOWN (likely a status byte like the ANC ack). Confidence: 0x0406 IMPLEMENTABLE (readback),
request framing THEORETICAL.

---

## 4. Touch / gesture control — key-function remap

**RESOLVED opcodes** (our gesture analysis AND Gadgetbridge agree exactly):

| op | dir | meaning |
|---|---|---|
| `0x0401` | host→device | **set key-functions (gesture remap)**, ack `0x8401` |
| `0x0108` | host→device GET | **get key-functions**, response `0x8108` |

**Item struct = 4 bytes** `[deviceType, button, buttonAction, function]` (`KeyFunctionInfo.txt:4-9`,
`convertToData()`/`copyIntoData()`). **SET 0x0401 payload** = `[count, item0(4B), item1(4B), …]`
(`HeadsetCoreService.txt:1067-1089`; opcode default `param_protocol=1025=0x0401`). **GET 0x0108
response** = `[status, count@1, count×4B items@2]` (`k.txt:444`, case `0x8108`). Confidence:
IMPLEMENTABLE (opcode independently corroborated by Gadgetbridge's `0x0401/0x0108/0x8108/0x8401`).

**Gesture-slot and action id enumerations are UNKNOWN** — `button`/`buttonAction`/`function` are raw
ints with no named constants in `btsdk` (resolved by UI/firmware). Capture one remap in the stock app
to enumerate them. (Do NOT mistake the `k.txt:~1592-1690` capability-bit indices 12/13/15/52/53 for
these — those are feature-presence bits, e.g. 13=camera-shutter, 53=long-press-volume.)

**Live touch-event notify** (device→host): `UserInteractionEventInfo.txt:4-10` — 5–6 bytes
`[deviceType, button, buttonAction, function, scene(, option)]`; reports the gesture the user
physically performed. Subscribing to this and tapping would enumerate the ids read-only.

**setTapLevelSettingValue `0x042D`** (`j.txt:30-31`, `TapLevelSettingInfo.txt:14-27`): notify payload
`[settingValue]` (1B); query-response `[settingValue, defaultValue]` (2B); SET writes one
tap-sensitivity byte. Value range UNKNOWN. Confidence: IMPLEMENTABLE.

> Pitfall logged: the app's **AIDL IPC case numbers are NOT the BT opcodes** (e.g. IPC case 1069 =
> setHostTriangleInfo, but BT opcode 0x042D = setTapLevelSettingValue). The real opcodes are the
> `cmd=0x…` dispatch-log values (EXP-0012), which is what this project uses.

---

## 5. Ear-scan / hearing-enhancement / personalized-ANC

Ordered flow (host↔device): read profile (`getHearingEnhancementData 0x0115`, `getEarScanData
0x011E`→`0x811E`) → guided test (`processHearingEnhancementDetection 0x040D`, `0x040E` data) →
measurement (`sendProcessEarScanData 0x0415`) → apply (`setPersonalizedNoiseReduction 0x0412`) → fit
calibration (`setHostTriangleInfo 0x0413`) → backup/restore (`0x0118`/`0x0411`).

Recovered layouts:
- **HearingDetectingInfo** 3-byte record `[deviceType, freqType, dbValue]` (`HearingDetectingInfo.txt:3-7,39-58`); a profile is a list of these. IMPLEMENTABLE.
- **Personalized-ANC result** 1 byte (`PersonalizedNoiseReductionResult.txt:4,21-23`); exist-flag 1 byte `==1` ⇒ stored profile present. IMPLEMENTABLE.
- **HearingEnhanceFreqPacket**: paginated per-ear sweep (`mTotalNum/mPacketId/mSamplingFrequency/mEnhanceType/mUid`, split L/R at `totalNum/2`); on-wire byte order UNKNOWN. 
- **Generic SET builder** `f.txt:684-695`: `[b0, b1, data…]` — same shape as ANC. Pattern-level only.

**`0x811E` GET reply — still EXPERIMENTAL/undecoded (correction).** The `parseEarScanResult` container
`[action u8][dataLen u16 LE][data][uid u32 BE]` (`d.txt:342-356`) was tested against our saved EXP-0011
176-byte `0x811E` payload and **does NOT fit** (dataLen would decode to 43011). So that container
belongs to a *different* path (the action-14 notify / `0x0415` result), not the `0x011E` GET reply.
The 176-byte block stays EXPERIMENTAL — bytes resemble floats but are NOT asserted. (Verified by
re-parsing `captures/raw/ear_scan_011e_2026-12-08.bin`, EXP-0013.)

---

## 6. Game / spatial / find / codec / bass / volume / fit (simple-value SETs)

These store as plain ints in `api/data/DeviceInfo.txt`, so each SET is the TLV `[0x01,0x01,<value>]`
(value bytes **THEORETICAL** until captured; envelope IMPLEMENTABLE):

| feature | op | value |
|---|---|---|
| setGameStatus | `0x0420` | `mGameMode` on/off (+ maybe mode id). GB implements game mode as a Misc-config sub-field under `0x0403` on older Enco — Buds 4 may use the dedicated `0x0420`; **worth a runtime check**. |
| setGameSoundTypeEnable | `0x0423` | enable flag |
| setSpatialAudioType / setHeadsetSpatialType | `0x041E` / `0x0422` | `mHeadsetSpatialType` id (`DeviceInfo:47,603`) |
| setVolumeValueInfo | `0x0427` | `mVolumeValueInfo` absolute volume (`DeviceInfo:90,788`) |
| setBassEngineValue | `0x041B` | within device-reported min..max (`BassEngineInfo.txt:4-6`); range model from code, bytes THEORETICAL |
| setFindMode | `0x0400` | locate-tone start/stop (not a persisted setting). GB corroborates `0x0400` find-device, ack `0x8400`. |
| setHighAudioCodecType | `0x041A` | 3-byte `[0x01,0x01,codecId]` (`b.txt:24-32`); **codec-id enum (LHDC/LDAC/AAC/SBC) UNKNOWN** |
| switchCompactnessDetectionStatus | `0x0405` | toggle fit/seal detection; result per-ear 2B `[deviceType, compactStatus]` (`CompactnessDetectionInfo.txt`) |
| setSwitchFeature | `0x0403` | generic per-feature toggle; confirmed for LE Audio (`HeadsetCoreService.txt:1523`); 0x010D bitmap per-bit meaning UNKNOWN |

---

## 7. Gadgetbridge cross-check (independent AGPLv3 source) — summary

`service/devices/oppo/commands/OppoCommand.java` (Codeberg). Confirms, byte-for-byte, our frame, the
vendor UUID `0000079a-d102-11e1-9b23-00025b00a5a5`, RFCOMM/BR-EDR transport, the `0x01xx GET /
0x04xx SET / 0x8xxx response` grouping, and **`ANC set = 0x0404`**.

GB opcodes **now confirmed as real Melody send sites** (EXP-0014, promoted cross-model→IMPLEMENTABLE):
firmware get `0x0105` (k.txt:100-101), battery get `0x0106` (k.txt:1456-1458), multipoint info
`0x0112`. EQ-preset **read-back** is `0x010F`→`0x810F` (builds `EqualizerModeInfo`), distinct from the
EQ-mode **SET** `0x0406`. Earbuds-status `0x0109` remains THEORETICAL (no confirmed Melody send site).
Full 65-opcode set: [HIDDEN_FEATURES.md §0](HIDDEN_FEATURES.md).

**Relabel adopted:** `0x02xx` is the **subscription** mechanism (`SUBSCRIPTION_SET 0x0205`,
`RET 0x0204`, ack `0x8205`) — not a generic "notify" group; unsolicited pushes arrive as `0x8xxx`
(request code OR'd with `0x8000`). **`0x03xx` OTA** is plausible but **uncorroborated** (GB implements
no OTA for these devices) — keep it unverified.

Sources: Gadgetbridge `OppoCommand.java` / `OppoHeadphonesSupport.java` / `OppoUuid.java`
(codeberg.org/Freeyourgadget/Gadgetbridge). See [HIDDEN_FEATURES.md](HIDDEN_FEATURES.md),
[SPATIAL_AUDIO_RESEARCH.md](SPATIAL_AUDIO_RESEARCH.md), [EXPERIMENT_LOG.md](EXPERIMENT_LOG.md) EXP-0012/0013.

---

## 8. Concrete enum values (EXP-0016 live capture + Gadgetbridge cross-check)

Gadgetbridge's AGPLv3 OPPO/Realme Enco source gives enum values our Melody decompile left as raw ints.
These are **cross-model candidates** (OPPO Enco / Realme) — our Buds 4 live readbacks confirm some and
differ on others; **capture before hardcoding SET values.** Gadgetbridge has NO OnePlus coordinator, and
Buds 4 use the vendor UUID (closer to the OPPO branch: big-endian MAC).

### ANC (`AncConfigType` / `AncConfigValue`) — level encoding CONFIRMED
- Sub-type byte: `MODE=0x01`, `TOUCH_CYCLE_MODES=0x02`, `DYNAMIC_LEVEL=0x04`.
- SET = `[subType, 0x01, value]`; GET(`0x010C`) = `[subType, 0x01]`.
- Mode bitmask (GB OPPO): `OFF=0x01, TRANSPARENCY=0x02, ON=0x08`. **(Conflicts with our EXP-0009 capture
  off=01/anc=02/tr=04/adaptive=08 — model difference; unresolved, capture to settle.)**
- **Level enum (the hidden "intensity" axis): `LOW=0x04, HIGH=0x08(==ON), NORMAL=0x10, DYNAMIC/auto=0x20`.**
  On level-capable units the MODE value byte is reinterpreted as a Level. **VERIFIED on Buds 4:** the live
  `0x810C` readback returned value `0x10 = NORMAL` (EXP-0016). This maps to the Buds-4 UI's "Low / Moderate /
  High + Auto". So ANC strength is a 4-value enum, not a continuous slider.

### Touch / gesture remap (`TouchConfig*`) — action enum RESOLVED
- SET item (5 bytes): `[0x01, side, type(u16 LE), function]`; our earlier `[deviceType,button,buttonAction,
  function]` = `[0x01 prefix][side][type-lo type-hi][function]` (button+buttonAction = the 16-bit type).
- Side: `LEFT=0x01, RIGHT=0x02, BOTH=0x04`.
- Gesture type (u16): single-tap `0x0101` (not exposed), double `0x0201`, triple `0x0301`, hold `0x0401`.
- Function id: `OFF=0x00, PLAY_PAUSE=0x01, VOICE_ASSISTANT=0x03 (OPPO) / 0x04 (Realme), PREVIOUS=0x05,
  NEXT=0x06, NOISE_CONTROL=0x08, VOLUME_UP=0x0B, VOLUME_DOWN=0x0C, GAME_MODE=0x11`.
- `TOUCH_CONFIG_REQ` (0x0108) payload = `{0x02,0x03,0x01}`. (These are candidate ids — confirm on Buds 4.)

### MiscConfig sub-types (older Enco path, `MISC_CONFIG 0x0403 SET / 0x010D REQ`)
`GAME_MODE=0x06, MULTIPOINT=0x11, HI_RES_CODEC=0x18, FIND_PHONE=0x26`. SET=`[typeCode, 01/00]`.
**Model difference:** our Buds-4 Melody SDK uses **dedicated** opcodes instead (`setGameStatus 0x0420`,
`operateMultiConnect 0x0429`, `setHighAudioCodecType 0x041A`) — Buds 4 (newer) likely uses the dedicated
opcodes; the MiscConfig sub-types are the older-Enco encoding. Try the dedicated opcode first, MiscConfig
as fallback.

### Subscription (`0x0205` payload `[count, type...]`) — live set VERIFIED
GB types: `BATTERY=0x01, EARBUDS_STATUS=0x02, ANC_SELECTOR=0x03, GAME_MODE=0x05, MULTIPOINT=0x06`.
Buds 4 live `0x8200` advertised `{01,02,03,04,08,0b,f1,f2,f3}` (EXP-0016) — overlaps on 01/02/03, and our
notify decode gave 04=fit, 0b=personalized-ANC; 0xf1/f2/f3 have no app handler.

### Earbuds status (`EARBUDS_STATUS_RET 0x8109`) & multipoint list (`0x8112`, VERIFIED structure)
- EarbudsStatusValue: `IN_CASE=0x00, OFF_EAR=0x01, READY=0x03`; Side `LEFT=0x01, RIGHT=0x02`. (Wear/in-ear
  is **read-only** via this + the subscription — there is no settable wear opcode. Note: Buds 4 wear
  detection is **optical/IR**, not IMU.)
- Multipoint RET per device: `mac(6), reserved(1), connected(==2), isSelf(==1), nameLen(1), name(UTF-8)` —
  matches our live `0x8112` decode exactly (EXP-0016). MultipointDeviceAction: `DISCONNECT=0x00, CONNECT=0x01,
  FORGET=0x02`.

### Battery / firmware (VERIFIED on Buds 4, EXP-0016)
- `BATTERY 0x0106` RET = `[status, count, {budId, percent}x]` (captured both buds 100%; case via ch17).
- `FIRMWARE 0x0105` RET = `[status, count, ASCII-CSV version components]`.
