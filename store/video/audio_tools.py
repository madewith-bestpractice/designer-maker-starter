#!/usr/bin/env python3
"""Measure and master YOUR soundtrack for a store preview. Audio only goes to files; nothing is played.

    audio_tools.py measure <track.wav>
    audio_tools.py master <in.wav> <out.wav> --duration 25 [--lufs -16] [--fade-out 0.6]

measure  prints integrated loudness (LUFS), true peak and length.
master   gentle compression and a limiter, loudness to --lufs (default -16, a
         common level for app previews; quieter is fine), trimmed to the cut's
         length with a short fade in and out. It doesn't change your mix beyond
         that. Listen to the result before you use it.

Use music and sounds you made or have a license for, including for store use.
Needs ffmpeg.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path


def measure(path):
    """(integrated LUFS, true peak dBTP, seconds) via ffmpeg's ebur128 filter."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true",
                        "-f", "null", "-"], capture_output=True, text=True)
    log = r.stderr
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", log)
    tp = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", log)
    dur = re.search(r"Duration: (\d+):(\d+):([\d.]+)", log)
    secs = int(dur[1]) * 3600 + int(dur[2]) * 60 + float(dur[3]) if dur else None
    if not i:
        sys.exit(f"ffmpeg couldn't measure {path}")
    return float(i[-1]), float(tp[-1]) if tp else None, secs


def master(in_wav, out_wav, duration_s, fade_out=0.6, lufs=-16.0):
    """Glue compression + limiter, loudness to `lufs`, trimmed to the cut with short fades."""
    chain = (f"acompressor=threshold=-18dB:ratio=3:attack=8:release=160:makeup=2,"
             f"alimiter=limit=0.93:attack=5:release=60,"
             f"loudnorm=I={lufs}:TP=-1.5:LRA=11,"
             f"atrim=0:{duration_s:.3f},afade=t=in:d=0.02,"
             f"afade=t=out:st={duration_s - fade_out:.3f}:d={fade_out}")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(in_wav), "-af", chain, "-ar", "44100",
                    "-ac", "2", str(out_wav)], check=True)
    return out_wav


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("measure", help="loudness, peak and length")
    m.add_argument("track", type=Path)
    s = sub.add_parser("master", help="compress, limit, set loudness, trim and fade")
    s.add_argument("inp", type=Path)
    s.add_argument("out", type=Path)
    s.add_argument("--duration", type=float, required=True, help="the cut's length in seconds")
    s.add_argument("--lufs", type=float, default=-16.0)
    s.add_argument("--fade-out", type=float, default=0.6)
    a = p.parse_args()
    if a.cmd == "measure":
        lufs, peak, secs = measure(a.track)
        print(f"{a.track.name}: {lufs:.1f} LUFS, true peak {peak} dBTP, {secs:.2f} s")
    else:
        master(a.inp, a.out, a.duration, a.fade_out, a.lufs)
        lufs, peak, secs = measure(a.out)
        print(f"{a.out}: {lufs:.1f} LUFS, true peak {peak} dBTP, {secs:.2f} s. Listen to it before using it.")


if __name__ == "__main__":
    main()
