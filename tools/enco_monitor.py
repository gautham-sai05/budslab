#!/usr/bin/env python3
"""Watch several Enco RFCOMM channels at once and timestamp every frame.

Read-only: opens the vendor channels, writes nothing, and prints each inbound
frame with a monotonic timestamp so pushes can be correlated with a physical
action you perform on the earbuds (tap, put one bud in the case, toggle ANC in
the stock app, etc.).

Usage:
    python3 tools/enco_monitor.py 88:92:CC:EF:90:33 --channels 15 17 --seconds 60
Then perform ONE physical action and note the time; the event push (if any)
will appear on whichever channel reports it. One action per run keeps the
differential clean.
"""
from __future__ import annotations
import argparse, os, select, socket, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sdp_browse import bt_connect

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("address")
    ap.add_argument("--channels", type=int, nargs="+", default=[15, 17])
    ap.add_argument("--seconds", type=float, default=60.0)
    ap.add_argument("--out", help="append a text log here")
    args = ap.parse_args()

    socks = {}
    for ch in args.channels:
        s = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
        try:
            bt_connect(s, (args.address, ch), timeout=20.0)
            s.setblocking(False)
            socks[s.fileno()] = (ch, s)
            print(f"[+] listening on RFCOMM ch {ch}")
        except OSError as e:
            print(f"[!] ch {ch} unreachable: {e}", file=sys.stderr)
    if not socks:
        return 1

    log = open(args.out, "a") if args.out else None
    t0 = time.monotonic()
    print(f"\n[+] watching {args.seconds}s. Perform ONE physical action now and note the time.\n")
    deadline = t0 + args.seconds
    try:
        while time.monotonic() < deadline:
            r, _, _ = select.select([s for _, s in socks.values()], [], [], 0.5)
            for s in r:
                ch, sock = socks[s.fileno()]
                try:
                    data = sock.recv(4096)
                except BlockingIOError:
                    continue
                if not data:
                    print(f"[ch{ch}] closed by peer"); continue
                dt = time.monotonic() - t0
                line = f"[{dt:7.2f}s ch{ch:>2}] {data.hex(' ')}"
                print(line)
                if log: log.write(line + "\n"); log.flush()
    except KeyboardInterrupt:
        pass
    finally:
        for _, s in socks.values(): s.close()
        if log: log.close()
    print("\n[=] done")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
