#!/usr/bin/env python3
"""Cut YOUR takes, in YOUR order, into an App Store preview file. Then check it against Apple's spec.

    compose.py <edit.json> <out.mp4> [--check-only] [--sheet stills.jpg]
    compose.py --verify <file.mp4> --target app-preview-iphone

You film the takes (real screen recordings of the app) and write the edit list.
This tool only cuts, scales and encodes them to the store's format, then checks
the result. It doesn't choose shots, write text or pick music.

edit.json (see examples/edit.example.json; it's an example to replace):
  {"target":   "app-preview-iphone" | "app-preview-ipad",
   "portrait": true,
   "clips":    [{"take": "takes/01.mov", "in": 1.2, "out": 6.0}, ...],   # in your order
   "overlays": [{"image": "text/01.png", "from": 0.0, "to": 3.0}],     # optional: your own
                                                                        # full-frame PNGs
   "audio":    "music/track.wav",                                       # optional: yours,
                                                                        # and licensed
   "rotate":   1,                                                       # optional: ffmpeg
                                                                        # transpose value
   "max_crop": 0.02}                                                    # optional

Previews must be full-screen captures of the app: each clip is scaled to fill
the frame and center-cropped. If filling would crop more than max_crop (2%) of
either side, it stops: re-record at the right shape instead of cutting off UI.
Paths are relative to edit.json. Times are seconds. With no audio, a silent
stereo track is added. That's a precaution, not a confirmed Apple rule: it keeps
the file in the audio format Apple lists for previews.

Checks after encoding (exit 1 on any failure): size for the target, 15-30 s,
30 fps or less, H.264, yuv420p, under 500 MB, AAC stereo audio.
--check-only checks the edit list (files exist, times inside each take,
total length 15-30 s) and writes nothing. --verify checks an existing file.

Needs ffmpeg and ffprobe.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

# App Store app preview formats. Portrait sizes; landscape swaps them.
TARGETS = {
    "app-preview-iphone": {"size": (886, 1920), "note": "iPhone 6.9\", 6.7\" and 6.5\" previews"},
    "app-preview-ipad": {"size": (1200, 1600), "note": "iPad 13\" and 12.9\" previews"},
}
MIN_S, MAX_S, MAX_MB, FPS = 15, 30, 500, 30


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def video_stream(info):
    return next(s for s in info["streams"] if s["codec_type"] == "video")


def aac_args():
    """Apple asks for AAC 256 kbps stereo. macOS's AudioToolbox encoder holds 256k exactly;
    ffmpeg's own encoder is close enough where AudioToolbox isn't available."""
    enc = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    codec = ["-c:a", "aac_at", "-aac_at_mode", "cbr"] if " aac_at " in enc else ["-c:a", "aac"]
    return [*codec, "-b:a", "256k", "-ar", "44100", "-ac", "2"]


def target_size(edit):
    w, h = TARGETS[edit["target"]]["size"]
    return (w, h) if edit.get("portrait", True) else (h, w)


def check_edit(edit, base):
    """Problems with the edit list, as plain sentences, plus the total length."""
    probs = []
    if edit.get("target") not in TARGETS:
        return [f"target must be one of {sorted(TARGETS)}"], 0
    if not edit.get("clips"):
        return ["the edit list has no clips. List your takes in the order you want them."], 0
    W, H = target_size(edit)
    total = 0.0
    for i, c in enumerate(edit["clips"], 1):
        take = base / c.get("take", "")
        if not take.is_file():
            probs.append(f"clip {i}: no take at {take}")
            continue
        info = probe(take)
        dur = float(info["format"]["duration"])
        a, b = c.get("in", 0), c.get("out", dur)
        if not 0 <= a < b <= dur + 0.05:
            probs.append(f"clip {i}: in {a} / out {b} isn't inside the take's {dur:.2f} s")
        total += b - a
        v = video_stream(info)
        w, h = v["width"], v["height"]
        if edit.get("rotate") in (1, 2, 0, 3):
            w, h = h, w
        scale = max(W / w, H / h)
        crop_w, crop_h = 1 - W / (w * scale), 1 - H / (h * scale)
        limit = edit.get("max_crop", 0.02)
        if max(crop_w, crop_h) > limit:
            probs.append(f"clip {i}: a {w}x{h} take would lose {max(crop_w, crop_h):.0%} of its "
                         f"{'width' if crop_w > crop_h else 'height'} to fill {W}x{H}. Previews must "
                         "show the whole screen; record at the right shape.")
    for i, o in enumerate(edit.get("overlays", []), 1):
        if not (base / o.get("image", "")).is_file():
            probs.append(f"overlay {i}: no image at {base / o.get('image', '')}")
        if not 0 <= o.get("from", 0) < o.get("to", 0) <= total + 0.05:
            probs.append(f"overlay {i}: from/to must fall inside the {total:.2f} s cut")
    if edit.get("audio") and not (base / edit["audio"]).is_file():
        probs.append(f"no audio file at {base / edit['audio']}")
    if not MIN_S <= total <= MAX_S:
        probs.append(f"the cut is {total:.2f} s; App Store previews must be {MIN_S}-{MAX_S} s")
    return probs, total


def compose(edit, base, out):
    W, H = target_size(edit)
    clips, overlays = edit["clips"], edit.get("overlays", [])
    args = ["ffmpeg", "-v", "error", "-y"]
    for c in clips:
        args += ["-i", str(base / c["take"])]
    for o in overlays:
        args += ["-loop", "1", "-i", str(base / o["image"])]
    total = sum(c.get("out", float(probe(base / c["take"])["format"]["duration"])) - c.get("in", 0)
                for c in clips)
    if edit.get("audio"):
        args += ["-i", str(base / edit["audio"])]
    else:
        # Precaution, not a confirmed Apple rule: Apple's preview spec lists a stereo AAC
        # track, so a silent one keeps a music-free preview inside that format.
        args += ["-f", "lavfi", "-t", f"{total:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
    g = ""
    for i, c in enumerate(clips):
        end = f":end={c['out']:.3f}" if "out" in c else ""
        g += f"[{i}:v]trim=start={c.get('in', 0):.3f}{end},setpts=PTS-STARTPTS,fps={FPS}"
        if edit.get("rotate") is not None:
            g += f",transpose={edit['rotate']}"
        g += (f",scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,"
              f"crop={W}:{H},setsar=1[c{i}];")
    g += "".join(f"[c{i}]" for i in range(len(clips))) + f"concat=n={len(clips)}:v=1:a=0[b0];"
    for k, o in enumerate(overlays):
        idx = len(clips) + k
        g += (f"[{idx}:v]scale={W}:{H},format=rgba[o{k}];"
              f"[b{k}][o{k}]overlay=0:0:enable='between(t,{o['from']:.3f},{o['to']:.3f})'[b{k + 1}];")
    g += f"[b{len(overlays)}]format=yuv420p[v]"
    audio_idx = len(clips) + len(overlays)
    args += ["-filter_complex", g, "-map", "[v]", "-map", f"{audio_idx}:a", "-af", "apad", *aac_args(),
             "-c:v", "libx264", "-profile:v", "high", "-level:v", "4.0", "-pix_fmt", "yuv420p",
             "-b:v", "10M", "-maxrate", "12M", "-bufsize", "20M", "-preset", "slow", "-r", str(FPS),
             "-t", f"{total:.3f}", "-movflags", "+faststart", str(out)]
    subprocess.run(args, check=True)
    return out


def verify(path, target, portrait=None):
    """Check a file against the App Store preview spec. Returns a list of failures."""
    info = probe(path)
    v = video_stream(info)
    audio = [s for s in info["streams"] if s["codec_type"] == "audio"]
    w, h = v["width"], v["height"]
    num, den = v["r_frame_rate"].split("/")
    fps = int(num) / int(den)
    dur = float(info["format"]["duration"])
    mb = int(info["format"]["size"]) / 1e6
    tw, th = TARGETS[target]["size"]
    fails = []
    if (w, h) not in ((tw, th), (th, tw)):
        fails.append(f"size {w}x{h}, want {tw}x{th} or {th}x{tw}")
    if not MIN_S <= dur <= MAX_S + 0.05:
        fails.append(f"length {dur:.2f} s, want {MIN_S}-{MAX_S}")
    if fps > FPS + 0.01:
        fails.append(f"{fps:g} fps, want {FPS} or less")
    if v["codec_name"] != "h264":
        fails.append(f"video codec {v['codec_name']}, want h264")
    if v.get("pix_fmt") != "yuv420p":
        fails.append(f"pixel format {v.get('pix_fmt')}, want yuv420p")
    if mb >= MAX_MB:
        fails.append(f"{mb:.0f} MB, want under {MAX_MB}")
    if not audio:
        fails.append("no audio stream")
    elif audio[0]["codec_name"] != "aac" or audio[0].get("channels") != 2:
        fails.append(f"audio {audio[0]['codec_name']} x{audio[0].get('channels')}, want AAC stereo")
    print(f"{Path(path).name}: {w}x{h} {v['codec_name']} {v.get('profile')} {v.get('pix_fmt')} {fps:g} fps "
          f"{dur:.2f} s {mb:.1f} MB audio={audio[0]['codec_name'] + ' ' + str(audio[0].get('bit_rate')) if audio else 'none'}")
    return fails


def stills(path, dest, count=8, height=480):
    """A strip of `count` evenly spaced frames, for looking at the cut."""
    from PIL import Image
    dur = float(probe(path)["format"]["duration"])
    tiles = []
    for k in range(count):
        t = dur * (k + 0.5) / count
        f = dest.parent / f"_still_{k}.png"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(path), "-frames:v", "1",
                        "-vf", f"scale=-2:{height}", str(f)], check=True)
        tiles.append(Image.open(f).convert("RGB"))
        f.unlink()
    gap = 10
    sheet = Image.new("RGB", (sum(t.width for t in tiles) + gap * (count + 1), height + 2 * gap), (120, 120, 120))
    x = gap
    for t in tiles:
        sheet.paste(t, (x, gap))
        x += t.width + gap
    sheet.save(dest)
    return dest


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("edit", nargs="?", type=Path)
    p.add_argument("out", nargs="?", type=Path)
    p.add_argument("--check-only", action="store_true", help="check the edit list; write nothing")
    p.add_argument("--sheet", type=Path, help="also write a strip of stills from the result")
    p.add_argument("--verify", type=Path, metavar="FILE", help="check an existing file against the spec")
    p.add_argument("--target", choices=sorted(TARGETS), help="with --verify")
    a = p.parse_args()

    if a.verify:
        if not a.target:
            sys.exit("--verify needs --target")
        if not a.verify.is_file():
            sys.exit(f"no such file: {a.verify}")
        fails = verify(a.verify, a.target)
        print("FAIL: " + "; ".join(fails) if fails else "OK: matches the App Store preview spec")
        sys.exit(1 if fails else 0)
    if not a.edit:
        p.error("give an edit list (or --verify FILE)")
    edit = json.load(open(a.edit, encoding="utf-8"))
    if "_EXAMPLE" in edit:
        sys.exit('this is the example edit list. Copy it, list your own takes and times, and delete the '
                 '"_EXAMPLE" line.')
    base = a.edit.parent
    probs, total = check_edit(edit, base)
    if probs:
        sys.exit("refusing (nothing was written):\n  " + "\n  ".join(probs))
    print(f"edit list OK: {len(edit['clips'])} clips, {total:.2f} s, {TARGETS[edit['target']]['note']}")
    if a.check_only:
        return
    if not a.out:
        p.error("give an output path")
    compose(edit, base, a.out)
    fails = verify(a.out, edit["target"])
    if a.sheet:
        print("stills:", stills(a.out, a.sheet))
    if fails:
        print("FAIL: " + "; ".join(fails))
        sys.exit(1)
    print("OK: matches the App Store preview spec. Watch the whole file before uploading it.")


if __name__ == "__main__":
    main()
