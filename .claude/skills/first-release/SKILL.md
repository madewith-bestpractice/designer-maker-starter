---
name: first-release
description: Walk a designer through their first App Store or Google Play release, one step at a time, stopping wherever they must act. Use when they say "help me ship to the App Store", "publish to Google Play", "first release", "get my app in the store" or "what do I need to submit".
---

# First release

## Rules for every store task

- The person writes and chooses. You check, preview and explain.
- Nothing is sent to a store without their explicit yes for that specific change.
- Never invent copy, captions, layouts or visuals. If something is missing, say what and ask.
- Never print, copy or write a secret (API keys, `.p8` files, service-account JSON, passwords).

The steps and commands live in `store/README.md`, `store/LESSONS.md` and `AGENTS.md` section (g). Follow them; this skill only orders the work.

## Steps

Go one step at a time. Say what the step is, what they'll see, and wait.

1. **Where are they?** Ask which store(s), whether the app runs on a real phone, and which accounts exist. Read the store-readiness checklist in `AGENTS.md` section (e) and tick off what's done.
2. **Accounts and payment are theirs.** Apple Developer Program, Google Play Console, agreements, bank and tax info, D-U-N-S: point to README step 12 and stop. Never sign up, pay or accept an agreement for them.
3. **Privacy and support pages.** `site/privacy.html` and `site/support.html` must be live and true for this app. If the privacy page doesn't match what the code does, show them where; they decide the wording.
4. **Keys.** Walk through "Keys" in `store/README.md`. They create and download keys themselves. Confirm with `python3 -I store/api/asc_status.py APP_ID` or `play_status.py`, never by printing a key.
5. **Questions only they can answer:** age rating, App Privacy and Data safety (use the `privacy-labels` skill), export compliance, price, release type. Explain each; they answer.
6. **Listing text.** They write it in `release/text.json` / `release/listing.json` from `store/examples/`. Then use the `store-preflight` skill.
7. **Screenshots.** Use the `screenshots` skill.
8. **Build and send.** Follow "Shipping a new build" in `store/README.md` with the `send-to-store` skill: preview, show, yes, send, read back. A new personal Play account needs a closed test first; Play Console shows the current rule.
9. **Submit for review** only on their yes. Tell them the release type (MANUAL means they press Release after approval).
10. **Clean up.** Remind them to delete `.ipa`, `.aab` and `build/` once the store has the build.

Stop and hand back whenever a step needs a signature, a payment, a legal answer, or a choice about words or looks.
