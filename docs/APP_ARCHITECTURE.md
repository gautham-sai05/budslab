# APP_ARCHITECTURE — com.oplus.melody (reverse-engineered)

End-to-end architecture of the stock OnePlus/OPPO Melody companion app, recovered by decompiling the
full first-party base APK (~2,115 classes, EXP-0014). Interface/architecture facts only — no proprietary
source is reproduced here, and the decompiled tree stays private (CLAUDE.md rule 7). Security specifics
live in the private `research/security/` tree, not here.

## 1. Two-process design
The app runs a **UI process** and a persistent **"alive" (model) process**; they communicate over a
ContentProvider IPC bridge, so the Bluetooth session and repositories survive the UI closing.

| Package | Role |
|---|---|
| `ui/` (~791 cls) | Compose/View screens + ViewModels (`ui/component/detail/*` per feature: anc, eq, automaticfirmwareupdate, firmwareversion, …). Observes LiveData; never talks to BT directly. |
| `model/repository/*` (17 domains: earphone, eq, firmware, hearingenhance, triangle, zenmode, multidevicesconnect, devicelist, account, diagnosis…) | Each domain has a **ClientImpl** (UI-process facade) and a **server-side impl** (runs in the alive process). |
| `model/net/` (obfuscated `a..z`,`A..E`) | OkHttp/Retrofit stack; `C`=request signer, `C$b`=per-host client+key, `g`=client builder. |
| `btsdk/` | The OPPO Enco protocol engine: `HeadsetCoreService`, `PollCommandManager`, `NotificationCommandManager`, `UpgradeManager`. |
| `alive/` | `MelodyAliveService` + `MelodyAlive{Repository,Preferences}Provider` — keeps the model process resident; the client↔server IPC channel. |
| `health/` (~317) | Spine/hearing health + its own cloud sync (`PrivacyCloudApi`, `SymmetricKeyRequester`). |
| `account/`, `track/`, `onespace/`, `diagnosis/`, `miniapp/`, `spy/` | Account SDK, OPLUS telemetry, cross-device, self-test, mini-app/WebView host, deeplink. |

## 2. End-to-end path: "set ANC" (UI → bud) and the return path
1. UI calls `EarphoneRepositoryClientImpl` (UI-process facade).
2. It marshals the call across process to the **server-side earphone repo** (obfuscated
   `model/repository/earphone/{C,D,E}`), via the alive-process `MelodyAliveRepositoryProvider`.
3. Server side invokes **`btsdk HeadsetCoreService`** → **`PollCommandManager`**, which builds the
   enco-link frame (`c.c(op,addr)` capability gate + `b.a(addr,op,payload)` sender) and writes it over
   RFCOMM ch15. For ANC that's `0x0404 [subType,0x01,value]`.
4. **Return path:** the bud's notify/response arrives at **`NotificationCommandManager`** (`btsdk
   .../commands/f.txt`), is decoded by event-type (battery 0x01, wear 0x02, noise 0x03, fit 0x04,
   personalized-ANC 0x0b, …), propagated server-repo → LiveData → ClientImpl observers → UI.
   (Note: GET `0x010C` returns a static field, so ANC LiveData reflects **last-SET**, not a live read.)

The project's own stack mirrors this: `protocol/registry.yaml` (source of truth) + `protocol/codec.py`
(encoder/decoder) ≈ `PollCommandManager`+framing; the Android app's `bluetooth-protocol` module ≈ the
btsdk bridge.

## 3. Epona IPC framework
`com.oplus.epona` is OPLUS's cross-process/-app call router (Request/Response/IRemoteTransfer/
ITransferCallback). `EponaProvider` (authority `com.oplus.melody.oplus.epona`) is the entry point;
registered "components" expose callable actions. The sensitive remote-transfer binder is handed out only
to callers holding `com.oplus.permission.safe.SECURITY` (guarded at manifest **and** in `call()`).

## 4. Networking & auth
OkHttp/Retrofit (`model/net/g` builds the client; **no CertificatePinner**). The API host is resolved at
runtime from a server **domain-config** (not a static literal). Every IoT request is signed in
`model/net/C`: headers `appid=earphone, sv, ts, nonce, sign=HmacSha1(data, key)` where the key is
**server-provisioned per host** (delivered with the domain-config, not embedded). Auth tier:
`/identity/v1/ticket/generate` → `authorization/v1/token/refresh`. Firmware endpoints
`v1/earphone/firmwareInfo|firmwareImage`, integrity = server SHA-256 + CRC32, **no in-app signature**
(the authenticity check is device-side in the GAIA design). Health uploads use `PrivacyCloudApi` with a
hybrid scheme (server public key wraps an **ephemeral per-request UUID** AES-GCM key).

## 5. Persistence
- **Room DB** (`model/db/`): tables `persnoal_dress`, `melody_equipment`, `hearing_enhancement`,
  `zenmode_resource_info`, `hey_translation_message`, `carousel_dress` — **unencrypted** (app-private).
- **SharedPreferences/DataStore**: `SyncSpHelper` caches the server public key; per-feature prefs via
  `MelodyAlivePreferencesProvider`.

## 6. Background / alive
`MelodyAliveService` + the alive providers keep the model process resident so the BT session, telemetry
subscription, and repositories persist across UI teardown; the UI re-attaches through the provider bridge.

## 7. Protocol surface (summary; full detail elsewhere)
Transport: OPPO Enco over **BT-Classic RFCOMM** ch15 (`enco link`, vendor UUID `0000079a-…`) + ch17
telemetry. Framing `AA <LEB128 len> <ctrl> <rsvd> | cmd16LE seq8 plen16LE payload`, no checksum. Command
groups: `0x01xx` GET / `0x02xx` subscription / `0x03xx` OTA (GAIA VM-Upgrade) / `0x04xx` SET / `0x8xxx`
response-or-notify; a `0x05xx` group also exists (notifies, meaning unknown). 65-opcode map in
[HIDDEN_FEATURES.md §0](HIDDEN_FEATURES.md); payloads/enums in [COMMAND_PAYLOADS.md](COMMAND_PAYLOADS.md).
The control channel has **no application-layer authentication** and is reachable **without bonding**
(see the private security track). Hardware context: no IMU, no LE Audio, SBC/AAC/LHDC 5.0; see
[FEATURE_OPPORTUNITIES.md §3](FEATURE_OPPORTUNITIES.md).
