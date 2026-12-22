"""Shared helpers for the store/api command-line tools.

App Store Connect: find a version, its localizations, the editable app info, and
upload an asset (screenshot) by the reserve -> upload chunks -> commit-with-md5 flow.

Google Play: `PlayEdit`, a context manager around one edit. It always deletes the
edit unless `commit()` succeeded, and `commit()` refuses unless the caller says
Play Console was checked and nothing is in review. `play_release_name` names a
release "<versionCode> (<versionName>)" from the bundle's own manifest.
"""
import hashlib
import os
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import asc  # noqa: E402
import play  # noqa: E402

PLATFORMS = ("IOS", "MAC_OS", "TV_OS", "VISION_OS")
# App Store states in which a version's metadata can still be edited.
# (A version waiting for or in review is locked; remove it from review in App Store Connect first.)
EDITABLE = {"PREPARE_FOR_SUBMISSION", "DEVELOPER_REJECTED", "REJECTED", "METADATA_REJECTED", "INVALID_BINARY"}
# States that mean a version has been on sale, now or in the past.
RELEASED = {"READY_FOR_SALE", "REPLACED_WITH_NEW_VERSION", "REMOVED_FROM_SALE", "DEVELOPER_REMOVED_FROM_SALE"}
OPEN_SUBMISSION = {"READY_FOR_REVIEW", "WAITING_FOR_REVIEW", "IN_REVIEW", "UNRESOLVED_ISSUES"}


# ---------------------------------------------------------------- App Store Connect

def versions(app, platform="IOS"):
    return asc.get_all(f"/v1/apps/{app}/appStoreVersions?limit=200&filter[platform]={platform}")


def find_version(app, version, platform="IOS"):
    for v in versions(app, platform):
        if v["attributes"]["versionString"] == version:
            return v
    sys.exit(f"no {platform} version {version} on app {app}")


def version_locs(version_id):
    return {l["attributes"]["locale"]: l for l in
            asc.get_all(f"/v1/appStoreVersions/{version_id}/appStoreVersionLocalizations?limit=200")}


def app_infos(app):
    return asc.get_all(f"/v1/apps/{app}/appInfos")


def editable_app_info(app):
    """The app info that is not live (the one a new version's name/subtitle go on)."""
    infos = [i for i in app_infos(app)
             if (i["attributes"].get("appStoreState") or i["attributes"].get("state")) != "READY_FOR_SALE"]
    if len(infos) != 1:
        sys.exit(f"expected one editable app info, found {len(infos)}: create the new version first")
    return infos[0]


def info_locs(app_info_id):
    return {l["attributes"]["locale"]: l for l in
            asc.get_all(f"/v1/appInfos/{app_info_id}/appInfoLocalizations?limit=200")}


def open_submissions(app, platform=None):
    subs = asc.get_all(f"/v1/reviewSubmissions?filter[app]={app}&limit=200")
    return [s for s in subs if s["attributes"]["state"] in OPEN_SUBMISSION
            and (platform is None or s["attributes"]["platform"] == platform)]


def upload_asset(create_type, parent_rel, parent_type, parent_id, path, file_name=None):
    """Reserve, upload and commit one asset (e.g. appScreenshots in an appScreenshotSet).
    Returns the new asset's id."""
    data = Path(path).read_bytes()
    res = asc.call("POST", f"/v1/{create_type}", {"data": {"type": create_type,
        "attributes": {"fileName": file_name or Path(path).name, "fileSize": len(data)},
        "relationships": {parent_rel: {"data": {"type": parent_type, "id": parent_id}}}}})["data"]
    for op in res["attributes"]["uploadOperations"]:
        req = urllib.request.Request(op["url"], data=data[op["offset"]:op["offset"] + op["length"]],
                                     method=op["method"],
                                     headers={h["name"]: h["value"] for h in op["requestHeaders"]})
        urllib.request.urlopen(req).read()
    asc.call("PATCH", f"/v1/{create_type}/{res['id']}", {"data": {"type": create_type, "id": res["id"],
             "attributes": {"uploaded": True, "sourceFileChecksum": hashlib.md5(data).hexdigest()}}})
    return res["id"]


