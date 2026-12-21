"""Minimal Google Play Developer API client: RS256 JWT via openssl, stdlib HTTP."""
import base64, json, os, subprocess, sys, tempfile, time, urllib.parse, urllib.request, urllib.error

# PLAY_KEY = path to the service account JSON, read on first use. Never print, copy or commit it.
API = "https://androidpublisher.googleapis.com/androidpublisher/v3/applications"
UPLOAD = "https://androidpublisher.googleapis.com/upload/androidpublisher/v3/applications"
PUBLISHER = "https://www.googleapis.com/auth/androidpublisher"
STORAGE_RO = "https://www.googleapis.com/auth/devstorage.read_only"  # the gs://pubsite_prod_* reports bucket
_tokens = {}  # scope -> (access_token, expiry)

def b64(b): return base64.urlsafe_b64encode(b).rstrip(b"=").decode()

def token(scope=PUBLISHER):
    cached = _tokens.get(scope)
    if cached and cached[1] > time.time() + 60:
        return cached[0]
    if "PLAY_KEY" not in os.environ:
        sys.exit("set PLAY_KEY to the service account JSON path (see store/README.md, Keys)")
    key = json.load(open(os.environ["PLAY_KEY"]))
    now = int(time.time())
    head = b64(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
    body = b64(json.dumps({"iss": key["client_email"], "scope": scope,
                           "aud": "https://oauth2.googleapis.com/token", "iat": now, "exp": now + 3000}).encode())
    with tempfile.NamedTemporaryFile("w", delete=False) as f:
        f.write(key["private_key"]); pem = f.name
    try:
        sig = subprocess.run(["openssl", "dgst", "-sha256", "-sign", pem], input=f"{head}.{body}".encode(),
                             capture_output=True, check=True).stdout
    finally:
        os.unlink(pem)
    data = urllib.parse.urlencode({"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                                   "assertion": f"{head}.{body}.{b64(sig)}"}).encode()
    r = json.loads(urllib.request.urlopen("https://oauth2.googleapis.com/token", data).read())
    _tokens[scope] = (r["access_token"], now + r.get("expires_in", 3600))
    return _tokens[scope][0]

def call(method, url, body=None, raw=None, ctype="application/json"):
    data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Authorization": "Bearer " + token(), "Content-Type": ctype})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            out = r.read()
            return json.loads(out) if out else {}
    except urllib.error.HTTPError as e:
        print(method, url.split("applications/")[-1][:120], e.code, e.read().decode()[:800], file=sys.stderr)
        raise
