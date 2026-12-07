#!/usr/bin/env python3
"""Decompile selected packages of an APK to text with androguard (DAD).

Pure-Python: needs no Java, no jadx, no Android SDK. Writes one .txt per class
under an output dir, mirroring the package path. Read-only on the APK.

Usage:
    python3 tools/decompile_pkg.py research/apk/com.oplus.melody.apk \
        --pkg com/oplus/melody/btsdk --out research/decompiled/melody
"""
import argparse, os, sys, time

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("apk")
    ap.add_argument("--pkg", nargs="+", required=True, help="package path prefixes, slash form")
    ap.add_argument("--out", required=True)
    ap.add_argument("--max", type=int, default=100000)
    a = ap.parse_args()

    from androguard.misc import AnalyzeAPK
    t0 = time.time()
    print(f"[.] analyzing {a.apk} (this can take a minute)...", file=sys.stderr)
    apk, dexes, dx = AnalyzeAPK(a.apk)
    print(f"[+] analyzed in {time.time()-t0:.0f}s", file=sys.stderr)

    prefixes = tuple("L" + p for p in a.pkg)
    n = 0
    for c in dx.get_classes():
        name = c.name  # e.g. Lcom/oplus/melody/btsdk/...;
        if not name.startswith(prefixes):
            continue
        rel = name[1:-1]  # strip L and ;
        path = os.path.join(a.out, rel + ".txt")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        try:
            src = c.get_class().get_source()
        except Exception as e:  # noqa
            src = f"// decompile failed: {e}\n"
        with open(path, "w") as fh:
            fh.write(src or "// (no source)\n")
        n += 1
        if n >= a.max:
            break
        if n % 25 == 0:
            print(f"    {n} classes...", file=sys.stderr)
    print(f"[+] wrote {n} classes to {a.out}", file=sys.stderr)

if __name__ == "__main__":
    main()
