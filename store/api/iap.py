#!/usr/bin/env python3
"""In-app purchases on App Store Connect and Google Play: list, rename, reprice, delete.

Dry run by default. App Store writes need --send; Play writes need --commit --nothing-in-review
(check Play Console > Publishing overview and Submission activity first, see store/LESSONS.md).

  iap.py list [--apple APP_ID ...] [--play PACKAGE ...] [--json out.json]
  iap.py set-names spec.json [--send] [--commit --nothing-in-review]
  iap.py set-price spec.json [--send] [--commit --nothing-in-review]
  iap.py delete APP_ID PRODUCT_ID [--send]
  iap.py create APP_ID PRODUCT_ID --reference-name NAME [--type NON_CONSUMABLE] [--family-sharable] [--send]

set-names spec (every key optional; only fields given are changed):
  {"apple": {"<app id>": {"<productId>": {
       "referenceName": "Small tip",
       "locs": {"en-US": {"name": "Your product name", "description": "..."}, "es-MX": {...}},
       "submit": true}}},                      # submit the IAP for review on its own afterwards
   "play":  {"<package>": {"<productId>": {
       "listings": {"en-US": {"title": "...", "description": "..."}}}}}}

  App Store: a locale that has a pending (not APPROVED) localization is edited in place. An
  APPROVED one can't be edited (409), so a new localization for the same locale is posted with the
  change; that starts an edit of the IAP (Apple copies every approved locale into a pending one)
  and the approved text stays live until the edit is approved. A missing locale is created. "submit" is refused while the app has a version
  submission open (waiting for review, in review or unresolved) unless --submit-anyway.
  Limits: display name 30, description 45, reference name 64. Play: title 55, description 200.

set-price spec: sets one USD price and lets each store equalize every other territory/region
  from it. App Store: replaces the whole price schedule (manual prices in other territories and
  scheduled changes are removed). Play: every region of that purchase option gets Play's
  converted price for the USD amount (availability is kept), and new regions get it too.
  {"apple": {"<app id>": {"<productId>": {"usd": "9.99"}}},
   "play":  {"<package>": {"<productId>": {"purchaseOption": "<id>", "usd": "9.99"}}}}

create: creates a new App Store IAP (App Store only; reference name and type; type can't be changed
  later). Then give it a localization with set-names and a price with set-price. A FIRST IAP for an
  app also needs an App Review screenshot and has to be added to the app's first version submission
  on the website (store/LESSONS.md). Play one-time products aren't created here.

delete: deletes an App Store IAP (only one that has never been approved can be deleted).
"""
import argparse
import datetime
import json
import sys
import urllib.error
import urllib.parse
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import asc  # noqa: E402
import play  # noqa: E402
import storeutil as su  # noqa: E402

APPLE_LIMITS = {"name": 30, "description": 45, "referenceName": 64}
PLAY_LIMITS = {"title": 55, "description": 200}
OPEN = {"WAITING_FOR_REVIEW", "IN_REVIEW", "UNRESOLVED_ISSUES", "READY_FOR_REVIEW"}


# ------------------------------------------------------------------ helpers

def money(p):
    """Play Money {units, nanos} -> Decimal."""
    return Decimal(p.get("units", "0")) + Decimal(p.get("nanos", 0)) / Decimal(10**9)


def to_money(amount, currency="USD"):
    d = Decimal(amount)
    units = int(d)
    return {"currencyCode": currency, "units": str(units), "nanos": int((d - units) * 10**9)}


def show(s):
    return "∅" if s is None else json.dumps(s, ensure_ascii=False)


def check_len(errors, where, field, value, limit):
    if value is not None and len(value) > limit:
        errors.append(f"{where} {field} is {len(value)} chars (limit {limit}): {value!r}")


def apple_iaps(app):
    return {p["attributes"]["productId"]: p for p in asc.get_all(f"/v1/apps/{app}/inAppPurchasesV2?limit=200")}


def apple_locs(iap_id):
    return asc.get_all(f"/v2/inAppPurchases/{iap_id}/inAppPurchaseLocalizations?limit=50")


def apple_prices(iap_id):
    """[(territory, customerPrice, startDate, endDate)] from the manual price schedule."""
    try:
        r = asc.call("GET", f"/v1/inAppPurchasePriceSchedules/{iap_id}/manualPrices"
                            "?include=inAppPurchasePricePoint,territory&limit=200")
    except urllib.error.HTTPError as e:
        if e.code == 404:  # a new IAP has no price schedule until the first set-price
            return []
        raise
    pts = {i["id"]: i["attributes"] for i in r.get("included", []) if i["type"] == "inAppPurchasePricePoints"}
    out = []
    for m in r["data"]:
        pp = m["relationships"]["inAppPurchasePricePoint"]["data"]["id"]
        terr = (m["relationships"].get("territory") or {}).get("data") or {}
        out.append((terr.get("id"), pts.get(pp, {}).get("customerPrice"),
                    m["attributes"].get("startDate"), m["attributes"].get("endDate")))
    return out


