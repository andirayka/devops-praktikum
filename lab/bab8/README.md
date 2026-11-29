# Lab Bab 8 — Hardening Container, Secret, Trivy, dan Private Registry

Berkas kerja untuk laporan Bab 8, diadaptasi dari cheatsheet dosen
(`materi/cheatsheets/bab-08-cs.md`, revisi November 2026). Bukti eksekusi ada di
`evidence/bab8/`.

## Isi

| Berkas | Fungsi |
| --- | --- |
| `compose.yaml` | Aplikasi diperkeras, registry TLS + htpasswd, Trivy (`profile: tools`) |
| `app/` | Flask, `Dockerfile` multi-stage UID 10001, `requirements.txt`, `requirements.lock` (hash, Latihan 3) |
| `scripts/generate-registry-assets.sh` | Sertifikat self-signed dan akun registry bcrypt |
| `scripts/scan-image.sh` | Trivy: laporan, SBOM, scan konfigurasi dan secret, security gate |
| `scripts/push-registry.sh` | Push hanya bila gate `PASS` dan image ID sama dengan yang dipindai |
| `scripts/verify-hardening.sh` | 13 negative test hardening |

## Menjalankan

```bash
cp .env.example .env && chmod 600 .env   # ganti REPLACE_WITH_A_LAB_PASSWORD (huruf, angka, tanda hubung)
chmod 700 secrets registry registry/certs registry/auth
openssl rand -hex 32 > secrets/app_secret.txt && chmod 444 secrets/app_secret.txt
./scripts/generate-registry-assets.sh
docker compose build --pull app && docker compose up -d app registry
./scripts/verify-hardening.sh && ./scripts/scan-image.sh && ./scripts/push-registry.sh
```

## Adaptasi dari cheatsheet

- `name: andi-devsecops-bab8` ditambahkan pada `compose.yaml`.
- `tmpfs /tmp` service `trivy` dinaikkan dari 64m ke 512m: unduhan database
  kerentanan (~139 MiB) gagal dengan `no space left on device`.
- `app/Dockerfile`: venv dibuat tanpa pip (`--without-pip`), `setuptools`
  dihapus dari runtime, dan `libzstd1` dinaikkan (`--only-upgrade`), agar gate
  Trivy lulus. Tanpa ini gate `BLOCKED` oleh `jaraco.context`, `wheel`, dan
  `libzstd1`.
- `.env.example` memakai placeholder password, bukan nilai contoh cheatsheet.

## Catatan keamanan

Secret, kunci TLS, `htpasswd`, `.env`, dan `reports/` di-ignore Git. Lab ini
hanya untuk laptop pembelajaran; mode file 0600 tidak memblokir pembacaan secret
pada bind mount virtiofs (Colima), lihat laporan.
