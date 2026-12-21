"""Tests for storeutil's Play release naming: "<versionCode> (<versionName>)" read from an .aab.

    python3 -I -m unittest discover -s store/tests

The bundles are built here: a zip holding base/manifest/AndroidManifest.xml encoded the way
aapt2 does it (a protobuf XmlNode), with only the fields the reader looks at plus some it skips.
"""
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "api"))
import storeutil as su  # noqa: E402


def varint(n):
    out = b""
    while True:
        byte, n = n & 0x7F, n >> 7
        out += bytes([byte | (0x80 if n else 0)])
        if not n:
            return out


def field(num, value):
    if isinstance(value, int):
        return varint(num << 3) + varint(value)
    value = value.encode() if isinstance(value, str) else value
    return varint(num << 3 | 2) + varint(len(value)) + value


def attr(name, value, ns=su.ANDROID_NS):
    # namespace, name, value, source position (skipped), resource id (skipped)
    return field(4, field(1, ns) + field(2, name) + field(3, value) + field(4, field(1, 7)) + field(5, 0x0101021B))


def manifest(*attrs, tag="manifest"):
    element = field(1, field(1, "android") + field(2, su.ANDROID_NS)) + field(3, tag) + b"".join(attrs)
    element += field(5, field(1, field(3, "application")))  # a child element
    return field(1, element) + field(3, field(1, 1))


class ReleaseName(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def aab(self, manifest_bytes, member="base/manifest/AndroidManifest.xml"):
        path = Path(self.tmp.name) / f"app{len(list(Path(self.tmp.name).iterdir()))}.aab"
        with zipfile.ZipFile(path, "w") as z:
            z.writestr(member, manifest_bytes)
        return path

    def test_reads_code_and_name(self):
        aab = self.aab(manifest(attr("versionCode", "46"), attr("versionName", "1.0.6"),
                                attr("package", "com.example", ns="")))
        self.assertEqual(su.aab_version(aab), ("46", "1.0.6"))
        self.assertEqual(su.play_release_name(aab), ("46 (1.0.6)", "46"))

    def test_name_overrides(self):
        aab = self.aab(manifest(attr("versionCode", "46"), attr("versionName", "1.0.6")))
        self.assertEqual(su.play_release_name(aab, "custom"), ("custom", "46"))

    def test_resource_version_name_needs_name(self):
        aab = self.aab(manifest(attr("versionCode", "46"), attr("versionName", "@string/ver")))
        with self.assertRaises(ValueError):
            su.aab_version(aab)
        with self.assertRaises(SystemExit):
            su.play_release_name(aab)
        self.assertEqual(su.play_release_name(aab, "46 (1.0.6)"), ("46 (1.0.6)", None))

    def test_unreadable_bundles_raise(self):
        bad = {"no versionName": manifest(attr("versionCode", "46")),
               "no versionCode": manifest(attr("versionName", "1.0.6")),
               "wrong root": manifest(attr("versionCode", "46"), attr("versionName", "1.0.6"), tag="x"),
               "truncated": b"\x0a\xff"}
        for why, data in bad.items():
            with self.subTest(why), self.assertRaises(ValueError):
                su.aab_version(self.aab(data))
        with self.assertRaises(ValueError):  # no manifest in the zip
            su.aab_version(self.aab(b"", member="other.xml"))
        not_zip = Path(self.tmp.name) / "not.aab"
        not_zip.write_bytes(b"nope")
        with self.assertRaises(ValueError):
            su.aab_version(not_zip)
        with self.assertRaises(ValueError):
            su.aab_version(Path(self.tmp.name) / "missing.aab")


if __name__ == "__main__":
    unittest.main()
