#!/usr/bin/env python3
"""Research for your own decisions: where apps rank on Google Play for terms you chose.

    play_ranks.py <terms.json> <results.json> [--package com.example.app] [--delay 2.5]

terms.json: {"play": {"en_US:US": ["term", ...], "es_419:MX": [...]}} (hl:gl -> terms;
see examples/terms.example.json).
Stores the package ids in page order per term and prints your rank. The page
is personalized and changes often: directional only. Resumable like
app_store_ranks.py. Read-only and keyless.
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("terms"); p.add_argument("out")
p.add_argument("--package")
p.add_argument("--delay", type=float, default=2.5)
a = p.parse_args()
terms = json.load(open(a.terms, encoding="utf-8"))["play"]
res = json.load(open(a.out)) if os.path.exists(a.out) else {}
for locale, kws in terms.items():
    hl, gl = locale.split(":")
    for k in kws:
        key = f"{gl}|{k}"
        if key in res:
            continue
        url = "https://play.google.com/store/search?" + urllib.parse.urlencode({"q": k, "c": "apps", "hl": hl, "gl": gl})
        try:
            h = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30).read().decode("utf-8", "ignore")
        except Exception as e:
            print("fail", key, e, file=sys.stderr); time.sleep(10); continue
        ids = []
        for m in re.finditer(r"/store/apps/details\?id=([A-Za-z0-9_.]+)", h):
            if m.group(1) not in ids:
                ids.append(m.group(1))
        res[key] = ids
        pos = (ids.index(a.package) + 1 if a.package in ids else None) if a.package else "-"
        print(f"{gl} {k:32} rank={pos} n={len(ids)} top3={ids[:3]}", flush=True)
        json.dump(res, open(a.out, "w"))
        time.sleep(a.delay)
