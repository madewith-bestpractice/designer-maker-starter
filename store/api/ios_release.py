#!/usr/bin/env python3
"""An App Store release, one step at a time. Write steps are dry runs without --send.

    ios_release.py <app_id> <version> <step> [--build N] [--platform IOS|MAC_OS] [--send]

Steps, in order:
  create   make the new version. It copies the previous version's release type,
           and copies its promotionalText per locale (Apple copies description,
           keywords, URLs and screenshots but leaves promotionalText empty).
  (text)   set What's New and anything else with asc_text.py.
  (upload) upload_ios.sh <ipa>, after bumping the version and building.
  build    attach build N once it's VALID. If export compliance is unanswered, it stops
           unless you pass --no-nonexempt-encryption (your answer, not a default).
  wait     poll until build N is VALID, then attach it (up to 40 min).
  check    pre-flight: build attached, every screenshot COMPLETE, What's New set
           (not needed for an app's first version on a platform), no open review submission on this platform
           (one on another platform is only noted).
  submit   check, then create a review submission, add the version, submit it.

Never cancels or withdraws anything: if a submission is open, it stops.
First-time in-app purchases must be added to the draft submission on the
website before it's submitted; the API can't add them.
"""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import asc  # noqa: E402
import storeutil as su  # noqa: E402

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("app_id")
p.add_argument("version")
p.add_argument("step", choices=["create", "build", "wait", "check", "submit"])
p.add_argument("--build", help="build number (CFBundleVersion), for build/wait")
p.add_argument("--platform", default="IOS", choices=su.PLATFORMS)
p.add_argument("--send", action="store_true", help="perform the write (default: dry run)")
p.add_argument("--no-nonexempt-encryption", action="store_true",
               help="your answer to export compliance for an unanswered build: the app uses no "
                    "non-exempt encryption (only HTTPS and other OS-provided encryption)")
a = p.parse_args()
APP, V, PL = a.app_id, a.version, a.platform


def create():
    vs = su.versions(APP, PL)
    if any(x["attributes"]["versionString"] == V for x in vs):
        print("exists"); return
    prev = next((x for x in vs if x["attributes"]["appStoreState"] == "READY_FOR_SALE"), vs[0] if vs else None)
    rel = prev["attributes"]["releaseType"] if prev else "AFTER_APPROVAL"
    print(f"create {PL} {V}, release type {rel} (from {prev and prev['attributes']['versionString']})")
    if not a.send:
        return
    new = asc.call("POST", "/v1/appStoreVersions", {"data": {"type": "appStoreVersions",
        "attributes": {"platform": PL, "versionString": V, "releaseType": rel},
        "relationships": {"app": {"data": {"type": "apps", "id": APP}}}}})["data"]
    if prev:
        old = su.version_locs(prev["id"])
        for loc, l in su.version_locs(new["id"]).items():
            promo = old.get(loc, {}).get("attributes", {}).get("promotionalText")
            if promo:
                asc.call("PATCH", f"/v1/appStoreVersionLocalizations/{l['id']}", {"data": {
                    "type": "appStoreVersionLocalizations", "id": l["id"], "attributes": {"promotionalText": promo}}})
                print("  copied promotionalText", loc)
    print("created", new["id"])


def find_build():
    if not a.build:
        sys.exit("--build N is required")
    rows = asc.call("GET", f"/v1/builds?filter[app]={APP}&filter[version]={a.build}"
                           f"&filter[preReleaseVersion.platform]={PL}")["data"]
    return rows[0] if rows else None


