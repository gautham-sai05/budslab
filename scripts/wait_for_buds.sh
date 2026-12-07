#!/usr/bin/env bash
# Wait for the Buds 4 to become connectable, then run the SDP browse.
# Usage: ./scripts/wait_for_buds.sh [mac] [max_seconds]
MAC="${1:-88:92:CC:EF:90:33}"
MAX="${2:-180}"
cd "$(dirname "$0")/.." || exit 1

echo "Waiting up to ${MAX}s for $MAC to answer page scans..."
(bluetoothctl scan on >/dev/null 2>&1 &) ; SCANPID=$!
trap 'bluetoothctl scan off >/dev/null 2>&1' EXIT

deadline=$(( $(date +%s) + MAX ))
while [ "$(date +%s)" -lt "$deadline" ]; do
  rssi=$(bluetoothctl info "$MAC" 2>/dev/null | grep -oP 'RSSI: \K-?\d+')
  if [ -n "$rssi" ]; then
    echo "[+] visible, RSSI ${rssi} dBm"
    if timeout 30 bluetoothctl connect "$MAC" 2>&1 | grep -q "Connection successful\|already connected"; then
      echo "[+] ACL link up"
    else
      echo "[~] bluetoothctl connect did not confirm; trying SDP anyway"
    fi
    sleep 2
    echo "----- SDP -----"
    exec python3 tools/sdp_browse.py "$MAC" \
      --json "captures/public/sdp/buds4_rfcomm_$(date +%F).json"
  fi
  printf '.'
  sleep 3
done
echo
echo "[!] $MAC never became visible in ${MAX}s."
echo "    Disconnect the buds from the phone (or turn the phone's Bluetooth off),"
echo "    or put them in pairing mode, then re-run this script."
exit 1
