#!/usr/bin/env python3
"""BudsLab daemon — local control service for the OnePlus Buds 4.

A small, dependency-free backend that:
  * opens the vendor "enco link" RFCOMM channel to the earbuds (Linux: BlueZ
    AF_BLUETOOTH; Windows: AF_BTH — see transport note),
  * holds one connection and polls verified state (battery, firmware, ANC, EQ,
    multipoint, gestures),
  * exposes a localhost JSON API and serves the premium web UI in ./web,
  * emits ONLY protocol-verified commands. Unverified opcodes are never sent;
    the UI renders them as explicitly "unverified" and the API refuses them.

This is a companion app for hardware you own. It performs no authentication
bypass of anyone else's device and contains no audio-capture functionality.

Run:  python3 desktop/budslabd.py --mac 88:92:CC:EF:90:33
Then open http://127.0.0.1:8777
"""
from __future__ import annotations
import argparse, json, os, socket, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "protocol"))
from codec import build_enco_link, EncoLinkReassembler  # noqa: E402

CH15 = 15

# Verified command/response opcodes (see protocol/registry.yaml). The daemon
# will only ever transmit these. Anything else is refused.
VERIFIED_SET = {0x0404, 0x0406, 0x0400}            # ANC, EQ preset, find-me
VERIFIED_GET = {0x0100, 0x0103, 0x0105, 0x0106, 0x010C, 0x010D, 0x010F,
                0x0112, 0x0114, 0x011C, 0x0108}


# --------------------------------------------------------------------------- #
# Transport                                                                   #
# --------------------------------------------------------------------------- #
def open_rfcomm(mac: str, channel: int = CH15, timeout: float = 12.0):
    """Open the vendor RFCOMM channel. Linux uses BlueZ AF_BLUETOOTH; Windows
    uses AF_BTH (scaffold — see desktop/transport/windows.py)."""
    if sys.platform.startswith("linux"):
        s = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
        s.settimeout(timeout)
        s.connect((mac, channel))
        return s
    if sys.platform.startswith("win"):
        # Windows: winsock AF_BTH + BTHPROTO_RFCOMM (ctypes). Untested here.
        from transport import windows as win_tp
        return win_tp.connect(mac, channel, timeout)
    raise NotImplementedError(f"no transport for platform {sys.platform!r}")


# --------------------------------------------------------------------------- #
# Connection manager                                                          #
# --------------------------------------------------------------------------- #
class Buds:
    """Owns one RFCOMM connection; serialises request/response; caches state."""

    def __init__(self, mac: str):
        self.mac = mac
        self._sock = None
        self._reasm = EncoLinkReassembler()
        self._seq = 1
        self._lock = threading.Lock()
        self.connected = False
        self.state = {"connected": False, "mac": mac}
        self.last_error = None

    # -- low level -------------------------------------------------------- #
    def _txn(self, cmd: int, payload: bytes = b"", want_resp: int | None = None,
             listen: float = 1.2):
        """Send one frame, collect frames for `listen` s, return the first
        packet whose cmd == want_resp (default: cmd|0x8000)."""
        if want_resp is None:
            want_resp = cmd | 0x8000
        with self._lock:
            if self._sock is None:
                raise RuntimeError("not connected")
            self._sock.settimeout(8.0)
            self._sock.send(build_enco_link(cmd, self._seq, payload))
            self._seq = (self._seq + 1) & 0xFF
            got = None
            self._sock.settimeout(listen)
            end = time.time() + listen
            try:
                while time.time() < end:
                    data = self._sock.recv(4096)
                    if not data:
                        break
                    for p in self._reasm.feed(data):
                        if p.valid and p.cmd == want_resp and got is None:
                            got = p
            except socket.timeout:
                pass
            return got

    def get(self, cmd: int):
        if cmd not in VERIFIED_GET:
            raise ValueError(f"refused: GET 0x{cmd:04x} is not verified")
        return self._txn(cmd, bytes([0x01, 0x01]))

    def set(self, cmd: int, payload: bytes):
        if cmd not in VERIFIED_SET:
            raise ValueError(f"refused: SET 0x{cmd:04x} is not verified")
        return self._txn(cmd, payload)

    # -- lifecycle -------------------------------------------------------- #
    def connect_loop(self):
        """Background: establish + hold the connection; reconnect on drop.
        The classic page-accept window is intermittent, so connecting retries."""
        while True:
            if self._sock is None:
                try:
                    self._sock = open_rfcomm(self.mac)
                    self._reasm = EncoLinkReassembler()
                    self._seq = 1
                    self._txn(0x0100)  # handshake/identity
                    self.connected = True
                    self.last_error = None
                except Exception as e:  # noqa: BLE001
                    self.last_error = str(e)
                    self._sock = None
                    self.connected = False
                    time.sleep(3)
                    continue
            try:
                self._poll()
                time.sleep(4)
            except Exception as e:  # noqa: BLE001
                self.last_error = f"poll: {e}"
                try:
                    self._sock.close()
                except OSError:
                    pass
                self._sock = None
                self.connected = False
                time.sleep(2)

    def _poll(self):
        st = {"connected": True, "mac": self.mac, "ts": int(time.time())}
        # battery (per-bud): [status, count, {id,pct}...]
        p = self.get(0x0106)
        if p and len(p.payload) >= 2:
            buds = {}
            body = p.payload[2:]
            for i in range(0, len(body) - 1, 2):
                buds[body[i]] = body[i + 1]
            st["battery"] = {"left": buds.get(0x01), "right": buds.get(0x02)}
        # firmware
        p = self.get(0x0105)
        if p and len(p.payload) >= 2:
            st["firmware"] = bytes(p.payload[2:]).decode("ascii", "replace")
        # ANC state (readback): [status, subType, len, value, ...]
        p = self.get(0x010C)
        if p and len(p.payload) >= 4:
            st["anc_raw"] = p.payload.hex(" ")
            st["anc_value"] = p.payload[3]
        # EQ preset
        p = self.get(0x010F)
        if p and len(p.payload) >= 2:
            st["eq_mode"] = p.payload[1]
        # ZenMode
        p = self.get(0x0114)
        if p and len(p.payload) >= 2:
            st["zenmode"] = p.payload[1]
        self.last_error = None
        self.state = st

    # -- high-level controls (verified only) ------------------------------ #
    ANC_LEVELS = {"low": 0x04, "normal": 0x10, "high": 0x08, "dynamic": 0x20}
    ANC_MODES = {"off": 0x01, "transparency": 0x04, "anc": 0x02, "adaptive": 0x08}

    def set_anc(self, value: int):
        return self.set(0x0404, bytes([0x01, 0x01, value & 0xFF]))

    def set_eq(self, mode_type: int):
        return self.set(0x0406, bytes([mode_type & 0xFF, 0x01]))

    def find(self, on: bool):
        return self.set(0x0400, bytes([0x01, 0x01, 0x01 if on else 0x00]))


