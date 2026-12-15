# Lab Bab 9 — IAM dengan Keycloak: OIDC, PKCE, dan RBAC

Berkas kerja untuk laporan Bab 9, diadaptasi dari cheatsheet dosen
(`materi/cheatsheets/bab-09-cs.md`). Bukti eksekusi ada di `evidence/bab9/`.

## Menjalankan

```bash
./scripts/generate-env.sh        # .env acak, mode 600 (tidak di-commit)
./scripts/validate-lab.sh
docker compose up -d --build
until curl -fs http://localhost:9000/health/ready >/dev/null; do sleep 3; done
./scripts/negative-tests.sh
python3 -I scripts/oidc_client.py   # login dan uji /viewer, /admin
```

Buka `http://localhost:15000` dan login sebagai `mahasiswa1`, `adminlab`, atau
`auditor1`; password ada di `.env`. Latihan mandiri: `scripts/latihan-token.py`
(Latihan 2 dan 4), `scripts/latihan-id-token.py` (5), `scripts/latihan-iam.py`
(3, 7, 8). Hentikan dengan `docker compose down -v`.

## Adaptasi dari cheatsheet

- `name: andi-devsecops-bab9` pada `compose.yaml`.
- Port host aplikasi `15000`, bukan `5000`: AirPlay Receiver macOS memakai 5000
  (redirect URI di realm ikut diubah).
- `requests==2.32.5` ditambahkan ke `app/requirements.txt`; tanpa itu aplikasi
  gagal start.
- Jaringan `edge-net` (tidak internal) untuk Keycloak dan app; `iam-net`
  (`internal: true`) hanya untuk PostgreSQL dan Keycloak.
- `app/app.py`: role dibaca dari access token yang divalidasi (JWKS dan issuer),
  karena ID Token tidak memuat `realm_access`; endpoint `/audit` (Latihan 1).
- Realm: role `auditor`, user `auditor1` (Latihan 1).
- `negative-tests.sh`: permintaan tanpa PKCE diharapkan `error=invalid_request`
  pada redirect 302, bukan HTTP 400.
- `collect-evidence.sh`: `shasum -a 256` menggantikan `sha256sum` (macOS).
- `.env.example` memakai placeholder, bukan nilai contoh cheatsheet.

## Catatan keamanan

`.env` dan `reports/` di-ignore Git. Lab ini hanya untuk laptop pembelajaran:
Keycloak berjalan dengan `start-dev` dan HTTP loopback.
