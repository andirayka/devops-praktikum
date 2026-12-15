# BAB IX — IDENTITY AND ACCESS MANAGEMENT DENGAN KEYCLOAK: OIDC, PKCE, DAN RBAC

**Nama:** Andi Rayka C · **NRP:** 3126640005 · **Kelas:** D4 LJ Informatika

## Pendahuluan

Laporan ini mengerjakan Bab 9 dengan skenario dosen (`materi/bab-09.md` dan `materi/cheatsheets/bab-09-cs.md`). Saya menjalankan Keycloak 26.7.2 dengan PostgreSQL 17.11 di Docker Compose (Colima, Ubuntu 24.04 ARM64), lalu menghubungkannya dengan aplikasi Flask lewat OpenID Connect *Authorization Code Flow* dengan PKCE S256. Hak akses diuji sebagai RBAC dengan skenario positif dan negatif untuk tiga akun: `mahasiswa1` (viewer), `adminlab` (viewer dan admin), dan `auditor1` (auditor, dari Latihan 1).

## Dasar Teori

Autentikasi membuktikan siapa pengguna, otorisasi menentukan apa yang boleh ia lakukan. OIDC menambah lapisan identitas di atas OAuth 2.0 [2]. Pada *Authorization Code Flow* aplikasi tidak pernah memegang password: Keycloak yang meminta login, lalu aplikasi menukar kode sekali pakai dengan token. PKCE mengikat kode itu pada pembuat permintaan lewat `code_challenge` [3], sedangkan redirect URI eksak membatasi tujuan pengiriman kode. Keduanya menangani risiko berbeda dan dipakai bersama.

Token hanya boleh dipercaya setelah signature (kunci dari JWKS), issuer, masa berlaku, `state`, dan `nonce` diverifikasi. Keycloak menerbitkan role, tetapi *resource server* (Flask) tetap yang menegakkan RBAC pada setiap request dan menolak secara bawaan (401 tanpa identitas, 403 tanpa role) [4]. Menghapus cookie aplikasi bukan mencabut sesi SSO atau token yang sudah terbit.

## Pelaksanaan Praktikum

Berkas lab ada di `lab/bab9/` (`name: andi-devsecops-bab9`). Urutannya: `generate-env.sh` membuat `.env` bermode 600 dengan password acak, `validate-lab.sh` memvalidasi realm dan Compose, lalu `docker compose up -d`. Realm `devsecops-lab` diimpor dari JSON. Ketiga service `healthy`; hanya port loopback yang dipublikasikan dan PostgreSQL tidak punya port host (Gambar 9.1). Login diuji di browser dan lewat klien OIDC skrip (`scripts/oidc_client.py`) yang tidak mencetak password atau token.

![Gambar 9.1. docker compose ps, health aplikasi dan Keycloak, dan discovery OIDC (PKCE S256 didukung).](../evidence/bab9/terminal-compose-ps.png)

**Masalah 1: aplikasi gagal start (ModuleNotFoundError: requests).** Container `app` restart terus. Log gunicorn menunjukkan Authlib butuh `requests` untuk mengambil metadata OIDC, padahal `requirements.txt` cheatsheet hanya berisi Flask, Authlib, dan Gunicorn. Saya menambahkan `requests==2.32.5`.

**Masalah 2: localhost:5000 dijawab macOS, bukan Flask.** `curl -i http://localhost:5000/healthz` menghasilkan `403` dengan `Server: AirTunes`: AirPlay Receiver macOS memakai port 5000, sementara container `healthy`. Port host aplikasi saya pindah ke 15000, termasuk redirect URI, `rootUrl`, dan `post.logout.redirect.uris` di realm.

