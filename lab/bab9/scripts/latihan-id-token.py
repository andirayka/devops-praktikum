"""Latihan 5: ID Token diubah satu karakter pada claim; tanda tangan harus gagal."""
import subprocess, sys, os, base64
sys.path.insert(0, os.path.dirname(__file__))
from kc_lib import *
env = ENV
print("\n== Latihan 5: ID Token diubah satu karakter ==")
q, ver, _ = pkce_code("adminlab", env["ADMINLAB_PASSWORD"]); st, t = exchange(q["code"][0], ver)
idt_raw = t["id_token"]; h, p, s = idt_raw.split(".")
raw = base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)).decode()
assert '"adminlab"' in raw
p2 = b64url(raw.replace('"adminlab"', '"adminlac"', 1).encode())  # satu karakter berubah, JSON tetap valid
tampered = ".".join([h, p2, s])
check = '''
import sys, json
from authlib.jose import jwt
from authlib.jose.errors import JoseError
import urllib.request
jwks = json.load(urllib.request.urlopen("http://keycloak.localhost:8080/realms/devsecops-lab/protocol/openid-connect/certs"))
for label, tok in zip(("asli", "diubah 1 karakter"), sys.stdin.read().split()):
    try:
        c = jwt.decode(tok, jwks); c.validate(); print(f"{label}: VALID (sub terverifikasi)")
    except Exception as e:
        print(f"{label}: DITOLAK ({type(e).__name__}: {str(e)[:60]})")
'''
r = subprocess.run(["docker", "compose", "exec", "-T", "app", "python", "-W", "ignore", "-c", check], input=idt_raw + "\n" + tampered, capture_output=True, text=True, cwd=os.path.join(os.path.dirname(__file__), ".."))
print(r.stdout.strip() or r.stderr.strip()[-300:])