def open_version_submissions(app):
    return [(s["attributes"]["platform"], s["attributes"]["state"])
            for s in asc.get_all(f"/v1/reviewSubmissions?filter[app]={app}&limit=200")
            if s["attributes"]["state"] in OPEN]


def play_product(pkg, pid):
    return play.call("GET", f"{play.API}/{pkg}/oneTimeProducts/{pid}")


def play_patch(pkg, product, mask):
    # The patch path is lowercase "onetimeproducts" (GET accepts either; PATCH 404s on camelCase).
    ver = urllib.parse.quote(product["regionsVersion"]["version"], safe="")
    body = {k: v for k, v in product.items() if k != "regionsVersion"}
    return play.call("PATCH", f"{play.API}/{pkg}/onetimeproducts/{product['productId']}"
                              f"?updateMask={mask}&regionsVersion.version={ver}", body)


# ------------------------------------------------------------------ list

def cmd_list(args):
    dump = {"apple": {}, "play": {}}
    for app in args.apple or []:
        print(f"\n## App Store {app}  open submissions: {open_version_submissions(app) or 'none'}")
        dump["apple"][app] = {}
        for pid, p in apple_iaps(app).items():
            a = p["attributes"]
            prices = apple_prices(p["id"])
            locs = [l["attributes"] | {"id": l["id"]} for l in apple_locs(p["id"])]
            dump["apple"][app][pid] = {"id": p["id"], "attributes": a, "prices": prices, "locs": locs}
            print(f"  {pid} [{p['id']}] ref={a.get('name')!r} {a.get('state')} {a.get('inAppPurchaseType')}")
            print(f"    prices: {prices}")
            for l in locs:
                print(f"    {l['locale']:6} {l.get('state'):24} {l.get('name')!r} / {l.get('description')!r}")
    for pkg in args.play or []:
        print(f"\n## Play {pkg}")
        dump["play"][pkg] = {}
        for p in play.call("GET", f"{play.API}/{pkg}/oneTimeProducts").get("oneTimeProducts", []):
            dump["play"][pkg][p["productId"]] = p
            print(f"  {p['productId']}")
            for l in p.get("listings", []):
                print(f"    {l['languageCode']:6} {l['title']!r} / {l.get('description')!r}")
            for po in p.get("purchaseOptions", []):
                cfg = {c["regionCode"]: c for c in po.get("regionalPricingAndAvailabilityConfigs", [])}
                us = cfg.get("US", {}).get("price")
                new = (po.get("newRegionsConfig") or {}).get("usdPrice")
                print(f"    option {po['purchaseOptionId']} {po.get('state')}: US {money(us) if us else '-'}"
                      f", new regions {money(new) if new else '-'}, {len(cfg)} regions")
                offers = play.call("GET", f"{play.API}/{pkg}/oneTimeProducts/{p['productId']}/purchaseOptions/"
                                          f"{po['purchaseOptionId']}/offers").get("oneTimeProductOffers", [])
                for o in offers:
                    print(f"      offer {o['offerId']} {o.get('state')} {json.dumps({k: v for k, v in o.items() if k in ('discountedOffer', 'preOrderOffer')})}")
    if args.json:
        Path(args.json).write_text(json.dumps(dump, indent=1, ensure_ascii=False))
        print("\nwrote", args.json)


# ------------------------------------------------------------------ set-names

