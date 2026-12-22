---
name: secret-check
description: Scan the project for keys, passwords, IDs and personal details before a commit, push or share, and explain each hit without printing the secret. Use before any commit or push, or when they ask "is this safe to share", "check for secrets", "did I leave a key in here" or "can I make this repo public".
---

# Secret check

## Rules for every store task

- The person writes and chooses. You check, preview and explain.
- Nothing is sent to a store without their explicit yes for that specific change.
- Never invent copy, captions, layouts or visuals. If something is missing, say what and ask.
- Never print, copy or write a secret (API keys, `.p8` files, service-account JSON, passwords).

The steps and commands live in `store/README.md`, `store/LESSONS.md` and `AGENTS.md` section (g). Follow them; this skill only orders the work.

## Steps

1. Run `./check-secrets.sh` (or `./check-secrets.sh --staged` for just the next commit). If gitleaks or trufflehog is installed, it runs that too, on the staged changes with `--staged`.
2. **Never print a secret's value.** Report `file:line` and the kind of thing (private key, service-account key, live Stripe key, token, email, long ID).
3. For each **secret** hit: say what it is and how to fix it. Move it out of the repo (`npx wrangler secret put`, GitHub Actions secrets, `worker/.dev.vars`, `~/.appstoreconnect/private_keys/`, or a path in an environment variable). If it was ever committed or pushed, tell them to revoke and replace it at the provider; deleting the line doesn't un-publish it.
4. For each **check** hit (emails, long ID numbers, UUIDs, Team IDs): ask whether it's meant to be public. A support address on the site is fine; a personal email, an app's store ID in a shared example, or a Team ID in a public template usually isn't.
5. Also look at what the script can't: `git status` for files that shouldn't be there (`release/`, `captures/`, `out/`, `.ipa`, `.aab`, screenshots with personal data), and staged images that show real people's data.
6. To run it before every commit, the header of `check-secrets.sh` shows the one-line pre-commit hook. Install it only if they want it.
