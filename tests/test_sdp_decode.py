"""Offline tests for the SDP data-element decoder.

These validate the decoder against hand-built records matching the
Bluetooth Core spec encoding, so the tool is trustworthy before it is
ever pointed at real hardware.
"""
import os
import sys
import uuid

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))

from sdp_browse import (  # noqa: E402
    decode_record,
    de_seq,
    de_uuid16,
    de_uuid128,
    describe,
    parse_de,
)


def test_uuid16_expands_to_base_uuid():
    val, off = parse_de(de_uuid16(0x110B))
    assert str(val) == "0000110b-0000-1000-8000-00805f9b34fb"
    assert off == 3


def test_uuid128_roundtrip():
    u = uuid.UUID("df21fe2c-2515-4fdb-8886-f12c4d67927c")
    val, _ = parse_de(de_uuid128(u))
    assert val == u


def test_nested_sequence():
    inner = de_seq(de_uuid16(0x0100) + b"\x09\x00\x01")  # L2CAP, uint16 PSM=1
    val, _ = parse_de(de_seq(inner))
    assert isinstance(val, list) and isinstance(val[0], list)
    assert val[0][1] == 1


def test_rfcomm_channel_is_extracted_from_protocol_descriptor_list():
    # ProtocolDescriptorList = ( (L2CAP), (RFCOMM, channel=5) )
    l2cap = de_seq(de_uuid16(0x0100))
    rfcomm = de_seq(de_uuid16(0x0003) + b"\x08\x05")  # uint8 channel 5
    pdl = de_seq(l2cap + rfcomm)
    record_body = b"\x09\x00\x04" + pdl  # attr id 0x0004
    rec, _ = parse_de(de_seq(record_body))
    info = describe(decode_record(rec))
    assert info["rfcomm_channel"] == 5
    assert info["protocol_stack"] == ["L2CAP", "RFCOMM"]


def test_service_name_and_class_decoded():
    name = b"\x25\x04" + b"SPP "              # text string len 4
    cls = de_seq(de_uuid16(0x1101))
    body = b"\x09\x01\x00" + name + b"\x09\x00\x01" + cls
    rec, _ = parse_de(de_seq(body))
    info = describe(decode_record(rec))
    assert info["service_name"] == "SPP "
    assert info["service_classes"] == ["00001101-0000-1000-8000-00805f9b34fb"]


def test_16bit_length_sequence_form():
    big = de_seq(b"\x09\x00\x01" * 100)       # 300 bytes of payload
    assert big[0] == (6 << 3) | 6, "should use the 16-bit length form"
    val, off = parse_de(big)
    assert len(val) == 100
    assert all(v == 1 for v in val)
    assert off == len(big)


if __name__ == "__main__":
    import traceback
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for fn in fns:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except Exception:
            failed += 1
            print(f"FAIL {fn.__name__}")
            traceback.print_exc()
    print(f"\n{len(fns)-failed}/{len(fns)} passed")
    raise SystemExit(1 if failed else 0)
