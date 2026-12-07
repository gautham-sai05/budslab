#!/usr/bin/env python3
"""Decoder for the two OnePlus Buds 4 vendor RFCOMM framings observed on
channels 15 ('enco link') and 17 ('RFCOMM COM').

Everything here is derived ONLY from captured bytes in captures/raw/ and is
labelled with the confidence it has earned. Unknown fields are left as 'raw'.
"""
from __future__ import annotations
import sys

def hexs(b): return b.hex(" ")

def decode_ch15(frame: bytes) -> dict:
    """'enco link' — the two-layer framing (EXP-0010/0011). This is a thin
    wrapper over the authoritative protocol/codec.EncoLinkReassembler so there
    is exactly ONE enco-link parser in the project. The pre-EXP-0010 "fixed
    header aa <len> 00 00 04 02 <seq>" reading is gone: `04 02` was command
    0x0204, not a header."""
    import os
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                    "..", "protocol"))
    from codec import parse_enco_link
    pkts = parse_enco_link(frame)
    return {
        "channel": 15, "service": "enco link", "raw": hexs(frame),
        "packets": [
            {"cmd": f"0x{p.cmd:04x}", "is_response": p.is_response,
             "seq": p.seq, "plen": p.plen, "fragments": p.fragments,
             "valid": p.valid, "note": p.note, "payload": hexs(p.payload)}
            for p in pkts
        ],
    }

def decode_ch17(stream: bytes) -> list:
    """'RFCOMM COM' — observed framing: 03 <op> 00 <len> <payload[len]> ...,
    multiple frames concatenated. op 0x03 payload has looked like battery."""
    frames, i = [], 0
    while i + 4 <= len(stream):
        prefix, op, b2, length = stream[i], stream[i+1], stream[i+2], stream[i+3]
        payload = stream[i+4:i+4+length]
        f = {"prefix": f"0x{prefix:02x}", "op": f"0x{op:02x}", "b2": f"0x{b2:02x}",
             "len": length, "payload": hexs(payload)}
        if prefix != 0x03:
            f["note"] = "prefix != 0x03, framing guess may be wrong"
        if op == 0x02 and length == 6:
            f["decoded"] = "MAC " + payload.hex(":")
        if op == 0x03 and length == 3:
            f["decoded"] = f"battery? L={payload[0]} R={payload[1]} case={payload[2]}"
        frames.append(f)
        i += 4 + length
    return frames

if __name__ == "__main__":
    import json, pathlib
    raw = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if raw:
        data = raw.read_bytes()
        if data[:1] == b"\xaa":
            print(json.dumps(decode_ch15(data), indent=2))
        else:
            print(json.dumps(decode_ch17(data), indent=2))
