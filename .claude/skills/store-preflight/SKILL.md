---
name: store-preflight
description: Check a store listing draft against App Store and Google Play rules and explain each problem plainly, without rewriting it. Use when they say "check my listing", "check my keywords", "is my description OK", "preflight", or before any store text change.
---

# Store preflight

## Rules for every store task

- The person writes and chooses. You check, preview and explain.
- Nothing is sent to a store without their explicit yes for that specific change.
- Never invent copy, captions, layouts or visuals. If something is missing, say what and ask.
- Never print, copy or write a secret (API keys, `.p8` files, service-account JSON, passwords).

The steps and commands live in `store/README.md`, `store/LESSONS.md` and `AGENTS.md` section (g). Follow them; this skill only orders the work.

## Steps

1. Find their drafts: usually `release/text.json` (App Store) and `release/listing.json` (Play). If they only have text in chat or a document, ask them to put it in those files (shapes in `store/examples/`). Don't move their words into files yourself unless they ask.
2. Ask whether they have a banned-words list or a list of other apps' and companies' names to avoid. Use them if so.
3. Run:
   ```
   python3 -I store/preflight.py --apple release/text.json --play release/listing.json [--banned words.txt] [--competitors names.txt]
   ```
4. For each error and warning, say in one sentence: the rule, where it is (locale and field), and what kind of change would clear it (for example "this is 34 characters; the limit is 30"). Point at the problem. Don't write replacement text.
5. If they ask for help with a specific field, offer options for that field only, show before and after, and let them choose.
6. When it's clean, the next step is the preview run of the send tool (see the `send-to-store` skill). Preflight never sends anything.

Also worth checking by eye, which the tool can't: claims the app can't back up, text in the wrong language for its locale, and privacy or support URLs that don't load.
