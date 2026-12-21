#!/usr/bin/env python3
"""Send an Android App Bundle to one or more Play tracks with release notes, in one edit. Dry run by default.

    play_release.py <package> <app-release.aab> <notes.json> [--track production[,alpha]]
        [--fraction 0.2] [--name "47 (1.0.21)"] [--commit --nothing-in-review]

notes.json maps language -> text (500 chars max), e.g. {"en-US": "...", "es-419": "..."}.
The release is named "<versionCode> (<versionName>)", e.g. "46 (1.0.6)", read from the
bundle's own manifest (base/manifest/AndroidManifest.xml) before anything is sent; the
versionCode is checked against the one Play reads from the upload. --name overrides it, and
is required if the manifest has no literal versionName (it stops and says so).
Without --fraction the release is "completed" (full rollout); with it, "inProgress"
at that share. --track takes a comma-separated list (e.g. production,alpha for
production plus closed testing): every track gets the same release in the SAME
edit, so one commit makes one submission. Never ship tracks as separate
commits: a later commit can cancel the earlier one's review. The dry run still uploads the bundle into the throwaway edit, which
checks the version code and signing, then discards it.
Before --commit, open Play Console > Publishing overview: if anything is In
review, don't commit (wait for the review to finish).
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import storeutil as su  # noqa: E402

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("package"); p.add_argument("aab", type=Path); p.add_argument("notes_json")
p.add_argument("--track", default="production",
               help="track name, or a comma-separated list sent in one edit (alpha = closed testing)")
p.add_argument("--fraction", type=float)
p.add_argument("--name", help="release name (default: \"<versionCode> (<versionName>)\" read from the bundle's manifest, e.g. \"46 (1.0.6)\")")
su.add_play_write_flags(p)
a = p.parse_args()
notes = json.load(open(a.notes_json, encoding="utf-8"))
if "_EXAMPLE" in notes:
    sys.exit("this is an example file: write your own text and delete the \"_EXAMPLE\" line")
for lang, t in notes.items():
    if len(t) > 500:
        sys.exit(f"{lang}: release notes {len(t)} > 500")
tracks = [t.strip() for t in a.track.split(",") if t.strip()]
name, aab_code = su.play_release_name(a.aab, a.name)
with su.PlayEdit(a.package) as e:
    for t in tracks:
        for r in e.get(f"tracks/{t}").get("releases", []):
            print(f"  {t} now: {r.get('name')} {r.get('versionCodes')} {r.get('status')}")
    b = e.upload_file("bundles", a.aab, "application/octet-stream")
    code = str(b["versionCode"])
    if aab_code and aab_code != code:
        sys.exit(f"Play read versionCode {code} from the upload, but the bundle manifest says {aab_code}")
    print("  bundle versionCode", code, b.get("sha256", "")[:12])
    rel = {"name": name, "versionCodes": [code],
           "releaseNotes": [{"language": l, "text": t} for l, t in notes.items()],
           "status": "inProgress" if a.fraction else "completed"}
    if a.fraction:
        rel["userFraction"] = a.fraction
    for t in tracks:
        e.call("PUT", f"tracks/{t}", {"track": t, "releases": [rel]})
        print(f"  {t} -> {rel['name']} {rel['status']}{' ' + str(a.fraction) if a.fraction else ''}")
    e.commit(a)
