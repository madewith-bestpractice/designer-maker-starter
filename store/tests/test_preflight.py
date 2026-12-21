"""Tests for preflight.py's listing checks. Made-up text only; no network, no keys.

    python3 -I -m unittest discover -s store/tests
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import preflight as pf  # noqa: E402


def joined(lines):
    return "\n".join(lines)


class Apple(unittest.TestCase):
    def test_clean_draft_passes(self):
        errs, warns = pf.check_apple({"en-US": {
            "name": "Sketch Week", "subtitle": "Daily drawing prompts",
            "keywords": "doodle,journal,ink,habit", "supportUrl": "https://example.com/help",
            "privacyPolicyUrl": "https://example.com/privacy"}}, [], [])
        self.assertEqual(errs, [])
        self.assertEqual(warns, [])

    def test_limits_and_unknown_fields(self):
        errs, _ = pf.check_apple({"en-US": {"name": "x" * 31, "buttonShape": "round"}}, [], [])
        self.assertIn("31 characters, limit 30", joined(errs))
        self.assertIn("en-US.buttonShape", joined(errs))

    def test_keyword_rules(self):
        errs, warns = pf.check_apple({"en-US": {"name": "Sketch Week", "subtitle": "Daily prompts",
                                                "keywords": "sketch, ink,ink,app"}}, [], [])
        self.assertIn("no spaces around commas", joined(errs))
        self.assertIn("['ink'] appear more than once", joined(warns))
        self.assertIn("'sketch'", joined(warns))
        self.assertIn("'app' adds nothing", joined(warns))

    def test_claims_prices_and_lists(self):
        errs, warns = pf.check_apple({"en-US": {"subtitle": "The #1 free sketchbook",
                                                "keywords": "ink,$1.99", "description": "Unlike Acme Draw"}},
                                     ["sketchbook"], ["Acme Draw"])
        text = joined(errs)
        self.assertIn("ranking", text)
        self.assertIn("price", text)
        self.assertIn("banned list", text)
        self.assertIn("another company's", text)
        self.assertIn("'free'", joined(warns))

    def test_https_and_missing_urls(self):
        errs, warns = pf.check_apple({"en-US": {"supportUrl": "http://example.com"}}, [], [])
        self.assertIn("https", joined(errs))
        self.assertIn("no privacyPolicyUrl", joined(warns))


class Play(unittest.TestCase):
    def test_play_rules(self):
        errs, warns = pf.check_play({"en-US": {"title": "SKETCH WEEK FREE", "shortDescription": "Top 10 app",
                                               "fullDescription": "Now 50% off"}}, [], [])
        self.assertIn("ranking", joined(errs))
        self.assertIn("price", joined(errs))
        self.assertIn("ALL CAPS", joined(warns))
        self.assertIn("'free'", joined(warns))

    def test_play_limit(self):
        errs, _ = pf.check_play({"en-US": {"shortDescription": "y" * 81}}, [], [])
        self.assertIn("81 characters, limit 80", joined(errs))


if __name__ == "__main__":
    unittest.main()
