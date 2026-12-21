"""Tests for caption_frames.py's checks (contrast, captions, fit). Needs Pillow; skipped without it.

    python3 -I -m unittest discover -s store/tests
"""
import sys
import unittest
from pathlib import Path

try:
    import PIL  # noqa: F401
except ImportError:
    PIL = None

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "screenshots"))
if PIL:
    import caption_frames as cf  # noqa: E402

# Any TrueType font already on the machine will do for measuring; none is shipped with the kit.
FONTS = [Path(p) for p in ("/System/Library/Fonts/Supplemental/Arial.ttf",
                           "/Library/Fonts/Arial.ttf",
                           "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                           "C:/Windows/Fonts/arial.ttf")]
FONT = next((f for f in FONTS if f.exists()), None)


def spec(**over):
    s = {"font": str(FONT or "missing.ttf"), "languages": ["en"],
         "captions": {"en": ["Plan the week", "Notes that stay put"]},
         "colors": {"background": "#FFFFFF", "caption": "#111111"},
         "sets": {"phone": {"store": "play", "src": "p", "size": [1080, 1920], "caption_box": [60, 60, 960, 300],
                            "font_size": 90, "min_font_size": 50, "screen": [190, 420, 700]}}}
    s.update(over)
    return s


@unittest.skipUnless(PIL, "Pillow not installed")
class Contrast(unittest.TestCase):
    def test_known_ratios(self):
        self.assertAlmostEqual(cf.contrast("#000000", "#FFFFFF"), 21, places=3)
        self.assertAlmostEqual(cf.contrast("#777777", "#FFFFFF"), 4.48, places=2)
        self.assertEqual(cf.contrast("#123456", "#123456"), 1)

    def test_low_contrast_refused(self):
        s = spec(colors={"background": "#FFFFFF", "caption": "#AAAAAA"})
        self.assertTrue(any("contrast" in p for p in cf.check_spec(s, Path("."))))

    def test_floor_cannot_go_under_large_text(self):
        s = spec(min_contrast=2)
        self.assertTrue(any("min_contrast" in p for p in cf.check_spec(s, Path("."))))


@unittest.skipUnless(PIL, "Pillow not installed")
class Captions(unittest.TestCase):
    def test_empty_and_placeholder_captions_refused(self):
        s = spec(captions={"en": ["", "REPLACE: yours"]})
        probs = " ".join(cf.check_spec(s, Path(".")))
        self.assertIn("empty", probs)
        self.assertIn("placeholder", probs)

    def test_example_marker_refused(self):
        self.assertTrue(any("example spec" in p for p in cf.check_spec(spec(_EXAMPLE="x"), Path("."))))

    def test_banned_words(self):
        s = spec(captions={"en": ["The best planner", "Only $4.99", "Fine words"]}, banned=["planner pro"])
        self.assertEqual(len(cf.check_captions(s)), 2)
        s = spec(captions={"en": ["Planner Pro for you"]}, banned=["planner pro"])
        self.assertEqual(len(cf.check_captions(s)), 1)

    def test_other_platforms_per_store(self):
        sets = {"ios-iphone-69": {}, "play-phone": {}}
        s = spec(captions={"en": ["Made for iPhone", "Works on Android", "Fine words"]}, sets=sets)
        probs = cf.check_captions(s)
        self.assertEqual(len(probs), 2)
        self.assertTrue(any(p.startswith("ios-iphone-69 en 02") and "Android" in p for p in probs))
        self.assertTrue(any(p.startswith("play-phone en 01") and "iPhone" in p for p in probs))

    def test_set_needs_a_store(self):
        s = spec(sets={"phone": {}}, captions={"en": ["Fine words"]})
        self.assertTrue(any('"store"' in p for p in cf.check_captions(s)))
        s = spec(sets={"phone": {"store": "play"}}, captions={"en": ["Fine words"]})
        self.assertEqual(cf.check_captions(s), [])

    def test_missing_keys(self):
        probs = cf.check_spec({"font": "x"}, Path("."))
        self.assertIn('the spec has no "colors"', probs)


@unittest.skipUnless(PIL and FONT, "Pillow or a system font not available")
class Fit(unittest.TestCase):
    def test_fits_and_clips(self):
        size, lines = cf.fit("Plan the week", str(FONT), 960, 300, 90, 50, 1.15)
        self.assertEqual(size, 90)
        self.assertEqual(lines, ["Plan the week"])
        self.assertEqual(cf.fit("word " * 60, str(FONT), 300, 100, 60, 40, 1.15), (None, None))

    def test_your_line_breaks_are_kept(self):
        _, lines = cf.fit("Plan\nthe week", str(FONT), 960, 300, 90, 50, 1.15)
        self.assertEqual(lines, ["Plan", "the week"])

    def test_layout_bleed_and_overflow(self):
        s = spec()
        cf.check_spec(s, Path("."))
        cfg = s["sets"]["phone"]
        probs, _ = cf.check_layout(s, "phone", cfg, "en", 1, "Plan the week", (1080, 2400))
        self.assertTrue(any("past the frame edge" in p for p in probs))
        probs, _ = cf.check_layout(s, "phone", {**cfg, "allow_bleed": True}, "en", 1, "Plan the week",
                                   (1080, 2400))
        self.assertEqual(probs, [])
        probs, _ = cf.check_layout(s, "phone", cfg, "en", 1, "word " * 80, None)
        self.assertTrue(any("doesn't fit" in p for p in probs))


if __name__ == "__main__":
    unittest.main()
