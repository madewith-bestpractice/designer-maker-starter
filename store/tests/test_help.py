"""Every tool answers --help, with or without Pillow installed.

    python3 -I -m unittest discover -s store/tests
"""
import subprocess
import sys
import unittest
from pathlib import Path

STORE = Path(__file__).resolve().parent.parent
TOOLS = sorted(p for p in STORE.rglob("*.py") if p.parent != Path(__file__).resolve().parent)
# Runs a tool with "import PIL" failing, as it does when Pillow isn't installed.
NO_PILLOW = ("import runpy, sys; sys.dont_write_bytecode = True; sys.modules['PIL'] = None; "
             "sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name='__main__')")


def run(tool, *args):
    return subprocess.run([sys.executable, "-I", "-c", NO_PILLOW, str(tool), *args],
                          capture_output=True, text=True)


class Help(unittest.TestCase):
    def test_help_without_pillow(self):
        for tool in TOOLS:
            with self.subTest(tool=tool.name):
                r = run(tool, "--help")
                self.assertEqual((r.returncode, r.stderr), (0, ""))

    def test_using_a_picture_tool_without_pillow_says_what_to_do(self):
        for tool, args in (("video/check_header.py", ["header", "x.mp4"]),
                           ("screenshots/contact_sheet.py", ["out.jpg", "x.png"]),
                           ("screenshots/caption_frames.py", ["spec.json", "captures", "out"]),
                           ("screenshots/check_shots.py", ["mac", "x"])):
            with self.subTest(tool=tool):
                r = run(STORE / tool, *args)
                self.assertEqual(r.returncode, 1)
                self.assertIn("needs Pillow", r.stderr)
                self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
