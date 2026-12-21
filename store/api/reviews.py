#!/usr/bin/env python3
"""Recent ratings and reviews across the App Store and Google Play. Read-only.

    reviews.py [--days 7] [--play PKG ...] [--no-apple] [--no-play]
    PLAY_PACKAGES="com.example.app" reviews.py --days 14

App Store: written reviews from the API (customerReviews, newest first) for every app on the
account, plus each app's public US rating count and average from the iTunes lookup API.
Google Play: the Reviews API, which only returns reviews from roughly the last week, and only
ones with text. Play packages come from --play or PLAY_PACKAGES; with neither, Play is skipped.

Keys come from the environment like the other tools (ASC_KEY_ID, ASC_ISSUER_ID, PLAY_KEY).
Never print the keys.
"""
import argparse, datetime as dt, json, os, sys, urllib.request, urllib.error
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Play has no "list my apps" call, so name your packages: --play com.example.app ...
# or PLAY_PACKAGES="com.example.app com.example.other" in the environment.
PLAY_DEFAULT = os.environ.get("PLAY_PACKAGES", "").split()


def short(s, n=160):
    s = " ".join((s or "").split())
    return s if len(s) <= n else s[:n - 1] + "…"


def apple(days):
    import asc
    since = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)
    apps = asc.get_all("/v1/apps?limit=200&fields[apps]=name,bundleId")
    print(f"== App Store ({len(apps)} apps), written reviews since {since:%b %d}")
    for a in sorted(apps, key=lambda a: a["attributes"]["name"].lower()):
        name, aid = a["attributes"]["name"], a["id"]
        try:
            lk = json.loads(urllib.request.urlopen(f"https://itunes.apple.com/lookup?id={aid}&country=us", timeout=20).read())
            r = (lk.get("results") or [{}])[0]
            count, avg = r.get("userRatingCount"), r.get("averageUserRating")
        except Exception:
            count = avg = None
        try:
            revs = asc.call("GET", f"/v1/apps/{aid}/customerReviews?sort=-createdDate&limit=20")["data"]
        except Exception as e:
            print(f"{name}: reviews unavailable ({str(e)[:60]})"); continue
        new = [x for x in revs if dt.datetime.fromisoformat(x["attributes"]["createdDate"].replace("Z", "+00:00")) >= since]
        rating = f"US {avg:.1f}★ from {count}" if count else "US no ratings yet"
        print(f"{name}: {rating}; {len(new)} new written review(s)")
        for x in new:
            at = x["attributes"]
            print(f"   {at['createdDate'][:10]} {at['rating']}★ {at.get('territory','')} {short(at.get('title'),60)!r}: {short(at.get('body'))}")


def play(pkgs, days):
    import play as p
    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)
    print(f"\n== Google Play, reviews since {cutoff:%b %d} (the API only keeps about a week)")
    for pkg in pkgs:
        try:
            req = urllib.request.Request(f"{p.API}/{pkg}/reviews?maxResults=50",
                                         headers={"Authorization": "Bearer " + p.token()})
            data = json.loads(urllib.request.urlopen(req, timeout=30).read())
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                continue  # not our package, or this service account can't see it
            print(f"{pkg}: HTTP {e.code}"); continue
        rows = []
        for rv in data.get("reviews", []):
            uc = (rv.get("comments") or [{}])[0].get("userComment", {})
            when = dt.datetime.fromtimestamp(int(uc.get("lastModified", {}).get("seconds", 0)), dt.timezone.utc)
            if when >= cutoff:
                rows.append((when, uc.get("starRating"), uc.get("text"), uc.get("appVersionName")))
        print(f"{pkg}: {len(rows)} new review(s)")
        for when, stars, text, ver in sorted(rows, reverse=True):
            print(f"   {when:%Y-%m-%d} {stars}★ v{ver or '?'}: {short(text)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--play", nargs="*", default=PLAY_DEFAULT)
    ap.add_argument("--no-apple", action="store_true")
    ap.add_argument("--no-play", action="store_true")
    a = ap.parse_args()
    if not a.no_apple:
        apple(a.days)
    if not a.no_play:
        if a.play:
            play(a.play, a.days)
        else:
            print("\n(Google Play skipped: pass --play com.example.app or set PLAY_PACKAGES)")
