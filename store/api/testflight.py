#!/usr/bin/env python3
"""External TestFlight through the App Store Connect API. Write steps are dry runs without --send.

    testflight.py status    <app_id> [--builds 5] [--platform IOS]
    testflight.py info      <app_id> <info.json> [--send]
    testflight.py group     <app_id> <name> [--public-link] [--limit N] [--send]
    testflight.py add-build <app_id> <build_number> <group> [--whats-new TEXT] [--locale en-US] [--send]

status     builds (version, build number, processing state, export compliance,
           external beta state, Beta App Review state, expiry), beta groups
           (internal or external, public link and its limit, testers, builds),
           the Test Information (beta app localizations) and the beta review detail.
info       sets the Test Information and the Beta App Review detail from a JSON
           file, printing a diff. Shape:
             {"localizations": {"en-US": {"description": "...", "feedbackEmail": "...",
                                          "marketingUrl": "...", "privacyPolicyUrl": "..."}},
              "review": {"contactFirstName": "...", "contactLastName": "...",
                         "contactPhone": "+1 555 ...", "contactEmail": "...",
                         "demoAccountRequired": false, "notes": "..."}}
           "contactName": "First Last" may stand in for the two name fields;
           demoAccountRequired defaults to false. Leave out a key to keep it.
group      creates an external group if there's none by that name; --public-link
           turns its public link on (with --limit N testers, 1-10000), then prints
           the link. Apple may refuse a public link until the group has a build.
add-build  sets the build's What to Test (--whats-new), sets export compliance to
           "no non-exempt encryption" if it's unset AND you pass
           --no-nonexempt-encryption (otherwise it stops and asks), adds the build to the group
           and submits it for Beta App Review. A build already submitted or
           approved is left alone. Only the first build of a version needs the
           review; later builds of the same version are usually approved at once.

Every --send is a store write. Run it only after you've read the dry run and said yes.
Never deletes or removes anything (testers, groups, builds, submissions).
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import asc  # noqa: E402
import storeutil as su  # noqa: E402

LOC_FIELDS = ("description", "feedbackEmail", "marketingUrl", "privacyPolicyUrl")
REVIEW_FIELDS = ("contactFirstName", "contactLastName", "contactPhone", "contactEmail",
                 "demoAccountRequired", "demoAccountName", "demoAccountPassword", "notes")
LIMITS = {"description": 4000, "notes": 4000, "whatsNew": 4000}
DONE_REVIEW = {"WAITING_FOR_REVIEW", "IN_REVIEW", "APPROVED"}

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
sub = p.add_subparsers(dest="cmd", required=True)
s = sub.add_parser("status", help="read-only overview")
s.add_argument("app_id")
s.add_argument("--builds", type=int, default=5, help="how many recent builds to show (default 5)")
s = sub.add_parser("info", help="set Test Information and the beta review detail")
s.add_argument("app_id"); s.add_argument("info_json")
s = sub.add_parser("group", help="create an external group, optionally with a public link")
s.add_argument("app_id"); s.add_argument("name")
s.add_argument("--public-link", action="store_true", help="turn the group's public link on")
s.add_argument("--limit", type=int, help="public link tester limit (1-10000)")
s = sub.add_parser("add-build", help="What to Test, add to a group, submit for Beta App Review")
s.add_argument("app_id"); s.add_argument("build_number"); s.add_argument("group")
s.add_argument("--whats-new", help="What to Test text for this build")
s.add_argument("--locale", default="en-US", help="locale for What to Test (default en-US)")
s.add_argument("--no-nonexempt-encryption", action="store_true",
               help="your answer to export compliance: the app uses no non-exempt encryption "
                    "(only HTTPS and other OS-provided encryption). Only pass it if that is true.")
for s in sub.choices.values():
    s.add_argument("--platform", default="IOS", choices=su.PLATFORMS)
    if s.prog.split()[-1] != "status":
        s.add_argument("--send", action="store_true", help="perform the write (default: dry run)")
a = p.parse_args()
APP = a.app_id
DRY = "" if getattr(a, "send", False) else "  (dry run)"


def rel(type_, id_):
    return {"data": {"type": type_, "id": id_}}


def groups():
    return asc.get_all(f"/v1/apps/{APP}/betaGroups?limit=200")


def count(path):
    """Total rows behind a relationship link, from paging meta."""
    r = asc.call("GET", path + ("&" if "?" in path else "?") + "limit=1")
    return ((r.get("meta") or {}).get("paging") or {}).get("total", len(r.get("data", [])))


def find_build(number):
    rows = asc.call("GET", f"/v1/builds?filter[app]={APP}&filter[version]={number}"
                           f"&filter[preReleaseVersion.platform]={a.platform}&include=preReleaseVersion")
    if not rows["data"]:
        sys.exit(f"no {a.platform} build {number} on app {APP} (still uploading or processing?)")
    b = rows["data"][0]
    pre = next((x for x in rows.get("included", []) if x["type"] == "preReleaseVersions"), None)
    b["_version"] = pre and pre["attributes"]["version"]
    return b


def review_sub(build_id):
    r = asc.call("GET", f"/v1/betaAppReviewSubmissions?filter[build]={build_id}")["data"]
    return r[0] if r else None


def show(v):
    return json.dumps(v, ensure_ascii=False) if not isinstance(v, str) or len(v) <= 70 else \
        json.dumps(v[:67] + "...", ensure_ascii=False) + f" [{len(v)}]"


# ---------------------------------------------------------------- status

def status():
    app = asc.call("GET", f"/v1/apps/{APP}")["data"]["attributes"]
    print(f"{app['name']}  bundle={app['bundleId']}")
    rows = asc.call("GET", f"/v1/builds?filter[app]={APP}&filter[preReleaseVersion.platform]={a.platform}"
                           f"&sort=-uploadedDate&limit={a.builds}"
                           "&include=preReleaseVersion,buildBetaDetail,betaAppReviewSubmission")
    inc = {(x["type"], x["id"]): x["attributes"] for x in rows.get("included", [])}

    def linked(b, name, type_):
        d = (b.get("relationships", {}).get(name) or {}).get("data")
        return inc.get((type_, d["id"]), {}) if d else {}

    print(f"\nbuilds ({a.platform}, newest first):")
    if not rows["data"]:
        print("  none")
    for b in rows["data"]:
        ba = b["attributes"]
        pre = linked(b, "preReleaseVersion", "preReleaseVersions")
        det = linked(b, "buildBetaDetail", "buildBetaDetails")
        rev = linked(b, "betaAppReviewSubmission", "betaAppReviewSubmissions")
        enc = ba.get("usesNonExemptEncryption")
        print(f"  {pre.get('version')} ({ba['version']})  {ba['processingState']}"
              f"  external={det.get('externalBuildState')} internal={det.get('internalBuildState')}"
              f"  beta review={rev.get('betaReviewState') or 'not submitted'}"
              f"  encryption={'unset' if enc is None else enc}"
              f"  expires={(ba.get('expirationDate') or '')[:10]}{' EXPIRED' if ba.get('expired') else ''}"
              f"  id={b['id']}")

    print("\nbeta groups:")
    gs = groups()
    if not gs:
        print("  none")
    for g in gs:
        ga = g["attributes"]
        kind = "internal" if ga.get("isInternalGroup") else "external"
        link = "off"
        if ga.get("publicLinkEnabled"):
            lim = ga.get("publicLinkLimit") if ga.get("publicLinkLimitEnabled") else "no limit"
            link = f"on ({lim}) {ga.get('publicLink')}"
        testers = count(f"/v1/betaGroups/{g['id']}/relationships/betaTesters")
        builds = count(f"/v1/betaGroups/{g['id']}/relationships/builds")
        print(f"  {ga['name']!r}  {kind}  testers={testers}  builds={builds}  public link={link}  id={g['id']}")

    print("\nTest Information (beta app localizations):")
    locs = asc.get_all(f"/v1/apps/{APP}/betaAppLocalizations?limit=200")
    if not locs:
        print("  none set")
    for l in locs:
        la = l["attributes"]
        print(f"  {la['locale']}: desc[{len(la.get('description') or '')}] feedback={la.get('feedbackEmail')}"
              f" marketing={la.get('marketingUrl')} privacy={la.get('privacyPolicyUrl')}")

    d = asc.call("GET", f"/v1/apps/{APP}/betaAppReviewDetail").get("data")
    print("\nBeta App Review detail:")
    if not d:
        print("  none")
    else:
        da = d["attributes"]
        name = " ".join(x for x in (da.get("contactFirstName"), da.get("contactLastName")) if x)
        print(f"  contact={name or None!r} phone set={bool(da.get('contactPhone'))}"
              f" email={da.get('contactEmail')} demo account required={da.get('demoAccountRequired')}"
              f" notes[{len(da.get('notes') or '')}]")
    open_ = [x for x in asc.get_all(f"/v1/betaAppReviewSubmissions?filter[build]="
                                    + ",".join(b["id"] for b in rows["data"]))
             if x["attributes"]["betaReviewState"] in ("WAITING_FOR_REVIEW", "IN_REVIEW")] if rows["data"] else []
    print("\nbeta reviews open:", len(open_) or "none")


# ---------------------------------------------------------------- info

def diff(label, cur, want):
    changes = {k: v for k, v in want.items() if cur.get(k) != v}
    for k, v in changes.items():
        print(f"  {label} {k}: {show(cur.get(k))} -> {show(v)}")
    if not changes:
        print(f"  {label}: no change")
    return changes


def info():
    spec = json.loads(Path(a.info_json).read_text(encoding="utf-8"))
    bad = set(spec) - {"localizations", "review"}
    if bad:
        sys.exit(f"unknown top-level keys {sorted(bad)}; use localizations and review")
    locs_want = spec.get("localizations") or {}
    review = dict(spec.get("review") or {})
    if "contactName" in review:
        first, _, last = review.pop("contactName").strip().partition(" ")
        review.setdefault("contactFirstName", first)
        review.setdefault("contactLastName", last)
    if review:
        review.setdefault("demoAccountRequired", False)
    problems = [f"{loc}: unknown field {k}" for loc, f in locs_want.items() for k in f if k not in LOC_FIELDS]
    problems += [f"review: unknown field {k}" for k in review if k not in REVIEW_FIELDS]
    problems += [f"{where}: {k} is {len(v)} chars, limit {LIMITS[k]}"
                 for where, f in list(locs_want.items()) + [("review", review)]
                 for k, v in f.items() if k in LIMITS and len(v) > LIMITS[k]]
    if problems:
        sys.exit("\n".join(problems))

    have = {l["attributes"]["locale"]: l for l in asc.get_all(f"/v1/apps/{APP}/betaAppLocalizations?limit=200")}
    print(f"Test Information{DRY}:")
    for loc, want in sorted(locs_want.items()):
        cur = have.get(loc)
        ch = diff(loc, cur["attributes"] if cur else {}, want)
        if not ch or DRY:
            continue
        if cur:
            asc.call("PATCH", f"/v1/betaAppLocalizations/{cur['id']}", {"data": {
                "type": "betaAppLocalizations", "id": cur["id"], "attributes": ch}})
        else:
            asc.call("POST", "/v1/betaAppLocalizations", {"data": {"type": "betaAppLocalizations",
                     "attributes": {"locale": loc, **want}, "relationships": {"app": rel("apps", APP)}}})
        got = {l["attributes"]["locale"]: l["attributes"]
               for l in asc.get_all(f"/v1/apps/{APP}/betaAppLocalizations?limit=200")}.get(loc, {})
        print(f"  {loc} read back:", "match" if all(got.get(k) == v for k, v in want.items()) else got)

    if not review:
        return
    print(f"Beta App Review detail{DRY}:")
    d = asc.call("GET", f"/v1/apps/{APP}/betaAppReviewDetail")["data"]
    ch = diff("review", d["attributes"], review)
    if ch and not DRY:
        asc.call("PATCH", f"/v1/betaAppReviewDetails/{d['id']}", {"data": {
            "type": "betaAppReviewDetails", "id": d["id"], "attributes": ch}})
        got = asc.call("GET", f"/v1/betaAppReviewDetails/{d['id']}")["data"]["attributes"]
        print("  read back:", "match" if all(got.get(k) == v for k, v in review.items())
              else {k: got.get(k) for k in review if got.get(k) != review[k]})


# ---------------------------------------------------------------- group

def find_group(name):
    return next((g for g in groups() if g["attributes"]["name"] == name), None)


def group():
    if a.limit is not None and not 1 <= a.limit <= 10000:
        sys.exit("--limit must be 1-10000")
    if a.limit is not None and not a.public_link:
        sys.exit("--limit only applies with --public-link")
    g = find_group(a.name)
    if g and g["attributes"].get("isInternalGroup"):
        sys.exit(f"{a.name!r} is an internal group; external testers need an external group")
    want = {}
    if a.public_link:
        want = {"publicLinkEnabled": True, "publicLinkLimitEnabled": a.limit is not None}
        if a.limit is not None:
            want["publicLinkLimit"] = a.limit
    if not g:
        print(f"create external group {a.name!r}{DRY}")
        if DRY:
            if want:
                print(f"  then turn on its public link{f' (limit {a.limit})' if a.limit else ''}")
            return
        g = asc.call("POST", "/v1/betaGroups", {"data": {"type": "betaGroups",
                     "attributes": {"name": a.name}, "relationships": {"app": rel("apps", APP)}}})["data"]
        print("  created", g["id"])
    else:
        print(f"group {a.name!r} exists, id={g['id']}")
    ch = {k: v for k, v in want.items() if g["attributes"].get(k) != v}
    if ch:
        print(f"  set {ch}{DRY}")
        if not DRY:
            g = asc.call("PATCH", f"/v1/betaGroups/{g['id']}", {"data": {
                "type": "betaGroups", "id": g["id"], "attributes": ch}})["data"]
    ga = g["attributes"]
    print(f"  public link: {ga.get('publicLink') if ga.get('publicLinkEnabled') else 'off'}")


# ---------------------------------------------------------------- add-build

def add_build():
    if a.whats_new and len(a.whats_new) > LIMITS["whatsNew"]:
        sys.exit(f"--whats-new is {len(a.whats_new)} chars, limit {LIMITS['whatsNew']}")
    b = find_build(a.build_number)
    ba = b["attributes"]
    print(f"build {b['_version']} ({ba['version']})  {ba['processingState']}  id={b['id']}")
    if ba["processingState"] != "VALID":
        sys.exit("build isn't VALID yet; wait for processing")
    if ba.get("expired"):
        sys.exit("build has expired")
    g = find_group(a.group)
    if not g:
        sys.exit(f"no group {a.group!r}; make it with: testflight.py group {APP} {a.group!r}")
    if g["attributes"].get("isInternalGroup"):
        sys.exit(f"{a.group!r} is internal; internal groups need no review")

    rev = review_sub(b["id"])
    state = rev and rev["attributes"]["betaReviewState"]
    if state in DONE_REVIEW:
        print(f"  already submitted for Beta App Review: {state}. Doing nothing.")
        return

    # What to Test
    if a.whats_new:
        locs = {l["attributes"]["locale"]: l for l in asc.get_all(f"/v1/builds/{b['id']}/betaBuildLocalizations")}
        cur = locs.get(a.locale)
        old = cur and cur["attributes"].get("whatsNew")
        if old == a.whats_new:
            print(f"  What to Test ({a.locale}): no change")
        else:
            print(f"  What to Test ({a.locale}): {show(old)} -> {show(a.whats_new)}{DRY}")
            if not DRY and cur:
                asc.call("PATCH", f"/v1/betaBuildLocalizations/{cur['id']}", {"data": {
                    "type": "betaBuildLocalizations", "id": cur["id"], "attributes": {"whatsNew": a.whats_new}}})
            elif not DRY:
                asc.call("POST", "/v1/betaBuildLocalizations", {"data": {"type": "betaBuildLocalizations",
                         "attributes": {"locale": a.locale, "whatsNew": a.whats_new},
                         "relationships": {"build": rel("builds", b["id"])}}})
    else:
        print("  What to Test: unchanged (no --whats-new)")

    # Export compliance: a build with it unset sits in MISSING_EXPORT_COMPLIANCE.
    if ba.get("usesNonExemptEncryption") is None:
        if not a.no_nonexempt_encryption:
            sys.exit("  " + "export compliance is unanswered for this build. It's a legal answer, so the tool won't guess. If the app uses no encryption beyond what the OS provides (HTTPS and the like), pass --no-nonexempt-encryption; otherwise answer it in App Store Connect.")
        print(f"  set usesNonExemptEncryption=false (export compliance, your answer){DRY}")
        if not DRY:
            asc.call("PATCH", f"/v1/builds/{b['id']}", {"data": {"type": "builds", "id": b["id"],
                     "attributes": {"usesNonExemptEncryption": False}}})

    # Group membership
    in_group = any(x["id"] == b["id"] for x in asc.get_all(f"/v1/betaGroups/{g['id']}/relationships/builds?limit=200"))
    if in_group:
        print(f"  already in group {a.group!r}")
    else:
        print(f"  add to group {a.group!r}{DRY}")
        if not DRY:
            asc.call("POST", f"/v1/betaGroups/{g['id']}/relationships/builds",
                     {"data": [{"type": "builds", "id": b["id"]}]})

    # Beta App Review
    if state == "REJECTED":
        print("  last Beta App Review was REJECTED; submitting again")
    print(f"  submit for Beta App Review{DRY}")
    if DRY:
        return
    r = asc.call("POST", "/v1/betaAppReviewSubmissions", {"data": {"type": "betaAppReviewSubmissions",
                 "relationships": {"build": rel("builds", b["id"])}}})["data"]
    print("  submitted:", r["attributes"].get("betaReviewState"), r["id"])
    ga = asc.call("GET", f"/v1/betaGroups/{g['id']}")["data"]["attributes"]
    print(f"  public link: {ga.get('publicLink') if ga.get('publicLinkEnabled') else 'off'}")


{"status": status, "info": info, "group": group, "add-build": add_build}[a.cmd]()
