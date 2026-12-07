"""Offline tests for the OnePlus Buds 4 protocol codec.

These parse the EXACT captured byte sequences recorded on the physical device
on 2026-12-07 (see captures/raw/) and assert the decoder reproduces the
verified ground-truth values. Pure Python, no hardware. Run:

    python3 tests/test_protocol.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "protocol"))

from codec import (  # noqa: E402
    EncoderRefused,
    FRAMES_BY_NAME,
    REGISTRY,
    decode_ch15,
    decode_ch17_stream,
    encode_frame,
)

# Exact captured bytes (captures/raw/, 2026-12-07). Byte-for-byte identical to
# captures/raw/enco_link_idle_2026-12-07.bin and ch17_idle_2026-12-07.bin
# (those live under the gitignored raw/ dir, so the ground truth is inlined).
#
# ch15: aa <len=36> 00 00 04 02 <seq=01> | 2f 00 | 06 02 <MAC1 LE> |
#       0b 'gautham-loq' | <MAC2 LE> | 11 00 00 | 0e 'OnePlus Nord 5'
CH15 = bytes.fromhex(
    "aa 36 00 00 04 02 01 "            # sync, len, header 00 00 04 02, seq=01
    "2f 00 06 02 84 c7 4e 32 35 c0 "   # u16 len, 06 02, MAC1 (LE)
    "0e 02 01 0b 67 61 75 74 68 61 6d 2d 6c 6f 71 "  # 0b 'gautham-loq'
    "b6 ab ec e5 f0 7c "               # MAC2 (LE) = phone
    "11 00 00 0e 4f 6e 65 50 6c 75 73 20 4e 6f 72 64 20 35"  # 0e 'OnePlus Nord 5'
)

# ch17: four concatenated 03 <op> 00 <len> <payload> frames (fromhex ignores
# the spaces).
CH17 = bytes.fromhex(
    "03 01 00 03 75 41 0d "        # op01 len3 payload 75 41 0d
    "03 02 00 06 88 92 cc ef 90 33 "  # op02 len6 bud MAC
    "03 03 00 03 64 64 3c "        # op03 len3 battery 100/100/60
    "03 03 00 03 64 64 3c"         # op03 again
)


def test_ch15_len_field_is_consistent():
    fr = decode_ch15(CH15)
    assert fr.sync == 0xAA
    assert fr.len_field == 0x36                 # 54
    assert fr.len_consistent is True            # len == len(frame) - 2
    assert len(CH15) == 2 + fr.len_field == 56


def test_ch15_header_and_seq_counter():
    fr = decode_ch15(CH15)
    assert fr.header == bytes([0x00, 0x00, 0x04, 0x02])
    assert fr.seq == 1                          # observed 0x01 (then 0x02)


def test_ch15_host_names_extracted():
    fr = decode_ch15(CH15)
    assert fr.host_names == ["gautham-loq", "OnePlus Nord 5"]


def test_ch15_embedded_macs_extracted():
    fr = decode_ch15(CH15)
    # Both paired hosts (multipoint), MACs stored little-endian.
    assert "c0:35:32:4e:c7:84" in fr.host_macs   # workstation BT MAC
    assert "7c:f0:e5:ec:ab:b6" in fr.host_macs   # phone BT MAC


def test_ch17_stream_splits_into_four_frames():
    frames = decode_ch17_stream(CH17)
    assert [f.op for f in frames] == [0x01, 0x02, 0x03, 0x03]
    assert all(f.prefix == 0x03 and f.pad == 0x00 for f in frames)


def test_ch17_mac_extraction():
    frames = decode_ch17_stream(CH17)
    mac_frame = next(f for f in frames if f.op == 0x02)
    assert mac_frame.name == "telemetry_mac"
    assert mac_frame.length == 6
    assert mac_frame.decoded["bud_mac"] == "88:92:cc:ef:90:33"


def test_ch17_battery_decodes_100_100_60():
    frames = decode_ch17_stream(CH17)
    batt = next(f for f in frames if f.op == 0x03)
    assert batt.name == "telemetry_battery"
    assert batt.decoded == {"left": 100, "right": 100, "case": 60}


def test_ch17_op01_payload_preserved_meaning_unknown():
    frames = decode_ch17_stream(CH17)
    f1 = next(f for f in frames if f.op == 0x01)
    assert f1.payload == bytes([0x75, 0x41, 0x0d])
    assert f1.decoded["meaning"] == "unknown"


def test_encoder_roundtrips_a_verified_frame():
    # Re-emitting a verified telemetry frame must reproduce the capture bytes.
    out = encode_frame("telemetry_battery", bytes([0x64, 0x64, 0x3c]))
    assert out == bytes.fromhex("03030003" + "64643c")


def test_encoder_refuses_unverified_frame():
    # anc_mode is a confidence:unknown TODO stub -> must raise, never guess.
    assert FRAMES_BY_NAME["anc_mode"]["confidence"] == "unknown"
    try:
        encode_frame("anc_mode", b"\x01")
    except EncoderRefused:
        pass
    else:
        raise AssertionError("encoder emitted bytes for an unverified frame")


def test_encoder_refuses_unknown_channel15_host_direction():
    # connected_hosts is verified device->host, but host->device framing is
    # UNKNOWN; the encoder must refuse rather than fabricate it.
    try:
        encode_frame("connected_hosts")
    except EncoderRefused:
        pass
    else:
        raise AssertionError("encoder fabricated a channel-15 host->device frame")


def test_registry_transport_and_todo_stubs_present():
    assert REGISTRY["transport"] == "rfcomm-classic"
    for stub in ("anc_mode", "eq", "gesture", "fw_version"):
        assert FRAMES_BY_NAME[stub]["confidence"] == "unknown"
        assert FRAMES_BY_NAME[stub].get("capture_ref") is None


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
    print(f"\n{len(fns) - failed}/{len(fns)} passed")
    raise SystemExit(1 if failed else 0)
