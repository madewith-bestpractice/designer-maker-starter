#!/usr/bin/env python3
"""Put YOUR captions on YOUR screen captures, laid out the way YOUR spec says. Then check them.

    caption_frames.py <spec.json> <captures dir> <out dir> [--check] [--sets a,b] [--pick en:04]

This tool has no look of its own. Every caption, font, color, size and position
comes from the spec you write. If something is missing, it stops and says what,
rather than filling the gap. See examples/caption-spec.example.json for the
shape (it's an example to replace, not a template to keep).

Captures: <captures>/<set's src>/<lang>/01.png, 02.png ... (real screens).
Output:   <out>/<set>/<lang>/01.png ... (RGB, exact store size), and
          <out>/contact-sheet-<set>-<lang>.jpg for review.

Before drawing anything it checks, and refuses on any failure:
  - every capture has a caption you wrote (and every caption has a capture)
  - captions avoid words stores reject in screenshot text (free, best, #1, prices,
    URLs) plus your own "banned" list, and each set's captions avoid the other
    platform's names (Android or Google Play on Apple sets; iPhone, iPad, iOS,
    Apple or App Store on Play sets)
  - caption text vs. its background meets WCAG contrast: 4.5:1 by default; you may
    set "min_contrast" down to 3 (WCAG's large-text floor) but not lower
  - each caption fits its box at or above "min_font_size" (no clipped text)
  - the capture stays inside the frame, unless you set "allow_bleed": true
--check runs only these checks and writes nothing.
--pick en:04 redraws only those frames and keeps the others.

Spec keys (all required unless marked optional):
  font            path to a font file you have the right to use in images
                  (relative to the spec, or absolute)
  languages       ["en", ...]
  captions        {"en": ["caption for 01", "caption for 02", ...]}. A "\\n" in a
                  caption is a line break you chose; otherwise lines wrap at spaces.
  banned          optional: extra words or regexes to refuse (competitor names, etc.)
  min_contrast    optional: 3 to 21, default 4.5
  colors          {"background": "#RRGGBB", "caption": "#RRGGBB",
                   "caption_background": "#RRGGBB" (optional; default: background)}
  sets            {name: {"store": "apple" | "play" (optional when the name starts
                                    with ios, mac, asc or play),
                          "src": capture folder, "size": [w, h],
                          "caption_box": [x, y, w, h],
                          "font_size": start size in px, "min_font_size": px,
                          "line_height": optional, default 1.15,
                          "align": optional "left" | "center" | "right", default center,
                          "uppercase": optional, default false,
                          "screen": [x, y, width]  (the capture is scaled to this width),
                          "screen_crop_top": optional px cut off the capture's top,
                          "screen_radius": optional corner radius in px,
                          "screen_border": optional {"width": px, "color": "#RRGGBB"},
                          "allow_bleed": optional, default false}}

Needs Pillow (python3 -m pip install Pillow).
"""
import argparse
import json
import re
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # --help works without it; main() says how to get it
    Image = None

sys.path.insert(0, str(Path(__file__).resolve().parent))
from contact_sheet import strip  # noqa: E402

# Words and patterns both stores reject in screenshot text.
BANNED = re.compile(r"\b(free|gratis|best|number one|top[- ]rated)\b"
                    r"|#1\b|[$€£¥]|https?:|www\.|\d+[.,]\d\d", re.I)
# Other platforms' names, refused per store: App Review rejects Android and Google Play
# mentions; Play rejects Apple's platforms and store.
OTHER_PLATFORMS = {
    "apple": re.compile(r"\b(android|google play|play store)\b", re.I),
    "play": re.compile(r"\b(iphone|ipad|ios|ipados|macos|apple|app store)\b", re.I),
}
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


# ------------------------------------------------------------------ checks (pure, tested)

def luminance(hex_color):
    """WCAG relative luminance of '#RRGGBB'."""
    def chan(c):
        c = c / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * chan(r) + 0.7152 * chan(g) + 0.0722 * chan(b)


def contrast(a, b):
    """WCAG contrast ratio between two '#RRGGBB' colors, 1 to 21."""
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def wrap(text, font, max_w):
    """Lines for `text` within max_w px. Breaks only at spaces and at your own \\n.
    Returns None if a single word is wider than max_w."""
    lines = []
    for para in text.split("\n"):
        cur = ""
        for word in para.split():
            trial = f"{cur} {word}".strip()
            if font.getlength(trial) <= max_w:
                cur = trial
            elif not cur:
                return None
            else:
                lines.append(cur)
                cur = word
                if font.getlength(cur) > max_w:
                    return None
        lines.append(cur)
    return lines


def fit(text, font_path, box_w, box_h, start, smallest, line_height):
    """Largest size from `start` down to `smallest` at which text fits the box.
    Returns (size, lines), or (None, None) if it would clip even at `smallest`."""
    for size in range(int(start), int(smallest) - 1, -1):
        font = ImageFont.truetype(font_path, size)
        lines = wrap(text, font, box_w)
        if lines and len(lines) * size * line_height <= box_h:
            return size, lines
    return None, None


