#!/usr/bin/env python3
"""Find the original high-resolution file behind an Instagram reel copy.

  python3 find_master.py --reel media/CODE.mp4 --search "/Volumes/Drive/Edits" ~/Downloads [--tol 0.6]

Probes every video under the search folders (cached in .probe-cache.json next
to this script's working dir), keeps files whose duration is within --tol
seconds of the reel, then compares 4 grayscale frames (at 20/45/70/90 % of
the length). Lower score = closer; under ~8 is usually the same edit, 8-20
a near version (check by eye), above that a different video.
Read-only: it never moves or changes the files it searches.
Limit: frames are compared at 9:16, so it finds originals that are vertical
edits of the same cut; a landscape master that was cropped into the reel will
score poorly, and that one needs an eye check.
"""
import argparse
import json
import os
import subprocess

VIDEO = (".mp4", ".mov", ".m4v")


def probe(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height:format=duration", "-of", "json", f],
                       capture_output=True, text=True, timeout=60)
    j = json.loads(r.stdout or "{}")
    st = (j.get("streams") or [{}])[0]
    return {"d": float(j.get("format", {}).get("duration", 0) or 0), "w": st.get("width"), "h": st.get("height")}


def frames(f, d):
    out = []
    for t in (0.2, 0.45, 0.7, 0.9):
        try:
            b = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(d * t), "-i", f, "-frames:v", "1",
                                "-vf", "scale=36:64,format=gray", "-f", "rawvideo", "-"],
                               capture_output=True, timeout=120).stdout
        except subprocess.TimeoutExpired:
            b = b""
        out.append(b)
    return out


def diff(a, b):
    s = n = 0
    for x, y in zip(a, b):
        if len(x) != len(y) or not x:
            return 999.0
        s += sum(abs(p - q) for p, q in zip(x, y))
        n += len(x)
    return s / n


ap = argparse.ArgumentParser()
ap.add_argument("--reel", required=True)
ap.add_argument("--search", nargs="+", required=True)
ap.add_argument("--tol", type=float, default=0.6)
ap.add_argument("--cache", default=".probe-cache.json")
a = ap.parse_args()

cache = json.load(open(a.cache)) if os.path.exists(a.cache) else {}
seen = set()
for root in a.search:
    for dp, dn, fn in os.walk(os.path.expanduser(root)):
        dn[:] = [d for d in dn if not d.startswith(".")]
        for f in fn:
            if f.lower().endswith(VIDEO) and not f.startswith("._"):
                p = os.path.join(dp, f)
                try:
                    st = os.stat(p)
                except OSError:  # broken link or vanished file
                    continue
                seen.add(p)
                sig = [st.st_size, int(st.st_mtime)]
                if cache.get(p, {}).get("sig") != sig:  # new or changed file
                    try:
                        cache[p] = probe(p)
                    except Exception:
                        cache[p] = {"d": 0}
                    cache[p]["sig"] = sig
json.dump(cache, open(a.cache, "w"))

rd = probe(a.reel)["d"]
ref = frames(a.reel, rd)
cands = [(p, i) for p, i in cache.items() if p in seen and abs(i.get("d", 0) - rd) <= a.tol]
scored = sorted(((diff(ref, frames(p, i["d"])), p, i) for p, i in cands), key=lambda x: x[0])
print("reel %.2fs, %d candidates within %.1fs" % (rd, len(cands), a.tol))
for s, p, i in scored[:5]:
    print("%6.1f  %.2fs %sx%s  %s" % (s, i["d"], i.get("w"), i.get("h"), p))
