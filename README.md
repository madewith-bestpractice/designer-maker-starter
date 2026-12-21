# Designer-Maker Starter Kit

A starting point for designers who want to make and ship their own small software. You get a website, a small server with a database and file storage, and automatic publishing. All of it runs on free plans until people use it a lot.

It is a companion to an essay about designer-makers using AI. You don't need AI to use it.

From Best Practice, Chicago.

## Who it's for

Designers who can open a terminal but don't write code every day. If you can follow a recipe, you can do this.

## Two ways to set up

Both paths end in the same place: a live website and a working API, on your own accounts.

- **On your own:** follow the steps below. Every command can be copied and pasted.
- **With an AI coding agent** (Claude Code or similar): open this folder in the agent and say "Set me up." It follows [AGENTS.md](AGENTS.md) and stops when it needs you. If you like, it can also connect to Cloudflare and Stripe to check its own work; see [Letting an AI assistant check your work](#letting-an-ai-assistant-check-your-work-optional).

## The 15-minute overview

**Two fidelities.** Start on paper. Sketch the screens, the flow, what someone sees first. That sketch is fidelity one. Fidelity two is the working thing, on a real phone, with real data. This kit makes the jump from one to two short, so you can test ideas as working things instead of pictures of them.

**What you get:**

| Folder / file | What it is |
|---|---|
| `site/` | A plain website with a home, privacy and support page. Stores ask for the last two. |
| `worker/` | A small API (Cloudflare Worker) that saves notes in a database (D1) and files in storage (R2). |
| `worker/src/checkout.js` | Optional: take payments on the web with Stripe. Off until you turn it on. |
| `setup.sh` | Creates the database, storage and website project for you. Asks first. |
| `.github/workflows/deploy.yml` | Publishes automatically when you push to GitHub. |
| `store/` | Optional: tools to check your store listing, screenshots and preview videos, preview every change, and send it to the App Store and Google Play only when you say yes. You write the words and choose the look. See [store/README.md](store/README.md). |
| `check-secrets.sh` | Looks for keys and personal details before you commit or share. |
| `COSTS.md` | Every price, plus a worksheet for when an app pays for itself. |
| `AGENTS.md` | Instructions for an AI agent to walk you through setup and store work. |
| `.claude/skills/` | Optional step-by-step guides an AI agent can follow for store work and secret checks. Listed in [AGENTS.md](AGENTS.md#skills). |
| `.mcp.json` | Optional connections that let an AI agent read Cloudflare's docs and your logs, and set up Stripe in test mode. Ignored if you don't use an agent. |

**What can't be automated:** signing up for accounts. Cloudflare, GitHub, Apple, Google and Stripe each need you to prove who you are, and the paid ones need a card. Those steps are yours. Everything after that can be scripted.

**Private by default.** No analytics, ads, tracking or user accounts are included. Add them only if you decide to.

---

## Setup, step by step (no AI needed)

Time: about an hour the first time. Cost: $0 for steps 1–10.

### 1. Open a terminal

- **Mac:** press ⌘ Space, type `Terminal`, press Return.
- **Windows:** install [Git for Windows](https://gitforwindows.org), then open **Git Bash** from the Start menu. Use it for every command here.

To paste into the terminal: ⌘V on Mac, right-click → Paste in Git Bash. Press Return to run.

### 2. Install Node.js

Download the **LTS** version from https://nodejs.org and install it. Close the terminal and open a new one. Then run:

```
node -v
```

**You should see** a version like `v22.12.0` (20 or higher is fine).

### 3. Get this kit onto your computer

Put this folder somewhere you'll find it, like your Documents folder. Then, in the terminal, type `cd ` (with a space), drag the folder onto the terminal window, and press Return.

```
ls
```

**You should see** `README.md`, `setup.sh`, `site`, `worker` and more.

### 4. Make a Cloudflare account (free)

1. Go to https://dash.cloudflare.com/sign-up.
2. Enter an email and password. Click **Sign up**.
3. Open the email from Cloudflare and click the link to verify.

No card needed yet.

### 5. Connect the terminal to Cloudflare

```
npx wrangler login
```

If it asks `Ok to proceed? (y)`, type `y` and press Return. A browser window opens. Click **Allow**.

**You should see** `Successfully logged in.` Check with:

```
npx wrangler whoami
```

**You should see** your email and account name.

### 6. Run the setup script

```
./setup.sh
```

(On Windows, or if you see "permission denied": `bash setup.sh`.)

It checks your tools, asks for an app name, then asks before creating each thing:

- a database (D1)
- a file bucket (R2)
- a website project (Pages)

Press Return to say yes. **You should see** a ✓ after each step and a "Done" box with your next steps. Run it again any time; it skips what already exists.

> R2 asks you to add a card in the Cloudflare dashboard the first time, even on the free plan. If step 5 of the script fails, go to https://dash.cloudflare.com → **R2 Object Storage** → follow the prompt. Then run `./setup.sh` again.

### 7. Try it on your computer

```
cd worker
npx wrangler dev
```

Open http://localhost:8787/api/health in your browser. **You should see** `{"ok":true}`. Then open http://localhost:8787/api/notes. **You should see** `{"notes":[]}`.

Press Ctrl+C in the terminal to stop. Then go back to the kit folder:

```
cd ..
```

To see the website, double-click `site/index.html`.

### 8. Publish (free)

This makes your API and website public. Replace `my-app` with the website name setup printed.

```
cd worker
npx wrangler deploy
cd ..
npx wrangler pages deploy site --project-name=my-app
```

**You should see** two web addresses: one ending in `.workers.dev` (your API) and one ending in `.pages.dev` (your website). Open both.

### 9. Turn on saving

Saving notes and files needs a password, so strangers can't write to your database. Pick any long random text.

```
cd worker
npx wrangler secret put WRITE_TOKEN
cd ..
```

Paste your text when it asks and press Return. For testing on your computer, make a file called `.dev.vars` inside `worker/` with one line:

```
WRITE_TOKEN=your-long-random-text
```

This file is ignored by git. Never put passwords in any other file.

### 10. Publish automatically from GitHub (optional, free)

After this, every change you push goes live on its own.

1. **Make a GitHub account** at https://github.com/signup.
2. **Put this folder on GitHub.** The easiest way is [GitHub Desktop](https://desktop.github.com): **File → Add Local Repository** → pick this folder → **Publish repository** → keep **Keep this code private** ticked.
3. **Make a Cloudflare API token.** In https://dash.cloudflare.com: click the person icon (top right) → **My Profile** → **API Tokens** → **Create Token** → **Edit Cloudflare Workers** → **Use template**. Under Permissions, click **+ Add more** and add:
   - Account → **Cloudflare Pages** → Edit
   - Account → **D1** → Edit

   Click **Continue to summary** → **Create Token**. Copy the token now; it's shown once.
4. **Find your Account ID.** In the Cloudflare dashboard, go to **Workers & Pages**. The Account ID is on the right side. Copy it.
5. **Add them to GitHub.** In your repo on github.com: **Settings** → **Secrets and variables** → **Actions**.
   - **Secrets** tab → **New repository secret**: name `CLOUDFLARE_API_TOKEN`, paste the token.
   - **New repository secret**: name `CLOUDFLARE_ACCOUNT_ID`, paste the Account ID.
   - **Variables** tab → **New repository variable**: name `PAGES_PROJECT`, value is your website name (like `my-app`).
6. **Push a change.** Edit any line in `site/index.html`, then in GitHub Desktop: write a summary → **Commit to main** → **Push origin**.

**You should see** a green check in the **Actions** tab of your repo after a minute or two.

### 11. Take payments on the web (optional)

1. Sign up at https://dashboard.stripe.com/register. Verify your email.
2. Keep **Test mode** on (toggle at the top).
3. **Product catalog** → **+ Add product** → give it a name and a one-time price → **Save**. Open the price and copy its ID (starts with `price_`).
4. **Developers** → **API keys** → copy the **Secret key** (starts with `sk_test_`).
5. Save it to your Worker:
   ```
   cd worker
   npx wrangler secret put STRIPE_SECRET_KEY
   cd ..
   ```
6. Follow the four steps at the top of `worker/src/checkout.js` to turn it on.

To take real money you'll need to finish Stripe's business verification (**Settings** → **Business**). It asks for ID and a bank account.

### 12. Make a mobile app (optional)

Install Flutter (https://docs.flutter.dev/get-started/install) and run `flutter create my_app` in this folder. Your app talks to the API from step 8.

Store accounts, when you're ready to ship (not before):

- **Apple ($99/year):** https://developer.apple.com/programs/enroll → sign in with your Apple Account (needs two-factor on) → follow the steps. As a business you'll need a D-U-N-S number. Then in https://appstoreconnect.apple.com: **Business** → accept the Paid Apps agreement and add bank and tax info. Then enroll in the **Small Business Program** (https://developer.apple.com/app-store/small-business-program/) to pay 15% instead of 30%.
- **Google Play ($25 once):** https://play.google.com/console/signup → choose personal or organization → pay → verify your ID. New personal accounts must run a closed test with outside testers before going public; Play Console shows the current rules.

Before you submit, you'll need: a live privacy page (`site/privacy.html`), a live support page (`site/support.html`), screenshots, and answers to the age rating questions. See the checklist in [AGENTS.md](AGENTS.md#store-readiness-checklist).

When you're ready to ship, [store/README.md](store/README.md) walks through a release step by step: check your listing, preview each change, then send it. Read [store/LESSONS.md](store/LESSONS.md) first; it lists what tends to go wrong.

---

## Letting an AI assistant check your work (optional)

Skip this if you're setting up on your own.

AI assistants are most useful when they can check things instead of guessing. This kit includes connections (in `.mcp.json`) to four official services. Claude Code, and other tools that read the same file, asks you before using each one the first time. Say no to any you don't want; everything else still works.

| Connection | What your assistant can do with it | You sign in with |
|---|---|---|
| Cloudflare docs | Look up Cloudflare's current instructions instead of relying on memory | Nothing |
| Cloudflare resources | See your database, file storage and Workers, and create new ones when you say yes | Your Cloudflare account |
| Cloudflare logs | Read your Worker's error logs, so it can explain why something failed | Your Cloudflare account |
| Stripe | Make products and payment links and look up test payments | Your Stripe account |

What it won't do: the instructions in [AGENTS.md](AGENTS.md#f-connections-to-cloudflare-and-stripe-optional) tell it to ask before creating anything, never to delete anything, to keep Stripe in test mode until you say otherwise, and never to handle live payment keys. Signing in happens in your browser; no passwords or keys go into the file.

**Stripe:** when you sign in, pick a test sandbox, not your live account, until you've tried checkout on your own phone. Stripe's sign-in lasts 14 days, then asks you to sign in again.

**Other tools:** the Claude app can add the same addresses as custom connectors (Settings → Connectors). Cursor reads `~/.cursor/mcp.json` and VS Code reads `.vscode/mcp.json`; copy the entries from `.mcp.json` into those. Each service's own guide: [Cloudflare](https://developers.cloudflare.com/agents/model-context-protocol/cloudflare/servers-for-cloudflare/), [Stripe](https://docs.stripe.com/mcp).

**To turn them off:** delete `.mcp.json`, or remove a single entry from it.

---

## If something goes wrong

**"command not found: node" or "npx: command not found"**
Node isn't installed, or the terminal opened before you installed it. Install the LTS from https://nodejs.org, close the terminal, open a new one.

**"You are not authenticated" or setup stops at step 2**
Run `npx wrangler login`, click **Allow** in the browser, then run `./setup.sh` again.

**"A database with that name already exists" or a name is taken**
D1 and Pages names must be unique. Run setup again with a different name: `./setup.sh my-app-2`.

**R2 step fails**
Cloudflare needs a card on file before the first bucket, even for free use. Dashboard → **R2 Object Storage** → follow the prompt. Then run `./setup.sh` again.

**GitHub Actions fails with "Authentication error" or code 10000**
The API token is missing a permission, or the secret name has a typo. Redo step 10.3 with Workers, Pages and D1 permissions, and check the secret names exactly match `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`.

**Actions fails with "Project not found"**
The website project doesn't exist yet, or `PAGES_PROJECT` doesn't match it. Run `npx wrangler pages project create my-app --production-branch=main` (use your name), and check the variable in GitHub matches.

**"permission denied: ./setup.sh"**
Run `bash setup.sh` instead.

---

License: MIT. Copy it, change it, ship with it. See [LICENSE](LICENSE).