# --------------------------------------------------------------------------- #
# HTTP API + static UI                                                        #
# --------------------------------------------------------------------------- #
class Handler(BaseHTTPRequestHandler):
    buds: Buds = None  # set on the server
    webroot = os.path.join(HERE, "web")

    def log_message(self, *a):  # quiet
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/state":
            return self._json(self.buds.state | {"last_error": self.buds.last_error})
        # static files
        path = self.path.split("?")[0]
        if path in ("/", ""):
            path = "/index.html"
        fp = os.path.normpath(os.path.join(self.webroot, path.lstrip("/")))
        if not fp.startswith(self.webroot) or not os.path.isfile(fp):
            return self._json({"error": "not found"}, 404)
        ctype = {".html": "text/html", ".css": "text/css", ".js": "application/javascript",
                 ".svg": "image/svg+xml", ".png": "image/png"}.get(os.path.splitext(fp)[1], "text/plain")
        with open(fp, "rb") as f:
            body = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        ln = int(self.headers.get("Content-Length", 0))
        try:
            req = json.loads(self.rfile.read(ln) or b"{}")
        except json.JSONDecodeError:
            return self._json({"error": "bad json"}, 400)
        b = self.buds
        try:
            if self.path == "/api/anc":
                v = req.get("value")
                if v is None:
                    v = b.ANC_LEVELS.get(req.get("level")) or b.ANC_MODES.get(req.get("mode"))
                if v is None:
                    return self._json({"error": "need value|level|mode"}, 400)
                b.set_anc(int(v)); return self._json({"ok": True})
            if self.path == "/api/eq":
                b.set_eq(int(req["mode"])); return self._json({"ok": True})
            if self.path == "/api/find":
                b.find(bool(req.get("on", True))); return self._json({"ok": True})
        except Exception as e:  # noqa: BLE001
            return self._json({"error": str(e)}, 400)
        return self._json({"error": "unknown endpoint"}, 404)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mac", default=os.environ.get("BUDSLAB_MAC", "88:92:CC:EF:90:33"))
    ap.add_argument("--port", type=int, default=8777)
    ap.add_argument("--host", default="127.0.0.1",
                    help="bind address; use 0.0.0.0 to reach the UI from your phone over LAN "
                         "(WARNING: exposes the control API to everyone on the network)")
    a = ap.parse_args()
    buds = Buds(a.mac)
    threading.Thread(target=buds.connect_loop, daemon=True).start()
    Handler.buds = buds
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    shown = "127.0.0.1" if a.host in ("127.0.0.1", "localhost") else a.host
    print(f"[budslabd] UI → http://{shown}:{a.port}  (target {a.mac})")
    if a.host not in ("127.0.0.1", "localhost"):
        print("[budslabd] WARNING: bound to a non-local address — the control API is reachable by "
              "anyone on this network. Use only on a trusted LAN.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
