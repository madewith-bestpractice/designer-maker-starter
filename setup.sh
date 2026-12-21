#!/usr/bin/env bash
# setup.sh — creates the free Cloudflare pieces for your app, one step at a time.
#
#   ./setup.sh                 ask before each step (recommended)
#   ./setup.sh my-app          use "my-app" as the base name
#   ./setup.sh --dry-run       show what would happen, change nothing
#   ./setup.sh --yes           don't ask, say yes to every step
#
# Safe to run again. It skips anything that already exists.
# Everything it creates is on Cloudflare's free plan.

set -euo pipefail

DRY_RUN=0
ASSUME_YES=0
BASE_NAME=""

for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    --yes|-y)  ASSUME_YES=1 ;;
    -h|--help) sed -n '2,11p' "$0"; exit 0 ;;
    -*) echo "Unknown option: $arg (try --help)"; exit 1 ;;
    *)  BASE_NAME="$arg" ;;
  esac
done

ROOT="$(cd "$(dirname "$0")" && pwd)"
WORKER_DIR="$ROOT/worker"
TOML="$WORKER_DIR/wrangler.toml"

say()  { printf '\n%s\n' "$*"; }
ok()   { printf '  ✓ %s\n' "$*"; }
warn() { printf '  ! %s\n' "$*"; }
stop() { printf '\n✗ %s\n' "$*"; exit 1; }

# Ask a yes/no question. Default is yes.
confirm() {
  if [[ $DRY_RUN -eq 1 || $ASSUME_YES -eq 1 ]]; then return 0; fi
  local reply
  read -r -p "  $1 [Y/n] " reply || reply=""
  [[ -z "$reply" || "$reply" =~ ^[Yy] ]]
}

# Run a command, or print it in dry-run mode.
run() {
  if [[ $DRY_RUN -eq 1 ]]; then
    printf '  [dry run] %s\n' "$*"
  else
    "$@"
  fi
}

# ---------------------------------------------------------------- 1. Tools
say "Step 1 of 6 — Checking your tools"

command -v node >/dev/null 2>&1 || stop "Node.js is not installed.
  Install the LTS version from https://nodejs.org, close this window,
  open a new terminal, and run ./setup.sh again."
ok "Node.js $(node -v)"

command -v npx >/dev/null 2>&1 || stop "npx is missing. Reinstall Node.js from https://nodejs.org."

if command -v wrangler >/dev/null 2>&1; then
  WRANGLER=(wrangler)
  ok "Wrangler $(wrangler --version 2>/dev/null | tail -n1)"
else
  WRANGLER=(npx --yes wrangler)
  ok "Wrangler not installed globally. Using npx (first run downloads it)."
fi

# ---------------------------------------------------------------- 2. Login
say "Step 2 of 6 — Checking you're logged in to Cloudflare"

if [[ $DRY_RUN -eq 1 ]]; then
  printf '  [dry run] %s whoami\n' "${WRANGLER[*]}"
elif "${WRANGLER[@]}" whoami 2>&1 | grep -qi "not authenticated"; then
  stop "You're not logged in to Cloudflare yet.
  Run this, click Allow in the browser, then run ./setup.sh again:

      npx wrangler login"
else
  ok "Logged in."
fi

# ---------------------------------------------------------------- 3. Names
say "Step 3 of 6 — Choosing names"

default_name="$(basename "$ROOT" | tr '[:upper:]' '[:lower:]' | tr -c 'a-z0-9-' '-' | sed 's/--*/-/g; s/^-//; s/-$//')"
[[ -z "$default_name" ]] && default_name="my-app"

if [[ -z "$BASE_NAME" && $DRY_RUN -eq 0 && $ASSUME_YES -eq 0 ]]; then
  echo "  Pick a short name for your app: lowercase letters, numbers and dashes."
  read -r -p "  App name [$default_name]: " BASE_NAME || true
fi
BASE_NAME="${BASE_NAME:-$default_name}"
BASE_NAME="$(echo "$BASE_NAME" | tr '[:upper:]' '[:lower:]' | tr -c 'a-z0-9-' '-' | sed 's/--*/-/g; s/^-//; s/-$//')"
[[ -z "$BASE_NAME" ]] && stop "That name had no usable letters. Try again with something like: my-app"

WORKER_NAME="$BASE_NAME-api"
DB_NAME="$BASE_NAME-db"
BUCKET_NAME="$BASE_NAME-files"
PAGES_NAME="$BASE_NAME"

echo "  Worker (API):   $WORKER_NAME"
echo "  Database (D1):  $DB_NAME"
echo "  Files (R2):     $BUCKET_NAME"
echo "  Website:        $PAGES_NAME  (will live at https://$PAGES_NAME.pages.dev)"

# ---------------------------------------------------------------- 4. D1
say "Step 4 of 6 — Database (Cloudflare D1, free)"

find_db_id() {
  "${WRANGLER[@]}" d1 list --json 2>/dev/null | node -e '
    let s = ""; process.stdin.on("data", d => s += d).on("end", () => {
      try {
        const start = s.indexOf("[");
        const list = JSON.parse(s.slice(start));
        const hit = list.find(d => d.name === process.argv[1]);
        if (hit) process.stdout.write(hit.uuid || hit.database_id || "");
      } catch {}
    });' "$DB_NAME"
}

DB_ID=""
if [[ $DRY_RUN -eq 1 ]]; then
  printf '  [dry run] %s d1 list --json   (look for %s)\n' "${WRANGLER[*]}" "$DB_NAME"
  run "${WRANGLER[@]}" d1 create "$DB_NAME"
  DB_ID="<id-from-cloudflare>"
