#!/bin/zsh
# Drive an app's file-drop screenshot harness, then capture the screen.
#   pose.sh <udid> <bundle id> <out.png|-> <file name> <json> [<json>...]
# Each JSON is written to <app Documents>/<file name> (e.g. shot.json), 2.5 s apart
# (override with WAIT=4). A "n" counter is appended to each JSON so identical poses still
# change the file. Pass - as out.png to pose without capturing.
# The app side: see screenshots/flutter-kit (it polls the file and acts on it).
set -u
D=$1; B=$2; OUT=$3; F=$4; shift 4
DOCS=$(xcrun simctl get_app_container $D $B data)/Documents || exit 1
for j in "$@"; do
  print -r -- "${j%\}}, \"n\": $RANDOM$RANDOM}" > $DOCS/$F
  /bin/sleep ${WAIT:-2.5}
done
[[ $OUT == - ]] || { xcrun simctl io $D screenshot --type=png $OUT >/dev/null && echo "$OUT"; }
