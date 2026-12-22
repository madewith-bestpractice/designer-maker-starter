#!/usr/bin/env python3
"""Replace Play listing images (phone screenshots by default), in order, per language.
Dry run by default.

    play_shots.py <package> --lang en-US=play/en --lang es-419=play/es [--type phoneScreenshots]
        [--commit --nothing-in-review]

Each folder's *.png are uploaded in name order, skipping contact
sheets. A screenshot type needs 2-8 files. Phone screenshots:
16:9 or 9:16, each side 320-3840 px (1080x1920 is safe). Types: phoneScreenshots,
sevenInchScreenshots, tenInchScreenshots, featureGraphic (one 1024x500 file), icon
(one 512x512). After committing, it reads the images back and compares sha256s.
"""
import argparse
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import storeutil as su  # noqa: E402

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("package")
p.add_argument("--lang", action="append", required=True, metavar="LANG=FOLDER")
p.add_argument("--type", default="phoneScreenshots",
               choices=sorted(su.PLAY_SHOT_TYPES | set(su.PLAY_SINGLE)))
su.add_play_write_flags(p)
a = p.parse_args()
plan = []
for spec in a.lang:
    lang, folder = spec.split("=", 1)
    files = sorted(f for f in Path(folder).glob("*.png") if "contact" not in f.name.lower())
    low, high = (2, 8) if a.type in su.PLAY_SHOT_TYPES else (1, 1)
    if not low <= len(files) <= high:
        sys.exit(f"{lang} {a.type}: want {low if low == high else '2-8'} PNG(s) in {folder}, found {len(files)}")
    plan.append((lang, files))
with su.PlayEdit(a.package) as e:
    langs = {l["language"] for l in e.get("listings").get("listings", [])}
    for lang, files in plan:
        if lang not in langs:
            sys.exit(f"{lang} is not a listing language: {sorted(langs)}")
        now = len(e.get(f"listings/{lang}/{a.type}").get("images", []))
        print(f"  {lang} {a.type}: {now} now -> {len(files)}")
        e.call("DELETE", f"listings/{lang}/{a.type}")
        for f in files:
            e.upload_file(f"listings/{lang}/{a.type}", f, "image/png")
    done = e.commit(a)
if done:
    with su.PlayEdit(a.package) as e:
        for lang, files in plan:
            live = [i["sha256"] for i in e.get(f"listings/{lang}/{a.type}").get("images", [])]
            print(f"  {lang}: matches local files in order:",
                  live == [hashlib.sha256(f.read_bytes()).hexdigest() for f in files])