**Masalah 3: login berhasil tetapi /viewer 403 untuk semua orang.** Halaman utama menampilkan `"roles": []`. Cheatsheet membaca `realm_access` dari `token["userinfo"]`, yaitu claim ID Token, padahal Keycloak menaruh role di access token; endpoint userinfo juga tidak memuatnya (saya coba dahulu, hasilnya tetap kosong). Perbaikan di `callback`: access token divalidasi signature (JWKS) dan issuer-nya dengan `authlib.jose`, lalu `realm_access.roles` dibaca darinya. Setelah itu `mahasiswa1` memperoleh `["viewer"]`. Dua masalah kecil lain: cek "tanpa PKCE" di skrip dosen mengharap HTTP 400, padahal Keycloak menjawab 302 ke redirect URI dengan `error=invalid_request` (cek saya sesuaikan); dan `curl` membuang cookie `*.localhost`, sehingga uji login otomatis memakai klien Python. Adaptasi lain: jaringan `iam-net` (`internal: true`) hanya dipakai PostgreSQL dan Keycloak, sedangkan Keycloak dan app juga masuk `edge-net`. Ini saya pasang sejak awal karena Bab 8 (Latihan 9) membuktikan jaringan internal memutus port publish; konfigurasi cheatsheet asli tidak saya jalankan.

![Gambar 9.2. Lima uji negatif otomatis dan matriks RBAC tiga akun.](../evidence/bab9/terminal-negatif-rbac.png)

## Hasil dan Pembahasan

| Kontrol | Bukti aktual | Hasil |
| --- | --- | --- |
| PostgreSQL tanpa port host | `docker compose ps`: hanya `5432/tcp` internal | PASS |
| Redirect URI eksak, PKCE wajib | URI penyerang: HTTP 400; tanpa PKCE: `error=invalid_request` | PASS |
| Direct Access Grant mati | token endpoint: 400 `unauthorized_client` | PASS |
| RBAC | `mahasiswa1` viewer 200/admin 403; `adminlab` 200/200; `auditor1` hanya `/audit` 200 | PASS |
| Hardening app (`evidence/bab9/05-…`) | `uid=10001`, `ReadOnly=true`, `CapDrop=["ALL"]`, PID 100, memori 256 MiB; tulis `/` ditolak | PASS |
| Persistensi | realm tetap ada setelah `restart keycloak` (2 realm di DB) | PASS |
| Logout SSO | `/logout-sso` mengarah ke endpoint logout Keycloak; halaman konfirmasi Keycloak tidak saya klik | Sebagian |

**Risiko dan rekomendasi production-like.** (1) Sesi Flask (cookie 900 detik) tidak melihat umur token: dengan access token 60 detik, `/admin` tetap 200 setelah token kedaluwarsa (Latihan 2), sehingga pencabutan role di Keycloak baru berlaku saat sesi habis; periksa ulang token atau perpendek sesi. (2) `start-dev`, HTTP, dan `SESSION_COOKIE_SECURE=False` hanya layak untuk laptop; produksi memakai `start`, TLS, hostname tervalidasi (Latihan 6). (3) Client secret dipakai bersama di `.env`; pemegang secret dapat menukar kode atas nama aplikasi. Gunakan secret manager dan rotasi. (4) Keycloak tidak diberi `cap_drop: ALL` dan berjalan tanpa healthcheck Compose; uji per versi lalu tambahkan. (5) Realm import bukan backup: state ada di PostgreSQL dan butuh backup serta uji restore.

## Kesimpulan

Alur OIDC dengan PKCE dan RBAC di resource server berfungsi dan dibuktikan lewat penolakan sistematis pada redirect, PKCE, grant, dan role. Tiga cacat nyata ditemukan dan diperbaiki: dependensi `requests` yang hilang, benturan port 5000 dengan AirPlay macOS, dan role yang tidak terbaca dari ID Token. Lab layak untuk laptop pembelajaran, belum untuk produksi tanpa TLS, secret manager, backup, dan pemeriksaan ulang token.

## Evaluasi dan Latihan Mandiri

