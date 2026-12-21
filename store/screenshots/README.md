# store/screenshots

Tools for store screenshots made from real screens. You capture the screens, write the captions and choose the look. These tools check and assemble.

Back to the [store kit guide](../README.md#screenshots-step-by-step). Needs Pillow ([setup step 2](../README.md#2-install-pillow-only-for-screenshots)).

## Rules worth knowing

- **Real app screens only.** Seeded demo data is fine. No mock-ups and nothing the app can't do.
- **Stores reject** "free", "best", "#1", rankings, prices and URLs in screenshot text. Each also rejects the other platform: no Android or Google Play on App Store screenshots, no iPhone, iPad, iOS, Apple or App Store on Play screenshots. Never use another company's name.
- **Every frame in a set is in that set's language,** including dates, units and buttons.
- **Text people can read.** Keep captions short and high-contrast. They're shown small on a phone.
- **Fonts and photos need a license** that covers use in store images. Your own work, or an open license such as the SIL Open Font License, is safest.
- **Status bar:** 9:41, full signal, full battery (`sim/status_bar.sh`).

---

### caption_frames.py

Puts your captions on your captures, laid out exactly as your spec says. No built-in look: font, colors, sizes and positions all come from you. It stops rather than guess.

```
python3 -I store/screenshots/caption_frames.py release/caption-spec.json captures out --check        # checks only
python3 -I store/screenshots/caption_frames.py release/caption-spec.json captures out                # draws
python3 -I store/screenshots/caption_frames.py release/caption-spec.json captures out --pick en:03   # redraw one
```

Captures go in `captures/<set src>/<language>/01.png, 02.png …`. Output goes in `out/<set>/<language>/` with a contact sheet per set and language.

Before drawing anything, it refuses:
- a capture with no caption, or a caption with no capture
- an empty caption, or one still reading `REPLACE`
- words stores reject, and any on your `banned` list
- the other platform's names, per set: Android or Google Play on Apple sets; iPhone, iPad, iOS, Apple or App Store on Play sets. A set named `ios-…`, `mac…`, `asc-…` or `play-…` is matched by its name; otherwise give it `"store": "apple"` or `"play"`.
- caption contrast under WCAG 4.5:1 (you may set `min_contrast` as low as 3, WCAG's large-text floor)
- text that won't fit its box at `min_font_size`
- a capture that runs past the frame, unless you set `"allow_bleed": true`

Example output:

```
can't start:
  caption #BBBBBB on #FFFFFF has contrast 1.92:1, under 4.5:1. Pick colors further apart.
  en 02: 'best' in 'The best planner' is a word stores reject in screenshot text (or one on your banned list)
```

Start from [`examples/caption-spec.example.json`](examples/caption-spec.example.json). It's an example to replace: copy it, write your own captions, choose your own font, colors and positions, and delete its `"_EXAMPLE"` line. `--help` lists every key. A `\n` in a caption is a line break you chose. No font is included; use one you have the right to use in images.

Prefer your own design tool? Export frames from it and use `check_shots.py` and `contact_sheet.py` on them.

### check_shots.py

Checks sizes and format before an upload. Exits 1 on any failure.

```
python3 -I store/screenshots/check_shots.py ios-iphone-69 out/ios-iphone-69/en
python3 -I store/screenshots/check_shots.py play-phone out/play-phone/en
```

Targets: `ios-iphone-69`, `ios-iphone-65`, `ios-ipad-13`, `mac`, `play-phone`, `play-tablet`, `play-feature`, `asc-header`, `asc-search`. Example output:

```
ok   out/ios-iphone-69/en/01.png  1320x2868 RGB
FAIL out/ios-iphone-69/en/02.png  1320x2868 RGBA  <- mode RGBA (want RGB, no alpha)
```

### contact_sheet.py

One image of many, for looking at a whole set at once.

```
python3 -I store/screenshots/contact_sheet.py review.jpg out/ios-iphone-69/en/*.png --cols 5 --labels
```

Open it, then the full-size files. It's the fastest way to spot a wrong language, a debug banner, a clipped caption or a stale screen.

### Simulator helpers

Mac only, in `sim/`. `booted` works in place of a simulator's ID.

```
store/screenshots/sim/status_bar.sh booted          # 9:41, full bars, 100% battery
store/screenshots/sim/status_bar.sh booted clear    # undo
store/screenshots/sim/wait_boot.sh booted           # wait until it shows more than the boot logo
store/screenshots/sim/pose.sh booted com.example.app captures/iphone/en/01.png shot.json '{"go": "/"}'
```

`pose.sh` writes each JSON to the app's Documents folder, waits, then captures. The app side is in [flutter-kit](flutter-kit/README.md). `wait_boot.sh` needs a `python3` with Pillow; set `PY=` to choose one.

### Website captures

For your site or press page, in `web/`.

```
store/screenshots/web/shot.sh https://example.com out/site.png
BASE=http://localhost:8788 node store/screenshots/web/shot.mjs out/site site- / /privacy.html /support.html
```

`shot.mjs` captures each page at 1440 and 390 wide and reports console errors, failed requests, broken images and sideways scrolling. Needs Google Chrome; `shot.mjs` also needs Node 22+.
