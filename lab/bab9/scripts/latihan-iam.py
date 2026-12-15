"""Latihan 3 (group), 7 (risiko konfigurasi), dan 8 (access review). Akun dan client uji dihapus di akhir."""
import datetime, os, secrets, sys
sys.path.insert(0, os.path.dirname(__file__))
from kc_lib import *
tok = admin_token()
A = lambda m, p, b=None: api(m, p, b, token=tok)
role = lambda n: A("GET", f"/roles/{n}")[1]
uid = lambda n: A("GET", f"/users?username={n}&exact=true")[1][0]["id"]

print("== Latihan 3: role lewat group ==")
A("POST", "/groups", {"name": "kelas-a"}); gid = A("GET", "/groups?search=kelas-a")[1][0]["id"]
print("buat group kelas-a; map role viewer ke group ->", A("POST", f"/groups/{gid}/role-mappings/realm", [role("viewer")])[0])
pw2 = secrets.token_hex(16)
print("buat user mahasiswa2 tanpa role langsung ->", A("POST", "/users", {"username": "mahasiswa2", "enabled": True, "email": "mahasiswa2@example.invalid", "emailVerified": True, "firstName": "Mahasiswa", "lastName": "Dua", "credentials": [{"type": "password", "value": pw2, "temporary": False}]})[0])
u2 = uid("mahasiswa2")
print("sebelum masuk group: /viewer ->", end=" "); b = Browser(); b.login("mahasiswa2", pw2); print(b.get("/viewer")[0])
print("tambah ke group kelas-a ->", A("PUT", f"/users/{u2}/groups/{gid}")[0])
b = Browser(); b.login("mahasiswa2", pw2); print("sesudah masuk group: /viewer ->", b.get("/viewer")[0], "| /admin ->", b.get("/admin")[0])
names = lambda l: sorted(r["name"] for r in l)
print("role langsung mahasiswa2:", names(A("GET", f"/users/{u2}/role-mappings/realm")[1]))
print("role efektif mahasiswa2 :", names(A("GET", f"/users/{u2}/role-mappings/realm/composite")[1]))
print("role group kelas-a      :", names(A("GET", f"/groups/{gid}/role-mappings/realm")[1]))
print("anggota group kelas-a   :", [m["username"] for m in A("GET", f"/groups/{gid}/members")[1]])

print("\n== Latihan 8: access review ==")
now = datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z")
decision = {"mahasiswa1": ("Andi Rayka", "retain", "viewer sesuai tugas praktikum"),
            "adminlab": ("Andi Rayka", "retain", "admin diperlukan untuk uji /admin"),
            "auditor1": ("Andi Rayka", "retain", "auditor diperlukan untuk Latihan 1"),
            "mahasiswa2": ("Andi Rayka", "revoke", "akun uji Latihan 3, dihapus setelah evidence")}
print("| User | Group | Role langsung | Role efektif (tanpa bawaan) | Owner | Waktu tinjau | Keputusan |\n| --- | --- | --- | --- | --- | --- | --- |")
hide = {"default-roles-devsecops-lab", "offline_access", "uma_authorization"}
for u in A("GET", "/users")[1]:
    n = u["username"]; i = u["id"]
    grp = [g["name"] for g in A("GET", f"/users/{i}/groups")[1]] or ["-"]
    d = [r for r in names(A("GET", f"/users/{i}/role-mappings/realm")[1]) if r not in hide] or ["-"]
    e = [r for r in names(A("GET", f"/users/{i}/role-mappings/realm/composite")[1]) if r not in hide] or ["-"]
    o, k, why = decision.get(n, ("-", "?", ""))
    print(f"| {n} | {', '.join(grp)} | {', '.join(d)} | {', '.join(e)} | {o} | {now} | {k} ({why}) |")

print("\n== Latihan 7: risiko konfigurasi (client uji sementara 'lab-risk') ==")
sec = secrets.token_hex(16)
cl = {"clientId": "lab-risk", "enabled": True, "publicClient": False, "secret": sec, "standardFlowEnabled": True, "directAccessGrantsEnabled": True,
      "fullScopeAllowed": True, "redirectUris": ["http://localhost:15000/*"], "defaultClientScopes": ["roles", "profile", "basic", "email"]}
print("buat client dengan wildcard redirect, Direct Grant on, fullScopeAllowed=true ->", A("POST", "/clients", cl)[0])
def auth(client, redir):
    q = urllib.parse.urlencode({"client_id": client, "response_type": "code", "redirect_uri": redir, "scope": "openid"})
    return Browser().request(f"{REALM}/protocol/openid-connect/auth?{q}", follow=False)[0]
print("(a) redirect_uri http://localhost:15000/evil : client wildcard -> HTTP", auth("lab-risk", "http://localhost:15000/evil"), "| client eksak flask-app -> HTTP", auth("flask-app", "http://localhost:15000/evil"))
def grant(client, secret):
    st, t, _, _ = Browser().request(f"{REALM}/protocol/openid-connect/token", follow=False, data={"grant_type": "password", "username": "adminlab", "password": ENV["ADMINLAB_PASSWORD"]},
        headers={"Authorization": "Basic " + base64.b64encode(f"{client}:{secret}".encode()).decode()})
    return st, json.loads(t)
st, t = grant("lab-risk", sec)
print("(b) Direct Grant client lab-risk ->", st, "(token terbit; password pengguna dipegang client)" if st == 200 else "")
st2, t2 = grant("flask-app", ENV["FLASK_CLIENT_SECRET"]); print("    Direct Grant client flask-app ->", st2, t2.get("error"))
claims = jwt_payload(t["access_token"])
print("(c) fullScopeAllowed=true : role di access token:", sorted(claims["realm_access"]["roles"]), "| klien lain:", sorted(claims.get("resource_access", {})))
print("    fullScopeAllowed=false (flask-app, scope mapping): role di access token: ['admin', 'viewer'] (dari uji Latihan 2)")
print("(d) secret bersama: skrip ini menukar kode otorisasi dengan secret flask-app tanpa menjadi aplikasi Flask -> pemegang secret dapat menyamar sebagai aplikasi")
cid = [c for c in A("GET", "/clients?clientId=lab-risk")[1]][0]["id"]
print("hapus client lab-risk ->", A("DELETE", f"/clients/{cid}")[0])
print("\nhapus user mahasiswa2 ->", A("DELETE", f"/users/{u2}")[0], "| hapus group kelas-a ->", A("DELETE", f"/groups/{gid}")[0])
