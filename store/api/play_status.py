#!/usr/bin/env python3
"""Read-only Google Play overview of one app. Opens an edit and always deletes it.

    play_status.py <package> [--listings]

Prints each track's releases (name, version codes, status, rollout, note
languages) and each listing language's title, short description and image
counts. It can't see what is in review: for that, open Play Console >
Publishing overview and Submission activity (there is no API for it).
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import storeutil as su  # noqa: E402

IMAGES = ("phoneScreenshots", "sevenInchScreenshots", "tenInchScreenshots", "featureGraphic", "icon")
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("package")
p.add_argument("--listings", action="store_true", help="also show listing text lengths and image counts")
a = p.parse_args()
with su.PlayEdit(a.package) as e:
    d = e.get("details")
    print(f"{a.package}  default language={d.get('defaultLanguage')}  contact={bool(d.get('contactEmail'))}")
    for t in e.get("tracks").get("tracks", []):
        for r in t.get("releases", []):
            print(f"  {t['track']:10} {r.get('name')!s:16} codes={r.get('versionCodes')} {r.get('status')}"
                  f"{' ' + str(r['userFraction']) if 'userFraction' in r else ''}"
                  f" notes={[n['language'] for n in r.get('releaseNotes', [])]}")
    for l in e.get("listings").get("listings", []):
        lang = l["language"]
        print(f"  listing {lang}: {l.get('title')!r} | short[{len(l.get('shortDescription', ''))}]"
              f" full[{len(l.get('fullDescription', ''))}]")
        if a.listings:
            counts = {t: len(e.get(f"listings/{lang}/{t}").get("images", [])) for t in IMAGES}
            print("     images:", counts)
