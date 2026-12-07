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
    """'enco link' — observed framing: aa <len> 00 00 04 02 <seq> <body...>.
    <len> = number of bytes after the aa/len pair. Byte 6 increments per push
    (a sequence counter). Body carries the connected-host descriptor(s)."""
    out = {"channel": 15, "service": "enco link", "raw": hexs(frame)}
    if not frame or frame[0] != 0xAA:
        out["note"] = "no 0xAA sync; unknown framing"; return out
    out["sync"] = "0xAA"
    out["len_field"] = frame[1]
    out["len_consistent"] = (len(frame) == 2 + frame[1])
    out["header_bytes"] = hexs(frame[2:7])
    out["seq_counter?"] = frame[6]
    # scan for the two ascii runs and the embedded MAC
    body = frame[7:]
    out["body"] = hexs(body)
    return out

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
