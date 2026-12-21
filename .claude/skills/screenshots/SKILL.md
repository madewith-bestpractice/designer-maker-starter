---
name: screenshots
description: Make store screenshots from real app screens with the person's own captions, layout and look, then check contrast, clipping and sizes and show contact sheets. Use when they say "make store screenshots", "frame my screenshots", "add captions to screenshots" or "check my screenshots".
---

# Screenshots

## Rules for every store task

- The person writes and chooses. You check, preview and explain.
- Nothing is sent to a store without their explicit yes for that specific change.
- Never invent copy, captions, layouts or visuals. If something is missing, say what and ask.
- Never print, copy or write a secret (API keys, `.p8` files, service-account JSON, passwords).

The steps and commands live in `store/README.md`, `store/LESSONS.md` and `AGENTS.md` section (g). Follow them; this skill only orders the work.

Commands: "Screenshots, step by step" in `store/README.md` and `store/screenshots/README.md`.

## Steps

1. **Ask first:** which screens, in what order, which languages, which devices. Do they design frames in their own tool (then skip to step 5), or use `caption_frames.py`?
2. **Capture real screens** from a real build: `sim/status_bar.sh`, then `xcrun simctl io booted screenshot`, or `sim/pose.sh` with the flutter-kit harness if the app has one. Save as `captures/<device>/<lang>/01.png …`. Real screens only; demo data is fine, mock-ups aren't. Delete any simulator you created when done.
3. **Their spec.** Ask for every caption, the font file (one they have the right to use in images), colors and positions. Copy `store/screenshots/examples/caption-spec.example.json` to `release/caption-spec.json` only to give them the shape. Don't fill in captions, colors or layout; don't remove its `"_EXAMPLE"` line for them.
4. **Check, then draw:** `caption_frames.py … --check`, explain each refusal (missing caption, store-rejected word, contrast under 4.5:1, text that clips, capture past the edge), let them fix it, then run without `--check`.
5. **Sizes:** `check_shots.py <target> <folder>` for each set.
6. **Look yourself** at every contact sheet and full-size frame: wrong language, debug banners, clipped text, stale screens, private data. Then show them the sheets.
7. **Upload** only with the `send-to-store` skill, after their yes on the frames.
