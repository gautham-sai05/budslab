#!/usr/bin/env python3
"""Fast string+class triage of an APK's DEX without a full decompile.

Lists classes whose names match a pattern and extracts printable strings near
a keyword, so protocol-relevant classes can be found before the (slow) full
androguard decompile. Read-only; operates on a local APK file only.

Usage:
    python3 tools/apk_grep.py research/apk/com.oplus.melody.apk --classes spp command enco
    python3 tools/apk_grep.py research/apk/com.oplus.melody.apk --strings 0000079a anc
"""
import argparse, re, sys, zipfile

def dex_blob(path):
    z = zipfile.ZipFile(path)
    return b"".join(z.read(n) for n in z.namelist() if n.endswith(".dex"))

def find_classes(blob, pats):
    # DEX type descriptors look like Lcom/oplus/melody/.../Foo;
    found = set()
    for m in re.finditer(rb"L[a-zA-Z0-9_/$]+;", blob):
        s = m.group().decode("latin1")
        low = s.lower()
        if any(p.lower() in low for p in pats):
            found.add(s)
    return sorted(found)

def find_strings(blob, pats, ctx=48):
    out = []
    low = blob.lower()
    for p in pats:
        pb = p.lower().encode()
        start = 0
        while True:
            i = low.find(pb, start)
            if i < 0: break
            seg = blob[max(0,i-ctx):i+len(pb)+ctx]
            printable = re.sub(rb"[^\x20-\x7e]", b".", seg).decode("latin1")
            out.append((p, printable))
            start = i + len(pb)
    return out

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("apk")
    ap.add_argument("--classes", nargs="*", default=[])
    ap.add_argument("--strings", nargs="*", default=[])
    ap.add_argument("--limit", type=int, default=80)
    a = ap.parse_args()
    blob = dex_blob(a.apk)
    if a.classes:
        cls = find_classes(blob, a.classes)
        print(f"# {len(cls)} matching classes (showing {min(len(cls),a.limit)}):")
        for c in cls[:a.limit]: print(c)
    if a.strings:
        for p, s in find_strings(blob, a.strings)[:a.limit]:
            print(f"[{p}] {s}")
