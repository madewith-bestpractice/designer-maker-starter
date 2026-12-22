"""Tests for check-secrets.sh, in a throwaway git repo. Needs git and bash.

    python3 -I -m unittest discover -s store/tests

Every fake secret is put together while the test runs, so none is written in this file.
"""
import os
import random
import shutil
import string
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent.parent / "check-secrets.sh"
RNG = random.Random(7)


def fake(n=24):
    """Random letters and digits, with both sure to be there."""
    return "a1" + "".join(RNG.choice(string.ascii_letters + string.digits) for _ in range(n - 2))


@unittest.skipUnless(shutil.which("git") and shutil.which("bash"), "needs git and bash")
class CheckSecrets(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name) / "repo"
        self.bin = Path(self.tmp.name) / "bin"
        self.repo.mkdir()
        self.bin.mkdir()
        shutil.copy(SCRIPT, self.repo / "check-secrets.sh")
        # Leave the machine's own scanners out of it; tests that want one add a stand-in.
        keep = [d for d in os.environ["PATH"].split(os.pathsep)
                if not any((Path(d) / t).exists() for t in ("gitleaks", "trufflehog"))]
        self.env = {**os.environ, "PATH": os.pathsep.join([str(self.bin), *keep])}
        self.git("init", "-q")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, env=self.env, check=True, capture_output=True)

    def scan(self, *args):
        r = subprocess.run(["bash", "check-secrets.sh", *args], cwd=self.repo, env=self.env,
                           capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def scan_lines(self, lines):
        """Scan one file holding these lines; returns (exit code, the line numbers called secret, output)."""
        (self.repo / "f.txt").write_text("\n".join(lines) + "\n")
        code, out = self.scan()
        hits = {int(ln.split(":")[1]) for ln in out.splitlines() if ln.startswith("secret")}
        return code, hits, out

    def test_finds_assignments_and_never_prints_them(self):
        v = [fake() for _ in range(9)]
        letters = "".join(RNG.choice(string.ascii_lowercase) for _ in range(24))
        lines = [f'{{"password": "{v[0]}"}}', f"'client_secret': '{v[1]}'", f'password = "{v[2]}"',
                 f"API_KEY={v[3]}", f"export STRIPE_SECRET_KEY={v[4]}", f"db_password: {v[5]}",
                 f"api_key = {v[6]}", f"SESSION_TOKEN={letters}", f'"api-key":"{v[7]}"',
                 f"AWS_SECRET_ACCESS_KEY={v[8]}"]
        code, hits, out = self.scan_lines(lines)
        self.assertEqual((code, hits), (1, set(range(1, len(lines) + 1))))
        for value in [*v, letters]:
            self.assertNotIn(value, out)

    def test_leaves_placeholders_and_lookups_alone(self):
        name = "TO" + "KEN"
        lines = [f"WRITE_{name}=your-long-random-text", f"{name}=YOUR_{name}_GOES_HERE", f'{name}="<paste it here>"',
                 f"{name}=${{MY_LONG_{name}_NAME}}", f'{name}="$MY_LONG_{name}_NAME"',
                 f"api{name}: ${{{{ secrets.CLOUDFLARE_API_{name} }}}}", f"{name}=process.env.MY_LONG_{name}_2",
                 f'{name} = os.environ["MY_LONG_{name}_2"]', f'token_env = "MY_LONG_{name}"',
                 f'"{name.lower()}": "MY_LONG_{name}_NAME"', f"{name}=xxxxxxxxxxxxxxxx", f"{name}=changeme-please-now",
                 "token = cachedAccessTokenValue", "token = sha256_of_the_token(value)", "token: AccessTokenType;"]
        code, hits, out = self.scan_lines(lines)
        self.assertEqual((code, hits), (0, set()), out)

    def test_placeholder_does_not_hide_a_secret_on_its_line(self):
        gh = "gh" + "p_" + fake(36)
        lines = [f"{gh} # see example.com", f"me@example.com {gh}", f"noreply@site.dev {gh}",
                 f"YOUR_{'TO' + 'KEN'}={fake()}", f'token = "<token>" or "{gh}"']
        code, hits, _ = self.scan_lines(lines)
        self.assertEqual((code, hits), (1, {1, 2, 3, 4, 5}))

    def test_example_addresses_are_not_reported_but_real_ones_are(self):
        real = "someone" + "@" + "studio.dev"
        _, _, out = self.scan_lines(["me@example.com", "a@mail.example.org", "noreply@studio.dev",
                                     f"me@example.com and {real}"])
        self.assertEqual([ln for ln in out.splitlines() if ln.startswith("check")], ["check   f.txt:4: email address"])

    def test_staged_scans_what_is_staged(self):
        f = self.repo / "caf\u00e9.txt"
        f.write_text(f"API_KEY={fake()}\n")
        self.git("add", f.name)
        f.write_text("clean\n")  # staged version still holds the secret
        code, out = self.scan("--staged")
        self.assertEqual(code, 1, out)
        self.git("add", f.name)
        f.write_text(f"API_KEY={fake()}\n")  # secret only in the working copy
        self.assertEqual(self.scan("--staged")[0], 0)
        self.assertEqual(self.scan()[0], 1)

    def scanner(self, name, body):
        p = self.bin / name
        p.write_text(f'#!/bin/sh\necho "$@" >> "{self.tmp.name}/calls"\n{body}\n')
        p.chmod(0o755)

    def calls(self):
        return (Path(self.tmp.name) / "calls").read_text().splitlines()

    def test_gitleaks_scans_staged_changes(self):
        self.scanner("gitleaks", '[ "$2" = --help ] && exit 0\nexit 1')
        self.assertEqual(self.scan("--staged")[0], 1)  # a finding fails the check
        self.assertEqual(self.calls()[-1], "git --staged --no-banner --redact .")
        self.scan()
        self.assertEqual(self.calls()[-1], "git --no-banner --redact .")

    def test_older_gitleaks(self):
        self.scanner("gitleaks", '[ "$1" = git ] && exit 1\nexit 0')
        self.assertEqual(self.scan("--staged")[0], 0)
        self.assertEqual(self.calls()[-1], "protect --staged --no-banner --redact")
        self.scan()
        self.assertEqual(self.calls()[-1], "detect --no-banner --redact")

    def test_trufflehog_scans_the_staged_copy(self):
        self.scanner("trufflehog", 'cat "$2/f.txt" >> "' + self.tmp.name + '/calls"')
        (self.repo / "f.txt").write_text("staged text\n")
        self.git("add", "f.txt")
        (self.repo / "f.txt").write_text("working text\n")
        self.assertEqual(self.scan("--staged")[0], 0)
        self.assertEqual(self.calls()[-1], "staged text")


if __name__ == "__main__":
    unittest.main()
