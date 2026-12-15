"""Latihan 2 (umur token) dan 4 (state acak)."""
import subprocess, sys, time, os, base64
sys.path.insert(0, os.path.dirname(__file__))
from kc_lib import *

print("== Latihan 2: access token 60 detik ==")
tok = admin_token()
st, realm, _ = api("GET", "", token=tok); realm["accessTokenLifespan"] = 60
print("PUT accessTokenLifespan=60 ->", api("PUT", "", realm, token=tok)[0])
env = ENV
b = Browser(); b.login("adminlab", env["ADMINLAB_PASSWORD"])
print("sesi Flask awal: /admin ->", b.get("/admin")[0])
q, ver, kb = pkce_code("adminlab", env["ADMINLAB_PASSWORD"])
st, t = exchange(q["code"][0], ver)
at, idt = jwt_payload(t["access_token"]), jwt_payload(t["id_token"])
print(f"access token : exp-iat = {at['exp']-at['iat']} detik; roles={sorted(at['realm_access']['roles'])}")
print(f"id token     : exp-iat = {idt['exp']-idt['iat']} detik")
def userinfo(a):
    return Browser().request(f"{REALM}/protocol/openid-connect/userinfo", follow=False, headers={"Authorization": f"Bearer {a}"})[0]
print("userinfo dengan access token segar ->", userinfo(t["access_token"]))
time.sleep(66)
print("66 detik kemudian:")
print("  userinfo dengan access token lama ->", userinfo(t["access_token"]), "(kedaluwarsa)")
print("  Flask /admin dengan cookie sesi lama ->", b.get("/admin")[0], "(sesi Flask 900 detik, tidak melihat umur token)")
q2, _, _ = pkce_code(browser=kb)
print("  login baru tanpa password di browser yang sama -> kode otorisasi diterbitkan:", "code" in q2, "(sesi SSO Keycloak masih aktif, idle 900 detik)")
realm["accessTokenLifespan"] = 300; print("pulihkan accessTokenLifespan=300 ->", api("PUT", "", realm)[0])

print("\n== Latihan 4: callback dengan state acak ==")
b = Browser(); b.request("http://localhost:15000/login", follow=False)  # buka sesi flow dengan state asli
for label, path in (("state acak + code palsu, sesi login berjalan", "/callback?code=abc&state=acak123"),):
    st, text, _ = b.get(path); print(f"{label}: HTTP {st} {text}")
st, text, _ = Browser().get("/callback?code=abc&state=acak123"); print(f"tanpa sesi sama sekali: HTTP {st} {text}")
st, text, _ = b.get("/viewer"); print("sesudahnya /viewer ->", st, "(tidak ada sesi terbentuk)")
