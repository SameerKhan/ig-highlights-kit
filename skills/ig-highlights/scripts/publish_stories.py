#!/usr/bin/env python3
"""Publish stories through the Instagram Graph API, in order, resumably.

  python3 publish_stories.py --check urls.json     # validate only, posts nothing
  python3 publish_stories.py urls.json             # creates, waits, publishes

urls.json maps an ordering key to a public HTTPS URL of the file, e.g.
  {"s01": "https://...signed-get-url...mp4", "s02": "https://.../photo.jpg"}
Keys are published in natural order (s2 before s10), so the first key plays
first. Videos (.mp4/.mov) must be 3-60 s (use split_for_story.py); .jpg/.jpeg/
.png go up as image stories. A presigned S3 GET with 60 minutes of life works.

State is written next to urls.json (containers.json, published.json). Each
entry records the file it was made from, so a rerun of the SAME batch resumes
(re-signed URLs for the same files are fine), while leftovers from a
DIFFERENT batch stop the run instead of being counted as done. Delete both
files when a batch is finished. THIS POSTS PUBLICLY: run it only after the
account owner has approved the exact list.
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

from igapi import get, ig_user_id, post

IMG = (".jpg", ".jpeg", ".png")
VID = (".mp4", ".mov")

ap = argparse.ArgumentParser()
ap.add_argument("urls")
ap.add_argument("--check", action="store_true", help="validate the URLs and config, post nothing")
ap.add_argument("--poll", type=int, default=10, help="seconds between status polls")
a = ap.parse_args()

here = os.path.dirname(os.path.abspath(a.urls))
urls = json.load(open(a.urls))
ig = ig_user_id()


def natural(k):
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", k)]


def src(u):
    """The file a URL points at, without its signature: same for a re-signed URL."""
    p = urllib.parse.urlsplit(u)
    return p.netloc + p.path


def kind(u):
    path = urllib.parse.urlsplit(u).path.lower()
    if path.endswith(IMG):
        return "image"
    if path.endswith(VID):
        return "video"
    return None


keys = sorted(urls, key=natural)

# Check: config, account, file types, and that each URL answers.
me = get(ig, fields="username")
if "error" in me:
    sys.exit("account check failed: %s" % me["error"].get("message"))
print("account @%s, %d stories queued, order: %s" % (me.get("username"), len(keys), " ".join(keys)))
bad = 0
for k in keys:
    if not kind(urls[k]):
        bad += 1
        print(k, "unknown file type (want .mp4/.mov or .jpg/.jpeg/.png)")
        continue
    why = ""
    try:  # presigned GETs often refuse HEAD, so ask for 1 byte instead
        req = urllib.request.Request(urls[k], headers={"Range": "bytes=0-0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            ok = resp.status in (200, 206)
            why = "HTTP %s" % resp.status
    except Exception as e:
        ok, why = False, type(e).__name__
    if ok:
        print(k, kind(urls[k]), "URL ok")
    else:
        bad += 1
        print(k, "URL not reachable:", why)

cpath, ppath = os.path.join(here, "containers.json"), os.path.join(here, "published.json")
cont = json.load(open(cpath)) if os.path.exists(cpath) else {}
done = json.load(open(ppath)) if os.path.exists(ppath) else {}
for name, state in (("containers.json", cont), ("published.json", done)):
    for k, v in state.items():
        if not isinstance(v, dict) or k not in urls or v.get("src") != src(urls[k]):
            bad += 1
            print("%s: entry %s is from a different batch; delete or move containers.json and "
                  "published.json before posting a new batch" % (name, k))
            break
if bad:
    sys.exit("%d problem(s); nothing was posted" % bad)
if a.check:
    print("check passed; nothing was posted")
    sys.exit(0)


def save():
    json.dump(cont, open(cpath, "w"), indent=1)
    json.dump(done, open(ppath, "w"), indent=1)


def create(k):
    field = "image_url" if kind(urls[k]) == "image" else "video_url"
    r = post(ig + "/media", media_type="STORIES", **{field: urls[k]})
    if "id" not in r:
        sys.exit("%s CREATE FAILED: %s" % (k, r.get("error", {}).get("message")))
    cont[k] = {"id": r["id"], "src": src(urls[k])}
    save()
    print(k, "container", r["id"], flush=True)


for k in keys:
    if k not in done and k not in cont:
        create(k)

pending = [k for k in keys if k not in done]
recreated = set()
for _ in range(90):
    st = {k: get(cont[k]["id"], fields="status_code").get("status_code") for k in pending}
    print(st, flush=True)
    for k, v in st.items():
        if v in ("ERROR", "EXPIRED"):
            if k in recreated:
                sys.exit("%s failed processing twice (%s): check the file (3-60 s, H.264/AAC, 9:16)" % (k, v))
            print(k, v, "- making a new container from the current URL", flush=True)
            recreated.add(k)
            create(k)
        elif v == "PUBLISHED":
            # Published on an earlier run whose reply was lost: never publish it again.
            done[k] = {"id": None, "src": src(urls[k]), "note": "container already PUBLISHED; check list_stories"}
            save()
    pending = [k for k in pending if k not in done]
    if all(st.get(k) == "FINISHED" for k in pending):
        break
    time.sleep(a.poll)
else:
    sys.exit("timed out waiting for processing; rerun later (finished work is kept)")

for k in pending:
    r = post(ig + "/media_publish", creation_id=cont[k]["id"])
    if "id" not in r:
        e = r.get("error", {})
        sys.exit("%s PUBLISH FAILED (%s/%s): %s. Rerun to resume." % (k, e.get("code"), e.get("error_subcode"), e.get("message")))
    done[k] = {"id": r["id"], "src": src(urls[k])}
    save()
    print(k, "published", r["id"], flush=True)
    time.sleep(4)
print("published %d of %d (this batch)" % (len(done), len(keys)))
