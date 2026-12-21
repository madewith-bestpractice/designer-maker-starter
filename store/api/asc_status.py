#!/usr/bin/env python3
"""Read-only App Store Connect overview of one app. Changes nothing.

    asc_status.py <app_id> [--platform IOS|MAC_OS] [--versions 3] [--shots]

Prints the recent versions (state, release type, attached build), each
version's localizations (keywords, promo text, What's New, support URL), the
editable app info's names and subtitles, the latest builds, open review
submissions, and with --shots the screenshot sets and their processing states.
Start every App Store task with this.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import asc  # noqa: E402
import storeutil as su  # noqa: E402

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("app_id")
p.add_argument("--platform", default="IOS", choices=su.PLATFORMS)
p.add_argument("--versions", type=int, default=2, help="how many recent versions to show (default 2)")
p.add_argument("--shots", action="store_true", help="also list screenshot sets and asset states")
a = p.parse_args()

app = asc.call("GET", f"/v1/apps/{a.app_id}")["data"]["attributes"]
print(f"{app['name']}  bundle={app['bundleId']}  primary locale={app.get('primaryLocale')}")

for v in su.versions(a.app_id, a.platform)[:a.versions]:
    va = v["attributes"]
    b = asc.call("GET", f"/v1/appStoreVersions/{v['id']}/build").get("data")
    print(f"\n{a.platform} {va['versionString']}  {va['appStoreState']}  release={va['releaseType']}"
          f"  build={b and b['attributes']['version']}  id={v['id']}")
    for loc, l in sorted(su.version_locs(v["id"]).items()):
        la = l["attributes"]
        print(f"  {loc}: kw[{len(la.get('keywords') or '')}]={la.get('keywords')!r}")
        print(f"      promo[{len(la.get('promotionalText') or '')}] new[{len(la.get('whatsNew') or '')}]"
              f" desc[{len(la.get('description') or '')}] support={la.get('supportUrl')} marketing={la.get('marketingUrl')}")
        if a.shots:
            for s in asc.get_all(f"/v1/appStoreVersionLocalizations/{l['id']}/appScreenshotSets"):
                shots = asc.get_all(f"/v1/appScreenshotSets/{s['id']}/appScreenshots")
                states = sorted({x["attributes"]["assetDeliveryState"]["state"] for x in shots})
                print(f"      {s['attributes']['screenshotDisplayType']}: {len(shots)} {states}")

print("\napp infos:")
for i in su.app_infos(a.app_id):
    st = i["attributes"].get("appStoreState") or i["attributes"].get("state")
    print(f"  {i['id']} {st}")
    for loc, l in sorted(su.info_locs(i["id"]).items()):
        la = l["attributes"]
        print(f"    {loc}: name={la.get('name')!r} subtitle={la.get('subtitle')!r} privacy={la.get('privacyPolicyUrl')}")

builds = asc.call("GET", f"/v1/builds?filter[app]={a.app_id}&sort=-uploadedDate&limit=3")["data"]
print("\nlatest builds:", [(x["attributes"]["version"], x["attributes"]["processingState"]) for x in builds])
subs = su.open_submissions(a.app_id)
print("open review submissions:", [(s["id"], s["attributes"]["platform"], s["attributes"]["state"]) for s in subs] or "none")
