# store/video

Tools for App Store preview videos and App Store header and search videos. You film the takes, choose the order and pick the music. These tools cut, encode and check against the store's spec.

Back to the [store kit guide](../README.md). Needs ffmpeg (`brew install ffmpeg`).

## What a preview needs

- **A full-screen capture of the app.** Previews that frame the app inside a border or device have been rejected.
- **15 to 30 seconds**, 30 fps or less, H.264, under 500 MB.
- **Size:** iPhone 886x1920 (or 1920x886), iPad 1200x1600 (or 1600x1200).
- **Audio:** AAC stereo. Use music you made or have a license for.
- **Google Play** takes a YouTube link instead of a file. Set it with `play_listing.py` (the `"video"` field).

Record takes with `xcrun simctl io booted recordVideo takes/01.mov` on the Simulator, or the screen recorder on a real phone.

---

### compose.py

Cuts your takes, in the order your edit list gives, into a preview. Then checks the file.

```
python3 -I store/video/compose.py release/edit.json --check-only          # check the edit list
python3 -I store/video/compose.py release/edit.json out/preview.mp4 --sheet out/preview-stills.jpg
python3 -I store/video/compose.py --verify out/preview.mp4 --target app-preview-iphone
```

The edit list names each take with an in and out time, plus optional overlays (full-frame PNGs you made, shown between two times) and an optional soundtrack. Start from [`examples/edit.example.json`](examples/edit.example.json): it's an example to replace, so delete its `"_EXAMPLE"` line once it's yours. `--sheet` needs Pillow.

It refuses before writing anything if a take is missing, a time falls outside its take, the cut isn't 15 to 30 seconds, or filling the frame would crop more than 2% of a take (re-record at the right shape instead). With no soundtrack it adds a silent stereo track. That's a precaution, not a confirmed Apple rule: Apple's spec lists a stereo AAC track, and a silent one keeps the file inside it. Example output:

```
edit list OK: 3 clips, 19.20 s, iPhone 6.9", 6.7" and 6.5" previews
preview.mp4: 886x1920 h264 High yuv420p 30 fps 19.20 s 6.6 MB audio=aac 256256
OK: matches the App Store preview spec. Watch the whole file before uploading it.
```

Upload with [`../api/asc_previews.py`](../api/README.md#asc_previewspy).

### audio_tools.py

Measures and masters a soundtrack you supply. Writes files only; plays nothing.

```
python3 -I store/video/audio_tools.py measure music/track.wav
python3 -I store/video/audio_tools.py master music/track.wav out/track-master.wav --duration 19.2
```

`master` applies gentle compression and a limiter, sets loudness (default −16 LUFS), trims to the cut and fades. Listen before you use it.

### check_header.py

Checks an App Store product page header or search-results video: size, frame rate, 5 to 30 seconds (15+ is safer), under 500 MB, 8-bit, and whether the loop point jumps.

```
python3 -I store/video/check_header.py header out/header.mp4 --sheet out/header-frames.png
python3 -I store/video/check_header.py search out/search.mp4
```

Needs Pillow too. Exits 1 on any failure.
