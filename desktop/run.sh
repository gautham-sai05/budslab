#!/usr/bin/env bash
# BudsLab desktop — Linux launcher. Needs BlueZ; buds reachable over BR/EDR.
set -euo pipefail
cd "$(dirname "$0")"
MAC="${1:-${BUDSLAB_MAC:-88:92:CC:EF:90:33}}"
exec python3 -I tray.py --mac "$MAC"
