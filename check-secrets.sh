#!/usr/bin/env bash
# Look for keys, passwords and personal details before you commit or share this folder.
#
#   ./check-secrets.sh            scan every file git tracks, plus new files not yet added
#   ./check-secrets.sh --staged   scan only what's staged for the next commit (for a pre-commit hook)
#
# Prints file:line and what kind of thing it found, never the value itself.
# "secret" hits exit 1. "check" hits (email addresses, long ID numbers, UUIDs) are
# printed for you to look at; many are fine (a support address you meant to publish).
# If gitleaks or trufflehog is installed, it runs that too.
#
# To run it before every commit (a git pre-commit hook), run this once in the kit's folder:
#   printf '#!/bin/sh\nexec ./check-secrets.sh --staged\n' > .git/hooks/pre-commit && chmod +x .git/hooks/pre-commit
# A commit then stops when a secret is found. Delete .git/hooks/pre-commit to turn it off.
set -u
cd "$(git rev-parse --show-toplevel 2>/dev/null || pwd)"

SECRET=(
  'private key block|-----BEGIN ([A-Z]+ )?PRIVATE KEY-----'
  'service account key|"private_key"[[:space:]]*:'
  'Stripe live key|(sk|rk)_live_[0-9A-Za-z]{10,}'
  'GitHub token|gh[pousr]_[0-9A-Za-z]{30,}'
  'AWS access key|AKIA[0-9A-Z]{16}'
  'Google API key|AIza[0-9A-Za-z_-]{35}'
  'Slack token|xox[abprs]-[0-9A-Za-z-]{10,}'
  'password or token assignment|(password|passwd|secret|api_key|apikey|token)[[:space:]]*[:=][[:space:]]*["'"'"'][^"'"'"'[:space:]]{12,}'
)
CHECK=(
  'email address|[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}'
  'long ID number|(^|[^0-9.])[0-9]{9,}([^0-9.]|$)'
  'UUID|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}'
  'Apple Team ID|[Tt]eam[ _-]?(ID|Id|id)?[^A-Za-z0-9]{1,6}[A-Z0-9]{10}([^A-Za-z0-9]|$)'
)
# Files that are fine to mention patterns in: this script.
SKIP='^check-secrets\.sh$'

root=.
if [[ ${1:-} == --staged ]]; then
  # Copy what's staged into a temp folder, so the scan sees exactly what would be committed.
  root=$(mktemp -d)
  trap 'rm -rf "$root"' EXIT
  while IFS= read -r f; do
    [[ -z $f ]] && continue
    mkdir -p "$root/$(dirname "$f")" && git show ":$f" > "$root/$f" 2>/dev/null
  done < <(git diff --cached --name-only --diff-filter=ACMR)
  files=$(cd "$root" && find . -type f | sed 's#^\./##')
else
  files=$( { git ls-files; git ls-files --others --exclude-standard; } | sort -u)
fi

bad=0; look=0
list=()
while IFS= read -r f; do
  [[ -z $f || $f =~ $SKIP ]] && continue
  case $f in
    *.p8|*.p12|*.mobileprovision|*.keystore|*.jks|.env|.env.*|*.dev.vars|*/.env|*/.dev.vars)
      echo "secret  $f: a key or secrets file should never be in git"; bad=1; continue;;
    *.png|*.jpg|*.jpeg|*.gif|*.mp4|*.mov|*.ttf|*.otf|*.woff|*.woff2|*.ico|*.pdf) continue;;
  esac
  [[ -f $root/$f ]] && list+=("$f")
done <<< "$files"

scan() {  # scan <label> <grep flags> <rule>...
  local label=$1 flags=$2; shift 2
  local rule name re
  for rule in "$@"; do
    name=${rule%%|*}; re=${rule#*|}
    while IFS=: read -r f line _; do
      [[ -n $line ]] || continue
      echo "$label $f:$line: $name"
      [[ $label == secret* ]] && bad=1 || look=1
    done < <(cd "$root" && printf '%s\0' "${list[@]}" | xargs -0 grep -HnI $flags -- "$re" 2>/dev/null \
             | grep -vE '(example\.(com|org)|noreply@)')
  done
}
if (( ${#list[@]} )); then
  scan "secret " -Ei "${SECRET[@]}"
  scan "check  " -E "${CHECK[@]}"
fi

if command -v gitleaks >/dev/null; then
  echo "running gitleaks…"; gitleaks detect --no-banner --redact || bad=1
elif command -v trufflehog >/dev/null; then
  echo "running trufflehog…"; trufflehog filesystem . --no-update --fail || bad=1
fi

if (( bad )); then
  echo "Found something that looks like a secret. Remove it before committing; if it was ever pushed, revoke it."
  exit 1
fi
(( look )) && echo "Nothing that looks like a secret. Look over the 'check' lines above; many are fine."
(( look )) || echo "Nothing found."
exit 0
