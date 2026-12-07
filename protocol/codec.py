#!/usr/bin/env python3
"""Typed parser/encoder for the OnePlus Buds 4 vendor RFCOMM framings.

Two framings are handled, BOTH derived only from captures in captures/raw/ and
described in protocol/registry.yaml (the single source of truth, loaded at
import):

  * channel 15 "enco link"  -- aa <len> 00 00 04 02 <seq> <body...>
  * channel 17 "RFCOMM COM"  -- 03 <op> 00 <len> <payload[len]>, concatenated

Confidence discipline (CLAUDE.md): the encoder refuses to emit any frame whose
registry entry is not `confidence: verified`, so this library can never put
guessed bytes on the wire. Opcodes are NOT hard-coded here; they come from the
registry.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REGISTRY_PATH = Path(__file__).with_name("registry.yaml")


# ---------------------------------------------------------------------------
# Registry loading: pyyaml if present, else a tiny inline parser for the
# block/flow subset this registry uses.
# ---------------------------------------------------------------------------
def _scalar(tok: str) -> Any:
    tok = tok.strip()
    if tok == "" or tok == "~" or tok == "null":
        return None
    if tok in ("true", "True"):
        return True
    if tok in ("false", "False"):
        return False
    if len(tok) >= 2 and tok[0] in "\"'" and tok[-1] == tok[0]:
        return tok[1:-1]
    if tok.startswith("[") and tok.endswith("]"):
        inner = tok[1:-1].strip()
        return [_scalar(p) for p in _split_top(inner)] if inner else []
    if tok.startswith("{") and tok.endswith("}"):
        out: dict[str, Any] = {}
        inner = tok[1:-1].strip()
        if inner:
            for part in _split_top(inner):
                k, _, v = part.partition(":")
                out[k.strip()] = _scalar(v)
        return out
    low = tok.lower()
    try:
        if low.startswith("0x") or low.startswith("-0x"):
            return int(tok, 16)
        if tok.lstrip("-").isdigit():
            return int(tok)
        if any(c in tok for c in ".eE") and tok.replace(".", "", 1).lstrip("-").isdigit():
            return float(tok)
    except ValueError:
        pass
    return tok


def _split_top(s: str) -> list[str]:
    """Split on commas not enclosed in [] or {}."""
    parts, depth, cur = [], 0, []
    for ch in s:
        if ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    if cur:
        parts.append("".join(cur))
    return [p.strip() for p in parts]


def _strip_comment(line: str) -> str:
    out, q = [], None
    for ch in line:
        if q:
            out.append(ch)
            if ch == q:
                q = None
        elif ch in "\"'":
            q = ch
            out.append(ch)
        elif ch == "#":
            break
        else:
            out.append(ch)
    return "".join(out).rstrip()


def _mini_yaml(text: str) -> dict:
    lines = []
    for raw in text.splitlines():
        stripped = _strip_comment(raw)
        if not stripped.strip():
            continue
        indent = len(stripped) - len(stripped.lstrip(" "))
        lines.append((indent, stripped.strip()))

    def parse(idx: int, indent: int):
        if lines[idx][1].startswith("- "):
            return parse_seq(idx, indent)
        return parse_map(idx, indent)

    def parse_map(idx: int, indent: int):
        out: dict[Any, Any] = {}
        while idx < len(lines):
            ind, content = lines[idx]
            if ind < indent:
                break
            if ind > indent or content.startswith("- "):
                raise ValueError(f"bad indent near: {content}")
            key, _, rest = content.partition(":")
            key = key.strip()
            k: Any = int(key) if key.lstrip("-").isdigit() else key
            rest = rest.strip()
            if rest:
                out[k] = _scalar(rest)
                idx += 1
            else:
                idx += 1
                if idx < len(lines) and lines[idx][0] > indent:
                    out[k], idx = parse(idx, lines[idx][0])
                else:
                    out[k] = None
        return out, idx

    def parse_seq(idx: int, indent: int):
        out: list[Any] = []
        while idx < len(lines):
            ind, content = lines[idx]
            if ind < indent or not content.startswith("- "):
                break
            if ind > indent:
                raise ValueError(f"bad seq indent near: {content}")
            item = content[2:].strip()
            if ":" in item and not (item.startswith("[") or item.startswith("{")):
                # map item: synthesize a sub-map starting on this line
                child_indent = indent + 2
                sub = [(child_indent, item)]
                idx += 1
                while idx < len(lines) and lines[idx][0] > indent:
                    sub.append((lines[idx][0], lines[idx][1]))
                    idx += 1
                saved = lines[:]
                try:
                    lines[:] = sub
                    val, _ = parse_map(0, child_indent)
                finally:
                    lines[:] = saved
                out.append(val)
            else:
                out.append(_scalar(item))
                idx += 1
        return out, idx

    value, _ = parse(0, 0)
    return value


def _load_registry(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore
        return yaml.safe_load(text)
    except ImportError:
        return _mini_yaml(text)


REGISTRY: dict = _load_registry(REGISTRY_PATH)
FRAMES: list[dict] = REGISTRY.get("frames", []) or []
FRAMES_BY_NAME: dict[str, dict] = {f["name"]: f for f in FRAMES}
CHANNELS: dict = REGISTRY.get("channels", {}) or {}


# ---------------------------------------------------------------------------
# Decoded structures
# ---------------------------------------------------------------------------
@dataclass
class Ch15Frame:
    """Decoded channel-15 'enco link' connected-hosts frame."""
    raw: bytes
    sync: int
    len_field: int
    len_consistent: bool
    header: bytes
    seq: int
    body: bytes
    host_names: list[str] = field(default_factory=list)
    host_macs: list[str] = field(default_factory=list)
    valid: bool = True
    note: str = ""


@dataclass
class Ch17Frame:
    """One decoded channel-17 'RFCOMM COM' telemetry frame."""
    raw: bytes
    prefix: int
    op: int
    pad: int
    length: int
    payload: bytes
    name: str | None = None
    decoded: dict = field(default_factory=dict)
    valid: bool = True
    note: str = ""


class EncoderRefused(Exception):
    """Raised when asked to emit a frame not marked `verified` in the registry."""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
_PRINTABLE = set(range(0x20, 0x7F))


def _mac_le(b: bytes) -> str:
    return ":".join(f"{x:02x}" for x in b[::-1])


def _mac_be(b: bytes) -> str:
    return ":".join(f"{x:02x}" for x in b)


def _scan_len8_ascii(body: bytes) -> list[tuple[int, str]]:
    """Find (offset, text) for every 1-byte-length-prefixed printable ASCII run
    of length 2..63. Verified framing for host names on channel 15."""
    found, i = [], 0
    while i < len(body):
        n = body[i]
        if 2 <= n <= 63 and i + 1 + n <= len(body) and all(
            c in _PRINTABLE for c in body[i + 1:i + 1 + n]
        ):
            found.append((i, body[i + 1:i + 1 + n].decode("ascii")))
            i += 1 + n
        else:
            i += 1
    return found


# ---------------------------------------------------------------------------
# Channel 15 decoder
# ---------------------------------------------------------------------------
def decode_ch15(frame: bytes) -> Ch15Frame:
    f = CHANNELS.get(15, {})
    if len(frame) < 7 or frame[0] != 0xAA:
        return Ch15Frame(
            raw=frame, sync=frame[0] if frame else -1, len_field=-1,
            len_consistent=False, header=b"", seq=-1, body=b"",
            valid=False, note="no 0xAA sync / too short; unknown framing",
        )
    len_field = frame[1]
    out = Ch15Frame(
        raw=frame,
        sync=frame[0],
        len_field=len_field,
        len_consistent=(len(frame) == 2 + len_field),
        header=frame[2:6],
        seq=frame[6],
        body=frame[7:],
    )
    body = out.body
    # Host names: verified length-prefixed ASCII.
    names = _scan_len8_ascii(body)
    out.host_names = [t for _, t in names]
    # Host MACs (experimental structure): first in the fixed slot at frame
    # offset 11 (body offset 4), before any variable-length field; each later
    # MAC immediately follows a host name. Values match the verified host MACs.
    macs: list[str] = []
    if len(body) >= 10:
        macs.append(_mac_le(body[4:10]))
    for off, text in names:
        end = off + 1 + len(text)
        if end + 6 <= len(body):
            cand = _mac_le(body[end:end + 6])
            if cand not in macs:
                macs.append(cand)
    out.host_macs = macs
    return out


# ---------------------------------------------------------------------------
# Channel 17 decoder
# ---------------------------------------------------------------------------
def _match_ch17(op: int, length: int) -> dict | None:
    for fr in FRAMES:
        if fr.get("channel") == 17 and fr.get("op") == op:
            return fr
    return None


def decode_ch17_frame(prefix: int, op: int, pad: int, length: int,
                      payload: bytes, raw: bytes) -> Ch17Frame:
    f = Ch17Frame(raw=raw, prefix=prefix, op=op, pad=pad, length=length,
                  payload=payload)
    if prefix != 0x03:
        f.valid = False
        f.note = "prefix != 0x03; framing guess may be wrong"
    entry = _match_ch17(op, length)
    if entry:
        f.name = entry["name"]
    # Decode only verified payload shapes.
    if op == 0x02 and length == 6 and len(payload) == 6:
        f.decoded = {"bud_mac": _mac_be(payload)}
    elif op == 0x03 and length == 3 and len(payload) == 3:
        f.decoded = {"left": payload[0], "right": payload[1], "case": payload[2]}
    elif op == 0x01:
        f.decoded = {"payload": payload.hex(" "), "meaning": "unknown"}
    return f


def decode_ch17_stream(stream: bytes) -> list[Ch17Frame]:
    """Parse concatenated 03 <op> 00 <len> <payload> frames."""
    frames, i = [], 0
    while i + 4 <= len(stream):
        prefix, op, pad, length = stream[i], stream[i + 1], stream[i + 2], stream[i + 3]
        payload = stream[i + 4:i + 4 + length]
        raw = stream[i:i + 4 + length]
        frames.append(decode_ch17_frame(prefix, op, pad, length, payload, raw))
        i += 4 + length
    return frames


# ---------------------------------------------------------------------------
# Encoder -- refuses anything not `verified`.
# ---------------------------------------------------------------------------
def encode_frame(name: str, payload: bytes = b"") -> bytes:
    """Build the on-wire bytes for a registry frame by name.

    Raises EncoderRefused unless the frame is `confidence: verified`, so the
    library can never emit guessed bytes. Currently only channel-17
    (03 <op> 00 <len> <payload>) reconstruction is supported; channel-15
    host->device framing is UNKNOWN and always refused.
    """
    entry = FRAMES_BY_NAME.get(name)
    if entry is None:
        raise EncoderRefused(f"no frame named {name!r} in registry")
    if entry.get("confidence") != "verified":
        raise EncoderRefused(
            f"frame {name!r} is confidence={entry.get('confidence')!r}; "
            "refusing to emit unverified/guessed bytes"
        )
    channel = entry.get("channel")
    if channel != 17:
        raise EncoderRefused(
            f"no verified host->device framing for channel {channel}; refusing"
        )
    op = entry.get("op")
    if not isinstance(op, int):
        raise EncoderRefused(f"frame {name!r} has no concrete op; refusing")
    if len(payload) > 0xFF:
        raise EncoderRefused("payload too long for 1-byte length field")
    return bytes([0x03, op, 0x00, len(payload)]) + bytes(payload)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import json
    import sys

    if len(sys.argv) > 1:
        data = Path(sys.argv[1]).read_bytes()
        if data[:1] == b"\xaa":
            fr = decode_ch15(data)
            print(json.dumps({
                "channel": 15, "seq": fr.seq, "len_field": fr.len_field,
                "len_consistent": fr.len_consistent, "host_names": fr.host_names,
                "host_macs": fr.host_macs,
            }, indent=2))
        else:
            for fr in decode_ch17_stream(data):
                print(f"op=0x{fr.op:02x} len={fr.length} name={fr.name} "
                      f"decoded={fr.decoded}")
    else:
        print(f"loaded registry: {len(FRAMES)} frames, "
              f"{len(CHANNELS)} channels from {REGISTRY_PATH}")