def attach():
    b = find_build()
    if not b:
        print("build not visible yet"); return False
    st = b["attributes"]["processingState"]
    print("build", a.build, st)
    if st != "VALID":
        return False
    if b["attributes"].get("usesNonExemptEncryption") is None and not a.no_nonexempt_encryption:
        sys.exit("export compliance is unanswered for this build. It's a legal answer, so the tool won't guess. If the app uses no encryption beyond what the OS provides (HTTPS and the like), pass --no-nonexempt-encryption; otherwise answer it in App Store Connect.")
    if not a.send:
        print("would attach (dry run)"); return True
    if b["attributes"].get("usesNonExemptEncryption") is None:
        asc.call("PATCH", f"/v1/builds/{b['id']}", {"data": {"type": "builds", "id": b["id"],
                 "attributes": {"usesNonExemptEncryption": False}}})
    v = su.find_version(APP, V, PL)
    asc.call("PATCH", f"/v1/appStoreVersions/{v['id']}/relationships/build", {"data": {"type": "builds", "id": b["id"]}})
    print("attached")
    return True


def wait():
    for _ in range(40):
        if attach():
            return
        time.sleep(60)
    sys.exit("build still not VALID after 40 min")


def check():
    vs = su.versions(APP, PL)
    v = next((x for x in vs if x["attributes"]["versionString"] == V), None)
    if not v:
        sys.exit(f"no {PL} version {V} on app {APP}")
    # Only an update has a What's New: Apple doesn't take one on the first version.
    update = any(x["id"] != v["id"] and x["attributes"]["appStoreState"] in su.RELEASED for x in vs)
    problems = []
    if v["attributes"]["appStoreState"] not in su.EDITABLE:
        problems.append(f"state is {v['attributes']['appStoreState']}")
    b = asc.call("GET", f"/v1/appStoreVersions/{v['id']}/build").get("data")
    if not b:
        problems.append("no build attached")
    for loc, l in su.version_locs(v["id"]).items():
        if update and not l["attributes"].get("whatsNew"):
            problems.append(f"{loc}: What's New is empty")
        for s in asc.get_all(f"/v1/appStoreVersionLocalizations/{l['id']}/appScreenshotSets"):
            for x in asc.get_all(f"/v1/appScreenshotSets/{s['id']}/appScreenshots"):
                st = x["attributes"]["assetDeliveryState"]["state"]
                if st != "COMPLETE":
                    problems.append(f"{loc} {s['attributes']['screenshotDisplayType']}: a screenshot is {st}")
    every = su.open_submissions(APP)
    subs = [s for s in every if s["attributes"]["platform"] == PL]
    others = [s for s in every if s["attributes"]["platform"] != PL]
    if others:  # reviewed separately, but they share the app's name and subtitle
        print(f"note: open on another platform: {[(s['attributes']['platform'], s['attributes']['state']) for s in others]}")
    if subs:
        problems.append(f"open review submission(s): {[(s['attributes']['platform'], s['attributes']['state']) for s in subs]}")
    print(f"{PL} {V} release={v['attributes']['releaseType']} build={b and b['attributes']['version']}")
    for x in problems:
        print("  problem:", x)
    if not problems:
        print("  ready to submit")
    return v, not problems


def submit():
    v, ok = check()
    if not ok:
        sys.exit("not submitting")
    if not a.send:
        print("would submit (dry run)"); return
    sub = asc.call("POST", "/v1/reviewSubmissions", {"data": {"type": "reviewSubmissions",
        "attributes": {"platform": PL}, "relationships": {"app": {"data": {"type": "apps", "id": APP}}}}})["data"]
    asc.call("POST", "/v1/reviewSubmissionItems", {"data": {"type": "reviewSubmissionItems", "relationships": {
        "reviewSubmission": {"data": {"type": "reviewSubmissions", "id": sub["id"]}},
        "appStoreVersion": {"data": {"type": "appStoreVersions", "id": v["id"]}}}}})
    asc.call("PATCH", f"/v1/reviewSubmissions/{sub['id']}", {"data": {"type": "reviewSubmissions",
             "id": sub["id"], "attributes": {"submitted": True}}})
    print("submitted", sub["id"], "->", su.find_version(APP, V, PL)["attributes"]["appStoreState"])


{"create": create, "build": attach, "wait": wait, "check": check, "submit": submit}[a.step]()
