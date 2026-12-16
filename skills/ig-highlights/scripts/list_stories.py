#!/usr/bin/env python3
"""Read back the account's live stories (last 24 h), newest last.

  python3 list_stories.py [--expect published.json]

With --expect, checks every story id in that file is live and says which
are missing.
"""
import argparse
import json

from igapi import get_all, ig_user_id

ap = argparse.ArgumentParser()
ap.add_argument("--expect")
a = ap.parse_args()

rows, err = get_all(ig_user_id() + "/stories", fields="id,media_type,timestamp,permalink")
if err:
    raise SystemExit("API error: %s" % err.get("message"))
rows.sort(key=lambda r: r["timestamp"])
for r in rows:
    print(r["timestamp"], r["media_type"], r["id"])
print("%d live stories" % len(rows))
if a.expect:
    want = json.load(open(a.expect))
    live = {r["id"] for r in rows}
    ids = {k: (v.get("id") if isinstance(v, dict) else v) for k, v in want.items()}
    unknown = sorted(k for k, v in ids.items() if not v)
    miss = sorted(k for k, v in ids.items() if v and v not in live)
    print("expected %d, missing %d %s" % (len(ids) - len(unknown), len(miss), miss or ""))
    if unknown:
        print("check by eye (published on a run whose reply was lost, id unknown): %s" % unknown)
