# store/api

Talk to App Store Connect and Google Play from the terminal. Python's standard library only, no SDKs; keys are signed with `openssl`, which every Mac has.

Back to the [store kit guide](../README.md). Read [LESSONS.md](../LESSONS.md) before your first send.

**Every write is a preview unless you add the flag.** `--send` for the App Store, `--commit --nothing-in-review` for Play. Keys come from `ASC_KEY_ID`, `ASC_ISSUER_ID` (with the `.p8` in `~/.appstoreconnect/private_keys/`, or `ASC_KEY_PATH`) and `PLAY_KEY`. See [Keys](../README.md#keys).

Examples use `APP_ID` (your App Store app ID), `1.2.0` (a version) and `com.example.app` (your Play package). Run them from the kit's folder.

---

## App Store

### asc_status.py

Read-only overview. Start every App Store task here.

```
python3 -I store/api/asc_status.py APP_ID --versions 2 --shots
```

Example output (shortened):

```
Your App  bundle=com.example.app  primary locale=en-US

IOS 1.2.0  PREPARE_FOR_SUBMISSION  release=MANUAL  build=None  id=…
  en-US: kw[24]='doodle,journal,ink,habit'
      promo[88] new[0] desc[1204] support=https://example.com/help marketing=None
      APP_IPHONE_67: 6 ['COMPLETE']
open review submissions: none
```

### asc_text.py

Sets your listing text for one version, per locale, from `text.json`. Shows `before -> after` for each changed field and checks Apple's limits.

```
python3 -I store/api/asc_text.py APP_ID 1.2.0 release/text.json            # preview
python3 -I store/api/asc_text.py APP_ID 1.2.0 release/text.json --send     # send
```

Fields: `description`, `keywords`, `promotionalText`, `whatsNew`, `supportUrl`, `marketingUrl`, `name`, `subtitle`, `privacyPolicyUrl`. Changing `name` also needs `--allow-name`; a name change takes effect at once. Shape: [`../examples/text.example.json`](../examples/text.example.json). Run [`../preflight.py`](../preflight.py) on it first.

### asc_shots.py

Replaces a version's screenshots, in name order, per locale. Files are `<root>/<set folder>/<locale folder>/*.png`.

```
python3 -I store/api/asc_shots.py APP_ID 1.2.0 --root out \
  --set APP_IPHONE_67=ios-iphone-69 --set APP_IPAD_PRO_3GEN_129=ios-ipad-13 \
  --locale en-US=en --locale es-MX=es --remove APP_IPHONE_65                  # preview
# … same line plus --send
```

`--set TYPE=folder:02,04` uploads only those files. `--remove` deletes a whole set type, such as an old 6.5" set. Check processing afterwards with `asc_status.py --shots`.

### asc_previews.py

Uploads App Preview videos to one locale. A set that already has a video needs `--replace`.

```
python3 -I store/api/asc_previews.py APP_ID 1.2.0 --status
python3 -I store/api/asc_previews.py APP_ID 1.2.0 --set IPHONE_67=preview.mp4 --poster 00:00:05:00   # preview
# … same line plus --wait --send
```

Make and check the file with [`../video/compose.py`](../video/README.md#composepy) first.

### ios_release.py

A release, one step at a time. Never cancels or withdraws anything.

```
python3 -I store/api/ios_release.py APP_ID 1.2.0 create            # new version; copies release type and promo text
python3 -I store/api/ios_release.py APP_ID 1.2.0 wait --build 7    # wait for the build, then attach it
python3 -I store/api/ios_release.py APP_ID 1.2.0 check             # build attached, screenshots done, What's New set (updates only), nothing open on this platform
python3 -I store/api/ios_release.py APP_ID 1.2.0 submit            # check, then submit for review
```

Each is a preview until you add `--send`. If the build's export compliance question is unanswered, `build` and `wait` stop. Answer it in App Store Connect, or pass `--no-nonexempt-encryption` if your app uses only HTTPS and other encryption the OS provides.

### upload_ios.sh

Uploads a built `.ipa` (or Mac `.pkg`) with Apple's `altool`. A preview unless you add `--send`. An upload alone changes nothing customers see.

```
flutter build ipa --release --export-options-plist=store/api/export_ios.plist
store/api/upload_ios.sh build/ios/ipa/YourApp.ipa              # preview: what it would send
store/api/upload_ios.sh build/ios/ipa/YourApp.ipa --validate   # Apple checks it; no upload
store/api/upload_ios.sh build/ios/ipa/YourApp.ipa --send       # upload
```

Add `macos` before the flag for a Mac `.pkg`. Example preview:

```
build/ios/ipa/YourApp.ipa: com.example.app 1.2.0 (7)
dry run: nothing uploaded (add --validate to have Apple check it, --send to upload)
```

**First:** open [`export_ios.plist`](export_ios.plist) and replace `YOUR_TEAM_ID` with your Team ID (developer.apple.com → Account → Membership details).

### testflight.py

External TestFlight.

```
python3 -I store/api/testflight.py status APP_ID
python3 -I store/api/testflight.py info APP_ID release/testflight-info.json             # preview; --send
python3 -I store/api/testflight.py group APP_ID "Public" --public-link --limit 1000     # preview; --send
python3 -I store/api/testflight.py add-build APP_ID 7 "Public" --whats-new "Your words"  # preview; --send
```

`python3 -I store/api/testflight.py --help` shows the `info.json` shape. It never deletes testers, groups or builds; do that on the website. `add-build` stops on an unanswered export compliance question, like `ios_release.py`.

### iap.py

In-app purchases on both stores, from a spec you write.

```
python3 -I store/api/iap.py list --apple APP_ID --play com.example.app
python3 -I store/api/iap.py set-names release/iap.json        # preview; --send and/or --commit --nothing-in-review
python3 -I store/api/iap.py set-price release/iap.json        # preview; same flags
```

`--help` shows the spec shapes and limits. Setting a price replaces the App Store price schedule, so a scheduled sale is removed.

### reviews.py

Recent ratings and reviews, read-only. Play has no "list my apps" call, so name your packages.

```
python3 -I store/api/reviews.py --days 14 --play com.example.app
PLAY_PACKAGES="com.example.app" python3 -I store/api/reviews.py --no-apple
```

---

## Google Play

Before any `--commit`, open Play Console → **Publishing overview** and **Submission activity**. If anything is **In review**, wait. See [LESSONS.md](../LESSONS.md#google-play).

### play_status.py

Read-only: tracks, releases, rollout and listings. It can't see what's in review.

```
python3 -I store/api/play_status.py com.example.app --listings
```

### play_listing.py

Sets title, short and full description per language from `listing.json`, with `before -> after`. Reads every language back after a commit.

```
python3 -I store/api/play_listing.py com.example.app release/listing.json                               # preview
python3 -I store/api/play_listing.py com.example.app release/listing.json --commit --nothing-in-review  # send
```

`--add-languages` creates a listing for a new language (it needs all three fields). Shape: [`../examples/listing.example.json`](../examples/listing.example.json).

### play_shots.py

Replaces listing images in name order, then checks them by checksum.

```
python3 -I store/api/play_shots.py com.example.app --lang en-US=out/play-phone/en     # preview
# … same line plus --commit --nothing-in-review
```

It skips contact sheets and refuses a screenshot folder that doesn't hold 2 to 8 PNGs. `--type` picks `phoneScreenshots` (default), `sevenInchScreenshots`, `tenInchScreenshots`, `featureGraphic` or `icon` (one PNG each).

### play_release.py

Sends an Android App Bundle to one or more tracks with your release notes, in one edit.

```
python3 -I store/api/play_release.py com.example.app app-release.aab release/notes.json --track production
# … same line plus --commit --nothing-in-review
```

The preview uploads into a throwaway edit, which checks the version code and signing. `--fraction 0.2` rolls out to 20%. The release is named like `12 (1.2.0)` from the bundle. Shape: [`../examples/notes.example.json`](../examples/notes.example.json).

### play_ship.py

A bundle plus its release notes, listing text, icon, feature graphic and screenshots, all in one edit. Use it whenever a release changes more than the bundle: one edit goes to review as one change, so it can't cancel its own review the way separate commits can.

```
python3 -I store/api/play_ship.py com.example.app app-release.aab release/notes.json \
  --listing release/listing.json \
  --image featureGraphic=out/feature.png \
  --shots phoneScreenshots:en-US=out/play-phone/en                     # preview
# … same line plus --commit --nothing-in-review
```

`--image type[:language]=file` replaces an icon or feature graphic (every language, or only `--lang` ones). `--shots type:language=folder` replaces one screenshot set in name order. `--add-languages` creates new listing languages in the same edit. The preview uploads everything into a throwaway edit and discards it; after a commit it reads everything back.

---

## Library

For writing your own tools:

- **`asc.py`:** `call(method, path, body)` and `get_all(path)`.
- **`play.py`:** `call(method, url, body)` and `token()`.
- **`storeutil.py`:** `find_version`, `version_locs`, `editable_app_info`, `info_locs`, `open_submissions`, `upload_asset`; `PlayEdit`, which discards the edit unless `commit()` succeeds; `add_play_write_flags`.

New tools should follow the same pattern: argparse with a docstring, preview by default, print what would change.

## Tests

No keys, no network:

```
python3 -I -m unittest discover -s store/tests
```