# ---------------------------------------------------------------- Google Play

# Screenshot sets hold 2-8 images; the other listing images are one file of a fixed size.
PLAY_SHOT_TYPES = {"phoneScreenshots", "sevenInchScreenshots", "tenInchScreenshots"}
PLAY_SINGLE = {"icon": (512, 512), "featureGraphic": (1024, 500)}
ANDROID_NS = "http://schemas.android.com/apk/res/android"


def _proto_fields(buf):
    """Yield (field number, wire type, value) for each field of one protobuf message."""
    i = 0

    def varint():
        nonlocal i
        out = shift = 0
        while True:
            if i >= len(buf) or shift > 63:
                raise ValueError("bad varint")
            byte = buf[i]
            i += 1
            out |= (byte & 0x7F) << shift
            if byte < 0x80:
                return out
            shift += 7

    while i < len(buf):
        key = varint()
        field, wire = key >> 3, key & 7
        if wire == 0:
            value = varint()
        elif wire in (1, 2, 5):
            size = varint() if wire == 2 else {1: 8, 5: 4}[wire]
            value, i = buf[i:i + size], i + size
            if i > len(buf):
                raise ValueError("truncated field")
        else:
            raise ValueError(f"unsupported wire type {wire}")
        yield field, wire, value


def aab_version(aab):
    """(versionCode, versionName) as strings from an .aab's base/manifest/AndroidManifest.xml.

    In a bundle the manifest is aapt2's protobuf XmlNode: field 1 is the root element, whose
    field 3 is its name and field 4 its attributes; an attribute's fields 1, 2 and 3 are its
    namespace, name and literal value. Raises ValueError if either value is missing or not a
    literal (a versionName that points at a string resource can't be read this way).
    """
    try:
        with zipfile.ZipFile(aab) as z:
            node = z.read("base/manifest/AndroidManifest.xml")
    except (OSError, KeyError, zipfile.BadZipFile) as e:
        raise ValueError(f"can't read the base manifest in {aab}: {e}") from e
    root = next((v for f, w, v in _proto_fields(node) if f == 1 and w == 2), b"")
    tag, attrs = None, {}
    for f, w, v in _proto_fields(root):
        if f == 3 and w == 2:
            tag = v.decode()
        elif f == 4 and w == 2:
            attr = {af: av for af, aw, av in _proto_fields(v) if aw == 2 and af in (1, 2, 3)}
            if attr.get(1) == ANDROID_NS.encode():
                attrs[attr.get(2, b"").decode()] = attr.get(3, b"").decode()
    if tag != "manifest":
        raise ValueError(f"{aab}: base manifest root is {tag!r}, not 'manifest'")
    code, name = attrs.get("versionCode", ""), attrs.get("versionName", "")
    if not code.isdigit() or not name or name.startswith("@"):
        raise ValueError(f"{aab}: no literal versionCode/versionName in the manifest "
                         f"(read {code!r} and {name!r})")
    return code, name


def play_release_name(aab, name=None):
    """Return (release name, the manifest's versionCode or None) for a bundle about to be uploaded.

    The name is "<versionCode> (<versionName>)", e.g. "46 (1.0.6)", read from the bundle itself.
    `name` (a tool's --name) overrides it. Exits if the bundle can't be read and there's no `name`.
    Check the returned versionCode against the one Play reports for the upload.
    """
    try:
        code, version_name = aab_version(aab)
    except ValueError as e:
        if name:
            return name, None
        sys.exit(f"{e}\npass --name \"<versionCode> (<versionName>)\" to name the release yourself")
    return name or f"{code} ({version_name})", code


