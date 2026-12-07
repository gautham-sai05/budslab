#!/usr/bin/env python3
"""Unprivileged Bluetooth Classic SDP browser.

Speaks SDP directly over L2CAP PSM 0x0001 so it needs no root and no
bluez-deprecated-tools (sdptool was dropped from bluez-utils 5.8x).

Why this exists: the OnePlus Buds 4 SDP record advertises vendor-specific
UUIDs. Knowing the UUID is not enough to talk to the device -- we need the
RFCOMM server channel each vendor service listens on, which lives in the
ProtocolDescriptorList (attribute 0x0004) of that service record. This tool
extracts it.

Usage:
    python3 tools/sdp_browse.py 88:92:CC:EF:90:33
    python3 tools/sdp_browse.py 88:92:CC:EF:90:33 --json out.json

The device must be powered on and in range (buds out of the case).
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import struct
import sys
import uuid as _uuid

SDP_PSM = 0x0001

SDP_SERVICE_SEARCH_ATTR_REQ = 0x06
SDP_SERVICE_SEARCH_ATTR_RSP = 0x07
SDP_ERROR_RSP = 0x01

PUBLIC_BROWSE_ROOT = 0x1002

BT_BASE = _uuid.UUID("00000000-0000-1000-8000-00805f9b34fb")

# Data element type codes (Bluetooth Core, Vol 3 Part B, 3.3)
T_NIL, T_UINT, T_SINT, T_UUID, T_STR, T_BOOL, T_SEQ, T_ALT, T_URL = range(9)

ATTR_NAMES = {
    0x0000: "ServiceRecordHandle",
    0x0001: "ServiceClassIDList",
    0x0002: "ServiceRecordState",
    0x0003: "ServiceID",
    0x0004: "ProtocolDescriptorList",
    0x0005: "BrowseGroupList",
    0x0006: "LanguageBaseAttributeIDList",
    0x0007: "ServiceInfoTimeToLive",
    0x0008: "ServiceAvailability",
    0x0009: "BluetoothProfileDescriptorList",
    0x000A: "DocumentationURL",
    0x000B: "ClientExecutableURL",
    0x000C: "IconURL",
    0x000D: "AdditionalProtocolDescriptorLists",
    0x0100: "ServiceName",
    0x0101: "ServiceDescription",
    0x0102: "ProviderName",
}

PROTO_NAMES = {
    0x0001: "SDP",
    0x0003: "RFCOMM",
    0x0007: "ATT",
    0x0008: "OBEX",
    0x0017: "AVCTP",   # AVRCP control, L2CAP PSM 23
    0x0019: "AVDTP",   # A2DP streaming, L2CAP PSM 25
    0x0100: "L2CAP",
}


# --------------------------------------------------------------------------
# Data element encoding
# --------------------------------------------------------------------------
def _de(type_code: int, size_index: int, body: bytes) -> bytes:
    return bytes([(type_code << 3) | size_index]) + body


def de_uuid16(v: int) -> bytes:
    return _de(T_UUID, 1, struct.pack(">H", v))


def de_uuid128(u: _uuid.UUID) -> bytes:
    return _de(T_UUID, 4, u.bytes)


def de_uint32(v: int) -> bytes:
    return _de(T_UINT, 2, struct.pack(">I", v))


def de_seq(payload: bytes) -> bytes:
    if len(payload) <= 0xFF:
        return _de(T_SEQ, 5, bytes([len(payload)]) + payload)
    return _de(T_SEQ, 6, struct.pack(">H", len(payload)) + payload)


# --------------------------------------------------------------------------
# Data element decoding (Bluetooth Core Vol 3 Part B, 3.3)
# --------------------------------------------------------------------------
def parse_de(buf: bytes, off: int = 0):
    hdr = buf[off]
    off += 1
    type_code, size_index = hdr >> 3, hdr & 0x07
    if size_index == 0:
        length = 0 if type_code == T_NIL else 1
    elif size_index == 1:
        length = 2
    elif size_index == 2:
        length = 4
    elif size_index == 3:
        length = 8
    elif size_index == 4:
        length = 16
    elif size_index == 5:
        length = buf[off]; off += 1
    elif size_index == 6:
        length = struct.unpack_from(">H", buf, off)[0]; off += 2
    else:
        length = struct.unpack_from(">I", buf, off)[0]; off += 4

    body = buf[off: off + length]
    off += length

    if type_code == T_NIL:
        return None, off
    if type_code == T_UINT:
        return int.from_bytes(body, "big"), off
    if type_code == T_SINT:
        return int.from_bytes(body, "big", signed=True), off
    if type_code == T_UUID:
        if length in (2, 4):
            return _uuid.UUID(int=(int.from_bytes(body, "big") << 96) | BT_BASE.int), off
        return _uuid.UUID(bytes=body), off
    if type_code == T_STR:
        return body.decode("utf-8", "replace"), off
    if type_code == T_URL:
        return body.decode("ascii", "replace"), off
    if type_code == T_BOOL:
        return bool(body[0]) if body else False, off
    if type_code in (T_SEQ, T_ALT):
        items, inner = [], 0
        while inner < len(body):
            val, inner = parse_de(body, inner)
            items.append(val)
        return items, off
    return body, off


# --------------------------------------------------------------------------
def bt_connect(sock: socket.socket, target, timeout: float = 20.0) -> None:
    """Connect a Bluetooth socket, tolerating BlueZ's EINPROGRESS.

    The Linux Bluetooth stack returns EINPROGRESS from connect() on L2CAP and
    RFCOMM sockets even when they are in blocking mode, because the ACL link to
    the remote device must be established first. The connection then completes
    asynchronously. Treating EINPROGRESS as a failure makes a perfectly
    reachable device look absent -- so wait for writability and read SO_ERROR
    to find out what actually happened.
    """
    import errno
    import select

    try:
        sock.connect(target)
        return
    except OSError as e:
        if e.errno not in (errno.EINPROGRESS, errno.EALREADY, errno.EAGAIN):
            raise

    _, writable, _ = select.select([], [sock], [], timeout)
    if not writable:
        raise TimeoutError(f"connect to {target} timed out after {timeout}s")

    err = sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
    if err != 0:
        raise OSError(err, os.strerror(err))


def encode_search_uuid(u) -> bytes:
    """Encode a search UUID as a data element: 16-bit if it fits, else 128-bit."""
    if isinstance(u, int):
        return de_uuid16(u)
    if isinstance(u, str):
        u = _uuid.UUID(u)
    # A UUID derived from the Bluetooth base can be sent in its short form.
    if (u.int & ((1 << 96) - 1)) == BT_BASE.int and (u.int >> 96) <= 0xFFFF:
        return de_uuid16(u.int >> 96)
    return de_uuid128(u)


def sdp_query(addr: str, search_uuid=PUBLIC_BROWSE_ROOT, timeout: float = 15.0,
              sock: socket.socket | None = None) -> list:
    """ServiceSearchAttributeRequest for all attributes of matching services.

    search_uuid may be a 16-bit int or a 128-bit UUID / UUID string. Vendor
    services are frequently NOT registered in the Public Browse Group, so
    browsing alone will not reveal them -- they must be searched for by their
    own UUID. Pass an open socket to reuse one L2CAP connection for several
    queries.
    """
    owns_sock = sock is None
    if owns_sock:
        sock = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_SEQPACKET, socket.BTPROTO_L2CAP)
        bt_connect(sock, (addr, SDP_PSM), timeout=timeout)
        sock.settimeout(timeout)

    attr_lists = []
    cont = b"\x00"
    txn = 1
    raw_chunks = []
    try:
        while True:
            params = (
                de_seq(encode_search_uuid(search_uuid))  # ServiceSearchPattern
                + struct.pack(">H", 0xFFFF)          # MaximumAttributeByteCount
                + de_seq(de_uint32(0x0000FFFF))      # AttributeIDList: all
                + cont
            )
            pdu = struct.pack(">BHH", SDP_SERVICE_SEARCH_ATTR_REQ, txn, len(params)) + params
            sock.send(pdu)
            resp = sock.recv(65535)
            if len(resp) < 5:
                raise RuntimeError("short SDP response")
            pdu_id, rtxn, plen = struct.unpack_from(">BHH", resp, 0)
            body = resp[5:5 + plen]
            if pdu_id == SDP_ERROR_RSP:
                raise RuntimeError(f"SDP error response: {body.hex()}")
            if pdu_id != SDP_SERVICE_SEARCH_ATTR_RSP:
                raise RuntimeError(f"unexpected SDP PDU 0x{pdu_id:02x}")

            count = struct.unpack_from(">H", body, 0)[0]
            chunk = body[2:2 + count]
            raw_chunks.append(chunk)
            cont_len = body[2 + count]
            cont = bytes([cont_len]) + body[3 + count: 3 + count + cont_len]
            txn += 1
            if cont_len == 0:
                break
    finally:
        if owns_sock:
            sock.close()

    full = b"".join(raw_chunks)
    records, off = parse_de(full, 0)
    return records if isinstance(records, list) else [records]


def decode_record(rec: list) -> dict:
    """rec is a flat [attr_id, value, attr_id, value, ...] list."""
    out = {}
    for i in range(0, len(rec) - 1, 2):
        aid, val = rec[i], rec[i + 1]
        if not isinstance(aid, int):
            continue
        out[aid] = val
    return out


def describe(rec: dict) -> dict:
    info = {"attributes": {}}
    for aid, val in rec.items():
        info["attributes"][f"0x{aid:04x} {ATTR_NAMES.get(aid, '')}".strip()] = _jsonable(val)

    classes = rec.get(0x0001) or []
    info["service_classes"] = [str(c) for c in classes if isinstance(c, _uuid.UUID)]
    info["service_name"] = rec.get(0x0100)

    # ProtocolDescriptorList -> RFCOMM channel / L2CAP PSM
    rfcomm, psm, stack = None, None, []
    pdl = rec.get(0x0004)
    if isinstance(pdl, list):
        for layer in pdl:
            if not isinstance(layer, list) or not layer:
                continue
            proto = layer[0]
            if not isinstance(proto, _uuid.UUID):
                continue
            pid = (proto.int >> 96) & 0xFFFFFFFF
            stack.append(PROTO_NAMES.get(pid, f"0x{pid:04x}"))
            if pid == 0x0003 and len(layer) > 1 and isinstance(layer[1], int):
                rfcomm = layer[1]
            if pid == 0x0100 and len(layer) > 1 and isinstance(layer[1], int):
                psm = layer[1]
    info["protocol_stack"] = stack
    info["rfcomm_channel"] = rfcomm
    info["l2cap_psm"] = psm
    return info


def _jsonable(v):
    if isinstance(v, _uuid.UUID):
        return str(v)
    if isinstance(v, bytes):
        return v.hex()
    if isinstance(v, list):
        return [_jsonable(x) for x in v]
    return v


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("address", help="Bluetooth MAC of the target device")
    ap.add_argument("--json", metavar="PATH", help="also write raw decoded records as JSON")
    ap.add_argument("--timeout", type=float, default=15.0)
    args = ap.parse_args()

    try:
        records = sdp_query(args.address, timeout=args.timeout)
    except OSError as e:
        import errno as _errno
        print(f"[!] could not reach {args.address}: {e}", file=sys.stderr)
        if e.errno in (_errno.EHOSTDOWN, _errno.ETIMEDOUT, _errno.ENOTCONN, _errno.EALREADY):
            print("""
    The device is not answering page scans. For earbuds, the usual cause is
    NOT that they are in the case -- it is that they are already connected to
    another host. A TWS earbud holding an active link to its phone stops being
    connectable from anywhere else.

    To free it up, in order of preference:
      1. On the phone, disconnect the earbuds (Settings > Bluetooth > the
         device > Disconnect), or turn the phone's Bluetooth off.
      2. Or put the earbuds into pairing mode (hold the case button) so they
         page-scan again.
      3. Confirm they are reachable from here with:
             bluetoothctl scan on      # the MAC should appear with an RSSI
