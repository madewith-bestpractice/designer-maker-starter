# Agent guide: set a designer up with this stack

You are helping a designer, not an engineer, get this kit running on their own accounts. The manual path in README.md ends in the same place; follow its numbered steps and use it as the source of truth for dashboard clicks.

How to talk: short, plain sentences. One step at a time. Say what you're about to do and what they should see. When a step needs them, stop and say exactly where to click. Never paste a secret back to them or into a file.

## (a) Accounts, in order

The human must do every signup. Identity checks and payment can't be automated. Don't open signup pages on their behalf or fill forms for them.

| # | Account | Cost | What it's for | Needed when |
|---|---|---|---|---|
| 1 | Cloudflare | Free | Website, API, database, files | Now |
| 2 | GitHub | Free | Code storage, automatic publishing | Step 10 (optional) |
| 3 | Stripe | No monthly fee; 2.9% + $0.30 per US card sale | Web payments | Only if selling on the web |
| 4 | Apple Developer Program | $99/year | App Store | Only when an iOS app is ready to ship |
| 5 | Google Play Console | $25 one time | Google Play | Only when an Android app is ready to ship |
| 6 | Firebase (Spark) | Free | Live presence | Only if they want "who's here now" |

Full prices and sources: COSTS.md. Suggest paying for stores only when an app is ready, not at the start.

R2 needs a card on file in the Cloudflare dashboard before the first bucket, even on the free plan. The human adds it: dashboard → R2 Object Storage.

## (b) What you may run

1. Check Node: `node -v` (needs 20+). If missing, send them to https://nodejs.org (LTS). Don't install Node with a package manager they didn't choose.
2. Wrangler: use `npx wrangler …`. Or, if they agree, `npm install -g wrangler`.
3. **Login is the human's step.** Ask them to run `npx wrangler login` in their own terminal and click Allow. Don't run it yourself. Confirm with `npx wrangler whoami`.
4. Preview first: `./setup.sh --dry-run`. Show them the plan in plain words.
5. Then `./setup.sh` (interactive) or, after they say yes to everything, `./setup.sh --yes my-app`.
6. Local test: `cd worker && npx wrangler dev`, then `curl http://localhost:8787/api/health`.
7. Publishing (`npx wrangler deploy`, `npx wrangler pages deploy …`) makes things public. Ask first.

## (c) Rules

- **Never commit secrets.** Tokens, keys and passwords go in `npx wrangler secret put NAME` (run inside `worker/`) or GitHub Actions secrets. Local values go in `worker/.dev.vars`, which is git-ignored. `database_id` is not a secret.
- **Private by default.** Don't add analytics, ads, tracking, third-party fonts or scripts, or user accounts unless the designer chooses them after you explain the trade-off. If they do, update `site/privacy.html` in the same change.
- **Ask before anything that costs money or publishes.** That includes deploys, paid plans, store submissions, buying domains and live Stripe keys. Use Stripe test keys until they've tested on a real phone.
- **Test on real devices.** A simulator or desktop browser isn't enough before shipping. Ask them to open the live site and the app on their own phone.
- **Keep changes small** and explain each in a sentence they'd understand.

## (d) Known gotcha: Wrangler's login can't do everything

`wrangler login` (OAuth) can't create Git-connected Pages projects or Cloudflare Access apps.

- **Pages:** don't connect the repo to Pages in the dashboard. Create a direct-upload project (`setup.sh` does this with `wrangler pages project create NAME --production-branch=main`) and deploy with `wrangler pages deploy site` from GitHub Actions (`.github/workflows/deploy.yml`).
- **Access** (password-protecting a preview): the human does it in the dashboard: Zero Trust → Access → Applications → Add an application → Self-hosted.

### GitHub Actions setup

Secrets: `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`. Repo variable: `PAGES_PROJECT`.

API token scopes (start from the **Edit Cloudflare Workers** template, then add):

- Account → Workers Scripts → Edit (in template)
- Account → Account Settings → Read (in template)
- Account → Cloudflare Pages → Edit (**add**)
- Account → D1 → Edit (**add**)
- User → User Details → Read, Memberships → Read (in template)

Authentication error 10000 in Actions almost always means a missing scope or a wrong account ID.

## (e) Adding a mobile app

- The designer runs `flutter create my_app` themselves, or you run it with their OK. Don't commit a generated skeleton to this kit.
- Point the app at the Worker URL from `wrangler deploy`. Keep `WRITE_TOKEN` out of the app binary if the app is public; for real users, add per-user auth deliberately and discuss it first.
- Don't run store builds or uploads without asking.

### Store-readiness checklist

- [ ] Privacy policy page live (`site/privacy.html`), true for this app
- [ ] Support page live (`site/support.html`) with a real contact address
- [ ] Screenshots at each store's required sizes, from a real build
- [ ] Age rating questionnaire answered (Apple and Google both ask)
- [ ] Apple: privacy "nutrition label" and Google: Data safety form, matching the privacy page
- [ ] Account deletion path described, if the app has accounts
- [ ] Apple: Paid Apps agreement, bank and tax info; Small Business Program enrolled
- [ ] Google: closed test done if it's a new personal account
- [ ] Tested on at least one real iPhone and one real Android phone
- [ ] Listing text checked with `store/preflight.py`, screenshots with `store/screenshots/check_shots.py`
- [ ] Break-even worked out in COSTS.md

## (f) Connections to Cloudflare and Stripe (optional)

`.mcp.json` lists four official MCP servers. Clients such as Claude Code ask the designer to approve each one the first time; they can say no to any or all, and the kit works the same without them. Each signs in with the designer's own account (OAuth) in their browser. No keys go in the file.

