#!/usr/bin/env python3
"""Download Instagram's own copy of reels (and their cover) by shortcode.

  python3 fetch_reel.py --dir media SHORTCODE [SHORTCODE ...]

Works for the account's own reels and for collab reels it can read. A reel
with music added inside Instagram has no media_url: it is reported as
APP SHARE ONLY and skipped. Writes media/<shortcode>.mp4 and .jpg plus
media/fetched.json with duration (ffprobe) and size.
"""
import argparse
import json
import os
import subprocess
import urllib.request

from igapi import get, get_all, ig_user_id, shortcode

ap = argparse.ArgumentParser()
ap.add_argument("--dir", default="media")
ap.add_argument("codes", nargs="+")
a = ap.parse_args()
os.makedirs(a.dir, exist_ok=True)

rows, err = get_all(ig_user_id() + "/media", fields="permalink", limit=100)
if err:
    print("warning: media lookup stopped early:", err.get("message"))
ids = {shortcode(m.get("permalink")): m["id"] for m in rows}
fpath = os.path.join(a.dir, "fetched.json")
done = json.load(open(fpath)) if os.path.exists(fpath) else {}
for code in a.codes:
    mid = code if code.isdigit() else ids.get(code)
    if not mid:
        print(code, "not found on this account (for a collab reel, pass its media id instead)")
        continue
    m = get(mid, fields="media_url,thumbnail_url,permalink")
    if "error" in m:
        print(code, "API error:", m["error"].get("message"))
        continue
    if not m.get("media_url"):
        print(code, "APP SHARE ONLY (no media_url; music added in Instagram)")
        continue
    mp4 = os.path.join(a.dir, code + ".mp4")
    try:
        urllib.request.urlretrieve(m["media_url"], mp4)
        if m.get("thumbnail_url"):
            urllib.request.urlretrieve(m["thumbnail_url"], os.path.join(a.dir, code + ".jpg"))
    except OSError as e:
        print(code, "download failed:", type(e).__name__)
        if os.path.exists(mp4):
            os.remove(mp4)  # never leave a partial file that looks complete
        continue
    pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                         "stream=width,height:format=duration", "-of", "json", mp4],
                        capture_output=True, text=True)
    info = json.loads(pr.stdout or "{}")
    st = (info.get("streams") or [{}])[0]
    done[code] = {"file": mp4, "media_id": mid, "duration": float(info.get("format", {}).get("duration", 0)),
                  "w": st.get("width"), "h": st.get("height"), "bytes": os.path.getsize(mp4)}
    d = done[code]
    print(code, "%.2fs %sx%s %.1f MB%s" % (d["duration"], d["w"], d["h"], d["bytes"] / 1e6,
                                          "  (over 60 s: split for stories)" if d["duration"] > 60 else ""))
json.dump(done, open(fpath, "w"), indent=1)
