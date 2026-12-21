#!/bin/zsh
# One quick screenshot of a page with headless Chrome (no Node needed).
#   shot.sh <url> <out.png> [width=1440] [height=6000]
# Env: CHROME (default Google Chrome). For several pages, both widths and console
# errors, use shot.mjs instead.
CH=${CHROME:-"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"}
W=$(mktemp -d)
"$CH" --headless=new --disable-gpu --hide-scrollbars --user-data-dir=$W --no-first-run \
  --window-size=${3:-1440},${4:-6000} --virtual-time-budget=4000 --screenshot="$2" "$1" 2>/dev/null
rm -rf $W; [[ -f $2 ]] && echo "$2"
