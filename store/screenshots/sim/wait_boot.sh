#!/bin/zsh
# Wait until a booted simulator shows more than the black boot logo (simctl bootstatus
# returns before SpringBoard is drawable).   wait_boot.sh <udid> [max checks, default 200]
# Under heavy machine load a first boot has taken 20-50 minutes; this checks every 15 s.
D=${1:?udid}; N=${2:-200}; P=$(mktemp -t boot_probe).png
# The probe needs Pillow, which not every python3 on PATH has (here the first one
# doesn't). Without it every check read 0 and the wait always ran out.
# Set PY to choose one.
if [[ -z ${PY:-} ]]; then
  for c in python3 /usr/local/bin/python3 /opt/homebrew/bin/python3 /usr/bin/python3; do
    $c -c 'import PIL' 2>/dev/null && { PY=$c; break; }
  done
fi
[[ -n ${PY:-} ]] || { echo "wait_boot: no python3 with Pillow found (set PY=...)" >&2; exit 2; }
for i in $(seq 1 $N); do
  xcrun simctl io $D screenshot --type=png $P >/dev/null 2>&1
  m=$($PY -c "from PIL import Image,ImageStat; print(int(ImageStat.Stat(Image.open('$P').convert('L')).mean[0]))" 2>/dev/null || echo 0)
  if (( m > 40 )); then echo "booted (mean $m) after $i checks"; rm -f $P; exit 0; fi
  /bin/sleep 15
done
rm -f $P; echo "still booting after $N checks"; exit 1
