# Alur Rilis dan Deployment

Repo ini memakai alur promosi tiga branch. Setiap tahap hanya bisa maju lewat pull
request yang lolos pemeriksaan CI.

```
main  ──PR──▶  Testing  ──PR──▶  Deployment
                  │                  │
                  ▼                  ▼
           staging :3127      produksi :3126
```

| Branch | Peran | CI | Deploy otomatis |
| --- | --- | --- | --- |
| `main` | Pengembangan, semua PR fitur masuk ke sini | ya | tidak |
| `Testing` | Integrasi dan uji sebelum rilis | ya | staging, `http://204.44.67.85:3127` |
| `Deployment` | Produksi | ya | produksi, `http://204.44.67.85:3126` |

Branch `main`, `Testing`, dan `Deployment` diproteksi: wajib pull request dan wajib
check **Run Quality & Test Checks** lolos sebelum merge.

## Cara merilis

```bash
# 1. Naikkan main ke staging
gh pr create --base Testing --head main --title "Promosi ke staging"
# tunggu CI hijau, lalu merge; deploy staging berjalan otomatis

# 2. Uji staging
curl -I http://204.44.67.85:3127

# 3. Naikkan staging ke produksi
gh pr create --base Deployment --head Testing --title "Promosi ke produksi"
# tunggu CI hijau, lalu merge; deploy produksi berjalan otomatis
```

Deploy juga bisa dipicu manual: Actions → **Axon CI & Deployment Pipeline** →
Run workflow → pilih `staging` atau `production`.

## Secrets yang dibutuhkan

Isi di Settings → Secrets and variables → Actions:

| Nama | Isi |
| --- | --- |
| `VPS_HOST` | Alamat IP VPS |
| `VPS_USERNAME` | User SSH, misalnya `root` |
| `VPS_SSH_KEY` | Private key untuk SSH ke VPS |
| `VPS_PORT` | Opsional, default `22` |

`GITHUB_TOKEN` disediakan otomatis dan dipakai untuk push image serta login GHCR
di server.

## Tata letak di VPS

| Folder | Branch | Isi |
| --- | --- | --- |
| `/root/devops-praktikum` | `Deployment` | clone untuk produksi, menjalankan `axon/docker-compose.prod.yml` |
| `/root/devops-praktikum-staging` | `Testing` | clone untuk staging, menjalankan `axon/docker-compose.staging.yml` |

Skrip deploy melakukan `git fetch` lalu `git reset --hard origin/<branch>` di folder
tersebut, jadi jangan menyimpan perubahan yang belum di-commit di sana.

Setiap folder butuh `.env` sendiri di dalam `axon/`:

```bash
DB_PASSWORD=...
DB_NAME=classicmodels
DB_USER=root
JWT_SECRET=...
# staging saja
STAGING_PORT=3127
```

## Catatan

- Image dibangun sekali per push oleh job CI dan dipakai kedua lingkungan, jadi
  yang diuji di staging adalah image yang sama dengan yang dirilis.
- Staging hanya menjalankan dua container (app dan MySQL). Monitoring
  (Prometheus, Grafana, Loki) hanya ada di produksi.
- Port MySQL hanya dipublikasikan di produksi. Staging tidak membuka database ke
  host.
