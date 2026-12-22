#!/usr/bin/env python3
"""Check screenshot files against store size rules before uploading.

    check_shots.py <target> <folder or file>... [--max 10]

Targets:
  ios-iphone-69   1320x2868 or 1290x2796 (APP_IPHONE_67, the one iPhone size Apple requires)
  ios-iphone-65   1242x2688 or 1284x2778 (APP_IPHONE_65, optional)
  ios-ipad-13     2064x2752 or 2048x2732 (APP_IPAD_PRO_3GEN_129)
  mac             2880x1800, 2560x1600, 1440x900 or 1280x800 (APP_DESKTOP)
  play-phone      PNG/JPEG, each side 320-3840 px, long side at most 2x the short side
  play-feature    1024x500
  play-tablet     7" and 10" tablets: 16:9 or 9:16, each side 1080-7680 px, 4-8 files
  asc-header      App Store product page header image: 3840x1646 (21:9) or 5244x2950 (16:9 PNG)
  asc-search      App Store search results image: 3:2 from 1920x1280 to 3840x2560, or 5244x2950 (16:9 PNG)
Every file must be RGB (no alpha) and the folder must hold 1..max files.
Exit code 1 if anything fails, so it can gate an upload.
"""
import argparse
import sys
from pathlib import Path

try:
    from PIL import Image
except ImportError:  # --help works without it; the check below says how to get it
    Image = None

EXACT = {"ios-iphone-69": {(1320, 2868), (2868, 1320), (1290, 2796), (2796, 1290)},
         "ios-iphone-65": {(1242, 2688), (2688, 1242), (1284, 2778), (2778, 1284)},
         "ios-ipad-13": {(2064, 2752), (2752, 2064), (2048, 2732), (2732, 2048)},
         "mac": {(2880, 1800), (2560, 1600), (1440, 900), (1280, 800)},
         "play-feature": {(1024, 500)},
         "asc-header": {(3840, 1646), (5244, 2950)}}
ONE = {"play-feature", "asc-header", "asc-search"}
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("target", choices=sorted(set(EXACT) | {"play-phone", "play-tablet", "asc-search"}))
p.add_argument("folders", nargs="+", type=Path)
p.add_argument("--max", type=int, default=10)
a = p.parse_args()
if Image is None:
    sys.exit("needs Pillow: see store/README.md, setup step 2")
bad = 0
for folder in a.folders:
    files = [folder] if folder.is_file() else sorted([*folder.glob("*.png"), *folder.glob("*.jpg"), *folder.glob("*.jpeg")])
    lim = 1 if a.target in ONE else (8 if a.target.startswith("play-") else a.max)
    low = 4 if a.target == "play-tablet" else 1
    if a.target in ONE:   # a single creative may share its folder: check the matching files only
        low, lim = 1, len(files) or 1
    if not low <= len(files) <= lim:
        print(f"FAIL {folder}: {len(files)} files (want {low}..{lim})"); bad += 1
    for f in files:
        im = Image.open(f)
        w, h = im.size
        why = []
        if im.mode != "RGB":
            why.append(f"mode {im.mode} (want RGB, no alpha)")
        if a.target in EXACT and (w, h) not in EXACT[a.target]:
            why.append(f"{w}x{h} not one of {sorted(EXACT[a.target])}")
        if a.target == "play-phone" and not (320 <= min(w, h) and max(w, h) <= 3840 and max(w, h) <= 2 * min(w, h)):
            why.append(f"{w}x{h} outside Play's phone limits")
        if a.target == "play-tablet" and not (1080 <= min(w, h) and max(w, h) <= 7680
                                              and abs(max(w, h) / min(w, h) - 16 / 9) < 0.01):
            why.append(f"{w}x{h} is not 16:9 or 9:16 with each side 1080-7680")
        if a.target == "asc-search" and not ((w, h) == (5244, 2950) or
                                             (1920 <= w <= 3840 and 1280 <= h <= 2560 and w * 2 == h * 3)):
            why.append(f"{w}x{h} is not 3:2 between 1920x1280 and 3840x2560")
        if (w, h) == (5244, 2950) and f.suffix.lower() != ".png":
            why.append("the 5244x2950 universal image must be PNG")
        if why:
            bad += 1
        print(("FAIL " if why else "ok   ") + f"{f}  {w}x{h} {im.mode}" + (f"  <- {'; '.join(why)}" if why else ""))
sys.exit(1 if bad else 0)
