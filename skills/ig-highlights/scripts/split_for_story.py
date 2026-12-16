#!/usr/bin/env python3
"""Make story-ready copies of videos: 9:16, H.264/AAC, 3-60 s per part.

  python3 split_for_story.py --out stories IN.mp4 [IN2.mp4 ...]

A video up to 59.5 s is re-encoded once. A longer one is cut into 59.5 s parts
plus the rest. If the rest would be under 3 s (too short for a story), the
part before it is shortened so the last part is exactly 3 s: nothing is
dropped. Output names: <stem>_p1.mp4, <stem>_p2.mp4 ...
Landscape sources are fitted onto a 1080x1920 frame (blurred fill), never
cropped, so nothing important is cut off without a human choosing the crop.
"""
import argparse
import json
import os
import subprocess

MAX, MIN = 59.5, 3.0  # 59.5 leaves room for encoder rounding under the 60 s limit


def dur(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", f],
                       capture_output=True, text=True)
    return float(json.loads(r.stdout)["format"]["duration"])


def has_audio(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                        "-of", "csv=p=0", f], capture_output=True, text=True)
    return bool(r.stdout.strip())


VF = ("[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=20:2[bg];"
      "[0:v]scale=1080:1920:force_original_aspect_ratio=decrease[fg];"
      "[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1,fps=30[v]")


def encode(src, start, length, dst):
    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", "%.3f" % start, "-t", "%.3f" % length, "-i", src]
    if not has_audio(src):
        cmd += ["-f", "lavfi", "-t", "%.3f" % length, "-i", "anullsrc=r=44100:cl=stereo"]
    cmd += ["-filter_complex", VF, "-map", "[v]", "-map", "0:a:0" if has_audio(src) else "1:a:0",
            "-c:v", "libx264", "-preset", "medium", "-crf", "23", "-maxrate", "8M", "-bufsize", "16M", "-pix_fmt", "yuv420p", "-profile:v", "high",
            "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-movflags", "+faststart", "-shortest", dst]
    subprocess.run(cmd, check=True)


ap = argparse.ArgumentParser()
ap.add_argument("--out", default="stories")
ap.add_argument("inputs", nargs="+")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
failed, used = 0, set()
for src in a.inputs:
    d = dur(src)
    stem = os.path.splitext(os.path.basename(src))[0]
    base, n = stem, 2
    while stem in used:  # two inputs with the same file name from different folders
        stem, n = "%s-%d" % (base, n), n + 1
    used.add(stem)
    cuts, t = [], 0.0
    while d - t > MAX:
        cuts.append((t, MAX))
        t += MAX
    rest = d - t
    if 0.05 < rest < MIN and cuts:
        s0, _ = cuts[-1]
        cuts[-1] = (s0, MAX - (MIN - rest))
        t, rest = d - MIN, MIN
    if not cuts and rest < MIN:
        print("SKIPPED %s: only %.1f s; stories need at least 3 s" % (src, rest))
        used.discard(stem)
        failed += 1
        continue
    if rest >= MIN:
        cuts.append((t, rest))
    for i, (s, l) in enumerate(cuts, 1):
        dst = os.path.join(a.out, "%s_p%d.mp4" % (stem, i))
        encode(src, s, l, dst)
        print("%s  %.1f-%.1f s -> %s (%.1f MB)" % (stem, s, s + l, dst, os.path.getsize(dst) / 1e6))
if failed:
    raise SystemExit("%d input(s) skipped" % failed)