**Evaluasi.** (1) Autentikasi membuktikan identitas (siapa), otorisasi menentukan hak (apa yang boleh). `mahasiswa1` terautentikasi tetapi `/admin` tetap 403. (2) Pada Authorization Code Flow password hanya diketik di Keycloak; aplikasi menerima kode sekali pakai yang terikat PKCE, sehingga aplikasi yang bocor tidak memegang password dan kode curian tidak bisa ditukar tanpa `code_verifier`. (3) Signature (JWKS), `iss`, `aud`, `exp`, algoritme yang diizinkan, serta `state` dan `nonce` pada alur login; claim hanya dipercaya setelah itu (Latihan 5 menunjukkan token yang diubah ditolak). (4) SSO mengurangi login berulang, tetapi satu sesi Keycloak yang dibajak membuka semua aplikasi: konsentrasi identitas, sehingga akun admin perlu MFA dan sesi perlu batas waktu. (5) Logout harus mengakhiri sesi SSO lewat RP-Initiated Logout (`/logout-sso`), bukan hanya cookie aplikasi (`/logout`); access token yang sudah terbit tetap valid sampai `exp` kecuali ada introspection atau revocation.

**Latihan mandiri.**

| No. | Percobaan dan hasil |
| --- | --- |
| 1 | Role `auditor`, user `auditor1`, endpoint `/audit` (realm JSON dan `app.py`). `mahasiswa1`: 200/403/403; `adminlab`: 200/200/403; `auditor1`: 403/403/200 (viewer/admin/audit). Role juga saya daftarkan di `scopeMappings` karena `fullScopeAllowed=false`. |
| 2 | Lifespan 60 detik: `exp-iat = 60`. Setelah 66 detik userinfo dengan token lama 401, tetapi Flask `/admin` tetap 200 (sesi 900 detik) dan login baru tanpa password tetap berhasil (SSO idle 900 detik). Tiga umur berbeda: token, sesi Flask, sesi SSO. |
| 3 | Group `kelas-a` diberi role `viewer`; `mahasiswa2` tanpa role langsung: `/viewer` 403, setelah masuk group 200 (role efektif memuat `viewer`). Audit group lebih ringkas (satu pemetaan untuk banyak anggota), tetapi role efektif tersebar di group dan komposit bawaan. Akun dihapus setelah uji. |
| 4 | `/callback?code=abc&state=acak123` dengan atau tanpa sesi login: HTTP 400 `oidc_request_rejected`; `/viewer` sesudahnya 302 (tidak ada sesi). Tidak ada token yang dicatat. |
| 5 | ID Token asli divalidasi `VALID`; nilai `adminlab` diubah menjadi `adminlac` (satu karakter, JSON tetap valid): `BadSignatureError`. Tanda tangan dihitung atas isi, sehingga perubahan apa pun gagal. |
| 6 | `keycloak start` tanpa TLS/hostname gagal: `Key material not provided to setup HTTPS`. Rancangan (belum diuji): reverse proxy TLS dengan `KC_PROXY_HEADERS`, hostname publik, `start` minimal dua instance, PostgreSQL terkelola, secret manager, backup `pg_dump` dan uji restore, metrics ke Prometheus, port manajemen internal. |
| 7 | Wildcard redirect `http://localhost:15000/*` menerima `/evil` (HTTP 200), client eksak menolaknya (400). Direct Grant on memberi token dari password pengguna (200), client `flask-app` menolak (400 `unauthorized_client`). `fullScopeAllowed=true` tidak menambah role pada `adminlab` karena ia tidak punya role lain; risikonya muncul pada akun dengan banyak role. Secret bersama membuat pemegangnya dapat menyamar sebagai aplikasi. Client uji dihapus. |
| 8 | Access review di `evidence/bab9/12-…`: 4 akun, group, role langsung dan efektif, owner, waktu tinjau, keputusan. `mahasiswa2` revoke (akun uji, dihapus), tiga lainnya retain. |

## Daftar Pustaka

1. Ferryas PENS, [Materi Bab 9](https://github.com/ferryas-pens/devsecops/blob/main/bab-09.md) dan [Cheatsheet Bab 9](https://github.com/ferryas-pens/devsecops/blob/main/cheatsheets/bab-09-cs.md).
2. OpenID Foundation, [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html).
3. IETF, [RFC 7636: Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636).
4. IETF, [RFC 9700: Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700).
5. Keycloak, [Running Keycloak in a container](https://www.keycloak.org/server/containers) dan [Importing and exporting realms](https://www.keycloak.org/server/importExport).
6. Authlib, [Web OAuth clients](https://docs.authlib.org/en/stable/oauth2/client/web/index.html).

