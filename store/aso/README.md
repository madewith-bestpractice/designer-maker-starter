# store/aso

Research for your own decisions about search. These tools show where apps rank for terms you chose. What to do with that is up to you; they don't suggest names, keywords or copy.

Back to the [store kit guide](../README.md). Keyless and read-only: they use Apple's public search API and Play's public search page, without signing in.

## Use

1. Write a list of terms you think people would type to find your app. Start from [`examples/terms.example.json`](examples/terms.example.json) and replace its terms with yours.
2. Run:
   ```
   python3 -I store/aso/app_store_ranks.py release/terms.json out/ranks.json --app-id APP_ID
   python3 -I store/aso/play_ranks.py release/terms.json out/play-ranks.json --package com.example.app
   ```
   Example output:
   ```
   us  sketch journal                      rank=14  top3=['…', '…', '…']
   ```
3. Both are resumable: run them again after a failure and they skip terms already saved. Delete the results file for a fresh pass.

`app_store_ranks.py` saves the top 100 apps for each term (name, developer, rating count, dates). Keep its ~3 second delay, or Apple starts refusing requests. `play_ranks.py` saves package order per term; Play's page is personalized, so its order moves around.

## Reading the results

- **Directional only.** Neither matches the store apps exactly. Don't promise anyone a rank.
- **Look at who holds the top 10.** A term held by apps with tens of thousands of ratings is hard to win. One where several have under 50 ratings is more open.
- **The words that rank most are in the App Store name and subtitle.** Keywords fill in the rest. Apple combines all three, so never repeat a word. `../preflight.py` checks that.
- **Write for people first.** A listing stuffed with search terms reads badly and converts badly.
