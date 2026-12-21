# Store kit

Command-line tools for shipping an app to the App Store and Google Play: check your listing, preview every change, then send it. Optional, like the rest of this kit. Use it when an app is ready to ship, not before.

## You decide, the tools check

You write the listing. You pick the captions, the layout, the look, the takes and their order. The tools check your work against the stores' rules, show you exactly what would change, and send it only when you say yes. Nothing here writes copy, makes a design or invents an image. When something is missing, a tool stops and says what's missing instead of filling the gap.

**Nothing is sent without your yes.** Every tool that can change a store is a dry run unless you add a flag: `--send` for the App Store, `--commit --nothing-in-review` for Google Play. Without the flag, it reads the store, prints what it would change, and stops.

If you use an AI agent, the same rules bind it. See the store section of [AGENTS.md](../AGENTS.md#g-shipping-to-the-stores-store).

## Contents

- [One-time setup](#one-time-setup)
- [Keys](#keys)
- [A typical release, step by step](#a-typical-release-step-by-step)
- [Screenshots, step by step](#screenshots-step-by-step)
- [Every tool](#every-tool)
- [Store lessons](LESSONS.md): things that bite
- [Troubleshooting and FAQ](#troubleshooting-and-faq)

Per-folder guides with a usage block for every tool: [api/](api/README.md), [screenshots/](screenshots/README.md), [video/](video/README.md), [aso/](aso/README.md).

---

## One-time setup

Time: about 30 minutes, after your store accounts exist (README step 12).

### 1. Check Python

Mac comes with Python once the Xcode command line tools are installed.

```
python3 --version
```

**You should see** `Python 3.10` or higher. If not, install it from https://www.python.org/downloads/.

### 2. Install Pillow (only for screenshots)

The screenshot tools need Pillow, a free image library. In this folder:

```
python3 -m venv .venv
source .venv/bin/activate
pip install Pillow
```

Run `source .venv/bin/activate` again in each new terminal before using the screenshot tools. The `.venv` folder is ignored by git.

### 3. Other tools, only if you need them

| You want to | Install |
|---|---|
| Make or check preview videos | ffmpeg: `brew install ffmpeg` (https://brew.sh) or https://ffmpeg.org |
| Capture iOS screens or upload iOS builds | Xcode, from the Mac App Store |
| Capture website screens | Google Chrome, and Node 22+ for `web/shot.mjs` |

### 4. Try a read-only tool

```
python3 -I store/api/asc_status.py --help
```

**You should see** what the tool does and how to call it. Every tool answers `--help`. The `-I` keeps Python from loading stray files from the current folder; use it every time.

---

## Keys

The tools talk to the stores with API keys. Keys are passwords. They live outside this folder, never in a file in it, never in a commit, never pasted into chat.

### App Store Connect key

1. Go to https://appstoreconnect.apple.com → **Users and Access** → **Integrations** → **App Store Connect API** → **Team Keys**.
2. Click **+** (Generate API Key). Name it, pick the **App Manager** role, click **Generate**.
3. Click **Download**. Apple lets you download it once.
4. Move the file to `~/.appstoreconnect/private_keys/`. Keep its name (`AuthKey_XXXXXXXXXX.p8`).
   ```
   mkdir -p ~/.appstoreconnect/private_keys
   mv ~/Downloads/AuthKey_*.p8 ~/.appstoreconnect/private_keys/
   ```
5. Note the **Key ID** (next to the key) and the **Issuer ID** (top of the page).

### Google Play key

1. In https://console.cloud.google.com, make a project (or pick one), then **APIs & Services** → **Library** → turn on **Google Play Android Developer API**.
2. **IAM & Admin** → **Service Accounts** → **Create service account**. Name it. Skip the optional roles.
3. Open the new account → **Keys** → **Add key** → **Create new key** → **JSON**. A file downloads.
4. Move it somewhere outside this folder, like `~/keys/play-service-account.json`.
5. In https://play.google.com/console → **Users and permissions** → **Invite new users**. Paste the service account's email (it ends in `iam.gserviceaccount.com`). Under **App permissions**, add your app and tick what the tools need: view app information, manage store presence, and release to production if you'll upload builds. Click **Invite user**.

### Tell the tools where the keys are

Each time you open a terminal, or once in `~/.zshrc` (which lives outside this folder):

```
export ASC_KEY_ID=YOUR_KEY_ID
export ASC_ISSUER_ID=YOUR_ISSUER_ID
export PLAY_KEY=~/keys/play-service-account.json
```

If your `.p8` lives somewhere else, also set `ASC_KEY_PATH` to its full path.

You'll also need your app's IDs. They aren't secret, but keep them out of shared examples:
- **App Store app ID:** App Store Connect → your app → **App Information** → **Apple ID** (a number).
- **Play package name:** Play Console → your app, under its name (like `com.example.app`).

---

## A typical release, step by step

Use your own app ID and package where you see `APP_ID` and `com.example.app`. Run everything from the kit's folder.

### 1. Look at what's live

```
python3 -I store/api/asc_status.py APP_ID --versions 2
python3 -I store/api/play_status.py com.example.app --listings
```

**You should see** your versions and their states, every language's text lengths and URLs, and any open review submissions. Nothing changes.

### 2. Write your text

You write it. Copy the example files and replace every value:

```
mkdir -p release
cp store/examples/text.example.json release/text.json
cp store/examples/listing.example.json release/listing.json
```

Open them in any text editor. Delete the `"_EXAMPLE"` line once the file holds your words. The tools refuse a file that still has it. `release/` is ignored by git, so drafts stay on your computer.

### 3. Preflight

```
python3 -I store/preflight.py --apple release/text.json --play release/listing.json
```

It checks length limits, keyword rules, prices, rankings, "best" and "#1", and missing URLs. To also catch words you never want, or other apps' names, list them one per line and add `--banned words.txt --competitors names.txt`.

**You should see** each problem with its locale and field, then a count. It never rewrites your text. Fix what it flags, then run it again.

### 4. Make sure nothing is in review

- **App Store:** step 1 shows the version's state. Only promotional text can change while a version waits for review or is in review.
- **Google Play:** open https://play.google.com/console → your app → **Publishing overview**, and look at **Submission activity**. If anything says **In review**, stop and wait. A Play commit can cancel a review that's under way. There's no API for this, so you have to look.

### 5. Preview the change

```
python3 -I store/api/asc_text.py APP_ID 1.2.0 release/text.json
python3 -I store/api/play_listing.py com.example.app release/listing.json
```

**You should see** a `before -> after` line for every field that would change, and `(dry run)`. Read every line.

### 6. Send it, when you're sure

```
python3 -I store/api/asc_text.py APP_ID 1.2.0 release/text.json --send
python3 -I store/api/play_listing.py com.example.app release/listing.json --commit --nothing-in-review
```

Pass `--nothing-in-review` only after you've looked at Play Console in step 4. The Play tools refuse to commit without it.

### 7. Read it back

Run step 1 again. Check the store shows what you sent.

### Shipping a new build

**iOS** (Mac only):

```
python3 -I store/api/ios_release.py APP_ID 1.2.0 create            # preview; add --send to create it
python3 -I store/api/asc_text.py APP_ID 1.2.0 release/text.json    # your What's New; --send
store/api/upload_ios.sh build/ios/ipa/YourApp.ipa                  # preview; --validate, then --send to upload
python3 -I store/api/ios_release.py APP_ID 1.2.0 wait --build 7 --send
python3 -I store/api/ios_release.py APP_ID 1.2.0 check
python3 -I store/api/ios_release.py APP_ID 1.2.0 submit            # preview; add --send to submit
```

Build first with `flutter build ipa --release --export-options-plist=store/api/export_ios.plist`, after putting your Team ID in that file. Uploading a build changes nothing customers see; it goes out only once you attach it and submit. If the build's export compliance question is unanswered, `wait` and `build` stop and ask you to answer it (a flag, or App Store Connect).

**Android:**

```
cp store/examples/notes.example.json release/notes.json            # then write your notes
python3 -I store/api/play_release.py com.example.app build/app/outputs/bundle/release/app-release.aab release/notes.json
# check Play Console (step 4), then the same line with --commit --nothing-in-review
```

The preview uploads the bundle into a throwaway edit, which checks the version code and signing, then discards it.

**Changing the listing or screenshots in the same release?** Use `play_ship.py` instead, so the bundle, text and images go to review as one change. Separate commits can cancel each other's review.

```
python3 -I store/api/play_ship.py com.example.app app-release.aab release/notes.json \
  --listing release/listing.json --shots phoneScreenshots:en-US=out/play-phone/en
# check Play Console (step 4), then the same line with --commit --nothing-in-review
```

---

## Screenshots, step by step

1. **Capture real screens** from a real build. On the iOS Simulator, set a clean status bar first:
   ```
   store/screenshots/sim/status_bar.sh booted
   xcrun simctl io booted screenshot captures/iphone/en/01.png
   ```
   Save them as `captures/<device>/<language>/01.png`, `02.png` and so on, in the order you want them shown. To pose an app from a script, see [flutter-kit](screenshots/flutter-kit/README.md).
2. **Write your captions and layout.** Copy `store/screenshots/examples/caption-spec.example.json` to `release/caption-spec.json`. Write every caption, choose a font you have the right to use in images, and set your colors and positions. Delete the `"_EXAMPLE"` line. Prefer to design frames in your own tool (Figma, Affinity, Sketch)? Export them and skip to step 4.
3. **Check, then draw:**
   ```
   python3 -I store/screenshots/caption_frames.py release/caption-spec.json captures out --check
   python3 -I store/screenshots/caption_frames.py release/caption-spec.json captures out
   ```
   It refuses a missing caption, a word stores reject, low text contrast (WCAG 4.5:1 by default) and text that would clip.
4. **Check sizes:**
   ```
   python3 -I store/screenshots/check_shots.py ios-iphone-69 out/ios-iphone-69/en
   python3 -I store/screenshots/check_shots.py play-phone out/play-phone/en
   ```
5. **Look at every frame.** Open `out/contact-sheet-*.jpg`, then the full-size files. Look for the wrong language, debug banners, clipped text and stale screens.
6. **Upload**: preview, then send.
   ```
   python3 -I store/api/asc_shots.py APP_ID 1.2.0 --root out --set APP_IPHONE_67=ios-iphone-69 --locale en-US=en
   python3 -I store/api/play_shots.py com.example.app --lang en-US=out/play-phone/en
   ```
   Add `--send` (App Store) or `--commit --nothing-in-review` (Play, after looking at Play Console).

---

## Every tool

"Changes a store" means the flag that does it. Without that flag every tool is a preview.

| Tool | What it does | Reads | Changes a store |
|---|---|---|---|
| [`preflight.py`](#a-typical-release-step-by-step) | Checks your listing draft: limits, keyword rules, claims, prices, your banned words | your JSON drafts | never |
| [`api/asc_status.py`](api/README.md#asc_statuspy) | App Store overview: versions, states, text, URLs, builds, open reviews | App Store Connect | never |
| [`api/asc_text.py`](api/README.md#asc_textpy) | Sets your listing text per locale, with a diff | your `text.json` | `--send` (`--allow-name` for the name) |
| [`api/asc_shots.py`](api/README.md#asc_shotspy) | Replaces screenshot sets in your order | your PNG folders | `--send` |
| [`api/asc_previews.py`](api/README.md#asc_previewspy) | Uploads App Previews (videos) | your MP4s | `--send` |
| [`api/ios_release.py`](api/README.md#ios_releasepy) | A release one step at a time: create, attach build, check, submit | App Store Connect | `--send` |
| [`api/upload_ios.sh`](api/README.md#upload_iossh) | Uploads an `.ipa` build (`--validate` has Apple check it without uploading) | your build | `--send`; nothing goes live until you submit |
| [`api/testflight.py`](api/README.md#testflightpy) | External TestFlight: status, test info, groups, add a build | your `info.json` | `--send` |
| [`api/iap.py`](api/README.md#iappy) | In-app purchases on both stores: list, rename, reprice | your spec JSON | `--send`, `--commit --nothing-in-review` |
| [`api/reviews.py`](api/README.md#reviewspy) | Recent ratings and reviews on both stores | both stores | never |
| [`api/play_status.py`](api/README.md#play_statuspy) | Play overview: tracks, releases, listings | Google Play | never |
| [`api/play_listing.py`](api/README.md#play_listingpy) | Sets your Play listing text, with a diff | your `listing.json` | `--commit --nothing-in-review` |
| [`api/play_shots.py`](api/README.md#play_shotspy) | Replaces Play listing images in your order | your PNG folders | `--commit --nothing-in-review` |
| [`api/play_release.py`](api/README.md#play_releasepy) | Sends a bundle to a track with your release notes | your `.aab`, `notes.json` | `--commit --nothing-in-review` |
| [`api/play_ship.py`](api/README.md#play_shippy) | Bundle, notes, listing text and images in one edit, so one release can't cancel its own review | your `.aab`, JSON, images | `--commit --nothing-in-review` |
| [`screenshots/caption_frames.py`](screenshots/README.md#caption_framespy) | Puts your captions on your captures, laid out by your spec; checks contrast and clipping | your spec, captures, font | never |
| [`screenshots/check_shots.py`](screenshots/README.md#check_shotspy) | Checks sizes and format against store rules | image files | never |
| [`screenshots/contact_sheet.py`](screenshots/README.md#contact_sheetpy) | One image of many, for review | image files | never |
| [`screenshots/sim/`](screenshots/README.md#simulator-helpers) | Clean status bar, wait for boot, pose and capture | the iOS Simulator | never |
| [`screenshots/web/`](screenshots/README.md#website-captures) | Website captures at desktop and phone widths, with errors | a web page | never |
| [`video/compose.py`](video/README.md#composepy) | Cuts your takes, in your order, into a preview; checks Apple's spec | your takes and edit list | never |
| [`video/audio_tools.py`](video/README.md#audio_toolspy) | Measures and masters your soundtrack | your audio | never |
| [`video/check_header.py`](video/README.md#check_headerpy) | Checks an App Store header or search video, including its loop | a video file | never |
| [`aso/app_store_ranks.py`](aso/README.md) | Research: App Store search order for terms you chose | public search | never |
| [`aso/play_ranks.py`](aso/README.md) | Research: Play search order for terms you chose | public search | never |

---

## Troubleshooting and FAQ

**"set ASC_KEY_ID" or "set PLAY_KEY"**
The terminal doesn't know where your keys are. Run the `export` lines from [Keys](#keys).

**"no private key for …"**
The `.p8` isn't in `~/.appstoreconnect/private_keys/`, or its name doesn't match `ASC_KEY_ID`. Move it there, or set `ASC_KEY_PATH`.

**HTTP 401 or 403**
401: the key ID, issuer ID or file don't match each other. 403: the key's role is too low (App Store) or the service account lacks that app's permission (Play Console → Users and permissions).

**"refusing to commit: check Play Console"**
That's on purpose. Look at Publishing overview first (release step 4), then add `--nothing-in-review`.

**"is not an editable state" / screenshots refused**
The version is waiting for review or in review. Only promotional text can change. Wait, or remove it from review in App Store Connect.

**"this is an example file"**
You passed one of the example files, or your copy still has its `"_EXAMPLE"` line. Write your own text and delete that line.

**`ModuleNotFoundError: No module named 'PIL'`**
Run `source .venv/bin/activate` first (setup step 2).

**Can a tool write my description or captions for me?**
No. That's yours. The tools check what you write. An agent may help with a piece you're writing if you ask it to, and it shows you every change.

**Do I have to use the caption tool?**
No. Frames from any design tool work. Run `check_shots.py` on them before uploading.

**Does any of this track anyone?**
No. The tools talk only to Apple and Google, with your keys. The rank tools read public search pages without signing in.

**Windows?**
The Python tools run anywhere. iOS capture and upload need a Mac. The `.sh` helpers need a Mac's `zsh`.
