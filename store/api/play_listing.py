#!/usr/bin/env python3
"""Set Play store listing text per language from a JSON file. Dry run by default.

    play_listing.py <package> <listing.json> [--add-languages]
        [--commit --nothing-in-review | --commit --not-sent-for-review]

listing.json maps language -> any of title (30), shortDescription (80),
fullDescription (4000), video (a YouTube URL). Prints before -> after per field.

A language with no listing yet is refused unless you pass --add-languages; it
then needs title, shortDescription and fullDescription, and is created whole
(PUT). A new language gets no images of its own: Play shows the default
language's screenshots and feature graphic for it until you add some.

Before --commit, open Play Console > Publishing overview: if anything is In
review, don't commit. Listing changes go to Google's review. After a commit it
reads every language back.

--commit --not-sent-for-review saves the changes in Play Console without sending
them (changesNotSentForReview=true). They wait in Publishing overview, next to
any edits made in the Console, until someone presses "Send changes for review".
Use it to batch API changes with Console-only ones (custom store listings) or
while another change is in review. Play only accepts it when the app isn't
sending changes for review automatically (for example after a rejection, or when
the Console already holds unsent changes); otherwise the commit is refused with
"Changes are sent for review automatically" and nothing is saved.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import storeutil as su  # noqa: E402

LIMITS = {"title": 30, "shortDescription": 80, "fullDescription": 4000, "video": 500}
NEEDED_FOR_NEW = ("title", "shortDescription", "fullDescription")
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("package"); p.add_argument("listing_json")
p.add_argument("--add-languages", action="store_true",
               help="create listings for languages that don't have one yet")
su.add_play_write_flags(p)
a = p.parse_args()
want = json.load(open(a.listing_json, encoding="utf-8"))
if "_EXAMPLE" in want:
    sys.exit("this is an example file: write your own text and delete the \"_EXAMPLE\" line")
for lang, f in want.items():
    for k, v in f.items():
        if k not in LIMITS or len(v) > LIMITS[k]:
            sys.exit(f"{lang}.{k}: unknown field or over {LIMITS.get(k)} ({len(v)})")
with su.PlayEdit(a.package) as e:
    cur = {l["language"]: l for l in e.get("listings").get("listings", [])}
    new = [lang for lang in want if lang not in cur]
    if new and not a.add_languages:
        sys.exit(f"{new} not listing languages yet {sorted(cur)}: pass --add-languages to create them")
    for lang in new:
        missing = [k for k in NEEDED_FOR_NEW if not want[lang].get(k)]
        if missing:
            sys.exit(f"{lang}: a new language needs {missing}")
    for lang, f in want.items():
        if lang in new:
            print(f"  {lang}: NEW listing")
            for k, v in f.items():
                print(f"    {k} ({len(v)}): {v[:60]!r}")
            e.call("PUT", f"listings/{lang}", {"language": lang, **f})
            continue
        ch = {k: v for k, v in f.items() if cur[lang].get(k, "") != v}
        for k, v in ch.items():
            print(f"  {lang}.{k}: {cur[lang].get(k, '')[:60]!r} -> {v[:60]!r} ({len(v)})")
        if ch:
            e.call("PATCH", f"listings/{lang}", ch)
        else:
            print(f"  {lang}: unchanged")
    if new:
        print(f"  new languages {new} have no images of their own; Play shows the default language's")
    done = e.commit(a)

if done:
    with su.PlayEdit(a.package) as e:
        now = {l["language"]: l for l in e.get("listings").get("listings", [])}
        for lang, f in want.items():
            ok = lang in now and all(now[lang].get(k) == v for k, v in f.items())
            print(f"  read back {lang} text matches:", ok)
