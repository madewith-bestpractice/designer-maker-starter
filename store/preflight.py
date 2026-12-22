#!/usr/bin/env python3
"""Check a listing draft you wrote, before anything goes near a store. Only checks; changes nothing.

    preflight.py --apple text.json [--play listing.json] [--banned words.txt] [--competitors names.txt]

--apple    the file asc_text.py sends: {"en-US": {"name": ..., "subtitle": ...,
           "keywords": ..., "description": ..., "promotionalText": ...,
           "whatsNew": ..., "supportUrl": ..., "marketingUrl": ...,
           "privacyPolicyUrl": ...}, "es-MX": {...}}
--play     the file play_listing.py sends: {"en-US": {"title": ...,
           "shortDescription": ..., "fullDescription": ...}}
--banned       optional: a text file, one word or phrase per line, you never want used
--competitors  optional: a text file of other apps' and companies' names, one per line

It reports, per locale and field:
  errors    over a store's character limit; unknown field; keywords with spaces
            after commas; prices, "#1", "best" or rankings in a name, subtitle,
            title or keywords; your banned words or competitor names anywhere;
            a URL that isn't https
  warnings  a keyword repeated inside the keyword field, or already in the
            name or subtitle (Apple combines them, so it's wasted space); "app"
            or the app's own name in keywords; "free" in a name, subtitle or
            title; ALL CAPS or emoji in a Play title; no privacy or support URL
            in the draft (fine if the store already has them; asc_status.py shows)
Exit code 1 if there are errors. It never rewrites your text: it points at the
problem and the fix is yours.
"""
import argparse
import json
import re
import sys
from pathlib import Path

APPLE_LIMITS = {"name": 30, "subtitle": 30, "keywords": 100, "promotionalText": 170,
                "description": 4000, "whatsNew": 4000, "supportUrl": 255, "marketingUrl": 255,
                "privacyPolicyUrl": 255}
PLAY_LIMITS = {"title": 30, "shortDescription": 80, "fullDescription": 4000, "video": 500}
URL_FIELDS = {"supportUrl", "marketingUrl", "privacyPolicyUrl"}
# Fields where stores reject prices, rankings and superlatives.
SHORT_FIELDS = {"name", "subtitle", "keywords", "title", "shortDescription"}
# A price has a currency, or is a bare 4.99 / 4,95. Other decimals are left alone: "version 2.15".
PRICE = re.compile(r"[$€£¥]\s?\d|\b\d+([.,]\d+)?\s?([$€£¥]|(usd|eur|gbp|dollars?|euros?|pounds?)\b)"
                   r"|(?<![\w.,])\d+[.,]9[59](?![\w]|[.,]\d)|\b\d+% off\b", re.I)
RANKING = re.compile(r"#\s?1\b|\bnumber one\b|\bbest\b|\btop[- ]?(rated|\d+)\b|\b(no\.|nr\.)\s?1\b", re.I)
FREE = re.compile(r"\b(free|gratis|gratuit[oa]?)\b", re.I)
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF]")


def load_list(path):
    if not path:
        return []
    return [ln.strip() for ln in Path(path).read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.startswith("#")]


def words(text):
    return {w for w in re.findall(r"[\w'-]+", (text or "").lower()) if len(w) > 1}


def find_any(phrases, text):
    low = (text or "").lower()
    return [p for p in phrases if re.search(r"(?<!\w)" + re.escape(p.lower()) + r"(?!\w)", low)]


