#!/usr/bin/env python3
"""Contact sheets for reviewing screenshots and frames: one strip, or a labelled grid.

    contact_sheet.py <out.jpg|png> <img>... [--height 900] [--cols 0] [--labels]

--cols 0 (default) puts everything in one row; --cols 4 wraps into a grid.
--labels writes each file's name above it. Open the sheet (or Read it, if you
are an agent) before showing a set to anyone: it is the fastest way to spot a
wrong language, a debug banner, a clipped caption or a stale frame.
Also importable: strip(files, out, thumb_w=300) is what caption_frames.py uses.
"""
import argparse
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw
except ImportError:  # --help works without it; main() says how to get it
    Image = None


def strip(files, out, thumb_w=300, gap=16):
    ims = [Image.open(f).convert("RGB") for f in files]
    th = round(thumb_w * ims[0].height / ims[0].width)
    sheet = Image.new("RGB", (len(ims) * (thumb_w + gap) + gap, th + 2 * gap), (60, 60, 60))
    for i, im in enumerate(ims):
        sheet.paste(im.resize((thumb_w, th), Image.LANCZOS), (gap + i * (thumb_w + gap), gap))
    sheet.save(out, "JPEG" if str(out).lower().endswith((".jpg", ".jpeg")) else "PNG", quality=82)
    return out


def grid(files, out, height=900, cols=0, labels=False, gap=12):
    ims = []
    for f in files:
        im = Image.open(f).convert("RGB")
        ims.append((Path(f).name, im.resize((round(im.width * height / im.height), height), Image.LANCZOS)))
    cols = cols or len(ims)
    rows = (len(ims) + cols - 1) // cols
    cw = max(i.width for _, i in ims)
    lab = 26 if labels else 0
    sheet = Image.new("RGB", (cols * (cw + gap) + gap, rows * (height + lab + gap) + gap), (110, 110, 110))
    d = ImageDraw.Draw(sheet)
    for k, (name, im) in enumerate(ims):
        x, y = gap + (k % cols) * (cw + gap), gap + (k // cols) * (height + lab + gap)
        if labels:
            d.text((x + 4, y + 6), name, fill=(255, 255, 255))
        sheet.paste(im, (x, y + lab))
    sheet.save(out, "JPEG" if str(out).lower().endswith((".jpg", ".jpeg")) else "PNG", quality=85)
    print(out, sheet.size)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("out"); p.add_argument("files", nargs="+")
    p.add_argument("--height", type=int, default=900)
    p.add_argument("--cols", type=int, default=0)
    p.add_argument("--labels", action="store_true")
    a = p.parse_args()
    if Image is None:
        sys.exit("needs Pillow: see store/README.md, setup step 2")
    grid(a.files, a.out, a.height, a.cols, a.labels)
