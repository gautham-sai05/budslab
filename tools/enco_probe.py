#!/usr/bin/env python3
"""Active Enco-link prober (research tool, deliberately outside the safe codec).

Builds and sends well-formed enco-link packets and prints responses. Framing is
independently confirmed (live capture + Gadgetbridge + Melody SDK). By default it
sends ONLY read-only GET/handshake opcodes; SET opcodes require --allow-set so a
state change is always an explicit choice.

  Link:   AA <len=LEB128 of bytes-after-len> <control=0> <rsvd=0> <packet>
  Packet: <cmd u16 LE> <seq u8> <payloadLen u16 LE> <payload>

Usage:
  python3 tools/enco_probe.py 88:92:CC:EF:90:33 --channel 15 \
      --send 0x0100 --send 0x0200 --send 0x010C --listen 6
  python3 tools/enco_probe.py <mac> --channel 15 --send 0x0404 --payload 01,01,01 --allow-set
"""
from __future__ import annotations
import argparse, os, select, socket, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sdp_browse import bt_connect

def leb128(n: int) -> bytes:
    out = bytearray()
    while True:
        b = n & 0x7F; n >>= 7
        out.append(b | (0x80 if n else 0))
        if not n: break
    return bytes(out)

def build(cmd: int, seq: int, payload: bytes = b"") -> bytes:
    packet = bytes([cmd & 0xFF, (cmd >> 8) & 0xFF, seq & 0xFF,
                    len(payload) & 0xFF, (len(payload) >> 8) & 0xFF]) + payload
    body = bytes([0x00, 0x00]) + packet          # control=0, reserved=0, then packet
    return b"\xAA" + leb128(len(body)) + body

def parse(buf: bytes):
    out = []
    i = 0
    while i < len(buf) and buf[i] == 0xAA:
        # length is LEB128; assume 1 byte (<128) which is almost always true here
        ln = buf[i+1]
        body = buf[i+2:i+2+ln]
        if len(body) < 2+5:
            out.append(("short", buf[i:i+2+ln].hex(" "))); break
        packet = body[2:]
        cmd = packet[0] | (packet[1] << 8)
        seq = packet[2]
        plen = packet[3] | (packet[4] << 8)
        pl = packet[5:5+plen]
        out.append({"cmd": f"0x{cmd:04x}", "is_response": bool(cmd & 0x8000),
                    "req": f"0x{cmd & 0x7fff:04x}", "seq": seq, "plen": plen,
                    "payload": pl.hex(" ")})
        i += 2 + ln
    if i < len(buf):
        out.append(("trailing", buf[i:].hex(" ")))
    return out

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("address"); ap.add_argument("--channel", type=int, default=15)
    ap.add_argument("--send", action="append", default=[], help="hex opcode, e.g. 0x010C")
    ap.add_argument("--payload", default="", help="comma hex bytes for the LAST --send")
    ap.add_argument("--listen", type=float, default=6.0)
    ap.add_argument("--allow-set", action="store_true", help="permit 0x04xx SET opcodes")
    ap.add_argument("--out", help="append a text log")
    a = ap.parse_args()

    # each --send is OP or OP:hexbyte,hexbyte  (per-op payload)
    ops = []
    for tok in a.send:
        if ":" in tok:
            op_s, pl_s = tok.split(":", 1)
            ops.append((int(op_s, 16), bytes(int(x, 16) for x in pl_s.split(","))))
        else:
            ops.append((int(op_s if False else tok, 16), None))
    for op, _pl in ops:
        if (op & 0x7F00) == 0x0400 and not a.allow_set:
            print(f"[!] {op:#06x} is a SET opcode; pass --allow-set to send it", file=sys.stderr)
            return 2
        if (op & 0x7F00) == 0x0300:
            print(f"[!] {op:#06x} is an OTA opcode; refusing (never from this tool)", file=sys.stderr)
            return 2
    payload = bytes(int(x, 16) for x in a.payload.split(",")) if a.payload else b""

    s = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
    bt_connect(s, (a.address, a.channel), timeout=20.0)
    print(f"[+] RFCOMM ch{a.channel} connected; writing nothing but the requested opcodes\n")
    log = open(a.out, "a") if a.out else None
    seq = 1
    s.setblocking(False)
    def drain(tag):
        t_end = time.monotonic() + a.listen
        got = bytearray()
        while time.monotonic() < t_end:
            r,_,_ = select.select([s], [], [], 0.4)
            if not r: continue
            try: d = s.recv(4096)
            except BlockingIOError: continue
            if not d: print("  [peer closed]"); break
            got += d
            for fr in parse(bytes(d)):
                line = f"  [{tag}] RX {fr}"
                print(line)
                if log: log.write(line+"\n")
        return bytes(got)
    try:
        # initial unsolicited greeting
        drain("greeting")
        for op, per_pl in ops:
            pl = per_pl if per_pl is not None else (payload if (op, per_pl) == ops[-1] else b"")
            frame = build(op, seq, pl)
            print(f"[>] TX cmd {op:#06x} seq {seq} payload {pl.hex(' ') or '-'} :: {frame.hex(' ')}")
            if log: log.write(f"TX {op:#06x} {frame.hex(' ')}\n")
            s.send(frame); seq = (seq + 1) & 0xFF
            drain(f"after {op:#06x}")
    finally:
        s.close()
        if log: log.close()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
