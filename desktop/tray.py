#!/usr/bin/env python3
"""BudsLab tray launcher — starts the daemon and opens the UI.

If `pystray` + `Pillow` are installed it shows a menu-bar / system-tray icon
(Open, Quit) with a live battery tooltip; otherwise it runs headless and just
opens the browser. Works the same on Arch/Linux and Windows.

    python3 desktop/tray.py --mac 88:92:CC:EF:90:33
"""
from __future__ import annotations
import argparse, os, sys, threading, time, webbrowser
from http.server import ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import budslabd  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mac", default=os.environ.get("BUDSLAB_MAC", "88:92:CC:EF:90:33"))
    ap.add_argument("--port", type=int, default=8777)
    ap.add_argument("--host", default="127.0.0.1",
                    help="0.0.0.0 to allow phone/LAN access (exposes the API on the network)")
    a = ap.parse_args()

    buds = budslabd.Buds(a.mac)
    threading.Thread(target=buds.connect_loop, daemon=True).start()
    budslabd.Handler.buds = buds
    srv = ThreadingHTTPServer((a.host, a.port), budslabd.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    shown = "127.0.0.1" if a.host in ("127.0.0.1", "localhost") else a.host
    url = f"http://{shown}:{a.port}"
    print(f"[BudsLab] {url}  (target {a.mac})")
    webbrowser.open(url)

    try:
        import pystray  # type: ignore
        from PIL import Image, ImageDraw  # type: ignore
    except Exception:
        print("[BudsLab] tray icon needs `pystray` + `Pillow`; running headless. Ctrl-C to quit.")
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            return

    def icon_img():
        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse((12, 8, 34, 40), fill=(246, 248, 252, 255))
        d.ellipse((30, 8, 52, 40), fill=(223, 232, 247, 255))
        d.rectangle((20, 34, 26, 56), fill=(246, 248, 252, 255))
        return img

    def title():
        b = buds.state.get("battery") or {}
        if not buds.connected:
            return "BudsLab — connecting…"
        return f"BudsLab — L {b.get('left','–')}%  R {b.get('right','–')}%"

    ico = pystray.Icon("budslab", icon_img(), title(),
                       menu=pystray.Menu(
                           pystray.MenuItem("Open BudsLab", lambda: webbrowser.open(url)),
                           pystray.MenuItem("Quit", lambda ic: ic.stop())))

    def updater():
        while True:
            try:
                ico.title = title()
            except Exception:
                pass
            time.sleep(5)
    threading.Thread(target=updater, daemon=True).start()
    ico.run()


if __name__ == "__main__":
    main()
