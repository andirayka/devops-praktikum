# BAB VIII — DOCKER SECURITY: HARDENING, SECRET, TRIVY, DAN PRIVATE REGISTRY

**Nama:** Andi Rayka C · **NRP:** 3126640005 · **Kelas:** D4 LJ Informatika

## Pendahuluan

Laporan ini mengerjakan Bab 8 dengan skenario dosen (`materi/bab-08.md`, cheatsheet revisi November 2026) dan alur praktikum langkah A sampai J. Saya membangun image Flask non-root `pens-web:1.0`, menjalankannya dengan runtime yang diperkeras, membuktikan tiap kontrol lewat *negative test*, memindainya dengan Trivy sebagai *security gate*, lalu mendistribusikannya ke private registry ber-TLS dan ber-autentikasi. Lab berjalan di VM Colima (Ubuntu 24.04 ARM64), Compose v5.1.4, Trivy 0.74.0.

> *Pernyataan penggunaan AI:* latar belakang dan tujuan ditulis dengan bantuan asisten AI (Amp, model Claude) dari materi dan cheatsheet dosen. Cakupan lab dan versi alat saya cocokkan dengan keluaran perintah yang benar-benar berjalan.

## Dasar Teori

Container berbagi kernel host, jadi keamanan dibangun berlapis (*defense in depth*) [2]: proses non-root (UID 10001), `cap_drop: ALL`, `no-new-privileges`, seccomp bawaan, rootfs *read-only* dengan `tmpfs` untuk `/tmp`, serta batas CPU, memori, swap, dan proses. Kontrol hanya bernilai bila dibuktikan pada konfigurasi efektif, misalnya `CapEff` dan `Seccomp` di `/proc/1/status`.

Compose tanpa Swarm memasang secret berbasis file sebagai *bind mount*, sehingga mode file host ikut terbawa ke `/run/secrets` [3]. Gate Trivy hanya memblokir temuan HIGH/CRITICAL yang sudah punya perbaikan (`--ignore-unfixed`); sisanya wajib ditriase [5]. Docker Engine menganggap `127.0.0.0/8` sebagai *insecure registry* dan mengabaikan galat sertifikatnya [4], sehingga push ke `localhost:5000` bukan bukti TLS; buktinya adalah `curl` dengan dan tanpa CA lab.

> *Pernyataan penggunaan AI:* ringkasan teori disusun dengan bantuan AI dari materi, cheatsheet, dan dokumentasi pada Daftar Pustaka, lalu diperiksa terhadap hasil uji di bawah.

## Pelaksanaan Praktikum

> *Pernyataan penggunaan AI:* seluruh perintah di bagian ini dijalankan dan dicatat oleh asisten AI (Amp) pada Colima di laptop saya atas instruksi saya; saya tidak mengetik perintahnya sendiri. Keluaran di bawah adalah hasil asli, bukan karangan.

Dua belas berkas Kotak Script ada di `lab/bab8/` (ditambah `name: andi-devsecops-bab8` pada `compose.yaml`). Urutannya: validasi statis; direktori `secrets/` dan `registry/` bermode 700 dengan file 444; sertifikat ber-SAN `localhost` dan `127.0.0.1`; `htpasswd` bcrypt; build dan `docker compose up`; `verify-hardening.sh`; `scan-image.sh`; `push-registry.sh`; uji secret tidak tertanam. Aplikasi `healthy` dengan `secret_ready` `true` (Gambar 8.1).

![Gambar 8.1. docker compose ps dan response aplikasi: UID 10001, secret terbaca, status healthy.](../evidence/bab8/terminal-compose-ps.png)

**Masalah 1: unduhan database Trivy gagal.** `scan-image.sh` berhenti dengan `no space left on device` saat mengunduh `db.tar.gz` ke `/tmp` scanner. Unduhan berhenti di ~64 MiB dari 138,86 MiB, sebesar `tmpfs /tmp:size=64m` service `trivy`, sedangkan disk VM lega (18 GB). Saya menaikkannya ke `size=512m` tanpa melepas `read_only` dan `noexec`.

