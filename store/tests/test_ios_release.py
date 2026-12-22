"""Tests for ios_release.py's check and submit steps, against a stand-in for the App Store API.

    python3 -I -m unittest discover -s store/tests
"""
import contextlib
import io
import runpy
import sys
import unittest
from pathlib import Path
from unittest import mock

API = Path(__file__).resolve().parent.parent / "api"
sys.path.insert(0, str(API))
import asc  # noqa: E402


def row(id_, **attributes):
    return {"id": id_, "attributes": attributes}


class Check(unittest.TestCase):
    def run_step(self, step, whats_new, others=(), submissions=()):
        """Run one step for iOS version 2.0; returns (output, exit code, writes)."""
        writes = []

        def call(method, path, body=None):
            if method != "GET":
                writes.append((method, path))
                return {"data": row("new")}
            path = path.split("?")[0]
            if path.endswith("/appStoreVersions"):
                return {"data": [row("v2", versionString="2.0", appStoreState="PREPARE_FOR_SUBMISSION",
                                     releaseType="MANUAL"),
                                 *(row(f"o{i}", versionString=f"1.{i}", appStoreState=s, releaseType="MANUAL")
                                   for i, s in enumerate(others))]}
            if path.endswith("/build"):
                return {"data": row("b", version="7")}
            if path.endswith("/appStoreVersionLocalizations"):
                return {"data": [row("l", locale="en-US", whatsNew=whats_new)]}
            if path.endswith("/reviewSubmissions"):
                return {"data": [row("s", platform=p, state=s) for p, s in submissions]}
            return {"data": []}

        out, code = io.StringIO(), 0
        argv = ["ios_release.py", "1", "2.0", step, "--send"]
        with mock.patch.object(asc, "call", call), mock.patch.object(sys, "argv", argv), \
                contextlib.redirect_stdout(out):
            try:
                runpy.run_path(str(API / "ios_release.py"), run_name="__main__")
            except SystemExit as e:
                code = e.code
        return out.getvalue(), code, writes

    def test_first_version_needs_no_whats_new(self):
        for others in ((), ("DEVELOPER_REJECTED",)):
            out, code, writes = self.run_step("submit", None, others)
            self.assertNotIn("What's New", out)
            self.assertEqual(code, 0)
            self.assertEqual(len(writes), 3)

    def test_update_needs_whats_new(self):
        for state in ("READY_FOR_SALE", "REPLACED_WITH_NEW_VERSION", "REMOVED_FROM_SALE",
                      "DEVELOPER_REMOVED_FROM_SALE"):
            out, code, writes = self.run_step("submit", None, (state,))
            self.assertIn("What's New is empty", out)
            self.assertEqual(code, "not submitting")
            self.assertEqual(writes, [])

    def test_update_with_whats_new_submits(self):
        _, code, writes = self.run_step("submit", "Fixes.", ("READY_FOR_SALE",))
        self.assertEqual((code, len(writes)), (0, 3))

    def test_open_submission_on_this_platform_stops_it(self):
        out, code, writes = self.run_step("submit", "Fixes.", ("READY_FOR_SALE",),
                                          [("IOS", "WAITING_FOR_REVIEW")])
        self.assertIn("IOS", out)
        self.assertEqual((code, writes), ("not submitting", []))

    def test_open_submission_on_another_platform_is_only_noted(self):
        out, code, writes = self.run_step("submit", "Fixes.", ("READY_FOR_SALE",),
                                          [("MAC_OS", "WAITING_FOR_REVIEW")])
        self.assertIn("another platform", out)
        self.assertEqual((code, len(writes)), (0, 3))

    def test_finished_submission_is_ignored(self):
        _, code, _ = self.run_step("check", "Fixes.", ("READY_FOR_SALE",), [("MAC_OS", "COMPLETE")])
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
