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
    EncoLinkReassembler,
    FRAMES_BY_NAME,
    REGISTRY,
    decode_ch15,
    decode_ch17_stream,
    encode_frame,
    parse_enco_link,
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
    # connected_hosts is a VERIFIED device->host push (not a command we send) -> the
    # encoder must refuse to emit it, never guess a host->device frame. (All former
    # confidence:unknown stubs have since been resolved to implementable opcodes.)
    assert FRAMES_BY_NAME["connected_hosts"]["confidence"] == "verified"
    try:
        encode_frame("connected_hosts", b"\x01")
    except EncoderRefused:
        pass
    else:
        raise AssertionError("encoder emitted bytes for a non-host->device frame")


def test_encoder_refuses_implementable_mined_opcodes():
    # EXP-0012 mined opcodes are IMPLEMENTABLE (recovered from the app) but NOT
    # verified on the wire -> the encoder must still refuse to emit them.
    for name in ("eq_custom", "game_mode", "find_mode", "spatial_audio_set",
                 "key_functions_set", "key_functions_get"):
        entry = FRAMES_BY_NAME[name]
        assert entry["confidence"] == "implementable"
        assert entry.get("capture_ref") is None
        assert isinstance(entry["cmd"], int)        # opcode is known
        try:
            encode_frame(name, b"\x01")
        except EncoderRefused:
            pass
        else:
            raise AssertionError(f"encoder emitted an unverified opcode {name}")


def test_encoder_refuses_a_device_to_host_push():
    # connected_hosts (cmd 0x0204) is a verified DEVICE->HOST push, not a
    # command we send; the encoder must refuse to emit it as a host->device frame.
    try:
        encode_frame("connected_hosts")
    except EncoderRefused:
        pass
    else:
        raise AssertionError("encoder emitted a device->host push as a command")


def test_encoder_builds_verified_ch15_anc_set_and_roundtrips():
    # anc_set (ch15 SET 0x0404) is VERIFIED host->device (EXP-0009); the encoder
    # must now build it and it must round-trip through the decoder.
    assert FRAMES_BY_NAME["anc_set"]["confidence"] == "verified"
    frame = encode_frame("anc_set", bytes([0x01, 0x01, 0x02]), seq=1)
    assert frame.hex(" ") == "aa 0a 00 00 04 04 01 03 00 01 01 02"
    p = parse_enco_link(frame)[0]
    assert p.valid and p.cmd == 0x0404 and p.seq == 1
    assert p.payload == bytes([0x01, 0x01, 0x02])


def test_registry_transport_and_todo_stubs_present():
    assert REGISTRY["transport"] == "rfcomm-classic"
    # GETs verified on the wire (EXP-0016) carry a capture_ref and confidence verified.
    for name in ("firmware_get", "battery_get", "eq_mode_get", "triangle_get"):
        assert FRAMES_BY_NAME[name]["confidence"] == "verified"
        assert FRAMES_BY_NAME[name].get("capture_ref") is not None
        assert isinstance(FRAMES_BY_NAME[name]["cmd"], int)
    # SET-side mined opcodes stay implementable (not yet verified) with a known cmd.
    for name in ("game_mode", "spatial_audio_set", "key_functions_set"):
        assert FRAMES_BY_NAME[name]["confidence"] == "implementable"
        assert FRAMES_BY_NAME[name].get("capture_ref") is None
    # eq_mode was promoted to verified on the wire (EXP-0017)
    assert FRAMES_BY_NAME["eq_mode"]["confidence"] == "verified"


# ---------------------------------------------------------------------------
# Enco-link two-layer parser (link framing + packet layer + reassembly).
# These pin the CORRECTED model: the old codec hard-coded 04 02 as a static
# header; it is really command 0x0204 (LE) in the packet layer.
# ---------------------------------------------------------------------------
def test_enco_link_parses_the_verified_ch15_capture():
    # Same bytes as CH15, re-read under the two-layer model.
    pkts = parse_enco_link(CH15)
    assert len(pkts) == 1
    p = pkts[0]
    assert p.valid
    assert p.cmd == 0x0204          # NOT a static header; it's the command
    assert p.seq == 0x01
    assert p.plen == 0x2F           # 47
    assert len(p.payload) == 47
    assert p.is_response is False
    assert p.group == 0x0200
    assert p.payload[0] == 0x06     # multi-connect sub-opcode
    assert p.payload[1] == 0x02     # device count


def test_enco_link_response_bit_is_decoded():
    # A 0x8100 identity response: AA 07 00 00 00 81 03 00 00 (empty payload).
    frame = bytes.fromhex("aa 07 00 00 00 81 03 00 00".replace(" ", ""))
    p = parse_enco_link(frame)[0]
    assert p.cmd == 0x8100
    assert p.is_response is True
    assert p.request_cmd == 0x0100
    assert p.seq == 0x03
    assert p.plen == 0 and p.payload == b""


def test_enco_link_two_packets_in_one_buffer():
    a = bytes.fromhex("aa0700000001010000")   # cmd 0x0100 seq1 empty
    b = bytes.fromhex("aa0700000002020000")   # cmd 0x0200 seq2 empty
    pkts = parse_enco_link(a + b)
    assert [p.cmd for p in pkts] == [0x0100, 0x0200]
    assert [p.seq for p in pkts] == [1, 2]


