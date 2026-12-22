"""Tests for the Play write flags and play_shots.py's file checks. No keys, no network.

    python3 -I -m unittest discover -s store/tests
"""
import argparse
import contextlib
import io
import runpy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

API = Path(__file__).resolve().parent.parent / "api"
sys.path.insert(0, str(API))
import play  # noqa: E402
import storeutil as su  # noqa: E402


def run(tool, *args):
    """Run a tool against a stand-in Play API; returns (exit code, stderr, API calls)."""
    calls = []

    def call(method, url, body=None, raw=None, ctype=None):
        calls.append((method, url))
        if url.endswith("/edits"):
            return {"id": "E"}
        if url.endswith("/listings"):
            return {"listings": [{"language": "en-US"}]}
        return {}

    code, err = 0, io.StringIO()
    with mock.patch.object(play, "call", call), mock.patch.object(sys, "argv", [tool, *args]), \
            contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
        try:
            runpy.run_path(str(API / tool), run_name="__main__")
        except SystemExit as e:
            code = e.code
    return code, err.getvalue(), calls


class WriteFlags(unittest.TestCase):
    def test_iap_has_no_not_sent_for_review(self):
        for cmd in ("set-names", "set-price"):
            code, err, calls = run("iap.py", cmd, "spec.json", "--commit", "--nothing-in-review",
                                   "--not-sent-for-review")
            self.assertEqual((code, calls), (2, []))
            self.assertIn("unrecognized arguments: --not-sent-for-review", err)

    def test_edit_tools_keep_it(self):
        p = argparse.ArgumentParser()
        su.add_play_write_flags(p)
        self.assertTrue(p.parse_args(["--commit", "--not-sent-for-review"]).not_sent_for_review)


class ShotCount(unittest.TestCase):
    def shots(self, count, *args):
        with tempfile.TemporaryDirectory() as d:
            for i in range(count):
                (Path(d) / f"{i:02}.png").write_bytes(b"png")
            (Path(d) / "contact-sheet.png").write_bytes(b"png")
            code, _, calls = run("play_shots.py", "com.example.app", "--lang", f"en-US={d}", *args)
        return code, calls

    def test_screenshots_need_two_to_eight(self):
        for count in (0, 1, 9):
            code, calls = self.shots(count)
            self.assertIn(f"found {count}", code)
            self.assertEqual(calls, [])  # refused before anything opens an edit
        for count in (2, 8):
            code, calls = self.shots(count)
            self.assertEqual(code, 0)
            self.assertEqual(sum("uploadType=media" in u for _, u in calls), count)  # not the contact sheet
            self.assertFalse(any(":commit" in u for _, u in calls))

    def test_single_images_need_exactly_one(self):
        self.assertEqual(self.shots(1, "--type", "icon")[0], 0)
        self.assertIn("found 2", self.shots(2, "--type", "featureGraphic")[0])


if __name__ == "__main__":
    unittest.main()
