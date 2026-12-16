"""Shared helpers for the ig-highlights scripts.

Config comes from environment variables, never from arguments, so a token
never lands in shell history or a process list:

  IG_USER_ID          Instagram professional account id (17841...).
  META_ENV_FILE       Path to a .env file holding META_USER_ACCESS_TOKEN=...
                      (or META_ACCESS_TOKEN=...), a token with instagram_basic
                      and instagram_content_publish.
  META_ACCESS_TOKEN   Also accepted, for CI secrets. Never set it inline on a
                      command line: that puts the token in shell history.
  GRAPH_VERSION       Optional, default v21.0.

The token goes in the Authorization header, never in a URL, and nothing in
these scripts prints it.
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

GRAPH = "https://graph.facebook.com/" + os.environ.get("GRAPH_VERSION", "v21.0")


def die(msg):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(2)


def ig_user_id():
    v = os.environ.get("IG_USER_ID", "").strip()
    if not v.isdigit():
        die("set IG_USER_ID to the Instagram professional account id")
    return v


def _token():
    t = os.environ.get("META_ACCESS_TOKEN", "").strip()
    if t:
        return t
    path = os.environ.get("META_ENV_FILE", "").strip()
    if not path:
        die("set META_ACCESS_TOKEN or META_ENV_FILE")
    try:
        text = open(os.path.expanduser(path)).read()
    except OSError as e:
        die("cannot read META_ENV_FILE (%s)" % e.strerror)
    m = re.search(r'^(?:META_USER_ACCESS_TOKEN|META_ACCESS_TOKEN)=["\']?([^"\'\n]+)', text, re.M)
    if not m:
        die("no META_USER_ACCESS_TOKEN / META_ACCESS_TOKEN line in META_ENV_FILE")
    return m.group(1).strip()


_TOKEN = None


def _auth():
    global _TOKEN
    if _TOKEN is None:
        _TOKEN = _token()
    return {"Authorization": "Bearer " + _TOKEN}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Graph JSON endpoints don't redirect; refuse, so the auth header never follows one."""
    def redirect_request(self, *args, **kwargs):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def _send(req):
    try:
        with _OPENER.open(req, timeout=120) as r:
            try:
                return json.load(r)
            except ValueError:
                return {"error": {"code": "bad_reply", "message": "non-JSON reply (HTTP %s)" % r.status}}
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read() or b"{}").get("error", {})
        except ValueError:
            err = {}
        return {"error": {"code": err.get("code", e.code), "error_subcode": err.get("error_subcode"),
                          "message": err.get("message", "HTTP %s" % e.code)}}
    except urllib.error.URLError as e:
        return {"error": {"code": "network", "message": str(e.reason)}}
    except OSError as e:  # timeouts while reading a reply, connection resets
        return {"error": {"code": "network", "message": type(e).__name__}}


def get(path, **params):
    url = "%s/%s" % (GRAPH, path.lstrip("/"))
    if params:
        url += "?" + urllib.parse.urlencode(params)
    return _send(urllib.request.Request(url, headers=_auth()))


def post(path, **data):
    body = urllib.parse.urlencode(data).encode()
    return _send(urllib.request.Request("%s/%s" % (GRAPH, path.lstrip("/")), data=body,
                                        headers=_auth(), method="POST"))


def get_all(path, limit_pages=20, **params):
    """Follow paging.next. Returns (rows, error)."""
    rows, r = [], get(path, **params)
    for _ in range(limit_pages):
        if "error" in r:
            return rows, r["error"]
        rows += r.get("data", [])
        nxt = r.get("paging", {}).get("next")
        if not nxt:
            break
        # paging.next carries its own query; drop any access_token it echoes.
        u = urllib.parse.urlsplit(nxt)
        q = [(k, v) for k, v in urllib.parse.parse_qsl(u.query) if k != "access_token"]
        if u.scheme != "https" or u.netloc != "graph.facebook.com":
            return rows, {"message": "paging.next points at an unexpected host; stopped"}
        nxt = urllib.parse.urlunsplit(u._replace(query=urllib.parse.urlencode(q)))
        r = _send(urllib.request.Request(nxt, headers=_auth()))
        time.sleep(0.3)
    else:
        print("note: stopped after %d pages; older items not listed" % limit_pages, file=sys.stderr)
    return rows, None


def shortcode(permalink):
    m = re.search(r"/(?:reel|p|tv)/([A-Za-z0-9_-]+)", permalink or "")
    return m.group(1) if m else None
