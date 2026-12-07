#!/usr/bin/env python3
"""Passively observe a vendor RFCOMM channel on a Bluetooth device.

Connects to an RFCOMM server channel and ONLY READS. It writes nothing to the
device: at this stage of the project the framing and any checksum are unknown,
so sending invented bytes risks putting the firmware into an undefined state.
Everything received is hex-dumped and appended to a capture file.

Usage:
    python3 tools/rfcomm_listen.py 88:92:CC:EF:90:33 15 --seconds 30 \
        --out captures/raw/enco_link_idle.bin
"""
from __future__ import annotations

import argparse
import os
import select
import socket
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sdp_browse import bt_connect  # noqa: E402


def hexdump(data: bytes, base: int = 0) -> str:
    lines = []
    for off in range(0, len(data), 16):
        chunk = data[off:off + 16]
        hx = " ".join(f"{b:02x}" for b in chunk)
        asc = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        lines.append(f"  {base + off:08x}  {hx:<47}  |{asc}|")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("address")
    ap.add_argument("channel", type=int)
    ap.add_argument("--seconds", type=float, default=30.0)
    ap.add_argument("--out", help="append raw bytes here")
    args = ap.parse_args()

    sock = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
    try:
        bt_connect(sock, (args.address, args.channel), timeout=20.0)
    except OSError as e:
        print(f"[!] RFCOMM channel {args.channel} unreachable: {e}", file=sys.stderr)
        return 1
    print(f"[+] connected: RFCOMM {args.address} channel {args.channel}")
    print(f"[+] listening {args.seconds}s, writing nothing to the device\n")

    sock.setblocking(False)
    total = bytearray()
    deadline = time.monotonic() + args.seconds
    try:
        while time.monotonic() < deadline:
            r, _, _ = select.select([sock], [], [], 0.5)
            if not r:
                continue
            try:
                data = sock.recv(4096)
            except BlockingIOError:
                continue
            if not data:
                print("[!] peer closed the channel")
                break
            print(f"[rx {len(data)} bytes]")
            print(hexdump(data, len(total)))
            total += data
    except KeyboardInterrupt:
        pass
    finally:
        sock.close()

    print(f"\n[=] {len(total)} bytes received in total")
    if args.out and total:
        os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
        with open(args.out, "ab") as fh:
            fh.write(total)
        print(f"[+] appended to {args.out}")
    elif not total:
        print("[=] channel is silent while idle -- it likely only answers requests,")
        print("    or only pushes events when device state changes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