""", file=sys.stderr)
        elif e.errno == _errno.ECONNREFUSED:
            print("    The device is reachable but refused SDP (PSM 1).", file=sys.stderr)
        return 1
    except Exception as e:  # noqa: BLE001
        print(f"[!] SDP query failed: {e}", file=sys.stderr)
        return 1

    decoded = []
    print(f"SDP records from {args.address}: {len(records)}\n")
    for n, rec in enumerate(records):
        if not isinstance(rec, list):
            continue
        d = describe(decode_record(rec))
        decoded.append(d)
        print(f"--- record {n} ---")
        if d["service_name"]:
            print(f"  ServiceName      : {d['service_name']}")
        for c in d["service_classes"]:
            print(f"  ServiceClass     : {c}")
        if d["protocol_stack"]:
            print(f"  ProtocolStack    : {' / '.join(d['protocol_stack'])}")
        if d["rfcomm_channel"] is not None:
            print(f"  >>> RFCOMM CHANNEL: {d['rfcomm_channel']}")
        if d["l2cap_psm"] is not None:
            print(f"  L2CAP PSM        : {d['l2cap_psm']}")
        print()

    if args.json:
        with open(args.json, "w") as fh:
            json.dump(decoded, fh, indent=2)
        print(f"[+] wrote {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
