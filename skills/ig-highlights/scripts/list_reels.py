#!/usr/bin/env python3
"""List the account's reels with what the API can do for each one.

  python3 list_reels.py [--out reels.json] [--since 2026-01-01] [--grep text]

Each row: shortcode, date, likes (and views with --insights), caption (first 120
chars), and api_media: true when the API returns a media_url (the reel can be
downloaded and re-posted as a story); false usually means music was added
inside Instagram (licensed audio), so it can only be shared from the app.
"""
import argparse
import json

from igapi import get, get_all, ig_user_id, shortcode

ap = argparse.ArgumentParser()
ap.add_argument("--out")
ap.add_argument("--since", help="YYYY-MM-DD, keep reels on or after this date")
ap.add_argument("--grep", help="case-insensitive caption filter")
ap.add_argument("--insights", action="store_true", help="also read views (one call per reel)")
a = ap.parse_args()

ig = ig_user_id()
fields = "caption,permalink,media_product_type,media_type,media_url,thumbnail_url,timestamp,like_count,comments_count"
rows, err = get_all(ig + "/media", fields=fields, limit=100)
if err:
    print("API error:", err.get("message"))
out = []
for m in rows:
    if m.get("media_product_type") != "REELS":
        continue
    if a.since and m["timestamp"][:10] < a.since:
        continue
    cap = (m.get("caption") or "").replace("\n", " ")
    if a.grep and a.grep.lower() not in cap.lower():
        continue
    row = {"id": m["id"], "shortcode": shortcode(m.get("permalink")), "date": m["timestamp"][:10],
           "permalink": m.get("permalink"), "likes": m.get("like_count"), "comments": m.get("comments_count"),
           "api_media": bool(m.get("media_url")), "caption": cap[:120]}
    if a.insights:
        r = get(m["id"] + "/insights", metric="views")
        try:
            row["views"] = r["data"][0]["values"][0]["value"]
        except (KeyError, IndexError):
            row["views"] = None
    out.append(row)

for r in out:
    flag = "" if r["api_media"] else "  [APP SHARE ONLY]"
    v = (" views=%s" % r["views"]) if "views" in r else ""
    print("%s %s likes=%s%s%s  %s" % (r["date"], r["shortcode"], r["likes"], v, flag, r["caption"][:70]))
print("%d reels" % len(out))
if a.out:
    json.dump(out, open(a.out, "w"), indent=1, ensure_ascii=False)
