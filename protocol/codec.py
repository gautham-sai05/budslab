#!/usr/bin/env python3
"""Typed parser/encoder for the OnePlus Buds 4 vendor RFCOMM framings.

Two framings are handled, BOTH derived only from captures in captures/raw/ and
described in protocol/registry.yaml (the single source of truth, loaded at
import):

  * channel 15 "enco link"  -- two-layer: link `AA <LEB128 len> <ctrl> <rsvd>
    [<fragIdx>]` + packet `<cmd u16 LE> <seq> <plen u16 LE> <payload>`.
    Parse/reassemble with EncoLinkReassembler; build with build_enco_link.
    (The pre-EXP-0010 "aa <len> 00 00 04 02 <seq>" reading was wrong: `04 02`
    is command 0x0204, not a static header.)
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


@dataclass
class EncoLinkPacket:
    """One reassembled enco-link packet (the layer ABOVE link framing).

    Verified structure (EXP-0006/0008, research/apk_analysis/01_FRAMING.md):
      packet = <cmd u16 LE> <seq u8> <plen u16 LE> <payload[plen]>
    with the command's bit15 (0x8000) marking a response and bits 8..14 the
    module group. The link layer that carried it (sync, LEB128 length, FSN
    fragmentation) has already been stripped and, if fragmented, reassembled.
    """
    cmd: int
    seq: int
    plen: int
    payload: bytes
    is_response: bool
    request_cmd: int          # cmd with the response bit cleared
    group: int                # cmd & 0x7F00
    fragments: int = 1        # how many link frames were reassembled into this
    valid: bool = True
    note: str = ""


# Sentinel object for EncoLinkReassembler._step.
_NEED_MORE = object()


def _read_leb128(buf, start: int):
    """Decode an unsigned LEB128 starting at `start`.

    Returns (value, n_bytes). Returns (None, 0) if the varint is not yet
    complete in `buf` (the continuation bit is set on the last available byte).
    """
    value = 0
    shift = 0
    i = start
    while i < len(buf):
        b = buf[i]
        value |= (b & 0x7F) << shift
        i += 1
        if (b & 0x80) == 0:
            return value, i - start
        shift += 7
    return None, 0


class EncoLinkReassembler:
    """Stateful link-layer reader for enco-link RFCOMM (channel 15).

    Feed it whatever bytes arrive from each socket read; it buffers across
    reads, so a packet split over several reads, several packets in one read,
    and a multi-fragment (FSN) packet are all handled. It emits only COMPLETE
    [EncoLinkPacket]s and keeps any partial tail for the next feed.

    Link framing (verified):
      [0]            = 0xAA sync
      [1..]          = LEB128 length = count of bytes AFTER the length field
      [+0]           = control byte; low 2 bits (&3) = FSN fragmentation
                       (0 = single/complete, 1/2 = first/middle, 3 = last)
      [+1]           = reserved (0)
      [+2]           = fragment index, PRESENT ONLY when (ctrl & 3) != 0
      [..]           = packet chunk (reassembled across fragments)
    There is no checksum anywhere; RFCOMM provides reliability.
    """

    _SYNC = 0xAA

    def __init__(self) -> None:
        self._buf = bytearray()
        self._frag = bytearray()     # accumulated fragment chunks
        self._frag_count = 0

    def feed(self, data: bytes) -> list[EncoLinkPacket]:
        """Add received bytes; return every packet now complete."""
        self._buf.extend(data)
        out: list[EncoLinkPacket] = []
        while self._step(out) is not _NEED_MORE:
            pass
        return out

    def _step(self, out: list[EncoLinkPacket]):
        buf = self._buf
        if not buf:
            return _NEED_MORE

        # Resync: drop leading bytes until a 0xAA sync, recording the loss once.
        if buf[0] != self._SYNC:
            drop = 0
            while drop < len(buf) and buf[drop] != self._SYNC:
                drop += 1
            lost = bytes(buf[:drop])
            del buf[:drop]
            out.append(EncoLinkPacket(
                cmd=-1, seq=-1, plen=0, payload=lost,
                is_response=False, request_cmd=-1, group=-1,
                valid=False, note=f"resync: dropped {drop} non-sync byte(s)",
            ))
            return None if buf else _NEED_MORE

        # Need the full LEB128 length before we know the frame size.
        length, len_bytes = _read_leb128(buf, 1)
        if length is None:                 # varint not fully arrived yet
            return _NEED_MORE
        frame_size = 1 + len_bytes + length
        if len(buf) < frame_size:          # whole frame not arrived yet
            return _NEED_MORE

        frame = bytes(buf[:frame_size])
        del buf[:frame_size]

        hdr = 1 + len_bytes                # index of the control byte
        if length < 2:
            out.append(EncoLinkPacket(
                cmd=-1, seq=-1, plen=0, payload=frame,
                is_response=False, request_cmd=-1, group=-1,
                valid=False, note="link frame too short for control+reserved",
            ))
            return None
        ctrl = frame[hdr]
        fsn = ctrl & 0x03
        chunk_start = hdr + 2 + (1 if fsn != 0 else 0)
        chunk = frame[chunk_start:]

        if fsn == 0:                       # single, complete packet
            out.append(self._packet(chunk, fragments=1))
        else:
            self._frag.extend(chunk)
            self._frag_count += 1
            if fsn == 3:                   # last fragment -> reassembled
                full = bytes(self._frag)
                n = self._frag_count
                self._frag = bytearray()
                self._frag_count = 0
                out.append(self._packet(full, fragments=n))
            # fsn 1/2: keep accumulating, emit nothing yet
        return None

    def _packet(self, chunk: bytes, fragments: int) -> EncoLinkPacket:
        if len(chunk) < 5:
            return EncoLinkPacket(
                cmd=-1, seq=-1, plen=0, payload=chunk,
                is_response=False, request_cmd=-1, group=-1,
                fragments=fragments, valid=False,
                note="packet shorter than 5-byte header",
            )
        cmd = chunk[0] | (chunk[1] << 8)
        seq = chunk[2]
        plen = chunk[3] | (chunk[4] << 8)
        payload = chunk[5:5 + plen]
        note = ""
        if len(payload) != plen:
            note = f"payload truncated: declared {plen}, got {len(payload)}"
        return EncoLinkPacket(
            cmd=cmd, seq=seq, plen=plen, payload=payload,
            is_response=bool(cmd & 0x8000),
            request_cmd=cmd & 0x7FFF,
            group=cmd & 0x7F00,
            fragments=fragments,
            valid=(note == ""),
            note=note,
        )


def parse_enco_link(buf: bytes) -> list[EncoLinkPacket]:
    """Convenience one-shot parse of a complete buffer (no cross-read state)."""
    return EncoLinkReassembler().feed(buf)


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
def _leb128(n: int) -> bytes:
    """Unsigned LEB128 encode (mirror of _read_leb128)."""
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        out.append(b | (0x80 if n else 0))
        if not n:
            break
    return bytes(out)


def build_enco_link(cmd: int, seq: int, payload: bytes = b"") -> bytes:
    """Build one single (unfragmented) enco-link frame for channel 15.

    This is the VERIFIED host->device framing (EXP-0008/0009): the device
    accepted frames of exactly this shape and answered correctly.

      link:   AA <LEB128 len> <ctrl=0> <rsvd=0> <packet>
      packet: <cmd u16 LE> <seq u8> <plen u16 LE> <payload>

    Round-trips with [EncoLinkReassembler]. Fragmentation on TX is not emitted
    here (the device MTU comfortably exceeds our command sizes); add it only if
    a command payload ever needs splitting.
    """
    if not (0 <= cmd <= 0xFFFF):
        raise EncoderRefused(f"cmd {cmd:#x} out of u16 range")
    if len(payload) > 0xFFFF:
        raise EncoderRefused("payload too long for u16 length field")
    packet = bytes([cmd & 0xFF, (cmd >> 8) & 0xFF, seq & 0xFF,
                    len(payload) & 0xFF, (len(payload) >> 8) & 0xFF]) + payload
    body = bytes([0x00, 0x00]) + packet            # control=0, reserved=0
    return b"\xAA" + _leb128(len(body)) + body


def encode_frame(name: str, payload: bytes = b"", seq: int = 1) -> bytes:
    """Build the on-wire bytes for a registry frame by name.

    Raises EncoderRefused unless the frame is `confidence: verified`, so the
    library can never emit guessed bytes. Two verified host->device framings are
    supported:
      * channel 17  -> `03 <op> 00 <len> <payload>` (telemetry reconstruction)
      * channel 15  -> the two-layer enco-link frame (see [build_enco_link]);
        host->device is VERIFIED since EXP-0008/0009 (e.g. the ANC SET 0x0404).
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
    # A frame's command byte may be under `op` (ch17 / legacy) or `cmd` (ch15).
    cmd = entry.get("op")
    if not isinstance(cmd, int):
        cmd = entry.get("cmd")

    if channel == 17:
        if not isinstance(cmd, int):
            raise EncoderRefused(f"frame {name!r} has no concrete op; refusing")
        if len(payload) > 0xFF:
            raise EncoderRefused("payload too long for 1-byte length field")
        return bytes([0x03, cmd, 0x00, len(payload)]) + bytes(payload)

    if channel == 15:
        if entry.get("direction") not in ("host->device", "both"):
            raise EncoderRefused(
                f"frame {name!r} is {entry.get('direction')!r}, not a host->device "
                "command; refusing to emit it"
            )
        if not isinstance(cmd, int):
            raise EncoderRefused(f"frame {name!r} has no concrete cmd; refusing")
        return build_enco_link(cmd, seq, payload)

    raise EncoderRefused(
        f"no verified host->device framing for channel {channel}; refusing"
    )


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
