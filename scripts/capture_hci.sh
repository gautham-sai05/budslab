#!/usr/bin/env bash
# Pull the phone's Bluetooth HCI snoop log WITHOUT root, via adb bugreport, and
# extract btsnoop_hci.log for Wireshark/tshark. OxygenOS keeps the live snoop at
# /data/misc/bluetooth/logs/ (root-only), but a bugreport bundles a copy.
#
# PREREQUISITE (one-time, in the phone UI): Developer options >
#   "Enable Bluetooth HCI snoop log" = Enabled (full filter). Then toggle
#   Bluetooth OFF and ON once so the snoop starts capturing payloads.
#
# Usage: ./scripts/capture_hci.sh [label]
set -uo pipefail
LABEL="${1:-capture}"
cd "$(dirname "$0")/.." || exit 1
mkdir -p captures/raw/hci
TS=$(date +%F_%H%M%S)
ZIP="captures/raw/hci/bugreport_${LABEL}_${TS}.zip"

echo "[.] taking bugreport (30-90s)..."
adb bugreport "$ZIP" || { echo "[!] bugreport failed"; exit 1; }

echo "[.] extracting btsnoop..."
OUT="captures/raw/hci/btsnoop_${LABEL}_${TS}.log"
if unzip -o -j "$ZIP" 'FS/data/misc/bluetooth/logs/btsnoop_hci.log' -d captures/raw/hci >/dev/null 2>&1; then
  mv captures/raw/hci/btsnoop_hci.log "$OUT"
elif unzip -l "$ZIP" | grep -oE 'FS/data/misc/bluetooth/logs/btsnoop_hci[^ ]*' | head -1 >/tmp/snoop_path; then
  P=$(cat /tmp/snoop_path); unzip -o -j "$ZIP" "$P" -d captures/raw/hci >/dev/null 2>&1 && mv captures/raw/hci/$(basename "$P") "$OUT"
else
  echo "[!] no btsnoop in bugreport. Is the Dev Options HCI snoop toggle ON + BT re-toggled?"
  echo "    zip contents matching 'snoop':"
  unzip -l "$ZIP" | grep -i snoop || echo "    (none)"
  exit 2
fi
echo "[+] $OUT"
echo "[.] Enco SPP (RFCOMM) frames (tshark):"
tshark -r "$OUT" -Y "btspp || btrfcomm.channel==15 || btrfcomm.channel==17" -x 2>/dev/null | head -60 \
  || echo "    (install tshark filters / open in wireshark: wireshark $OUT)"