def test_enco_link_reassembles_across_reads_split_mid_frame():
    frame = bytes.fromhex("aa0700000001010000")
    r = EncoLinkReassembler()
    assert r.feed(frame[:4]) == []          # header split: nothing complete yet
    out = r.feed(frame[4:])                 # rest arrives
    assert len(out) == 1 and out[0].cmd == 0x0100


def test_enco_link_multibyte_leb128_length():
    # A packet whose length needs a 2-byte LEB128 (>127 following bytes).
    # payload of 200 bytes -> packet 205 -> link body 207 -> LEB128 = cf 01.
    payload = bytes(range(256))[:200]
    packet = bytes([0x0c, 0x01, 0x05, len(payload) & 0xFF, len(payload) >> 8]) + payload
    body = bytes([0x00, 0x00]) + packet     # ctrl=0, reserved=0
    assert len(body) == 207
    frame = b"\xaa" + bytes([(207 & 0x7F) | 0x80, 207 >> 7]) + body
    p = parse_enco_link(frame)[0]
    assert p.cmd == 0x010C
    assert p.plen == 200
    assert p.payload == payload
    assert p.fragments == 1


def test_enco_link_fsn_fragment_reassembly():
    # Split a 10-byte packet across two FSN fragments (first=1, last=3), each
    # carrying a fragment-index byte after the reserved byte.
    packet = bytes.fromhex("0c01050500") + bytes.fromhex("0102030405")  # 10 bytes
    half1, half2 = packet[:6], packet[6:]
    # first fragment: ctrl=0x01, reserved=0x00, fragidx=0x00, chunk=half1
    body1 = bytes([0x01, 0x00, 0x00]) + half1
    f1 = b"\xaa" + bytes([len(body1)]) + body1
    # last fragment: ctrl=0x03, reserved=0x00, fragidx=0x01, chunk=half2
    body2 = bytes([0x03, 0x00, 0x01]) + half2
    f2 = b"\xaa" + bytes([len(body2)]) + body2
    r = EncoLinkReassembler()
    assert r.feed(f1) == []                 # first fragment: nothing yet
    out = r.feed(f2)                        # last fragment completes it
    assert len(out) == 1
    p = out[0]
    assert p.fragments == 2
    assert p.cmd == 0x010C
    assert p.plen == 5
    assert p.payload == bytes.fromhex("0102030405")


def test_enco_link_0x811e_regression_the_old_parser_misread():
    # EXP-0011 ground truth: the 0x811E ear-scan response has link header
    # `aa b7 01 00 00 1e 81 ...` — a 2-BYTE LEB128 length of 183. The old
    # 1-byte-length parser read 0xb7=183 as the length and misaligned every
    # field, yielding the phantom cmd=0x1e00 / plen=45064. The corrected parser
    # must recover cmd=0x811E, plen=176. (Real ear-scan payload bytes live only
    # in the gitignored raw capture; a dummy payload is used here.)
    plen = 176
    packet = bytes([0x1e, 0x81, 0x02, plen & 0xFF, plen >> 8]) + bytes(plen)
    body = bytes([0x00, 0x00]) + packet            # ctrl=0, reserved=0
    assert len(body) == 183                        # forces a 2-byte LEB128
    frame = b"\xaa" + bytes([(183 & 0x7F) | 0x80, 183 >> 7]) + body
    assert frame[:7].hex(" ") == "aa b7 01 00 00 1e 81"   # the exact on-wire header
    p = parse_enco_link(frame)[0]
    assert p.valid
    assert p.cmd == 0x811E
    assert p.is_response is True
    assert p.request_cmd == 0x011E
    assert p.seq == 0x02
    assert p.plen == 176
    assert len(p.payload) == 176
    assert p.fragments == 1


def test_enco_link_truncated_tail_waits_not_drops():
    # A complete packet followed by the start of another: only the first emits,
    # the partial tail is retained (no silent drop, no over-read).
    whole = bytes.fromhex("aa0700000001010000")   # cmd 0x0100 seq1 empty
    second = bytes.fromhex("aa0700000202020000")   # cmd 0x0202 seq2 empty
    r = EncoLinkReassembler()
    out = r.feed(whole + second[:3])        # second frame only 3 bytes in
    assert len(out) == 1 and out[0].cmd == 0x0100
    out2 = r.feed(second[3:])               # finish 2nd frame
    assert len(out2) == 1 and out2[0].cmd == 0x0202


def test_enco_link_resyncs_on_leading_garbage():
    frame = bytes.fromhex("aa0700000001010000")
    pkts = parse_enco_link(b"\xde\xad" + frame)
    assert pkts[0].valid is False and "resync" in pkts[0].note
    assert pkts[1].cmd == 0x0100


def test_enco_link_rejects_short_packet_without_fabricating():
    # A link frame whose packet chunk is < 5 bytes must be flagged, not decoded.
    body = bytes([0x00, 0x00]) + bytes([0x01, 0x02])   # 2-byte chunk
    frame = b"\xaa" + bytes([len(body)]) + body
    p = parse_enco_link(frame)[0]
    assert p.valid is False
    assert "header" in p.note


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