def apple_names(app, items, args, errors):
    iaps = apple_iaps(app)
    subs = open_version_submissions(app)
    print(f"\n## App Store {app}  open submissions: {subs or 'none'}")
    for pid, want in items.items():
        if pid not in iaps:
            errors.append(f"{app}: no IAP {pid}")
            continue
        p = iaps[pid]
        check_len(errors, f"{app} {pid}", "referenceName", want.get("referenceName"), APPLE_LIMITS["referenceName"])
        print(f"  {pid} ({p['attributes']['state']})")
        ref = want.get("referenceName")
        if ref is not None and ref != p["attributes"]["name"]:
            print(f"    reference name: {show(p['attributes']['name'])} -> {show(ref)}")
            if args.send:
                try:
                    asc.call("PATCH", f"/v2/inAppPurchases/{p['id']}",
                             {"data": {"type": "inAppPurchases", "id": p["id"], "attributes": {"name": ref}}})
                except urllib.error.HTTPError as e:
                    errors.append(f"{app} {pid}: reference name not editable ({e.code})")
        for loc, fields in want.get("locs", {}).items():
            # Re-read each time: the first edit to an approved IAP makes Apple copy every
            # approved localization into a pending one.
            existing = {}
            for l in apple_locs(p["id"]):
                lc = l["attributes"]["locale"]
                if lc not in existing or existing[lc]["attributes"].get("state") == "APPROVED":
                    existing[lc] = l  # prefer the pending copy over the approved one
            cur = existing.get(loc)
            if cur:
                a = cur["attributes"]
                change = {f: v for f, v in fields.items() if a.get(f) != v}
                for f, v in change.items():
                    print(f"    {loc} {f} [{a.get('state')}]: {show(a.get(f))} -> {show(v)}")
                if not change or not args.send:
                    continue
                if a.get("state") == "APPROVED":
                    # An approved localization can't be edited (409 "in ACTIVE state"); posting
                    # the same locale again creates the pending edit, which goes to review.
                    asc.call("POST", "/v1/inAppPurchaseLocalizations", {"data": {
                        "type": "inAppPurchaseLocalizations",
                        "attributes": {"locale": loc, "name": a.get("name"), "description": a.get("description"), **change},
                        "relationships": {"inAppPurchaseV2": {"data": {"type": "inAppPurchases", "id": p["id"]}}}}})
                else:
                    try:
                        asc.call("PATCH", f"/v1/inAppPurchaseLocalizations/{cur['id']}",
                                 {"data": {"type": "inAppPurchaseLocalizations", "id": cur["id"], "attributes": change}})
                    except urllib.error.HTTPError as e:
                        errors.append(f"{app} {pid} {loc}: not editable in state {a.get('state')} ({e.code})")
            else:
                print(f"    {loc} new: {show(fields.get('name'))} / {show(fields.get('description'))}")
                if args.send:
                    try:
                        asc.call("POST", "/v1/inAppPurchaseLocalizations", {"data": {
                            "type": "inAppPurchaseLocalizations", "attributes": {"locale": loc, **fields},
                            "relationships": {"inAppPurchaseV2": {"data": {"type": "inAppPurchases", "id": p["id"]}}}}})
                    except urllib.error.HTTPError as e:
                        errors.append(f"{app} {pid} {loc}: could not add ({e.code})")
        if want.get("submit"):
            if subs and not args.submit_anyway:
                print(f"    submit: SKIPPED, the app has an open submission {subs} (edits stay staged)")
            else:
                print("    submit: IAP for review on its own")
                if args.send:
                    try:
                        asc.call("POST", "/v1/inAppPurchaseSubmissions", {"data": {
                            "type": "inAppPurchaseSubmissions",
                            "relationships": {"inAppPurchaseV2": {"data": {"type": "inAppPurchases", "id": p["id"]}}}}})
                    except urllib.error.HTTPError as e:
                        errors.append(f"{app} {pid}: submit failed ({e.code}); edits are staged")


def play_names(pkg, items, args, errors):
    print(f"\n## Play {pkg}")
    for pid, want in items.items():
        try:
            p = play_product(pkg, pid)
        except urllib.error.HTTPError:
            errors.append(f"{pkg}: no product {pid}")
            continue
        listings = {l["languageCode"]: dict(l) for l in p.get("listings", [])}
        changed = False
        for lang, fields in want.get("listings", {}).items():
            for f, v in fields.items():
                check_len(errors, f"{pkg} {pid} {lang}", f, v, PLAY_LIMITS[f])
            cur = listings.get(lang)
            if cur is None:
                if "title" not in fields:
                    errors.append(f"{pkg} {pid} {lang}: a new listing needs a title")
                print(f"  {pid} {lang} new: {show(fields.get('title'))} / {show(fields.get('description'))}")
                listings[lang] = {"languageCode": lang, **fields}
                changed = True
                continue
            for f, v in fields.items():
                if cur.get(f) != v:
                    print(f"  {pid} {lang} {f}: {show(cur.get(f))} -> {show(v)}")
                    cur[f] = v
                    changed = True
        if changed and args.commit:
            p["listings"] = list(listings.values())
            try:
                play_patch(pkg, p, "listings")
            except urllib.error.HTTPError as e:
                errors.append(f"{pkg} {pid}: listings not saved ({e.code})")


