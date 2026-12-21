---
name: send-to-store
description: Send a change to the App Store or Google Play safely - preview, show the diff, get an explicit yes, send, then read back and report what was verified. Use when they say "upload", "submit", "publish the listing", "push screenshots", "send it to the store", "release the build" or "update the store".
---

# Send to store

## Rules for every store task

- The person writes and chooses. You check, preview and explain.
- Nothing is sent to a store without their explicit yes for that specific change.
- Never invent copy, captions, layouts or visuals. If something is missing, say what and ask.
- Never print, copy or write a secret (API keys, `.p8` files, service-account JSON, passwords).

The steps and commands live in `store/README.md`, `store/LESSONS.md` and `AGENTS.md` section (g). Follow them; this skill only orders the work.

Commands for every tool: `store/api/README.md`. Store rules: `store/LESSONS.md`.

## Steps

1. **Name the change** in one line: which store, app, version, locales and what changes. One change at a time. On Play, if a release changes the bundle and the listing or images, plan one `play_ship.py` edit, not several commits: separate commits can cancel each other's review.
2. **Check nothing is in review.**
   - App Store: `python3 -I store/api/asc_status.py APP_ID`. A version waiting for review or in review takes only promotional text.
   - Google Play: Play Console → Publishing overview and Submission activity, looked at just now, by them or by you with their browser if they've set that up. There's no API for it. If anything is In review, stop.
3. **Preview:** run the tool without its write flag. For text, run `store/preflight.py` first (the `store-preflight` skill).
4. **Show the preview output** in full: every `before -> after` line, every file and its order, every track and version code. Say what goes live when, and anything irreversible (a name change is instant; a Play price change can't be undone).
5. **Ask for a yes for this change.** A yes for one thing doesn't cover the next (screenshots ≠ submit).
6. **Send:** the same command plus `--send` (App Store, including `upload_ios.sh`) or `--commit --nothing-in-review` (Play, only after step 2's look).
7. **Read back** with `asc_status.py` / `play_status.py` (and `--shots` / `--listings`). Report what you verified, not what you expected. Screenshots process for a few minutes.
8. If anything fails, explain the error in one sentence before trying anything else. Never retry a write with different flags to get around a refusal.
