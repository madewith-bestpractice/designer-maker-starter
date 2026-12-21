#!/usr/bin/env python3
"""Ship an Android App Bundle with its listing text and images, all in ONE edit. Dry run by default.

    play_ship.py <package> <app-release.aab> <notes.json> [--listing listing.json]
        [--image icon=icon-512.png] [--image featureGraphic=art.png]
        [--shots phoneScreenshots:en-US=shots/en] [--shots phoneScreenshots:es-419=shots/es]
        [--lang en-US --lang es-419] [--track production] [--fraction 0.2] [--name "49 (1.3.0)"]
        [--add-languages]
        [--commit --nothing-in-review]

Use this instead of play_release.py + play_listing.py + play_shots.py when a release
changes more than the bundle. It's the safest way not to cancel your own review. A Play commit can cancel a submission in review, so three
commits in a row can cancel the first; one edit goes to review as one change.

The release is named "<versionCode> (<versionName>)", e.g. "49 (1.3.0)", read from the
bundle's manifest and checked against the versionCode Play reads; --name overrides it.

notes.json maps language -> release notes (500). listing.json maps language -> title (30),
shortDescription (80), fullDescription (4000). --image replaces that single image type for
every listing language (or only the --lang ones). --shots replaces one screenshot type for
one language with the PNGs in a folder, in name order, skipping contact sheets.
A listing.json language that isn't a listing language yet is refused unless you pass
--add-languages; it then needs title, shortDescription and fullDescription and is created
whole (PUT) in the same edit, and release notes may use it. A new language gets no images
of its own: Play shows the default language's screenshots and feature graphic for it.
The dry run still uploads everything into a throwaway edit, which checks the version code and signing, then discards it.
Before --commit, open Play Console > Publishing overview and Submission activity: if
anything is In review, don't commit. After a commit it reads everything back.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import storeutil as su  # noqa: E402

LIMITS = {"title": 30, "shortDescription": 80, "fullDescription": 4000, "video": 500}
SINGLE = {"icon": (512, 512), "featureGraphic": (1024, 500)}
SHOT_TYPES = {"phoneScreenshots", "sevenInchScreenshots", "tenInchScreenshots"}

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("package"); p.add_argument("aab", type=Path); p.add_argument("notes_json")
p.add_argument("--listing")
p.add_argument("--image", action="append", default=[], help="type[:language]=file, e.g. icon=icon-512.png")
p.add_argument("--lang", action="append", help="limit --image to these languages")
p.add_argument("--shots", action="append", default=[], help="type:language=folder of PNGs")
p.add_argument("--track", default="production")
p.add_argument("--fraction", type=float)
p.add_argument("--name", help="release name (default: \"<versionCode> (<versionName>)\" read from the bundle's manifest, e.g. \"46 (1.0.6)\")")
p.add_argument("--add-languages", action="store_true",
               help="create listing.json languages that have no listing yet (needs all three text fields)")
su.add_play_write_flags(p)
a = p.parse_args()

notes = json.load(open(a.notes_json, encoding="utf-8"))
if "_EXAMPLE" in notes:
    sys.exit("this is an example file: write your own text and delete the \"_EXAMPLE\" line")
for lang, t in notes.items():
    if len(t) > 500:
        sys.exit(f"{lang}: release notes {len(t)} > 500")
want = json.load(open(a.listing, encoding="utf-8")) if a.listing else {}
if "_EXAMPLE" in want:
    sys.exit("this is an example file: write your own text and delete the \"_EXAMPLE\" line")
for lang, f in want.items():
    for k, v in f.items():
        if k not in LIMITS or len(v) > LIMITS[k]:
            sys.exit(f"{lang}.{k}: unknown field or over {LIMITS.get(k)} ({len(v)})")
images = []
for item in a.image:
    spec, _, path = item.partition("=")
    typ, _, lang = spec.partition(":")
    if typ not in SINGLE or not Path(path).is_file():
        sys.exit(f"--image {item}: want one of {sorted(SINGLE)}[:<language>]=<existing file>")
    images.append((typ, lang, Path(path)))

shots = []
for item in a.shots:
    spec, _, folder = item.partition("=")
    typ, _, lang = spec.partition(":")
    files = sorted(f for f in Path(folder).glob("*.png") if "contact" not in f.name.lower())
    if typ not in SHOT_TYPES or not lang or not 2 <= len(files) <= 8:
        sys.exit(f"--shots {item}: want {sorted(SHOT_TYPES)}:<language>=<folder of 2-8 PNGs>, found {len(files)}")
    shots.append((typ, lang, files))

name, aab_code = su.play_release_name(a.aab, a.name)
with su.PlayEdit(a.package) as e:
    for r in e.get(f"tracks/{a.track}").get("releases", []):
        print(f"  {a.track} now: {r.get('name')} {r.get('versionCodes')} {r.get('status')}")
    cur = {l["language"]: l for l in e.get("listings").get("listings", [])}
    new = [lang for lang in want if lang not in cur]
    if new and not a.add_languages:
        sys.exit(f"{new} not listing languages yet {sorted(cur)}: pass --add-languages to create them")
    for lang in new:
        missing = [k for k in ("title", "shortDescription", "fullDescription") if not want[lang].get(k)]
        if missing:
            sys.exit(f"{lang}: a new language needs {missing}")
    for lang in [*notes, *(a.lang or []), *(s[1] for s in shots)]:
        if lang not in cur and lang not in new:
            sys.exit(f"{lang} is not a listing language: {sorted(cur)}")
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
    e.call("PUT", f"tracks/{a.track}", {"track": a.track, "releases": [rel]})
    print(f"  {a.track} -> {rel['name']} {rel['status']}{' ' + str(a.fraction) if a.fraction else ''}")
    for lang in new:
        e.call("PUT", f"listings/{lang}", {"language": lang, **want[lang]})
        print(f"  {lang}: new listing, " + ", ".join(f"{k} {len(v)}" for k, v in want[lang].items()) + " chars")
    if new:
        print(f"  new languages {new} have no images of their own; Play shows the default language's")
    for lang, f in want.items():
        if lang in new:
            continue
        ch = {k: v for k, v in f.items() if cur[lang].get(k, "") != v}
        for k, v in ch.items():
            print(f"  {lang}.{k}: {len(cur[lang].get(k, ''))} -> {len(v)} chars")
        if ch:
            e.call("PATCH", f"listings/{lang}", ch)
    for typ, only, path in images:
        for lang in ([only] if only else a.lang or sorted(cur)):
            now = [i["sha256"][:12] for i in e.get(f"listings/{lang}/{typ}").get("images", [])]
            e.call("DELETE", f"listings/{lang}/{typ}")
            e.upload_file(f"listings/{lang}/{typ}", path, "image/png")
            print(f"  {lang} {typ}: {now} -> {hashlib.sha256(path.read_bytes()).hexdigest()[:12]}")
    for typ, lang, files in shots:
        now = len(e.get(f"listings/{lang}/{typ}").get("images", []))
        e.call("DELETE", f"listings/{lang}/{typ}")
        for f in files:
            e.upload_file(f"listings/{lang}/{typ}", f, "image/png")
        print(f"  {lang} {typ}: {now} now -> {len(files)}")
    done = e.commit(a)

if done:
    with su.PlayEdit(a.package) as e:
        for r in e.get(f"tracks/{a.track}").get("releases", []):
            print(f"  read back {a.track}: {r.get('name')} {r.get('versionCodes')} {r.get('status')}")
        now = {l["language"]: l for l in e.get("listings").get("listings", [])}
        for lang, f in want.items():
            print(f"  read back {lang} text matches:", all(now[lang].get(k) == v for k, v in f.items()))
        for typ, only, path in images:
            sha = hashlib.sha256(path.read_bytes()).hexdigest()
            for lang in ([only] if only else a.lang or sorted(cur)):
                live = [i["sha256"] for i in e.get(f"listings/{lang}/{typ}").get("images", [])]
                print(f"  read back {lang} {typ} matches file:", live == [sha])
        for typ, lang, files in shots:
            live = [i["sha256"] for i in e.get(f"listings/{lang}/{typ}").get("images", [])]
            print(f"  read back {lang} {typ} matches files in order:",
                  live == [hashlib.sha256(f.read_bytes()).hexdigest() for f in files])