**Masalah 2: gate berstatus BLOCKED.** Image pertama memuat tiga temuan HIGH berperbaikan: `libzstd1` (CVE-2026-124851), `jaraco.context`, dan `wheel`. Dua paket Python itu salinan vendor di `setuptools`, yang tidak dipakai saat runtime. Dockerfile saya perbaiki: venv tanpa pip (`--without-pip`), `setuptools` dihapus dari runtime, `libzstd1` dinaikkan dengan `apt-get --only-upgrade`. Setelah build dan scan ulang gate `PASS` tanpa mengubah status manual (Gambar 8.3); `verify-hardening.sh` dijalankan ulang pada image final (Gambar 8.2).

![Gambar 8.2. verify-hardening.sh: 13 kontrol PASS pada image final.](../evidence/bab8/terminal-verify-hardening.png)

![Gambar 8.3. Gate BLOCKED, remediasi, gate PASS, checksum laporan, dan push ke registry.](../evidence/bab8/terminal-gate-registry.png)

## Hasil dan Pembahasan

> *Pernyataan penggunaan AI:* analisis disusun dengan bantuan AI dari keluaran di `evidence/bab8/`; angka pada tabel disalin dari evidence tersebut, dan saya yang bertanggung jawab atas kesimpulannya.

| Kontrol | Bukti aktual | Hasil |
| --- | --- | --- |
| Non-root, read-only rootfs | `uid=10001`; `touch /app/app.py` menghasilkan `Read-only file system` | PASS |
| Capability, seccomp, limit | `CapEff 0…0`, `NoNewPrivs 1`, `Seccomp 2`; memori=swap 256 MiB, 0,5 CPU, PID 100 | PASS |
| Secret | terbaca UID 10001, tidak ada `APP_SECRET`, tidak ada di history dan filesystem image | PASS |
| TLS registry | `curl` tanpa CA lab: exit 60; dengan CA: HTTP 401 anonim | PASS |
| Gate Trivy | image pertama BLOCKED (5 baris HIGH berperbaikan), image final PASS | PASS setelah remediasi |
| Distribusi | digest registry sama dengan image ID yang dipindai (`cbee45b2…`) | PASS |

Image final masih memuat 13 CVE HIGH unik tanpa perbaikan (10 `affected`, 3 `fix_deferred`; `util-linux`, `openssl`, `ncurses`, `libsqlite3`). Tidak ikut gate dan tidak hilang dengan *rebuild*, sehingga dicatat sebagai exception, misalnya CVE-2026-107494 (DoS QUIC di OpenSSL) yang tidak terjangkau karena aplikasi hanya melayani HTTP/1.1 (`evidence/bab8/20-…`).

**Temuan platform: mode 0600 tidak memblokir secret di Colima.** Cheatsheet menyatakan secret bermode 0600 tidak terbaca aplikasi, tetapi di lab ini `secret_ready` tetap `true` dan `/health` 200 setelah `chmod 600`. Dengan UID 10001 dan `--cap-drop ALL`, file 0600 pada bind mount virtiofs (`lab/bab8/secrets`) tetap terbaca, sedangkan pada `/tmp` VM (ext4) ditolak (`Permission denied`). Jadi perlindungan lewat mode file bergantung pada filesystem; virtiofs hanya hipotesis penyebab karena yang terbukti hanya perbedaan lokasi.

**Risiko dan rekomendasi production-like.** (1) Docker Bench menandai container `registry` berjalan sebagai root tanpa batas memori, CPU, PID, dan healthcheck; tambahkan `user`, `mem_limit`, `pids_limit`, `healthcheck`. (2) Network tidak `internal`, sehingga egress terbuka; batasi di host atau platform. (3) Gate berjalan di sisi klien: akun mana pun dapat `docker push` langsung tanpa skrip (akun `reader`, Latihan 6), jadi produksi perlu admission policy di registry. (4) Rujuk image lewat digest; tambahkan signature dan attestation SBOM.

> *Pernyataan penggunaan AI:* risiko dan rekomendasi dirumuskan dengan bantuan AI dari hasil uji dan Docker Bench.

## Kesimpulan

Kontrol hardening runtime, secret, scan, dan registry berfungsi dan dibuktikan lewat negative test pada konfigurasi efektif. Tiga cacat nyata ditemukan: tmpfs Trivy terlalu kecil (diperbaiki), gate BLOCKED oleh dependensi vendor dan `libzstd1` (diperbaiki), dan asumsi mode 0600 yang tidak berlaku pada virtiofs. Lab layak untuk laptop pembelajaran, belum untuk produksi tanpa pembatasan egress, hardening container registry, dan admission policy.

