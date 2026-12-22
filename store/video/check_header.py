#!/usr/bin/env python3
"""Check an App Store header or search-results video before it's uploaded.

    python3 -I check_header.py header|search <video.mp4> [--sheet out.png]

Checks the file against Apple's spec (size, 30 or 60 fps, 5-30 s, under 500 MB,
8-bit SDR), warns under 15 s (App Store Connect's API data has asked for more
than the help page says), and measures the loop: how far the last frame is from
the first, against the clip's ordinary step between frames. A seam well above
the ordinary step is a visible jump. Exits 1 on any failure. Needs ffmpeg and
Pillow.
"""
import argparse
import json
import statistics
import subprocess
import sys
from pathlib import Path

try:
    from PIL import Image, ImageChops, ImageStat
except ImportError:  # --help works without it; main() says how to get it
    Image = None

SPEC = {"header": ((3840, 1646), (3840, 1646)), "search": ((1920, 1280), (3840, 2560))}


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def frames(path, w, h):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"scale={w}:{h}:flags=area",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    size = w * h * 3
    while True:
        buf = p.stdout.read(size)
        if len(buf) < size:
            break
        yield Image.frombytes("RGB", (w, h), buf)
    if p.wait():
        sys.exit("ffmpeg could not decode the file")


def gap(a, b):
    return sum(ImageStat.Stat(ImageChops.difference(a, b)).mean) / 3


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=SPEC)
    ap.add_argument("video", type=Path)
    ap.add_argument("--sheet", type=Path, help="write 8 frames across the loop here")
    a = ap.parse_args()
    if Image is None:
        sys.exit("needs Pillow: see store/README.md, setup step 2")

    info = probe(a.video)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    audio = [s for s in info["streams"] if s["codec_type"] == "audio"]
    w, h = v["width"], v["height"]
    num, den = v["r_frame_rate"].split("/")
    fps = int(num) / int(den)
    dur = float(info["format"]["duration"])
    size = int(info["format"]["size"])
    (lo_w, lo_h), (hi_w, hi_h) = SPEC[a.kind]

    fails, warns = [], []
    if not (lo_w <= w <= hi_w and lo_h <= h <= hi_h) or abs(w / h - hi_w / hi_h) > 0.01:
        fails.append(f"size {w}x{h}")
    if fps not in (30, 60):
        fails.append(f"frame rate {fps:g}")
    if not 5 <= dur <= 30:
        fails.append(f"length {dur:.2f} s")
    if size >= 500 * 1024 * 1024:
        fails.append(f"file size {size / 1e6:.0f} MB")
    if v.get("pix_fmt") not in ("yuv420p", "yuvj420p"):
        fails.append(f"pixel format {v.get('pix_fmt')}")
    if dur < 15:
        warns.append(f"{dur:.1f} s is under the safer 15 s")

    sw, sh = w // 6, h // 6
    first = prev = None
    steps, kept, n = [], [], 0
    for im in frames(a.video, sw, sh):
        if first is None:
            first = im
        else:
            steps.append(gap(prev, im))
        if n % 15 == 0:
            kept.append(im)
        prev, n = im, n + 1
    seam = gap(prev, first)
    typical, worst = statistics.median(steps), max(steps)
    if n != round(fps * dur):
        fails.append(f"{n} frames for {dur:.2f} s at {fps:g} fps")
    if seam > max(worst * 1.5, typical * 4, 0.5):
        fails.append(f"loop seam {seam:.3f} against a worst step of {worst:.3f}")

    print(f"{a.video.name}: {w}x{h} {v['codec_name']} {v.get('profile')} {v.get('pix_fmt')} {fps:g} fps "
          f"{dur:.2f} s {n} frames {size / 1e6:.1f} MB audio={'yes' if audio else 'none'}")
    print(f"frame step: median {typical:.3f}, worst {worst:.3f}; loop seam {seam:.3f}")
    for x in warns:
        print("warning:", x)
    if a.sheet:
        idx = [round(i * (len(kept) - 1) / 7) for i in range(8)]
        s = Image.new("RGB", (sw * 4, sh * 2))
        for i, k in enumerate(idx):
            s.paste(kept[k], ((i % 4) * sw, (i // 4) * sh))
        s.save(a.sheet)
    if fails:
        print("FAIL:", "; ".join(fails))
        sys.exit(1)
    print("OK")


if __name__ == "__main__":
    main()
