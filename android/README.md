# BudsLab — Android app

An independent companion app for the **OnePlus Buds 4**. It shows only data
backed by a **verified** device interface and renders every unverified feature as
an explicit "not yet supported" card — never a fake control (see the project
`CLAUDE.md`, rule 5).

> Status: **scaffold**. Structure and compiling-quality code. The only live data
> paths are the two verified inbound RFCOMM framings (battery/MAC telemetry and
> the multipoint descriptor). There is **no write/command path** because the
> host→device protocol (opcodes, framing, checksums) is not yet verified.

## What it reads (and why that is all)

Verified on the physical device on 2026-12-07 (`tools/sdp_browse.py`,
`tools/enco_decode.py`, cross-checked with `bluetoothctl`):

| Source | Transport | Decoded |
| --- | --- | --- |
| `enco link`, UUID `0000079a-…a5a5` | Classic RFCOMM ch 15 | Connected-device / multipoint state (`AA <len> 00 00 04 02 <seq> …`) |
| `RFCOMM COM`, UUID `df21fe2c-…927c` | Classic RFCOMM ch 17 | Battery L/R/case (op `0x03`), own MAC (op `0x02`) |

Control is **Bluetooth Classic RFCOMM/SPP**, not BLE GATT. A GATT/ATT endpoint
exists (L2CAP PSM 31) but is not the vendor control path.

The channel-15 *envelope* is verified; the host/device **name and MAC offsets
inside its body are not**, so names are shown as best-effort ASCII candidates and
the embedded MAC is not claimed. ANC, EQ, gestures, codec, spatial audio and
firmware all have no verified protocol yet and appear as disabled cards.

## Module map

```
android/
├─ settings.gradle.kts         Gradle (Kotlin DSL) multi-module build
├─ gradle/libs.versions.toml   Version catalog (single source of versions)
├─ bluetooth-protocol/         Pure Kotlin/JVM. Inbound frame parser — the Kotlin
│                              mirror of tools/enco_decode.py. Unit-tested. No
│                              Android deps. (package com.budslab.protocol)
├─ device-state/               Pure Kotlin/JVM. State models + DeviceStateHolder
│                              (StateFlow of connection/battery/hosts/log).
│                              (package com.budslab.state)
├─ device-connection/          Android library. RFCOMM/SPP transport via
│                              BluetoothSocket.createRfcommSocketToServiceRecord
│                              using the verified UUIDs, plus BudsRepository that
│                              connects, reads, decodes and exposes Flows.
│                              (package com.budslab.connection)
└─ app/                        Android application. Jetpack Compose + Material 3,
                               dynamic colour, dark/light. ViewModel + two
                               screens: verified Dashboard and the always-truthful
                               Protocol Inspector. (package com.budslab.app)
```

Dependency direction: `app → device-connection → {device-state → bluetooth-protocol}`.
`bluetooth-protocol` depends on nothing Android, so the protocol logic is testable
on the JVM (`./gradlew :bluetooth-protocol:test`).

## Build prerequisites

**This workstation currently has no Android SDK or Gradle installed, so the
project is not expected to build here yet.** It is written to compile once the
toolchain is present. To build elsewhere:

- JDK 17
- Android SDK with platform **android-35** (compileSdk/targetSdk 35; minSdk 26)
- Android Studio Ladybug+ (or the command line)
- Point the SDK location via `ANDROID_HOME`, or create `android/local.properties`:
  `sdk.dir=/path/to/Android/Sdk` (git-ignored)

The Gradle **wrapper jar is not committed** (binary). Generate the wrapper once
with a local Gradle 8.11.1:

```
cd android
gradle wrapper --gradle-version 8.11.1
```

Then:

```
./gradlew :bluetooth-protocol:test   # runs the parser unit tests (no device, no SDK emulator)
./gradlew :app:assembleDebug         # builds the app (needs android-35)
```

## Runtime permissions

The app declares `BLUETOOTH_CONNECT` and `BLUETOOTH_SCAN` (`neverForLocation`),
plus legacy `BLUETOOTH`/`BLUETOOTH_ADMIN` for API ≤ 30. On API 31+ the UI requests
`BLUETOOTH_CONNECT` at runtime and only then opens the RFCOMM socket.

## Device safety

The app is **read-only** against the buds. It does not send commands, does not
touch firmware, and opens only the two verified inbound channels. The write
protocol will not be added until it is captured and verified.