def check_spec(spec, spec_dir):
    """Every problem with the spec itself, as a list of plain sentences."""
    probs = []
    for key in ("font", "languages", "captions", "colors", "sets"):
        if key not in spec:
            probs.append(f'the spec has no "{key}"')
    if probs:
        return probs
    font = Path(spec["font"]).expanduser()
    font = font if font.is_absolute() else (spec_dir / font)
    if not font.exists():
        probs.append(f"font file not found: {font} (use a font you have the right to use in images)")
    spec["_font"] = str(font.resolve())
    colors = spec["colors"]
    for key in ("background", "caption"):
        if not HEX.match(str(colors.get(key, ""))):
            probs.append(f'colors.{key} must be a "#RRGGBB" color you chose')
    if "caption_background" in colors and not HEX.match(str(colors["caption_background"])):
        probs.append('colors.caption_background must be "#RRGGBB" (or leave it out)')
    floor = spec.get("min_contrast", 4.5)
    if not 3 <= floor <= 21:
        probs.append("min_contrast must be between 3 (WCAG large text) and 21")
    if not probs:
        behind = colors.get("caption_background", colors["background"])
        ratio = contrast(colors["caption"], behind)
        if ratio < floor:
            probs.append(f"caption {colors['caption']} on {behind} has contrast {ratio:.2f}:1, "
                         f"under {floor}:1. Pick colors further apart.")
    if "_EXAMPLE" in spec:
        probs.append("this is the example spec. Copy it, write your own captions, font, colors and "
                     'layout, and delete the "_EXAMPLE" line.')
    for lang in spec["languages"]:
        if lang not in spec["captions"]:
            probs.append(f"no captions for language {lang!r}")
            continue
        for n, c in enumerate(spec["captions"][lang], 1):
            if not isinstance(c, str) or not c.strip():
                probs.append(f"{lang} {n:02d}: caption is empty. Write one; the tool won't.")
            elif "REPLACE" in c:
                probs.append(f"{lang} {n:02d}: {c!r} is a placeholder. Write your own caption.")
    for name, cfg in spec["sets"].items():
        for key in ("src", "size", "caption_box", "font_size", "min_font_size", "screen"):
            if key not in cfg:
                probs.append(f"set {name}: missing {key!r}")
    return probs


def store_of(name, cfg):
    """'apple' or 'play' for a set: its "store" key, or its name (ios-*, mac*, asc-* or play-*)."""
    if cfg.get("store") in OTHER_PLATFORMS:
        return cfg["store"]
    if name.startswith(("ios", "mac", "asc")):
        return "apple"
    if name.startswith("play"):
        return "play"
    return None


def check_captions(spec):
    """Captions that use words stores reject (shared, and per store for each set's target),
    or words on the spec's banned list."""
    extra = [re.compile(x, re.I) for x in spec.get("banned", [])]
    probs = []
    for name, cfg in spec.get("sets", {}).items():
        store = store_of(name, cfg)
        if store is None:
            probs.append(f'set {name}: add "store": "apple" or "play" so its captions are checked '
                         "against that store's rules")
            continue
        for lang in spec["languages"]:
            for n, c in enumerate(spec["captions"].get(lang, []), 1):
                if not isinstance(c, str):
                    continue
                hit = OTHER_PLATFORMS[store].search(c)
                if hit:
                    probs.append(f"{name} {lang} {n:02d}: {hit.group(0)!r} names another platform; "
                                 f"{'App Review' if store == 'apple' else 'Play'} rejects that in screenshots")
                    continue
                hit = BANNED.search(c) or next((m for m in (x.search(c) for x in extra) if m), None)
                if hit:
                    probs.append(f"{name} {lang} {n:02d}: {hit.group(0)!r} in {c!r} is a word stores "
                                 "reject in screenshot text (or one on your banned list)")
    return probs


def case(text, cfg):
    return text.upper() if cfg.get("uppercase") else text


def check_layout(spec, name, cfg, lang, n, caption, capture_size):
    """Refusals and notes for one frame, without drawing it. capture_size is (w, h) or None."""
    probs, notes = [], []
    w, h = cfg["size"]
    bx, by, bw, bh = cfg["caption_box"]
    tag = f"{name} {lang} {n:02d}"
    if bx < 0 or by < 0 or bx + bw > w or by + bh > h:
        probs.append(f"{tag}: caption_box runs outside the {w}x{h} frame")
    size, _ = fit(case(caption, cfg), spec["_font"], bw, bh, cfg["font_size"], cfg["min_font_size"],
                  cfg.get("line_height", 1.15))
    if size is None:
        probs.append(f"{tag}: {caption!r} doesn't fit its box even at {cfg['min_font_size']} px. "
                     "Shorten it, add a line break, or make the box bigger.")
    if capture_size:
        cw, ch = capture_size
        ch -= cfg.get("screen_crop_top", 0)
        sx, sy, sw = cfg["screen"]
        sh = round(sw * ch / cw)
        over = max(0, sx + sw - w, -sx, -sy, sy + sh - h)
        if over and not cfg.get("allow_bleed"):
            probs.append(f'{tag}: the capture runs {over} px past the frame edge '
                         '(set "allow_bleed": true if you want that)')
        if sy < by + bh and sy + sh > by and sx < bx + bw and sx + sw > bx:
            notes.append(f"{tag}: the capture overlaps the caption box")
    return probs, notes


