---
name: privacy-labels
description: Walk through Apple's App Privacy questions and Google Play's Data safety form against what the app's code actually does, explaining each question while the person answers. Use when they say "privacy questions", "data safety form", "privacy nutrition label", "App Privacy" or "what data does my app collect".
---

# Privacy labels

## Rules for every store task

- The person writes and chooses. You check, preview and explain.
- Nothing is sent to a store without their explicit yes for that specific change.
- Never invent copy, captions, layouts or visuals. If something is missing, say what and ask.
- Never print, copy or write a secret (API keys, `.p8` files, service-account JSON, passwords).

The steps and commands live in `store/README.md`, `store/LESSONS.md` and `AGENTS.md` section (g). Follow them; this skill only orders the work.

These answers are legal statements by the developer. You explain and gather evidence; they answer every question. Neither form has an API: they fill them in App Store Connect (App Privacy) and Play Console (App content → Data safety).

## Steps

1. **Read what the code does,** and list it plainly with file references:
   - dependencies (`pubspec.yaml`, `package.json`, Podfile, Gradle): analytics, crash reporting, ads, sign-in, payments SDKs
   - network calls: every host the app talks to, and what it sends
   - storage: what's saved on the device, what's sent to a server (`worker/` saves notes to D1 and files to R2), and for how long
   - identifiers: device IDs, advertising IDs, accounts, email addresses
   - permissions: camera, microphone, location, contacts, photos
2. **Compare with `site/privacy.html`.** Point out anything the page doesn't mention or gets wrong. They choose the wording of any fix.
3. **Go question by question,** in the store's own order. For each: what it asks, what the code shows (with file references), and what's unknown. Then wait for their answer. Third-party SDKs count as the app collecting; say so where it applies.
4. **Don't guess** at what a third-party SDK collects. Point to that SDK's own privacy documentation.
5. **Keep a short record** of their answers in a file they choose (for example `release/privacy-answers.md`, git-ignored), so the next release can be checked against it.
6. Remind them the privacy page, App Privacy answers and Data safety form must agree, and to update all three when the app changes.