def check_apple(draft, banned, competitors):
    errs, warns = [], []
    for loc, f in draft.items():
        if not isinstance(f, dict):
            errs.append(f"{loc}: expected a set of fields")
            continue
        for k, v in f.items():
            tag = f"apple {loc}.{k}"
            if k not in APPLE_LIMITS:
                errs.append(f"{tag}: not a field App Store Connect takes here")
                continue
            if len(v) > APPLE_LIMITS[k]:
                errs.append(f"{tag}: {len(v)} characters, limit {APPLE_LIMITS[k]}")
            if k in URL_FIELDS and v and not v.startswith("https://"):
                errs.append(f"{tag}: use an https:// address")
            if k in SHORT_FIELDS:
                if PRICE.search(v):
                    errs.append(f"{tag}: a price ({PRICE.search(v).group(0)!r}); stores reject prices here")
                if RANKING.search(v):
                    errs.append(f"{tag}: {RANKING.search(v).group(0)!r} is a ranking or superlative claim")
                if k in ("name", "subtitle") and FREE.search(v):
                    warns.append(f"{tag}: 'free' in the name or subtitle often gets rejected")
            for hit in find_any(banned, v):
                errs.append(f"{tag}: {hit!r} is on your banned list")
            for hit in find_any(competitors, v):
                errs.append(f"{tag}: {hit!r} is another company's or app's name")
        kw = f.get("keywords")
        if kw is not None:
            if ", " in kw or " ," in kw:
                errs.append(f"apple {loc}.keywords: no spaces around commas (they count against the 100)")
            items = [x.strip().lower() for x in kw.split(",") if x.strip()]
            seen, dup = set(), set()
            for item in items:
                for w in item.split():
                    (dup if w in seen else seen).add(w)
            if dup:
                warns.append(f"apple {loc}.keywords: {sorted(dup)} appear more than once")
            taken = words(f.get("name")) | words(f.get("subtitle"))
            again = sorted(seen & taken)
            if again:
                warns.append(f"apple {loc}.keywords: {again} are already in the name or subtitle; "
                             "Apple combines them, so these use space for nothing")
            if "app" in seen or "apps" in seen:
                warns.append(f"apple {loc}.keywords: 'app' adds nothing; every result is an app")
        if "privacyPolicyUrl" not in f:
            warns.append(f"apple {loc}: no privacyPolicyUrl in this draft (fine if App Store Connect "
                         "already has one)")
        if "supportUrl" not in f:
            warns.append(f"apple {loc}: no supportUrl in this draft (fine if App Store Connect already "
                         "has one)")
    return errs, warns


def check_play(draft, banned, competitors):
    errs, warns = [], []
    for lang, f in draft.items():
        if not isinstance(f, dict):
            errs.append(f"{lang}: expected a set of fields")
            continue
        for k, v in f.items():
            tag = f"play {lang}.{k}"
            if k not in PLAY_LIMITS:
                errs.append(f"{tag}: not a field play_listing.py sends")
                continue
            if len(v) > PLAY_LIMITS[k]:
                errs.append(f"{tag}: {len(v)} characters, limit {PLAY_LIMITS[k]}")
            if PRICE.search(v):
                errs.append(f"{tag}: a price ({PRICE.search(v).group(0)!r}); Play policy rejects "
                            "prices and promotions in the listing")
            if RANKING.search(v):
                errs.append(f"{tag}: {RANKING.search(v).group(0)!r} is a ranking or superlative claim; "
                            "Play policy rejects these")
            for hit in find_any(banned, v):
                errs.append(f"{tag}: {hit!r} is on your banned list")
            for hit in find_any(competitors, v):
                errs.append(f"{tag}: {hit!r} is another company's or app's name")
            if k == "title":
                if FREE.search(v):
                    warns.append(f"{tag}: 'free' in the title often gets rejected")
                if EMOJI.search(v):
                    warns.append(f"{tag}: emoji in the title goes against Play's metadata policy")
                letters = [c for c in v if c.isalpha()]
                if len(letters) > 3 and all(c.isupper() for c in letters):
                    warns.append(f"{tag}: ALL CAPS goes against Play's metadata policy unless "
                                 "it's how your brand is written")
    return errs, warns


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--apple", type=Path, help="App Store text draft (asc_text.py format)")
    p.add_argument("--play", type=Path, help="Play listing draft (play_listing.py format)")
    p.add_argument("--banned", type=Path)
    p.add_argument("--competitors", type=Path)
    a = p.parse_args()
    if not (a.apple or a.play):
        p.error("give --apple and/or --play")
    banned, competitors = load_list(a.banned), load_list(a.competitors)
    errs, warns = [], []
    for path, check in ((a.apple, check_apple), (a.play, check_play)):
        if path:
            draft = json.load(open(path, encoding="utf-8"))
            if "_EXAMPLE" in draft:
                errs.append(f"{path.name} is an example: write your own text and delete the "
                            '"_EXAMPLE" line')
                draft.pop("_EXAMPLE")
            e, w = check(draft, banned, competitors)
            errs += e
            warns += w
    for x in errs:
        print("error:  ", x)
    for x in warns:
        print("warning:", x)
    print(f"\n{len(errs)} error(s), {len(warns)} warning(s)."
          + ("" if errs else " Nothing blocking. Read the dry run of the send tool next."))
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