# ------------------------------------------------------------------ drawing

def draw(spec, cfg, caption, capture, dest):
    colors = spec["colors"]
    w, h = cfg["size"]
    frame = Image.new("RGB", (w, h), colors["background"])
    d = ImageDraw.Draw(frame)
    bx, by, bw, bh = cfg["caption_box"]
    if "caption_background" in colors:
        d.rectangle([bx, by, bx + bw - 1, by + bh - 1], fill=colors["caption_background"])

    im = Image.open(capture).convert("RGB")
    if cfg.get("screen_crop_top"):
        im = im.crop((0, cfg["screen_crop_top"], im.width, im.height))
    sx, sy, sw = cfg["screen"]
    im = im.resize((sw, round(sw * im.height / im.width)), Image.LANCZOS)
    radius = cfg.get("screen_radius", 0)
    border = cfg.get("screen_border")
    if border:
        bwid = border["width"]
        d.rounded_rectangle([sx - bwid, sy - bwid, sx + im.width + bwid - 1, sy + im.height + bwid - 1],
                            radius=radius + bwid if radius else 0, fill=border["color"])
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, im.width - 1, im.height - 1], radius=radius, fill=255)
    frame.paste(im, (sx, sy), mask)

    text = case(caption, cfg)
    lh = cfg.get("line_height", 1.15)
    size, lines = fit(text, spec["_font"], bw, bh, cfg["font_size"], cfg["min_font_size"], lh)
    font = ImageFont.truetype(spec["_font"], size)
    top = by + (bh - len(lines) * size * lh) / 2
    align = cfg.get("align", "center")
    for i, line in enumerate(lines):
        lw = font.getlength(line)
        x = {"left": bx, "right": bx + bw - lw}.get(align, bx + (bw - lw) / 2)
        y = top + i * size * lh + (size * lh - size) / 2
        d.text((x, y), line, font=font, fill=colors["caption"])
    frame.save(dest, "PNG")


# ------------------------------------------------------------------ main

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("spec", type=Path)
    p.add_argument("captures", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--check", action="store_true", help="run the checks only; write nothing")
    p.add_argument("--sets", help="comma-separated set names (default: all)")
    p.add_argument("--pick", nargs="*", default=[], help="lang:NN frames to redraw; others are kept")
    a = p.parse_args()
    if Image is None:
        sys.exit("needs Pillow: see store/README.md, setup step 2")

    spec = json.load(open(a.spec, encoding="utf-8"))
    probs = check_spec(spec, a.spec.parent)
    if "captions" in spec and "languages" in spec:
        probs += check_captions(spec)
    if probs:
        sys.exit("can't start:\n  " + "\n  ".join(probs))
    names = a.sets.split(",") if a.sets else list(spec["sets"])
    jobs, notes = [], []
    for name in names:
        if name not in spec["sets"]:
            sys.exit(f"no set {name!r} in the spec: {sorted(spec['sets'])}")
        cfg = spec["sets"][name]
        for lang in spec["languages"]:
            caps = spec["captions"][lang]
            folder = a.captures / cfg["src"] / lang
            found = sorted(folder.glob("[0-9][0-9].png"))
            if len(found) > len(caps):
                probs.append(f"{name} {lang}: {len(found)} captures but {len(caps)} captions. "
                             f"Write captions for {[f.name for f in found[len(caps):]]}.")
            for n, caption in enumerate(caps, 1):
                src = folder / f"{n:02d}.png"
                size = None
                if src.exists():
                    with Image.open(src) as im:
                        size = im.size
                else:
                    probs.append(f"{name} {lang} {n:02d}: no capture at {src}")
                pr, nt = check_layout(spec, name, cfg, lang, n, caption, size)
                probs += pr
                notes += nt
                jobs.append((name, cfg, lang, n, caption, src))
    for x in notes:
        print("note:", x)
    if probs:
        sys.exit("refusing (nothing was drawn):\n  " + "\n  ".join(probs))
    colors = spec["colors"]
    ratio = contrast(colors["caption"], colors.get("caption_background", colors["background"]))
    print(f"checks passed: {len(jobs)} frames, caption contrast {ratio:.2f}:1")
    if a.check:
        return

    sheets = {}
    for name, cfg, lang, n, caption, src in jobs:
        d = a.out / name / lang
        d.mkdir(parents=True, exist_ok=True)
        dest = d / f"{n:02d}.png"
        if not a.pick or f"{lang}:{n:02d}" in a.pick or not dest.exists():
            draw(spec, cfg, caption, src, dest)
        sheets.setdefault((name, lang), []).append(dest)
    for (name, lang), files in sheets.items():
        sheet = strip(files, a.out / f"contact-sheet-{name}-{lang}.jpg")
        print(f"{name} {lang}: {len(files)} frames -> {sheet}")
    print("Now open every contact sheet, then the full-size frames, before anything goes to a store.")


if __name__ == "__main__":
    main()
