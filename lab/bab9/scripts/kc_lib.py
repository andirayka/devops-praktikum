"""Pembantu Admin API dan alur PKCE manual untuk latihan mandiri. Token tidak pernah dicetak."""
import base64, hashlib, json, os, secrets, sys, urllib.parse
sys.path.insert(0, os.path.dirname(__file__))
from oidc_client import Browser, load_env, html, re

KC = "http://keycloak.localhost:8080"
REALM = f"{KC}/realms/devsecops-lab"
ENV = load_env()


def b64url(b): return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def jwt_payload(tok):
    p = tok.split(".")[1]; return json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)))


def admin_token():
    st, text, _, _ = Browser().request(f"{KC}/realms/master/protocol/openid-connect/token", follow=False,
        data={"grant_type": "password", "client_id": "admin-cli", "username": ENV["KC_BOOTSTRAP_ADMIN_USERNAME"], "password": ENV["KC_BOOTSTRAP_ADMIN_PASSWORD"]})
    return json.loads(text)["access_token"]


def api(method, path, body=None, token=None):
    import http.client
    h = {"Host": "keycloak.localhost:8080", "Authorization": f"Bearer {token or admin_token()}"}
    if body is not None: h["Content-Type"] = "application/json"
    c = http.client.HTTPConnection("127.0.0.1", 8080, timeout=20)
    c.request(method, f"/admin/realms/devsecops-lab{path}", json.dumps(body) if body is not None else None, h)
    r = c.getresponse(); t = r.read().decode()
    return r.status, (json.loads(t) if t.strip().startswith(("{", "[")) else t), r.headers.get("Location")


def pkce_code(user=None, password=None, client_id=None, redirect="http://localhost:15000/callback", browser=None, state=None):
    """Mulai Authorization Code + PKCE; kembalikan (code, verifier, browser). Tanpa password bila sesi SSO aktif."""
    b = browser or Browser(); client_id = client_id or ENV["FLASK_CLIENT_ID"]
    ver = b64url(secrets.token_bytes(40)); chal = b64url(hashlib.sha256(ver.encode()).digest())
    q = urllib.parse.urlencode({"client_id": client_id, "response_type": "code", "scope": "openid profile email roles", "redirect_uri": redirect,
        "state": state or "s1", "nonce": "n1", "code_challenge": chal, "code_challenge_method": "S256"})
    st, page, loc, _ = b.request(f"{REALM}/protocol/openid-connect/auth?{q}", follow=False)
    if st == 302: return urllib.parse.parse_qs(urllib.parse.urlsplit(loc).query), ver, b
    m = re.search(r'action="([^"]+)"', page)
    if not m: return {"http": st}, ver, b
    st, page, loc, _ = b.request(html.unescape(m.group(1)), data={"username": user, "password": password}, follow=False)
    return (urllib.parse.parse_qs(urllib.parse.urlsplit(loc).query) if loc else {"http": st}), ver, b


def exchange(code, ver, client_id=None, secret=None, redirect="http://localhost:15000/callback"):
    cid = client_id or ENV["FLASK_CLIENT_ID"]; sec = secret or ENV["FLASK_CLIENT_SECRET"]
    st, text, _, _ = Browser().request(f"{REALM}/protocol/openid-connect/token", follow=False,
        data={"grant_type": "authorization_code", "code": code, "redirect_uri": redirect, "code_verifier": ver},
        headers={"Authorization": "Basic " + base64.b64encode(f"{cid}:{sec}".encode()).decode()})
    return st, json.loads(text)
