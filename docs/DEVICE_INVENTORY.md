# DEVICE_INVENTORY

Environment as actually inspected on **2026-12-07**. Every line here came from a
command whose output is quoted or stored; nothing is assumed from the project brief.

## Research workstation

| Property | Value | How determined |
|---|---|---|
| Distro | EndeavourOS (Arch-based), BUILD_ID 2025.03.19 | `/etc/os-release` |
| Kernel | 6.18.35-1-lts | `uname` / env |
| Package managers | `pacman`, `yay` | `command -v` |
| Python | 3.14.5 | `python3 --version` |
| Hostname (BT alias) | `gautham-loq` | `bluetoothctl show` |
| BT controller | `C0:35:32:4E:C7:84`, Realtek USB `0bda:4853` | `bluetoothctl show`, `lsusb` |
| BT manufacturer id | `0x005d` (93) | `bluetoothctl show` |
| BT role | central | `bluetoothctl show` |
| `sudo` | **password required** — no package installs possible unattended | `sudo -n true` |
| `CAP_NET_RAW` | not held — `l2ping`, `btmgmt`, HCI raw sockets unavailable | `l2ping` → `Operation not permitted` |

### Tools present
`adb` 1.0.41 (android-tools 35.0.2), `git`, `python3` 3.14.5 + numpy 2.5.4 / scipy 1.18.1 /
matplotlib 3.11.2, `bleak` (pip-installed into the active venv), `wireshark`, `tshark`,
`radare2`, `ffmpeg`, `strings`, `xxd`, `bluetoothctl`, `btmon`, `l2ping` (unusable, no caps).

### Tools absent (block specific workstreams)
| Missing | Blocks | Install route |
|---|---|---|
| `java` (JDK), `jadx`, `apktool`, `aapt2` | APK static analysis (Agent 1) | `pacman -S jdk-openjdk`, AUR `jadx`, `apktool` |
| `binwalk`, `unblob`, `ghidra` | firmware analysis (Agent 3) | `pacman -S binwalk`, AUR `unblob`, `ghidra` |
| `sdptool`, `hcitool`, `rfcomm` | classic BT SDP/RFCOMM CLI | dropped from bluez-utils 5.86; AUR `bluez-deprecated-tools` |
| `gradle`, `kotlinc`, Android SDK | Android app build (Agent 6) | `pacman -S android-sdk*` / AUR, or Android Studio |
| `sox` | audio measurement convenience | `pacman -S sox` |
| `frida` | runtime app instrumentation | `pip install frida-tools` (also needs frida-server on phone, needs root) |

`sdptool` being gone is why this project ships its own
[`tools/sdp_browse.py`](../tools/sdp_browse.py) — an unprivileged SDP client speaking
SDP directly over L2CAP PSM 1. Validated by [`tests/test_sdp_decode.py`](../tests/test_sdp_decode.py) (6/6).

## Phone — OnePlus Nord 5

| Property | Value | How determined |
|---|---|---|
| Model | OnePlus Nord 5 | USB descriptor `iProduct` |
| USB VID:PID | `22d9:2764` | `lsusb` |
| USB vendor string | OPPO Electronics Corp. / `iManufacturer` = OnePlus | `lsusb -v` |
| Bluetooth MAC | `7C:F0:E5:EC:AB:B6` | paired record on workstation |
| Paired to workstation | yes, bonded | `bluetoothctl info` |
| Advertised profiles | Audio **Source** (A2DP SRC), Handsfree **Audio Gateway**, Phonebook Access Server | `bluetoothctl info` |
| Android version / build | **UNKNOWN** | requires ADB |
| ADB state | **NOT AVAILABLE** | see below |

### ADB is not available — and the brief was wrong about this
The brief stated ADB was already authorised. It is not. The phone is physically
attached and enumerating, but it exposes exactly **one** USB interface:

```
bNumInterfaces      1
bInterfaceClass     6 Imaging
bInterfaceSubClass  1 Still Image Capture
bInterfaceProtocol  1 Picture Transfer Protocol (PIMA 15470)
iInterface          5 MTP
```

