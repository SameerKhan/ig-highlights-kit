---
name: ig-highlights
description: Post Instagram reels as public stories through the Graph API and add stories to profile Highlights on instagram.com, with a count read-back after every change. Use when someone says "add these to my highlights", "update my highlights", "post my reels as stories", "put this reel in the Ocean highlight", "rebuild my highlights", "share my reels to story", "/ig-highlights", or asks to fix or refresh Instagram story highlights. Not for feed posts, scheduling, or editing a reel itself.
---

# ig-highlights: reels to stories, stories to Highlights

Two halves, often run together:

1. **Reels to stories (API).** Download the reel (or find its high-resolution original), make 3-60 s
   story copies, stage them at a public URL, publish them as stories in order, read them back.
2. **Stories to Highlights (browser).** Instagram's API cannot touch Highlights. Claude edits them on
   instagram.com in the owner's own logged-in Chrome (Claude in Chrome), then counts the stories to prove
   the change.

**First, read `LOCAL.md` in this folder if it exists.** It holds the account's ids, where the token
lives, the staging bucket, the highlight ids, the owner's standing rules and anything learned on this
account. Where LOCAL.md is stricter than this file, LOCAL.md wins.

## What only the owner can do (say so up front, don't try)

| Action | Why |
|---|---|
| Reels with music added inside Instagram | The API returns no `media_url` for them, and a re-upload loses the licensed track. The owner shares them from the app (reel, paper plane, "Add to story"); Claude then adds the resulting stories to highlights on the web. |
| Pinning a post or reel | No pin option on web or API. App only. |
| Profile links, highlight order | App only. Instagram puts the last-changed highlight first; a save with no real change does not move it. |
| Close Friends stories | Never use them for highlights: highlights are public. |
| Login, passwords, 2FA | The owner's own Chrome must already be logged in. Never type credentials. |

## Approvals (always)

- **Posting a story is public.** Show the owner the exact list with thumbnails (a contact sheet built with
  ffmpeg works) and get a clear yes before `publish_stories.py` runs. A yes covers that list only.
- **Removing a story from a highlight** counts as a change the owner must approve by name; adding the
  approved ones does not need a second ask.
- Never delete a story, a highlight or a post. Dropping a story from a highlight keeps it in the archive.

## Part 1: reels to stories

Work in a fresh folder in the session scratchpad (never inside the skill folder), and call the scripts by
absolute path. Set the environment as LOCAL.md says:

```bash
S=~/.claude/skills/ig-highlights/scripts      # where this skill is installed
export IG_USER_ID=...  META_ENV_FILE=...       # values from LOCAL.md
```

The token stays in the env file: the scripts read it and send it in a header. Never print it, never put
it in a URL, and never set it inline on a command line.

1. **Pick the reels.** `python3 $S/list_reels.py --since YYYY-MM-DD [--insights] --out reels.json`
   lists reels with likes (and views with `--insights`). Rows marked `[APP SHARE ONLY]` have
   Instagram-added music: hand those links to the owner (step 8).
2. **Get the best copy.** `python3 $S/fetch_reel.py --dir media CODE ...` downloads Instagram's copy
   (720p) and reports durations. For a sharper story, look for the original:
   `python3 $S/find_master.py --reel media/CODE.mp4 --search <folders>` scores local videos by frame
   difference (under about 8 = the same edit). Check the top match by eye before using it. Search
   folders are read-only.
3. **Make story copies.** `python3 $S/split_for_story.py --out stories <files>` gives 1080x1920
   H.264/AAC parts of at most 59.5 s (just under Instagram's 60 s limit). A longer reel becomes 59.5 s
   parts plus the rest; if the rest would be under 3 s, the part before it is shortened so nothing is
   dropped. Sources under 3 s are skipped and reported.
4. **Show the owner and get the yes.** One contact sheet, numbered in posting order. Order matters: the
   first story posted plays first.
5. **Stage at a public URL.** Any HTTPS URL that serves the file works. With S3: get a presigned PUT,
   upload with `curl -T` under a prefix unique to this batch (date and time, e.g.
   `tmp/20261216-1405/s01.mp4`, so a leftover state file can never match a new batch),
   then a presigned GET with 60 minutes of life (processing can take a while).
   Write `{"s01": url, "s02": url}` to `urls.json` (chmod 600; it holds signed URLs). Zero-pad the keys;
   they post in that order.
6. **Publish.** `python3 $S/publish_stories.py --check urls.json` first (posts nothing), then
   `python3 $S/publish_stories.py urls.json`. It creates every container, waits until all are
   FINISHED, then publishes in key order. It is resumable: rerun the same batch after a failure and it
   skips what is already live. If the signed URLs expired, re-sign the same files into `urls.json` and
   rerun: containers that failed or expired are made again from the new URLs. State files left from a
   different batch stop the run before anything posts.
7. **Read back and clean up.** `python3 $S/list_stories.py --expect published.json` must show
   0 missing. Then delete the staged files (list, delete, list again: the prefix must be empty),
   `urls.json`, `containers.json`, `published.json`, and any local renders.
8. **App-only reels.** Give the owner each link as `https://www.instagram.com/reel/<code>/` with the
   steps "open on your phone, paper plane, Add to story". Wait for them to say done, then do Part 2.

## Part 2: stories to Highlights (instagram.com, Claude in Chrome)

Load the Chrome tools in one ToolSearch call (tabs_context_mcp, tabs_create_mcp, navigate, computer,
javascript_tool, browser_batch, tabs_close_mcp). Work in a new tab and close it at the end.

**Count before and after.** Open `https://www.instagram.com/stories/highlights/<id>/` and read
`$S/highlight_count.js`, then pass its contents (the code, not the path) to javascript_tool. The big
number in the result is the story count.

**Add or remove stories in an existing highlight** (coordinates are for a 1512 px wide window;
take a screenshot first if yours differs):

1. Open the highlight. Click the "..." menu at the top right of the story (about x=936, y=59), then
   **Edit**. The menu may show a spinner for a second; wait and screenshot.
2. The name dialog opens. Press **Next**.
3. The picker opens on the **Selected** tab. **Never press Next here**: it lazy-loads only a couple of
   the selected stories, and saving from it can drop the rest. Switch to the **Stories** tab.
4. The Stories tab lists the whole archive, newest first, with a date badge on the first story of
   each day. Stories already in the highlight show a filled tick; others show an empty circle (video
   tiles may show a play icon instead). Click a tile to toggle it. Zoom on the tiles to confirm each tick
   before going on.
   - The grid only loads tiles as you scroll. For older stories, scroll inside the grid and screenshot
     again; for a large scan, use a background async JS loop (a single evaluate times out at about 45 s)
     and match tiles by their image file name.
   - Shared reels show the poster's handle at the top of the tile; reshared posts by other accounts
     look similar, so read the handle.
5. Press **Next**, then on **Select cover** leave the cover unless told otherwise, then **Done**.
6. Reload the highlight URL and run the count again. The new count must equal the old count plus the
   added stories minus the removed ones. If it does not, open the editor again and look; do not guess.

**Create a new highlight:** on the profile page, the "New" circle in the highlights row opens the same
picker (name, stories, cover). Count it afterwards the same way.

**Reorder:** not possible on web. Tell the owner which highlight to open and re-save in the app.

## Report

Per highlight: old count, new count, what was added and removed, cover kept or changed. Per story batch:
the published ids, the read-back result and the cleanup result. Then list what is still the owner's
(app-only items). Record anything new about the account in LOCAL.md.