def add_play_write_flags(parser, not_sent=True):
    """not_sent=False leaves out --not-sent-for-review, for writes that aren't part of an edit."""
    parser.add_argument("--commit", action="store_true",
                        help="actually commit the edit (default: dry run, the edit is discarded)")
    parser.add_argument("--nothing-in-review", action="store_true",
                        help="you opened Play Console > Publishing overview and Submission activity "
                             "for this app just now and nothing is In review. Required with --commit"
                             + (", unless --not-sent-for-review." if not_sent else "."))
    if not not_sent:
        return
    parser.add_argument("--not-sent-for-review", action="store_true",
                        help="with --commit: save the changes to Play Console without sending them for "
                             "review (changesNotSentForReview=true, no validate). They wait in Publishing "
                             "overview until someone presses 'Send changes for review' there. Allowed while "
                             "something is in review; ERROR_IF_IN_REVIEW is still passed, but check Publishing "
                             "overview afterwards that the earlier review is still in review. Play refuses it "
                             "(400) for an app that sends changes for review automatically.")


class PlayEdit:
    """with PlayEdit(pkg) as e: e.get("listings"); e.call("PATCH", "listings/en-US", {...}); e.commit(args)"""

    def __init__(self, package):
        self.pkg = package
        self.base = f"{play.API}/{package}"
        self.upload = f"{play.UPLOAD}/{package}"
        self.committed = False

    def __enter__(self):
        self.id = play.call("POST", f"{self.base}/edits")["id"]
        return self

    def url(self, rel):
        return f"{self.base}/edits/{self.id}/{rel}"

    def get(self, rel):
        return play.call("GET", self.url(rel))

    def call(self, method, rel, body=None):
        return play.call(method, self.url(rel), body)

    def upload_file(self, rel, path, ctype):
        return play.call("POST", f"{self.upload}/edits/{self.id}/{rel}?uploadType=media",
                         raw=Path(path).read_bytes(), ctype=ctype)

    def commit(self, args, validate=True):
        """Commit only with --commit and --nothing-in-review; otherwise say so (the edit is discarded)."""
        if not getattr(args, "commit", False):
            print("dry run: edit discarded (pass --commit --nothing-in-review to send)")
            return False
        not_sent = getattr(args, "not_sent_for_review", False)
        if not not_sent and not getattr(args, "nothing_in_review", False):
            sys.exit("refusing to commit: check Play Console > Publishing overview first, then pass "
                     "--nothing-in-review. A commit can cancel a submission that is in review. "
                     "(Or pass --not-sent-for-review to save without sending.)")
        query = "changesInReviewBehavior=ERROR_IF_IN_REVIEW"
        if not_sent:
            # Play can't validate an edit that won't be sent; the Console checks it when it's sent.
            query += "&changesNotSentForReview=true"
        elif validate:
            play.call("POST", f"{self.base}/edits/{self.id}:validate")
        try:
            r = play.call("POST", f"{self.base}/edits/{self.id}:commit?{query}")
        except urllib.error.HTTPError as err:
            if not_sent and err.code == 400:
                sys.exit("Play refused --not-sent-for-review: it only accepts that when the app isn't "
                         "auto-sending changes (Play says 'Changes are sent for review "
                         "automatically'). Nothing was saved. Make the change in Play Console instead, or "
                         "commit normally once nothing is in review.")
            raise
        self.committed = True
        print("committed edit", r.get("id"))
        if not_sent:
            print("  saved, NOT sent for review: press 'Send changes for review' in Play Console > "
                  "Publishing overview. Check there that anything already in review still is.")
        return True

    def __exit__(self, *exc):
        if not self.committed:
            try:
                play.call("DELETE", f"{self.base}/edits/{self.id}")
            except Exception as e:  # an edit left open expires on its own
                print("could not delete edit:", e, file=sys.stderr)
        return False


def env_check(*names):
    missing = [n for n in names if n not in os.environ]
    if missing:
        sys.exit("set " + ", ".join(missing))