An ADB-enabled Android device exposes an additional vendor-specific interface
(class 0xFF, subclass 0x42, protocol 0x01). There is no such interface, so
**USB debugging is switched off on the phone**, and `adb devices` is correctly empty.
There are also no Android udev rules installed on this workstation, which may become
a second, separate blocker once debugging is enabled.

## OnePlus Buds 4 — already paired to the workstation

This was the most valuable discovery of Phase 0: the buds are bonded to the **Linux box**,
not only to the phone. That means Bluetooth protocol research can proceed from the
workstation with full BlueZ visibility and no dependence on ADB or on root.

| Property | Value |
|---|---|
| Name | `OnePlus Buds 4` |
| Bluetooth MAC | `88:92:CC:EF:90:33` |
| Class of Device | `0x00240404` — Audio/Video major, Headset minor, services: Audio + Rendering |
| Paired / Bonded | yes / yes |
| Trusted | no |
| Legacy pairing | no (so Secure Simple Pairing) |
| Connected at inspection | no — buds were in the case |

Raw record: [`captures/public/sdp/buds4_sdp_uuids_2026-12-07.txt`](../captures/public/sdp/buds4_sdp_uuids_2026-12-07.txt)

### Advertised SDP service UUIDs (VERIFIED — read from the device's own bond record)

Standard profiles:

| UUID | Profile | Meaning for us |
|---|---|---|
| `0000110b` | Audio Sink | A2DP sink — music playback. |
| `0000110c` | A/V Remote Control **Target** | bud accepts AVRCP commands. |
| `0000110e` / `0000110f` | A/V Remote Control / Controller | bud can also *send* AVRCP (play/pause from taps). |
| `0000111e` | Handsfree (HF role) | **call audio path — the microphone investigation lives here.** |
| `00001203` | Generic Audio | — |
| `00001800` / `00001801` | GAP / GATT | a GATT database exists; it may be LE or BR/EDR-transported. |
| `00000001` | SDP | — |

**Absent and significant:** no Audio *Source*, no Hands-Free *Audio Gateway* (correct for a
headset), and **no A2DP sink entry advertising a vendor codec at SDP level** — codec support
is negotiated in AVDTP capabilities, not SDP, so this says nothing about LHDC either way.
Also **no LE Audio / ASHA / Auracast service UUIDs appear**, though BR/EDR SDP would not
necessarily list them.

### Three vendor-specific UUIDs — the attack surface

| UUID | Status |
|---|---|
| `0000079a-d102-11e1-9b23-00025b00a5a5` | **Primary vendor-channel candidate.** Note the UUID base `-d102-11e1-9b23-00025b00a5a5`: the trailing `00025b` is an IEEE OUI, so this is a vendor-derived 128-bit base with a 16-bit service id `0x079A` (1946) slotted in — the same construction pattern Bluetooth uses for its own base UUID. Which vendor owns this base is an open question being researched; **do not assume**. |
| `df21fe2c-2515-4fdb-8886-f12c4d67927c` | Second vendor service, fully random 128-bit (no structured base). Purpose unknown. |
| `99999999-9999-9999-9999-999999999999` | Third vendor service. A placeholder-looking UUID; strongly suggests an SDK default left in shipping firmware, which is itself a useful fingerprint of the chipset SDK. |

**Confidence: VERIFIED that these UUIDs are advertised. UNKNOWN what any of them do.**
No opcode, framing or command has been observed yet, and none will be written into
[`BLUETOOTH_PROTOCOL.md`](BLUETOOTH_PROTOCOL.md) until it comes from a capture.

### Immediate consequence for architecture
Three vendor services advertised over **Bluetooth Classic SDP** is strong evidence the
control channel is **RFCOMM/SPP, not BLE GATT**. SDP service records are a BR/EDR
construct. This makes the next experiment obvious and cheap: resolve each vendor UUID
to its RFCOMM server channel. That is exactly what `tools/sdp_browse.py` does, and it
only needs the buds out of their case.

## Other paired devices (context only, not research targets)
`OnePlus Nord Buds` (`8C:64:A2:2F:B8:9C`) is also bonded here — potentially useful as a
**contrast device** for distinguishing OnePlus-family protocol conventions from
Buds-4-specific behaviour. `OnePlus Nord CE 2`, `vivo Y28 5G` and assorted non-audio
devices are unrelated.