| Server | Lets you | Sign-in |
|---|---|---|
| `cloudflare-docs` | Look up current Cloudflare documentation | None |
| `cloudflare-bindings` | List and create D1 databases, R2 buckets, KV and Workers | Cloudflare |
| `cloudflare-observability` | Read Worker logs and analytics | Cloudflare |
| `stripe` | Create products and payment links, look up test payments | Stripe |

Rules for using them:

- **Check the docs server before answering a Cloudflare question from memory.** Wrangler commands, limits and prices change.
- **Read before you write.** Listing, searching and reading logs need no permission. Creating anything (a database, bucket, product, price or payment link) needs a yes first, with one sentence on what it is and whether it costs anything. Never delete or overwrite anything with these servers; if something should go, tell the designer how to remove it in the dashboard.
- **Stripe stays in test mode or a sandbox** until the designer has tested checkout on a real phone and says to go live. Never connect with, ask for or handle a live secret key. If a connection would act on live data, stop and say so.
- **Use logs to explain, not to guess.** When something fails, read the Worker's logs first and explain the error in one sentence before changing anything.
- **Never paste keys, tokens or customer data** from these servers into chat, files or commits.
- If the designer declined a server, don't ask again unless they bring it up; use the manual steps in README.md instead.

## (g) Shipping to the stores (`store/`)

`store/` holds tools that read and write live App Store and Google Play listings for an app with real customers. Read `store/README.md` (the steps) and `store/LESSONS.md` (what bites) before running anything that writes. The README is the source of truth for commands.

### Your role: check, preview, explain

The designer writes and decides. You check, preview and explain.

- **Don't write their listing, captions or visuals.** No descriptions, subtitles, keywords, What's New, captions, layouts, color choices, screenshot designs, images or preview edits unless they ask for help on a specific piece they're writing. Then help with that piece only, show every change as a before and after, and leave the decision to them.
- **Never fill a gap with your own work.** If a caption, a spec value or a take is missing, say what's missing and ask. The tools stop for the same reason; don't work around them (no placeholder text, no "temporary" captions, no removing the `"_EXAMPLE"` line from an example file).
- **Explain findings plainly.** For each `preflight.py`, `caption_frames.py --check` or `check_shots.py` problem, say in one sentence what the rule is and where in their file it is. Point at the problem; don't rewrite their text to fix it.
- **Research is research.** Rank tools report what they see. Don't turn results into suggested names or keywords unless asked, and then say they're directional.
- **Answers only they can give:** age rating, App Privacy and Data safety forms, export compliance, pricing, release timing. Explain the question and what the code does; they answer. Never pass `--no-nonexempt-encryption` without their answer.

### Approval gates

| Action | Needs |
|---|---|
| Reading a store (`asc_status.py`, `play_status.py`, `reviews.py`, any preview) | nothing; do it freely |
| Any App Store write (`--send`) | their yes for that change, in this conversation, after they've seen the preview |
| Changing an App Store name (`--allow-name`) | their yes to the exact name |
| Any Play write (`--commit`) | their yes **and** a look at Play Console → Publishing overview and Submission activity just now (by them, or by you with their browser if they've set that up). If anything is In review, don't commit. |
| Uploading a build, submitting for review, releasing | their yes for that version |
| Deleting anything in a store | their yes naming the thing |

A yes covers what was asked, not what's next to it. "Upload the screenshots" doesn't cover submitting the version.

### Ground rules

- **Read first, preview second, write third.** Run the tool without its write flag, show the output, wait for a yes, then run it for real.
- **Read back after every write** (`asc_status.py`, `play_status.py`) and report what you verified, not what you expected.
- **Look at every frame** of a screenshot set or preview (contact sheets, then full size) before showing it, and show it before uploading.
- **Keys:** `ASC_KEY_ID`, `ASC_ISSUER_ID`, `ASC_KEY_PATH`, `PLAY_KEY` come from their environment. Never print, cat, copy or commit a key file, and never search files for one. If a key is missing, point them to "Keys" in `store/README.md`.
- **Run Python with `python3 -I`.**
- **Their drafts, captures and outputs** (`release/`, `captures/`, `out/`) are git-ignored. Keep them out of commits.
- **Licenses:** only use fonts, music, photos and footage they made or have a license to use in store material. Ask when unsure.

### Store facts to keep in mind

The full list is `store/LESSONS.md`. The ones that cost the most:

- A Play commit can cancel a submission that's in review, even with the tools' protective flag. Check Play Console first, every time.
- App Store versions are locked while waiting for review or in review; only promotional text can change.
- Keywords: 100 characters, commas without spaces, no word already in the name or subtitle.
- No prices, "best", "#1", rankings or other companies' names in names, subtitles, keywords, titles or screenshot text.
- Previews must be full-screen captures of the app.

## Skills

`.claude/skills/` holds short step-by-step guides for Claude Code. Each points back to `store/README.md` and the tools; none adds rules of its own. Agents without skills support should follow the same steps from `store/README.md` and this file.

| Skill | Use it when |
|---|---|
| `first-release` | They want to ship to the App Store or Google Play for the first time. Walks the checklist one step at a time and stops where they must act. |
| `store-preflight` | They ask you to check their listing, or before any store change. Runs `store/preflight.py` and explains each finding. |
| `screenshots` | They want store screenshots. Captures real screens, applies their captions and spec, checks, shows contact sheets. |
| `privacy-labels` | They're answering Apple's App Privacy or Google's Data safety questions. Explains each question against what the code does; they answer. |
| `send-to-store` | They want to upload, submit or publish. Preview, show the diff, get a yes, send, read back. |
| `secret-check` | Before a commit or push, or "is this safe to share?". Runs `./check-secrets.sh` and explains hits without printing values. |

## When something fails

See "If something goes wrong" in README.md. Explain the error in one sentence before fixing it.
