#!/usr/bin/env python3
"""Replace a version's App Store screenshots, in order, per locale. Dry run by default.

    asc_shots.py <app_id> <version> --root <dir>
        --set APP_IPHONE_67=ios-iphone-69 [--set APP_IPAD_PRO_3GEN_129=ios-ipad-13:02,04,06]
        --locale en-US=en --locale en-CA=en --locale es-MX=es
        [--remove APP_IPHONE_65] [--platform IOS] [--send]

Files are <root>/<set folder>/<locale folder>/*.png, uploaded in name order. The
optional `:02,04` after a folder keeps only those file stems. Each listed set is
emptied and refilled; --remove deletes a whole set type (e.g. an old 6.5" set
that would otherwise keep showing on 6.5" phones). Run check_shots.py on the
folders first. Assets process for a few minutes after upload; asc_status.py
--shots shows when they're all COMPLETE.

Display types: APP_IPHONE_67 (6.9"/6.7": 1320x2868, 1290x2796), APP_IPHONE_65
(1242x2688, 1284x2778), APP_IPAD_PRO_3GEN_129 (13": 2064x2752, 2048x2732),
APP_DESKTOP (Mac: 2880x1800 and others).
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import asc  # noqa: E402
import storeutil as su  # noqa: E402


def pair(s):
    if "=" not in s:
        raise argparse.ArgumentTypeError(f"expected KEY=VALUE, got {s!r}")
    return tuple(s.split("=", 1))


p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("app_id")
p.add_argument("version")
p.add_argument("--root", required=True, type=Path)
p.add_argument("--set", dest="sets", action="append", type=pair, required=True, metavar="TYPE=FOLDER[:a,b]")
p.add_argument("--locale", dest="locales", action="append", type=pair, required=True, metavar="LOCALE=FOLDER")
p.add_argument("--remove", action="append", default=[], metavar="TYPE")
p.add_argument("--platform", default="IOS", choices=su.PLATFORMS)
p.add_argument("--send", action="store_true", help="upload (default: dry run)")
a = p.parse_args()

plan = []
for kind, spec in a.sets:
    folder, _, picks = spec.partition(":")
    for loc, sub in a.locales:
        files = sorted((a.root / folder / sub).glob("*.png"))
        if picks:
            keep = picks.split(",")
            files = [f for f in files if f.stem in keep]
            missing = set(keep) - {f.stem for f in files}
            if missing:
                sys.exit(f"{folder}/{sub}: missing {sorted(missing)}")
        if not files:
            sys.exit(f"no PNGs in {a.root / folder / sub}")
        if len(files) > 10:
            sys.exit(f"{folder}/{sub}: {len(files)} files, Apple allows 10 per set")
        plan.append((loc, kind, files))

v = su.find_version(a.app_id, a.version, a.platform)
print(f"{a.platform} {a.version} {v['attributes']['appStoreState']}" + ("" if a.send else "  (dry run)"))
if v["attributes"]["appStoreState"] not in su.EDITABLE:
    sys.exit("that version can't take new screenshots in its current state")
locs = su.version_locs(v["id"])
for loc, _ in a.locales:
    if loc not in locs:
        sys.exit(f"{loc} is not a localization of {a.version}: {sorted(locs)}")


def sets_of(loc_id):
    return {s["attributes"]["screenshotDisplayType"]: s["id"]
            for s in asc.get_all(f"/v1/appStoreVersionLocalizations/{loc_id}/appScreenshotSets")}


for loc, kind, files in plan:
    lid = locs[loc]["id"]
    have = sets_of(lid)
    old = asc.get_all(f"/v1/appScreenshotSets/{have[kind]}/appScreenshots") if kind in have else []
    print(f"  {loc} {kind}: {len(old)} now -> {len(files)}: {[f.stem for f in files]}")
    if not a.send:
        continue
    sid = have.get(kind) or asc.call("POST", "/v1/appScreenshotSets", {"data": {"type": "appScreenshotSets",
        "attributes": {"screenshotDisplayType": kind},
        "relationships": {"appStoreVersionLocalization": {"data": {"type": "appStoreVersionLocalizations", "id": lid}}}}})["data"]["id"]
    for s in old:
        asc.call("DELETE", f"/v1/appScreenshots/{s['id']}")
    ids = [su.upload_asset("appScreenshots", "appScreenshotSet", "appScreenshotSets", sid, f,
                           file_name=f"{f.parent.parent.name}-{f.parent.name}-{f.name}") for f in files]
    asc.call("PATCH", f"/v1/appScreenshotSets/{sid}/relationships/appScreenshots",
             {"data": [{"type": "appScreenshots", "id": i} for i in ids]})

for kind in a.remove:
    for loc, _ in a.locales:
        have = sets_of(locs[loc]["id"])
        if kind not in have:
            continue
        print(f"  {loc}: remove {kind}")
        if a.send:
            for s in asc.get_all(f"/v1/appScreenshotSets/{have[kind]}/appScreenshots"):
                asc.call("DELETE", f"/v1/appScreenshots/{s['id']}")
            asc.call("DELETE", f"/v1/appScreenshotSets/{have[kind]}")
if a.send:
    print("uploaded. Check processing with: asc_status.py", a.app_id, "--shots")
