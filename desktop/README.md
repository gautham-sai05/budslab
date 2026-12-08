# BudsLab Desktop

An open-source taskbar/tray companion app for the **OnePlus Buds 4** — an honest,
premium alternative to the stock HeyMelody app, for **Arch/Linux and Windows**.

It shows a live 3D render of the earbuds, connection state, per-bud battery, and
gives real control over the features whose device interface has been **verified on
the wire** — noise control (incl. the hidden intensity levels), EQ presets, and a
find-my locate tone — plus firmware/multipoint/ZenMode readouts.

![architecture](#architecture)

## What it is (and isn't)
- A **companion for hardware you own.** It controls *your* connected earbuds over
  their vendor Bluetooth channel.
- It transmits **only protocol-verified commands.** Unverified opcodes are shown in
  an "Experimental" section as explicitly unverified and **disabled** — the daemon
  refuses to send them (no fake controls; see the project's CLAUDE.md rule 5).
- It contains **no attack mode and no audio-capture functionality.** "Hi-res"
  streaming (LHDC 5.0) is negotiated by the OS Bluetooth stack, not by this app; the
  app surfaces the codec, it does not implement streaming.

## Quick start
### Arch / Linux
```bash
# needs: python 3, BlueZ; the buds reachable over Bluetooth Classic
./desktop/run.sh                       # or: python3 desktop/tray.py --mac <BUD_MAC>
# optional tray icon: pip install pystray Pillow
```
Then open http://127.0.0.1:8777 (the launcher opens it for you).

### Windows
```powershell
# pair the earbuds in Windows Bluetooth settings first
./desktop/run.ps1                      # or: python -I desktop\tray.py --mac <BUD_MAC>
```
> The Windows RFCOMM transport (`transport/windows.py`) is a **scaffold written to the
> Winsock AF_BTH API but not yet tested on a Windows host** — validate before relying on it.

## Use it from your phone
There are two options, because this is a Bluetooth-Classic (RFCOMM) protocol that a phone *browser*
cannot speak directly (Web Bluetooth is BLE-only):

1. **Phone browser → laptop daemon (works today).** Run the daemon bound to your LAN and open the UI
   on the phone. The phone then controls the buds *through the laptop's* Bluetooth connection:
   ```bash
   ./desktop/run.sh            # then, for LAN access:
   python3 desktop/tray.py --host 0.0.0.0        # or: budslabd.py --host 0.0.0.0
   # on the phone (same Wi-Fi): http://<laptop-LAN-IP>:8777     e.g. http://10.16.235.191:8777
   ```
   > Security: `--host 0.0.0.0` exposes the control API to everyone on the network. Use only on a
   > trusted LAN, and stop the daemon when done.

2. **Native Android app (needs a build machine).** The repo's `../android/` Kotlin/Compose app is the
   proper on-phone client (uses the *phone's own* Bluetooth). It can't be built in this environment
   (no JDK/Gradle), but on a machine with Android Studio / the Android SDK:
   ```bash
   cd android && ./gradlew assembleDebug        # (add the Gradle wrapper if missing: `gradle wrapper`)
   adb install -r app/build/outputs/apk/debug/app-debug.apk
   ```
   See `../docs/ENGINEERING_BACKLOG.md` for wiring the verified controls into it.

## Architecture
```
 web/ (3D UI, three.js)  ──HTTP/JSON──►  budslabd.py (daemon)  ──RFCOMM ch15──►  OnePlus Buds 4
   index.html / css / js                  • holds one connection                 (OPPO "enco link")
   stylised earbuds render                • polls verified state
   verified controls + gated exp.         • emits verified commands only
                                          • serves the UI on 127.0.0.1
 tray.py  → launches the daemon + opens the UI (+ optional system-tray icon)
 transport/linux.py  (BlueZ, in budslabd) · transport/windows.py (AF_BTH scaffold)
```
The daemon reuses the project's protocol library (`../protocol/codec.py`) and command
registry (`../protocol/registry.yaml`) as the single source of truth for framing and
which opcodes are verified.

## Verified controls (live)
Battery (per-bud), firmware/version, ANC mode + **intensity** (Low/Moderate/High/Auto),
EQ preset, find-my tone, ZenMode/multipoint/fit readouts, live wear/noise/fit events.
See `../docs/IMPLEMENTATION_PLAN.md` for the full tier list and build order.

## Status / limits
- Linux core is functional and tested against a live unit; the buds' Bluetooth-Classic
  page-accept is intermittent, so the daemon retries and holds the connection once up.
- Windows transport untested (scaffold). 3D model is an original stylised earbud, not a
  product-design clone. EQ preset *names* are provisional (indices are device-native).

## License
Open source under the repository's [LICENSE](../LICENSE).
