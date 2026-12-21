#!/usr/bin/env python3
"""Upload App Previews (videos) to one version's localization. Dry run by default.

    asc_previews.py <app_id> <version> --set IPHONE_65=iphone.mp4 [--set IPAD_PRO_3GEN_129=ipad.mp4]
        [--locale en-US] [--poster 00:00:05:00] [--platform IOS] [--replace] [--wait] [--send]
    asc_previews.py <app_id> <version> --status [--locale en-US]
    asc_previews.py <app_id> - --treatment <treatment_id> --set ... [--replace] [--wait] [--send]

--treatment targets a product page optimization (PPO) treatment's localization instead of a
version's (the version argument is then ignored; pass -). Apple fills a new treatment
localization with copies of the live page's previews, so replacing them needs --replace. A
rejected test's treatment stays editable, so its previews can be fixed before a resubmit.

Each --set adds one video to that preview type's set, creating the set if needed. A set
that already has a video is refused unless --replace, which deletes what's there first.
--poster sets previewFrameTimeCode (hh:mm:ss:ff) once the video is processed (Apple 409s
before), so pass --wait with it. --wait polls until every video in the locale reaches COMPLETE
or FAILED, up to 30 minutes. The version must be editable: Apple
locks previews during review.

Preview types: IPHONE_67, IPHONE_65, IPHONE_DUO (all 886x1920), IPAD_PRO_3GEN_129 (1200x1600).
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
p.add_argument("--set", action="append", default=[], metavar="TYPE=file")
p.add_argument("--locale", default="en-US")
p.add_argument("--poster", help="hh:mm:ss:ff, e.g. 00:00:05:00")
p.add_argument("--platform", default="IOS", choices=su.PLATFORMS)
p.add_argument("--treatment", help="a PPO treatment id: work on its localization, not the version's")
p.add_argument("--replace", action="store_true")
p.add_argument("--status", action="store_true")
p.add_argument("--wait", action="store_true")
p.add_argument("--send", action="store_true")
a = p.parse_args()

if a.treatment:
    TLOC = "appStoreVersionExperimentTreatmentLocalizations"
    LOC_TYPE, LOC_REL = TLOC, "appStoreVersionExperimentTreatmentLocalization"
    t = asc.call("GET", f"/v1/appStoreVersionExperimentTreatments/{a.treatment}")["data"]
    print(f"treatment {a.treatment} '{t['attributes'].get('name')}'{'' if a.send else '  (dry run)'}")
    loc = {l["attributes"]["locale"]: l for l in
           asc.call("GET", f"/v1/appStoreVersionExperimentTreatments/{a.treatment}/{TLOC}?limit=50")["data"]}.get(a.locale)
else:
    LOC_TYPE, LOC_REL = "appStoreVersionLocalizations", "appStoreVersionLocalization"
    v = su.find_version(a.app_id, a.version, a.platform)
    print(f"{a.platform} {a.version} {v['attributes']['appStoreState']}{'' if a.send else '  (dry run)'}")
    loc = su.version_locs(v["id"]).get(a.locale)
if not loc:
    sys.exit(f"no {a.locale} localization")


def sets():
    return {s["attributes"]["previewType"]: s
            for s in asc.call("GET", f"/v1/{LOC_TYPE}/{loc['id']}/appPreviewSets?limit=50")["data"]}


def previews(set_id):
    return asc.call("GET", f"/v1/appPreviewSets/{set_id}/appPreviews?limit=10")["data"]


def state(pv):
    at = pv["attributes"]
    return (at.get("videoDeliveryState") or at.get("assetDeliveryState") or {}).get("state")


def show():
    for typ, s in sorted(sets().items()):
        for pv in previews(s["id"]) or [None]:
            print(f"  {typ}", pv and (pv["attributes"].get("fileName"), state(pv), pv["attributes"].get("previewFrameTimeCode"),
                                      (pv["attributes"].get("videoDeliveryState") or {}).get("errors")))


if a.status:
    show()
    sys.exit()

have = sets()
posters = []
for spec in a.set:
    typ, _, f = spec.partition("=")
    path = Path(f)
    if not path.is_file():
        sys.exit(f"no such file: {f}")
    old = previews(have[typ]["id"]) if typ in have else []
    print(f"  {typ}: {path.name} ({path.stat().st_size / 1e6:.1f} MB), {len(old)} there now")
    if old and not a.replace:
        sys.exit(f"{typ} already has a video; pass --replace")
    if not a.send:
        continue
    for pv in old:
        asc.call("DELETE", f"/v1/appPreviews/{pv['id']}")
    sid = have[typ]["id"] if typ in have else asc.call("POST", "/v1/appPreviewSets", {"data": {
        "type": "appPreviewSets", "attributes": {"previewType": typ}, "relationships": {
            LOC_REL: {"data": {"type": LOC_TYPE, "id": loc["id"]}}}}})["data"]["id"]
    pid = su.upload_asset("appPreviews", "appPreviewSet", "appPreviewSets", sid, path)
    print("  uploaded", pid)
    if a.poster:  # Apple takes the poster only once the video is processed (409 before)
        posters.append(pid)

if a.send and a.wait:
    for _ in range(90):
        states = [state(pv) for s in sets().values() for pv in previews(s["id"])]
        print("  states", states, flush=True)
        if states and all(x in ("COMPLETE", "FAILED") for x in states):
            break
        time.sleep(20)
for pid in posters:
    pv = asc.call("GET", f"/v1/appPreviews/{pid}")["data"]
    if state(pv) == "COMPLETE":
        asc.call("PATCH", f"/v1/appPreviews/{pid}", {"data": {"type": "appPreviews", "id": pid,
                                                              "attributes": {"previewFrameTimeCode": a.poster}}})
        print("  poster", pid, a.poster)
    else:
        print(f"  poster not set on {pid} ({state(pv)}): run again with --wait, or set it once processed")
if a.send:
    show()
