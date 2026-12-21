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

The deploy job only runs when `PAGES_PROJECT` is set, so an unconnected copy of the kit doesn't fail on every push. Add the secrets first, then the variable.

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

## When something fails

See "If something goes wrong" in README.md. Explain the error in one sentence before fixing it.
