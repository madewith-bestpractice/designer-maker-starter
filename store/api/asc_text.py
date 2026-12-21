#!/usr/bin/env python3
"""Set App Store text for one version, per locale, from a JSON file. Dry run by default.

    asc_text.py <app_id> <version> <text.json> [--platform IOS] [--send] [--allow-name]

text.json maps locale -> fields. Any subset of:
  version fields:  description, keywords, promotionalText, whatsNew, supportUrl, marketingUrl
  app info fields: name, subtitle, privacyPolicyUrl     (on the editable app info)
e.g. {"en-US": {"keywords": "stairs,framing", "whatsNew": "Fixes."}, "es-MX": {...}}

Prints a before -> after line per changed field and checks Apple's limits. Writes
only with --send. Changing `name` also needs --allow-name: App Store names are
unique per locale, a refused name comes back 409 DUPLICATE.DIFFERENT_ACCOUNT, and
an accepted one is set immediately, so only send a name you've decided on, in the order you'd accept them.
Promotional text can change at any time; everything else needs a version that
is still editable (PREPARE_FOR_SUBMISSION, or rejected).
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import asc  # noqa: E402
import storeutil as su  # noqa: E402

VERSION_FIELDS = {"description": 4000, "keywords": 100, "promotionalText": 170, "whatsNew": 4000,
                  "supportUrl": 255, "marketingUrl": 255}
INFO_FIELDS = {"name": 30, "subtitle": 30, "privacyPolicyUrl": 255}

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("app_id")
p.add_argument("version")
p.add_argument("text_json")
p.add_argument("--platform", default="IOS", choices=su.PLATFORMS)
p.add_argument("--send", action="store_true", help="write the changes (default: dry run)")
p.add_argument("--allow-name", action="store_true", help="permit changing the app name")
a = p.parse_args()

text = json.load(open(a.text_json, encoding="utf-8"))
if "_EXAMPLE" in text:
    sys.exit("this is an example file: write your own text and delete the \"_EXAMPLE\" line")
bad = []
for loc, fields in text.items():
    for k, v in fields.items():
        lim = VERSION_FIELDS.get(k) or INFO_FIELDS.get(k)
        if lim is None:
            bad.append(f"{loc}.{k}: unknown field")
        elif len(v) > lim:
            bad.append(f"{loc}.{k}: {len(v)} > {lim}")
        if k == "keywords" and (", " in v):
            bad.append(f"{loc}.keywords: no spaces after commas (they count against the 100)")
        if k == "name" and not a.allow_name:
            bad.append(f"{loc}.name: pass --allow-name to change the app name")
if bad:
    sys.exit("refusing:\n  " + "\n  ".join(bad))

v = su.find_version(a.app_id, a.version, a.platform)
state = v["attributes"]["appStoreState"]
vlocs = su.version_locs(v["id"])
needs_info = any(k in INFO_FIELDS for f in text.values() for k in f)
ilocs = su.info_locs(su.editable_app_info(a.app_id)["id"]) if needs_info else {}
print(f"{a.platform} {a.version} {state}" + ("" if a.send else "  (dry run)"))
if state not in su.EDITABLE and any(set(f) - {"promotionalText"} for f in text.values()):
    print(f"  warning: {state} is not an editable state; only promotionalText will be accepted")


def apply(kind, loc_obj, changes):
    if a.send and changes:
        asc.call("PATCH", f"/v1/{kind}/{loc_obj['id']}",
                 {"data": {"type": kind, "id": loc_obj["id"], "attributes": changes}})


for loc, fields in text.items():
    for kind, table, allowed in (("appStoreVersionLocalizations", vlocs, VERSION_FIELDS),
                                 ("appInfoLocalizations", ilocs, INFO_FIELDS)):
        want = {k: v for k, v in fields.items() if k in allowed}
        if not want:
            continue
        if loc not in table:
            print(f"  {loc}: no {kind} for this locale (add the locale in App Store Connect first)")
            continue
        cur = table[loc]["attributes"]
        changes = {k: v for k, v in want.items() if (cur.get(k) or "") != v}
        for k, val in changes.items():
            old = (cur.get(k) or "").replace("\n", " / ")
            print(f"  {loc}.{k}: {old[:70]!r} -> {val.replace(chr(10), ' / ')[:70]!r} ({len(val)})")
        if not changes:
            print(f"  {loc}: {kind.replace('Localizations', '')} already up to date")
        apply(kind, table[loc], changes)
if a.send:
    print("sent. Re-run asc_status.py to read it back.")