else
  DB_ID="$(find_db_id)"
  if [[ -n "$DB_ID" ]]; then
    ok "Database $DB_NAME already exists. Using it."
  elif confirm "Create database \"$DB_NAME\"?"; then
    if ! "${WRANGLER[@]}" d1 create "$DB_NAME"; then
      stop "Could not create the database. If the name is taken, run ./setup.sh again with another name:
      ./setup.sh my-other-name"
    fi
    DB_ID="$(find_db_id)"
    [[ -n "$DB_ID" ]] || stop "Created the database but couldn't read its ID. Run ./setup.sh again."
    ok "Created database $DB_NAME."
  else
    warn "Skipped. Your Worker needs a database to save notes."
  fi
fi

# ---------------------------------------------------------------- 5. R2
say "Step 5 of 6 — File storage (Cloudflare R2, free up to 10 GB)"
echo "  Note: R2 asks for a card on file in the Cloudflare dashboard the first time,"
echo "  even on the free plan. If this step fails, open dash.cloudflare.com → R2,"
echo "  follow the prompt, then run ./setup.sh again."

if [[ $DRY_RUN -eq 1 ]]; then
  printf '  [dry run] %s r2 bucket list   (look for %s)\n' "${WRANGLER[*]}" "$BUCKET_NAME"
  run "${WRANGLER[@]}" r2 bucket create "$BUCKET_NAME"
elif "${WRANGLER[@]}" r2 bucket list 2>/dev/null | grep -Eq "^name:[[:space:]]+$BUCKET_NAME\$"; then
  ok "Bucket $BUCKET_NAME already exists. Using it."
elif confirm "Create file bucket \"$BUCKET_NAME\"?"; then
  "${WRANGLER[@]}" r2 bucket create "$BUCKET_NAME" || warn "Could not create the bucket. See the note above."
else
  warn "Skipped. File uploads won't work until a bucket exists."
fi

# ---------------------------------------------------------------- Write config
say "Saving names into worker/wrangler.toml"
if [[ $DRY_RUN -eq 1 ]]; then
  printf '  [dry run] write name=%s, database_name=%s, database_id=%s, bucket_name=%s\n' \
    "$WORKER_NAME" "$DB_NAME" "$DB_ID" "$BUCKET_NAME"
else
  node -e '
    const fs = require("fs");
    const [file, worker, db, id, bucket] = process.argv.slice(1);
    let t = fs.readFileSync(file, "utf8");
    t = t.replace(/^name = ".*"$/m, `name = "${worker}"`)
         .replace(/^database_name = ".*"$/m, `database_name = "${db}"`)
         .replace(/^bucket_name = ".*"$/m, `bucket_name = "${bucket}"`);
    if (id) t = t.replace(/^database_id = ".*"$/m, `database_id = "${id}"`);
    fs.writeFileSync(file, t);
  ' "$TOML" "$WORKER_NAME" "$DB_NAME" "$DB_ID" "$BUCKET_NAME"
  ok "Saved."
fi

# Tables: local copy (for testing on your computer) and the real one.
if [[ -n "$DB_ID" ]]; then
  say "Adding tables to the database"
  if confirm "Add tables (from worker/schema.sql) to the database?"; then
    (cd "$WORKER_DIR" && run "${WRANGLER[@]}" d1 execute "$DB_NAME" --local --file=schema.sql --yes)
    (cd "$WORKER_DIR" && run "${WRANGLER[@]}" d1 execute "$DB_NAME" --remote --file=schema.sql --yes)
    ok "Tables ready (on your computer and on Cloudflare)."
  fi
fi

# ---------------------------------------------------------------- 6. Pages
say "Step 6 of 6 — Website project (Cloudflare Pages, free)"
echo "  This makes an empty website project. Nothing is published yet."

if [[ $DRY_RUN -eq 1 ]]; then
  printf '  [dry run] %s pages project list   (look for %s)\n' "${WRANGLER[*]}" "$PAGES_NAME"
  run "${WRANGLER[@]}" pages project create "$PAGES_NAME" --production-branch=main
elif "${WRANGLER[@]}" pages project list 2>/dev/null | grep -Fq -- " $PAGES_NAME "; then
  ok "Website project $PAGES_NAME already exists."
elif confirm "Create website project \"$PAGES_NAME\"?"; then
  "${WRANGLER[@]}" pages project create "$PAGES_NAME" --production-branch=main \
    || warn "Could not create it. If the name is taken, pick another and run: npx wrangler pages project create NEW-NAME --production-branch=main"
else
  warn "Skipped."
fi

# ---------------------------------------------------------------- Done
cat <<EOF

────────────────────────────────────────────────────────
Done. Nothing has been published yet. Here's what to do next:

Each command below starts from this kit's folder.

1. Try it on your computer:
     cd worker
     npx wrangler dev
   Open http://localhost:8787/api/health — you should see {"ok":true}.
   Press Ctrl+C to stop, then type: cd ..

2. Publish (free; this makes things public):
     cd worker && npx wrangler deploy && cd ..
     npx wrangler pages deploy site --project-name=$PAGES_NAME

3. Turn on saving with a password (pick any long random text):
     cd worker && npx wrangler secret put WRITE_TOKEN && cd ..
   For testing on your computer, also make a file worker/.dev.vars containing:
     WRITE_TOKEN=the-same-text

4. Optional: publish automatically from GitHub. See README, step 10.
   Use this as the PAGES_PROJECT variable: $PAGES_NAME
────────────────────────────────────────────────────────
EOF