def validate_names(spec):
    """Check every string against the store limits before anything is sent."""
    errors = []
    for app, items in spec.get("apple", {}).items():
        for pid, want in items.items():
            check_len(errors, f"{app} {pid}", "referenceName", want.get("referenceName"), APPLE_LIMITS["referenceName"])
            for loc, fields in want.get("locs", {}).items():
                for f, v in fields.items():
                    if f not in APPLE_LIMITS or f == "referenceName":
                        errors.append(f"{app} {pid} {loc}: unknown field {f}")
                    else:
                        check_len(errors, f"{app} {pid} {loc}", f, v, APPLE_LIMITS[f])
    for pkg, items in spec.get("play", {}).items():
        for pid, want in items.items():
            for lang, fields in want.get("listings", {}).items():
                for f, v in fields.items():
                    if f not in PLAY_LIMITS:
                        errors.append(f"{pkg} {pid} {lang}: unknown field {f}")
                    else:
                        check_len(errors, f"{pkg} {pid} {lang}", f, v, PLAY_LIMITS[f])
    return errors


def play_guard(args, spec_has_play):
    if spec_has_play and args.commit and not args.nothing_in_review:
        sys.exit("refusing to write to Play: check Play Console > Publishing overview and Submission "
                 "activity for each app first, then pass --nothing-in-review.")


def cmd_set_names(args):
    spec = json.loads(Path(args.spec).read_text())
    play_guard(args, bool(spec.get("play")))
    errors = validate_names(spec)
    if errors:
        sys.exit("spec over the limits, nothing sent:\n  " + "\n  ".join(errors))
    for app, items in spec.get("apple", {}).items():
        apple_names(app, items, args, errors)
    for pkg, items in spec.get("play", {}).items():
        play_names(pkg, items, args, errors)
    finish(args, errors)


def finish(args, errors):
    if errors:
        print("\nPROBLEMS:\n  " + "\n  ".join(errors))
    if not args.send:
        print("\nApp Store: dry run (pass --send to write)")
    if not args.commit:
        print("Play: dry run (pass --commit --nothing-in-review to write)")
    if errors:
        sys.exit(1)


# ------------------------------------------------------------------ set-price

def apple_price(app, pid, usd, args, errors):
    p = apple_iaps(app).get(pid)
    if not p:
        errors.append(f"{app}: no IAP {pid}")
        return
    before = apple_prices(p["id"])
    pts = asc.get_all(f"/v2/inAppPurchases/{p['id']}/pricePoints?filter[territory]=USA&limit=200")
    match = [x for x in pts if Decimal(x["attributes"]["customerPrice"]) == Decimal(usd)]
    if not match:
        errors.append(f"{app} {pid}: no USA price point for {usd}")
        return
    print(f"  {app} {pid}: manual prices {before}\n    -> USA {usd} from today, other territories equalized by Apple")
    if args.send:
        asc.call("POST", "/v1/inAppPurchasePriceSchedules", {
            "data": {"type": "inAppPurchasePriceSchedules", "relationships": {
                "inAppPurchase": {"data": {"type": "inAppPurchases", "id": p["id"]}},
                "baseTerritory": {"data": {"type": "territories", "id": "USA"}},
                "manualPrices": {"data": [{"type": "inAppPurchasePrices", "id": "${p0}"}]}}},
            "included": [{"type": "inAppPurchasePrices", "id": "${p0}",
                          "attributes": {"startDate": None},
                          "relationships": {"inAppPurchasePricePoint": {
                              "data": {"type": "inAppPurchasePricePoints", "id": match[0]["id"]}}}}]})


def play_price(pkg, pid, want, args, errors):
    p = play_product(pkg, pid)
    po = next((o for o in p.get("purchaseOptions", []) if o["purchaseOptionId"] == want["purchaseOption"]), None)
    if not po:
        errors.append(f"{pkg} {pid}: no purchase option {want['purchaseOption']}")
        return
    conv = play.call("POST", f"{play.API}/{pkg}/pricing:convertRegionPrices", {"price": to_money(want["usd"])})
    regional = {k: v["price"] for k, v in conv["convertedRegionPrices"].items()}
    changes, missing = [], []
    for c in po.get("regionalPricingAndAvailabilityConfigs", []):
        new = regional.get(c["regionCode"])
        if new is None:
            missing.append(c["regionCode"])
            continue
        if c.get("price") != new:
            changes.append((c["regionCode"], c.get("price"), new))
            c["price"] = new
    if missing:
        errors.append(f"{pkg} {pid}: Play gave no converted price for {missing}; not changed")
        return
    other = conv.get("convertedOtherRegionsPrice") or {}
    nrc = po.get("newRegionsConfig")
    if nrc and other:
        nrc["usdPrice"], nrc["eurPrice"] = other["usdPrice"], other["eurPrice"]
    print(f"  {pkg} {pid}/{po['purchaseOptionId']}: {len(changes)} of "
          f"{len(po.get('regionalPricingAndAvailabilityConfigs', []))} regions change, new regions -> "
          f"{money(other['usdPrice']) if other else '?'} USD")
    for r, old, new in changes:
        print(f"    {r}: {money(old) if old else '-'} {old and old.get('currencyCode')} -> {money(new)} {new['currencyCode']}")
    if args.commit:
        for o in p["purchaseOptions"]:
            o.pop("state", None)
        play_patch(pkg, p, "purchaseOptions")


