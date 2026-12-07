#!/usr/bin/env python3
"""Extract and decode OnePlus Buds 4 enco-link traffic from an HCI btsnoop log.

Pipeline: tshark reads the btsnoop_hci.log, isolates RFCOMM channel-15 ('enco
link') and channel-17 ('RFCOMM COM') payloads with their HCI direction and
timestamp, then the authoritative protocol/codec.EncoLinkReassembler decodes the
ch15 stream per direction. Each decoded packet is labelled with the command name
from the EXP-0012 mined opcode map, so a feature toggle captured from the stock
app is identified by opcode on sight.

Read-only: it only reads a capture file. Usage:
    python3 tools/hci_enco_extract.py captures/raw/hci/btsnoop_<label>.log
    python3 tools/hci_enco_extract.py <log> --since 0 --only-set
"""
from __future__ import annotations
import argparse, os, subprocess, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "protocol"))
from codec import EncoLinkReassembler  # noqa: E402

# EXP-0012 mined opcode -> name (see docs/HIDDEN_FEATURES.md §0). Response bit
# 0x8000 is masked off before lookup.
OPCODE_NAMES = {
    0x0100: "getRemoteCapability", 0x0101: "getRemoteMTU", 0x0103: "getRemotePID",
    0x0107: "getUpgradeCapability", 0x010C: "getIntelligentNoiseReductionMode",
    0x010D: "getFeatureSwitchStatus", 0x0115: "getHearingEnhancementData",
    0x0118: "getEarRestoreData", 0x011E: "getEarScanData", 0x0126: "getSpineHistoryData",
    0x0127: "getScreenOffBroadcastDelayTime", 0x0129: "getSpineCalibratedState",
    0x012A: "getHeadsetSpatialType", 0x0136: "getLeBrSwitchStateInfo",
    0x0200: "capability/subscribe", 0x0204: "connected_hosts(notify)", 0x0205: "registerNotifyMulti",
    0x0400: "setFindMode", 0x0403: "setSwitchFeature",
    0x0404: "setCurrentNoiseReduction(ANC) [VERIFIED]", 0x0405: "switchCompactnessDetection(fit)",
    0x0406: "setEqMode", 0x0408: "setRelatedDeviceInfo", 0x040D: "processHearingEnhancementDetection",
    0x040E: "sendProcessHearingDetectionData", 0x040F: "setSystemCameraStatus",
    0x0410: "setZenModeCheckInformation", 0x0411: "setEarRestoreData",
    0x0412: "setPersonalizedNoiseReduction", 0x0413: "setHostTriangleInfo",
    0x0414: "setFreeDialogRecoveryTime", 0x0415: "sendProcessEarScanData", 0x0417: "setTone",
    0x0418: "setEqInfo(custom)", 0x0419: "sendHostCapabilitiesToDevice",
    0x041A: "setHighAudioCodecType", 0x041B: "setBassEngineValue", 0x041E: "setSpatialAudioType",
    0x041F: "setDeviceBuildModel", 0x0420: "setGameStatus", 0x0421: "setSpineRangeDetection",
    0x0422: "setHeadsetSpatialType", 0x0423: "setGameSoundTypeEnable", 0x0424: "setLeAudioAction",
    0x0425: "setAISummaryType", 0x0426: "syncAIPromptSound", 0x0427: "setVolumeValueInfo",
    0x0428: "setTranslationAppStatus", 0x0429: "operateMultiConnectHandheldDevice",
    0x042D: "setTapLevelSettingValue", 0x042E: "setVoiceMultiConversationStatus",
    0x0433: "setLeBrSwitchState",
}


def name_for(cmd: int) -> str:
    base = cmd & 0x7FFF
    n = OPCODE_NAMES.get(base)
    if n is None:
        return f"UNKNOWN(group 0x{base & 0x7F00:04x})"
    return ("resp " if cmd & 0x8000 else "") + n


def run_tshark(path: str):
    """Yield (t_rel, direction, channel, payload_bytes) per RFCOMM frame.

    hci_h4.direction: 0 = host->controller (TX, our commands), 1 = controller->host (RX).
    """
    fields = ["-e", "frame.time_relative", "-e", "hci_h4.direction",
              "-e", "btrfcomm.channel", "-e", "btspp.data", "-e", "data.data"]
    cmd = ["tshark", "-r", path, "-Y",
           "btrfcomm.channel==15 || btrfcomm.channel==17",
           "-T", "fields", "-E", "separator=|", *fields]
    out = subprocess.run(cmd, capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"tshark failed: {out.stderr.strip()[:300]}")
    for line in out.stdout.splitlines():
        parts = line.split("|")
        if len(parts) < 5:
            continue
        t, d, ch, spp, dat = parts[0], parts[1], parts[2], parts[3], parts[4]
        hexstr = (spp or dat or "").replace(":", "").strip()
        if not ch or not hexstr:
            continue
        try:
            payload = bytes.fromhex(hexstr)
            yield float(t or 0), int(d or 0), int(ch), payload
        except ValueError:
            continue


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("log")
    ap.add_argument("--since", type=float, default=0.0, help="only frames at/after this t_relative (s)")
    ap.add_argument("--only-set", action="store_true", help="only host->device SET group 0x04xx")
    args = ap.parse_args()

    # One reassembler per (direction) so TX and RX streams don't interleave.
    reasm = {0: EncoLinkReassembler(), 1: EncoLinkReassembler()}
    rows = [r for r in run_tshark(args.log) if r[0] >= args.since]
    ch17_seen = 0
    print(f"# {len(rows)} ch15/17 RFCOMM frames at/after t={args.since}s\n")
    print(f"{'t_rel':>9}  {'dir':<9} {'cmd':<8} {'seq':>3} {'plen':>5}  name  | payload")
    print("-" * 100)
    for t, d, ch, payload in rows:
        if ch == 17:
            ch17_seen += 1
            continue
        for p in reasm[d].feed(payload):
            if not p.valid:
                continue
            if args.only_set and (p.cmd & 0x7F00) != 0x0400:
                continue
            direction = "host->dev" if d == 0 else "dev->host"
            print(f"{t:9.3f}  {direction:<9} 0x{p.cmd:04x}  {p.seq:>3} {p.plen:>5}  "
                  f"{name_for(p.cmd)}  | {p.payload.hex(' ')}")
    if ch17_seen:
        print(f"\n# ({ch17_seen} ch17 telemetry frames skipped; use enco_decode.py for those)")


if __name__ == "__main__":
    main()
