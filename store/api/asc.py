"""Minimal App Store Connect API client: ES256 JWT via openssl, stdlib HTTP."""
import base64, json, os, subprocess, sys, time, urllib.request, urllib.error

# Keys come from the environment, read on first use (so --help works without them):
#   ASC_KEY_ID, ASC_ISSUER_ID, and the .p8 at ~/.appstoreconnect/private_keys/AuthKey_<ASC_KEY_ID>.p8
#   (or wherever ASC_KEY_PATH points)
# Never print, copy or commit the .p8.
def _creds():
    try:
        kid, iss = os.environ["ASC_KEY_ID"], os.environ["ASC_ISSUER_ID"]
    except KeyError as e:
        sys.exit(f"set {e.args[0]} (see store/README.md, Keys)")
    key = os.path.expanduser(os.environ.get("ASC_KEY_PATH")
                             or f"~/.appstoreconnect/private_keys/AuthKey_{kid}.p8")
    if not os.path.exists(key):
        sys.exit(f"no private key for {kid}: put AuthKey_{kid}.p8 in ~/.appstoreconnect/private_keys "
                 "or set ASC_KEY_PATH")
    return kid, iss, key

API = "https://api.appstoreconnect.apple.com"

def b64(b): return base64.urlsafe_b64encode(b).rstrip(b"=").decode()

def der_to_raw(der):
    # SEQUENCE { INTEGER r, INTEGER s } -> r||s, 32 bytes each
    i = 2 if der[1] < 0x80 else 2 + (der[1] & 0x7F)
    out = b""
    for _ in range(2):
        assert der[i] == 0x02
        n = der[i + 1]; v = der[i + 2:i + 2 + n]; i += 2 + n
        out += v.lstrip(b"\0").rjust(32, b"\0")
    return out

def token():
    KEY_ID, ISSUER, KEY = _creds()
    now = int(time.time())
    head = b64(json.dumps({"alg": "ES256", "kid": KEY_ID, "typ": "JWT"}).encode())
    body = b64(json.dumps({"iss": ISSUER, "iat": now, "exp": now + 1000,
                           "aud": "appstoreconnect-v1"}).encode())
    msg = f"{head}.{body}".encode()
    der = subprocess.run(["openssl", "dgst", "-sha256", "-sign", KEY], input=msg,
                         capture_output=True, check=True).stdout
    return f"{head}.{body}.{b64(der_to_raw(der))}"

def call(method, path, body=None, _tries=3):
    req = urllib.request.Request(API + path, method=method,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + token(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            data = r.read()
            return json.loads(data) if data else {}
    except urllib.error.HTTPError as e:
        # An occasional 401 with a freshly signed token: sign again and retry.
        if e.code == 401 and _tries > 1:
            time.sleep(2)
            return call(method, path, body, _tries - 1)
        print(method, path, e.code, e.read().decode()[:1500], file=sys.stderr)
        raise


def get_all(path):
    """GET every page of a list endpoint (follows links.next)."""
    out, url = [], path
    while url:
        r = call("GET", url)
        out += r.get("data", [])
        nxt = (r.get("links") or {}).get("next")
        url = nxt[len(API):] if nxt else None
    return out
