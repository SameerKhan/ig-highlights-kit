# ig-highlights-kit

A Claude Code skill that keeps Instagram story Highlights fresh: it posts your best reels as stories
through the Instagram Graph API, then adds them to your profile Highlights on instagram.com, and
counts the stories after every change so you know it worked.

```
/ig-highlights  add my last three ocean reels to the Ocean highlight
```

## Why this exists

Highlights are the first thing a new visitor taps on a profile, and they go stale fast. Updating them
by hand means re-sharing each reel to your story, waiting, opening every highlight and ticking the
right tiles. The API can do half of it and cannot do the other half at all:

| Step | How this kit does it |
|---|---|
| Post a reel as a story | Graph API (`media_type=STORIES`), in order, resumable |
| Add stories to a highlight | instagram.com in your own logged-in Chrome, driven by Claude in Chrome |
| Prove it worked | Read live stories back by API; count highlight segments on the page |

## What it cannot do, stated plainly

- **Reels with music added inside Instagram.** The API gives no file for them, and a re-upload would
  lose the licensed track. You share those from the app ("Add to story"); the skill then adds the
  resulting stories to your highlights.
- **Pinning, profile links, highlight order.** App only. Instagram shows the last-changed highlight
  first.
- **Logging in.** Your Chrome must already be signed in. The skill never types a password.
- **Close Friends.** Highlights are public; the skill only works with public stories.

Every story it posts is public, so the skill always shows you the exact list, with thumbnails, and
waits for your yes before publishing.

## What's inside

```
skills/ig-highlights/
  SKILL.md              the workflow Claude follows
  LOCAL.example.md      copy to LOCAL.md for your ids, token location, rules (git-ignored)
  scripts/
    igapi.py            config + Graph API helpers (token in a header, never printed)
    list_reels.py       your reels, with which ones the API can re-post
    fetch_reel.py       download Instagram's copy of a reel (also collab reels by media id)
    find_master.py      find the high-resolution original on your disk by frame matching
    split_for_story.py  1080x1920 story copies, at most 59.5 s each, nothing dropped
    publish_stories.py  create, wait, publish in order, resumable; --check posts nothing
    list_stories.py     read back live stories, compare with what was published
    highlight_count.js  count the stories in an open highlight
```

Python 3.9+ standard library only, plus `ffmpeg`/`ffprobe` on your PATH.

## Setup

1. You need an Instagram **professional** account linked to a Facebook Page, and a Meta access token
   with `instagram_basic` and `instagram_content_publish` (plus `instagram_manage_insights` for
   views, and whatever Page permissions your login flow needs; Meta's content publishing docs list
   them). Put it in a `.env` file as `META_USER_ACCESS_TOKEN=...` and point `META_ENV_FILE` at it, so
   the token never appears on a command line.
2. Copy the skill into Claude Code:
   ```bash
   cp -r skills/ig-highlights ~/.claude/skills/
   cp ~/.claude/skills/ig-highlights/LOCAL.example.md ~/.claude/skills/ig-highlights/LOCAL.md
   ```
   Fill in `LOCAL.md`: your `IG_USER_ID`, the path to your `.env`, your highlight ids, and where
   your original videos live.
3. For the browser half, install the Claude in Chrome extension and sign in to instagram.com in that
   Chrome.
4. Story files must be reachable at a public HTTPS URL while Instagram fetches them. A presigned S3
   GET URL with 60 minutes of life works; delete the files afterwards.

Try the read-only parts first:

```bash
export IG_USER_ID=... META_ENV_FILE=...
python3 ~/.claude/skills/ig-highlights/scripts/list_reels.py --since 2026-01-01
python3 ~/.claude/skills/ig-highlights/scripts/list_stories.py
```

## Notes from real use

- The web highlight editor opens on a **Selected** tab that only shows a couple of the stories
  already in the highlight. Saving from there risks dropping the rest. The **Stories** tab lists the
  whole archive with ticks on what is already in, so the skill always edits from there.
- The story grid loads tiles as you scroll; old stories need scrolling or a background scan.
- Containers can take a minute to process. The publisher creates all of them first, waits for every
  one to finish, then publishes in order, so a slow upload cannot shuffle your sequence.
- The Instagram web UI changes. Coordinates in SKILL.md are for a 1512 px wide window and are a
  starting point; the skill takes a screenshot before clicking.

## License

MIT