def cmd_set_price(args):
    spec = json.loads(Path(args.spec).read_text())
    play_guard(args, bool(spec.get("play")))
    errors = []
    print(f"## set-price ({datetime.date.today()})")
    for app, items in spec.get("apple", {}).items():
        for pid, want in items.items():
            apple_price(app, pid, want["usd"], args, errors)
    for pkg, items in spec.get("play", {}).items():
        for pid, want in items.items():
            play_price(pkg, pid, want, args, errors)
    finish(args, errors)


# ------------------------------------------------------------------ create

IAP_TYPES = ("NON_CONSUMABLE", "CONSUMABLE", "NON_RENEWING_SUBSCRIPTION")


def cmd_create(args):
    if len(args.reference_name) > APPLE_LIMITS["referenceName"]:
        sys.exit(f"reference name is {len(args.reference_name)} chars (limit {APPLE_LIMITS['referenceName']})")
    existing = apple_iaps(args.app).get(args.product)
    if existing:
        a = existing["attributes"]
        print(f"exists: {args.product} [{existing['id']}] type={a.get('inAppPurchaseType')} "
              f"ref={a.get('name')!r} state={a.get('state')}; nothing to do")
        return
    body = {"data": {"type": "inAppPurchases",
                     "attributes": {"name": args.reference_name, "productId": args.product,
                                    "inAppPurchaseType": args.type,
                                    "familySharable": args.family_sharable},
                     "relationships": {"app": {"data": {"type": "apps", "id": args.app}}}}}
    print(f"create {args.app} {args.product}: type={args.type} ref={args.reference_name!r} "
          f"familySharable={args.family_sharable}")
    if not args.send:
        print("dry run (pass --send to create)")
        return
    r = asc.call("POST", "/v2/inAppPurchases", body)
    print(f"created [{r['data']['id']}] state={r['data']['attributes'].get('state')}")


# ------------------------------------------------------------------ delete

def cmd_delete(args):
    p = apple_iaps(args.app).get(args.product)
    if not p:
        sys.exit(f"{args.app}: no IAP {args.product}")
    a = p["attributes"]
    print(f"delete {args.product} [{p['id']}] ref={a.get('name')!r} state={a.get('state')}")
    if a.get("state") == "APPROVED":
        sys.exit("refusing: an approved IAP can't be deleted (remove it from sale instead)")
    if args.send:
        asc.call("DELETE", f"/v2/inAppPurchases/{p['id']}")
        print("deleted")
    else:
        print("dry run (pass --send to delete)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    l = sub.add_parser("list", help="show IAPs, localizations, prices and offers")
    l.add_argument("--apple", nargs="*", help="App Store app IDs")
    l.add_argument("--play", nargs="*", help="Play package names")
    l.add_argument("--json", help="also write everything read to this file")
    for name, fn in (("set-names", cmd_set_names), ("set-price", cmd_set_price)):
        s = sub.add_parser(name)
        s.add_argument("spec")
        s.add_argument("--send", action="store_true", help="write to App Store Connect")
        s.add_argument("--submit-anyway", action="store_true",
                       help="submit IAPs even while the app has a version submission open")
        su.add_play_write_flags(s, not_sent=False)  # these writes aren't edits; they apply at once
        s.set_defaults(fn=fn)
    c = sub.add_parser("create", help="create an App Store IAP")
    c.add_argument("app")
    c.add_argument("product")
    c.add_argument("--reference-name", required=True)
    c.add_argument("--type", choices=IAP_TYPES, default="NON_CONSUMABLE")
    c.add_argument("--family-sharable", action="store_true")
    c.add_argument("--send", action="store_true")
    c.set_defaults(fn=cmd_create)
    d = sub.add_parser("delete")
    d.add_argument("app")
    d.add_argument("product")
    d.add_argument("--send", action="store_true")
    d.set_defaults(fn=cmd_delete)
    l.set_defaults(fn=cmd_list)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
