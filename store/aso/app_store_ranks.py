#!/usr/bin/env python3
"""Research for your own decisions: where apps rank on the App Store for terms you chose.

    app_store_ranks.py <terms.json> <results.json> [--app-id YOUR_APP_ID] [--delay 3.2]

terms.json: {"app_store": {"us": ["term", ...], "mx": [...]}}
(see examples/terms.example.json; write your own list).
For each storefront and term it stores the top 100 apps (id, name, developer,
ratings, price, genre, dates) in results.json and prints your rank and the top 3.
Resumable: terms already in results.json are skipped, so rerun after a failure;
delete the file for a fresh pass. The Search API's order is close to, not the
same as, the App Store app's, so treat ranks as directional. Keep the delay
(about 20 requests a minute) or Apple starts returning 403s.
Read-only and keyless. It reports what it sees; what to do with that is your call.
"""
import argparse
import json
import os
import sys
import time
import urllib.parse
import urllib.request

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("terms"); p.add_argument("out")
p.add_argument("--app-id", type=int, help="your app's App Store id, to print its rank")
p.add_argument("--delay", type=float, default=3.2)
a = p.parse_args()
terms = json.load(open(a.terms, encoding="utf-8"))["app_store"]
res = json.load(open(a.out)) if os.path.exists(a.out) else {}
for country, kws in terms.items():
    for k in kws:
        key = f"{country}|{k}"
        if key in res:
            continue
        url = "https://itunes.apple.com/search?" + urllib.parse.urlencode(
            {"term": k, "country": country, "entity": "software", "limit": 100})
        for attempt in range(4):
            try:
                d = json.load(urllib.request.urlopen(
                    urllib.request.Request(url, headers={"User-Agent": "aso-check/1.0"}), timeout=30))
                break
            except Exception as e:
                print("retry", key, e, file=sys.stderr); time.sleep(20)
        else:
            continue
        rows = [{"id": r["trackId"], "name": r["trackName"], "dev": r.get("artistName"),
                 "ratings": r.get("userRatingCount", 0), "avg": r.get("averageUserRating"),
                 "price": r.get("price"), "genre": r.get("primaryGenreName"),
                 "released": r.get("releaseDate", "")[:10], "updated": r.get("currentVersionReleaseDate", "")[:10]}
                for r in d["results"]]
        res[key] = rows
        pos = next((i + 1 for i, r in enumerate(rows) if r["id"] == a.app_id), None) if a.app_id else "-"
        print(f"{country:3} {k:35} rank={pos}  top3={[r['name'][:28] for r in rows[:3]]}", flush=True)
        json.dump(res, open(a.out, "w"))
        time.sleep(a.delay)