> *Pernyataan penggunaan AI:* kesimpulan dirumuskan dengan bantuan AI dari hasil yang tercatat di atas.

## Evaluasi dan Latihan Mandiri

**Evaluasi.** (1) Container berbagi kernel host; tanpa user namespace (Docker Bench 2.9 WARN di lab saya) UID 0 container adalah UID 0 host, sehingga bind mount tertulis, capability, atau socket dapat menjadi jalan keluar. (2) *Environment variable* terlihat lewat `docker inspect` dan `/proc/<pid>/environ`, diwariskan ke proses turunan, dan mudah masuk log. (3) Lihat ada tidaknya perbaikan, keterjangkauan kode rentan, exploit, dan paparan: `libzstd1` berperbaikan sehingga wajib diperbaiki; CVE-2026-107494 tidak berperbaikan dan tidak terjangkau sehingga ditoleransi lewat exception berbatas waktu. (4) Registry biasa hanya menyimpan image; registry bergate menolak image yang gagal scan atau berbeda dari yang dipindai, tetapi gate di klien (`push-registry.sh`) dapat dilewati dengan `docker push` langsung (Latihan 6). (5) Docker socket memberi akses API daemon (root); penyerang dapat menjalankan container privileged yang me-mount `/` host.

**Latihan mandiri.**

| No. | Percobaan dan hasil |
| --- | --- |
| 1 | Fork 200 proses ditolak pada proses ke-95 (`Resource temporarily unavailable`); `pids.current` 6 → 100 = `pids.max`. Aplikasi tetap `healthy`. |
| 2 | Tanpa `--ignore-unfixed` gate memblokir 58 baris HIGH (53 tanpa perbaikan) dan tidak akan lulus meski di-rebuild. Menerima temuan tanpa perbaikan hanya aman dengan triase, mitigasi, dan exception berbatas waktu. |
| 3 | `pip-compile --generate-hashes` mengunci 8 paket (6 transitif tadinya mengambang), 165 hash (`app/requirements.lock`). `--require-hashes` berhasil; hash dirusak: pip exit 1 (`DO NOT MATCH THE HASHES`). |
| 4 | Tag `python:3.11.18-slim` diperbarui 2026-11-28 (isi tag dapat berubah); digest `sha256:70328419…` (base) dan `sha256:cbee45b2…` (aplikasi) mengidentifikasi isi persis. |
| 5 | Ganti hash `htpasswd`, buat ulang container registry: password lama HTTP 401, baru 200, katalog `pens-web` tetap ada (volume utuh). Sertifikat dirotasi serupa. |
| 6 | Akun `reader` dapat mem-push tag `reader-test`: autentikasi basic tidak memberi otorisasi per-repository; perlu token authentication atau RBAC. |
| 7 | Docker Bench v1.6.0 (`154869da6418`), WARN: host 13 (audit), daemon 8 (userns, live restore, logging), image 2 (`registry` root, content trust), runtime 5 (port, memori, CPU, healthcheck, PID di `registry`). |
| 8 | Exception CVE-2026-107494 (owner, alasan, mitigasi, 14 hari) di `evidence/bab8/20-…`; persetujuan dosen belum ada. |
| 9 | Dengan `internal: true`, `docker port` kosong dan `curl 127.0.0.1:8088` gagal (exit 7), egress mati; dipulihkan setelah uji. Pengganti: batasi egress di host/platform. |
| 10 | Mode 0600 di virtiofs tetap terbaca, `/health` 200 (lihat Pembahasan). `is_file()` hanya memeriksa keberadaan, bukan keterbacaan UID aplikasi. |

## Daftar Pustaka

1. Ferryas PENS, [Materi Bab 8](https://github.com/ferryas-pens/devsecops/blob/main/bab-08.md) dan [Cheatsheet Bab 8](https://github.com/ferryas-pens/devsecops/blob/main/cheatsheets/bab-08-cs.md).
2. NIST, [SP 800-190: Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final).
3. Docker, [Manage secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/).
4. Docker, [Verify repository client with certificates](https://docs.docker.com/engine/security/certificates/).
5. Aqua Security, [Trivy: Container image scanning](https://trivy.dev/docs/latest/guide/target/container_image/).
6. Docker, [Docker Bench for Security](https://github.com/docker/docker-bench-security).

> *Pernyataan penggunaan AI:* AI membantu menemukan dan merangkum tautan sumber.
