#!/usr/bin/env bash
# BudsLab phone-side reconnaissance. Read-only: no settings are changed,
# no app data cleared, nothing installed. Safe to run repeatedly.
#
# Usage: ./scripts/phone_probe.sh [output_dir]
# Output defaults to research/phone/<date>/ and is NOT auto-committed --
# it can contain paired-device MACs and account identifiers. Review first.

set -uo pipefail
OUT="${1:-research/phone/$(date +%F_%H%M%S)}"
mkdir -p "$OUT"

say() { printf '\n\033[1;36m== %s\033[0m\n' "$*"; }
cap() {  # cap <name> <command...>
  local name="$1"; shift
  if out=$("$@" 2>&1); then
    printf '%s\n' "$out" > "$OUT/$name.txt"
    printf '  [ok]   %-34s %s lines\n' "$name" "$(printf '%s\n' "$out" | wc -l)"
  else
    printf '%s\n' "$out" > "$OUT/$name.FAILED.txt"
    printf '  [FAIL] %-34s (see %s.FAILED.txt)\n' "$name" "$name"
  fi
}

say "ADB connectivity"
if ! adb get-state >/dev/null 2>&1; then
  cat <<'MSG'
  No device in ADB.

  On the phone:
    1. Settings > About device > tap "Build number" 7 times (enables Developer options)
    2. Settings > System > Developer options > USB debugging  -> ON
    3. Replug USB, and set the USB mode to "File transfer / MTP"
       (charge-only can suppress the ADB interface)
    4. Accept the "Allow USB debugging?" prompt on the phone, tick "Always allow"

  Verify with:  lsusb -v -d 22d9:2764 | grep -A2 bInterfaceClass
  You want to see a second interface with class 255 (vendor specific).
MSG
  exit 1
fi
adb devices -l | tee "$OUT/adb_devices.txt"

say "Device identity"
cap getprop_all            adb shell getprop
for p in ro.product.model ro.product.name ro.product.device ro.product.manufacturer \
         ro.build.version.release ro.build.version.sdk ro.build.version.security_patch \
         ro.build.fingerprint ro.build.display.id ro.soc.model ro.soc.manufacturer \
         ro.board.platform ro.oxygen.version ro.build.version.ota; do
  printf '%-42s %s\n' "$p" "$(adb shell getprop $p 2>/dev/null)" >> "$OUT/identity.txt"
done
cat "$OUT/identity.txt"

say "Companion / earbud-related packages"
# Cast a wide net, then we read it by hand. Vendor naming varies across OxygenOS builds.
adb shell pm list packages 2>/dev/null | sed 's/^package://' | sort > "$OUT/packages_all.txt"
adb shell pm list packages -3 2>/dev/null | sed 's/^package://' | sort > "$OUT/packages_3rdparty.txt"
grep -iE 'melody|headset|tws|pods|earphone|buds|audio|bluetooth|heytap|oplus|oneplus|amled|wireless' \
  "$OUT/packages_all.txt" | tee "$OUT/packages_candidates.txt"
printf '\n  total packages: %s (3rd-party: %s)\n' \
  "$(wc -l < "$OUT/packages_all.txt")" "$(wc -l < "$OUT/packages_3rdparty.txt")"

say "Versions + permissions of candidate packages"
: > "$OUT/candidate_details.txt"
while read -r pkg; do
  [ -z "$pkg" ] && continue
  {
    echo "################ $pkg"
    adb shell dumpsys package "$pkg" 2>/dev/null | sed -n '1,/^$/p'
    echo "--- versionName/Code ---"
    adb shell dumpsys package "$pkg" 2>/dev/null | grep -E 'versionName|versionCode|firstInstallTime|lastUpdateTime|apkSigningVersion' | head
    echo "--- BLUETOOTH/AUDIO perms ---"
    adb shell dumpsys package "$pkg" 2>/dev/null | grep -iE 'BLUETOOTH|RECORD_AUDIO|LOCATION|granted=true' | head -40
    echo "--- apk path ---"
    adb shell pm path "$pkg" 2>/dev/null
    echo
  } >> "$OUT/candidate_details.txt"
done < "$OUT/packages_candidates.txt"
echo "  wrote candidate_details.txt ($(wc -l < "$OUT/candidate_details.txt") lines)"

say "Bluetooth state"
cap dumpsys_bluetooth_manager  adb shell dumpsys bluetooth_manager
cap dumpsys_bluetooth          adb shell dumpsys bluetooth
echo "  --- A2DP codec config (the key fields) ---"
adb shell dumpsys bluetooth_manager 2>/dev/null \
  | grep -iE -A4 'codec|sample.?rate|bits.?per|channel.?mode|ldac|aptx|lhdc|SBC|AAC|mSBC|swb|current.?config' \
  | head -60 | tee "$OUT/a2dp_codec_grep.txt"

say "Audio state"
cap dumpsys_audio              adb shell dumpsys audio
cap dumpsys_audioflinger       adb shell dumpsys media.audio_flinger
cap dumpsys_audiopolicy        adb shell dumpsys media.audio_policy
echo "  --- HFP / SCO / mic hints ---"
adb shell dumpsys audio 2>/dev/null \
  | grep -iE 'mode:|sco|bluetooth_sco|hfp|voice_comm|input device|AUDIO_SOURCE|mic' \
  | head -40 | tee "$OUT/hfp_grep.txt"

say "Feature flags"
cap pm_features                adb shell pm list features
adb shell pm list features 2>/dev/null | grep -iE 'bluetooth|le|audio' | tee "$OUT/features_bt.txt"

say "Developer settings relevant to us (read-only)"
for k in bluetooth_select_a2dp_codec bluetooth_a2dp_sink_enabled bluetooth_hci_log \
         btsnoop_log_mode bluetooth_disable_absolute_volume; do
  printf '%-40s global=%s  secure=%s\n' "$k" \
    "$(adb shell settings get global $k 2>/dev/null)" \
    "$(adb shell settings get secure $k 2>/dev/null)"
done | tee "$OUT/settings_bt.txt"

say "Done"
echo "  Output: $OUT"
echo "  Review before committing -- may contain paired MACs and account identifiers."
