# Arsitektur as-is: odoo-testcontainers

Cakupan: sumber `.agents/skills/odoo-testcontainers`, kondisi saat ditelusuri secara statis. Referensi berikut relatif terhadap root `/workspace`. Graphify tidak tersedia (`graphify-out/graph.json` tidak ada). Tidak ada pengujian runtime baru; seluruh klaim eksekusi adalah perilaku yang dinyatakan kode, bukan hasil integrasi.

## Batas sistem dan kepercayaan

Runner CLI eksperimental mengorkestrasi daemon Docker, Testcontainers/Ryuk, PostgreSQL 10 dan Odoo 13; dependensi Python `testcontainers==4.14.1` dan PyYAML tercantum pada `.agents/skills/odoo-testcontainers/pyproject.toml:5-13`. Docker, image, addon dan dependensi harus dipercaya: log dan database dikendalikan kode addon, bukan pengamat independen (`.agents/skills/odoo-testcontainers/lib/runner.py:246-247,280-282`). Label tidak mengautentikasi pemilik (`.agents/skills/odoo-testcontainers/lib/session.py:1,22-26`). Daemon ID diperiksa konsistensinya tetapi berasal dari daemon sendiri (`.agents/skills/odoo-testcontainers/lib/runner.py:154-157`); ini bukan autentikasi daemon atau sandbox.

## Entry point dan dependensi

| Titik masuk | Perilaku |
|---|---|
| `odoo-testcontainers` | `main` memvalidasi CLI lalu menjalankan sesi (`.agents/skills/odoo-testcontainers/pyproject.toml:11-13`, `.agents/skills/odoo-testcontainers/scripts/run_test.py:20-56`). |
| `odoo-testcontainers-doctor` | Periksa Python, paket, direktori, kapasitas lokal, Docker, image standar dan modul (`.agents/skills/odoo-testcontainers/scripts/doctor.py:25-62,65-74`). Kapasitas yang diperiksa berasal dari filesystem dan `/proc/meminfo` proses CLI, bukan bukti kapasitas host daemon jarak jauh (`.agents/skills/odoo-testcontainers/scripts/doctor.py:15-22,30-36`). |
| `scripts/list_sessions.py` | Daftar container, jaringan dan volume berdasarkan label; bukan bukti kepemilikan (`.agents/skills/odoo-testcontainers/scripts/list_sessions.py:9-15`, `.agents/skills/odoo-testcontainers/lib/session.py:5-19`). |
| `scripts/cleanup.py` | Memanggil cleanup manual yang selalu menolak penghapusan karena kepemilikan belum terbukti (`.agents/skills/odoo-testcontainers/scripts/cleanup.py:10-22`, `.agents/skills/odoo-testcontainers/lib/session.py:22-26`). |

Tidak ada route HTTP, cron atau UI runner yang teridentifikasi pada titik masuk di atas. Odoo sendiri mengaktifkan HTTP pada mode browser (`.agents/skills/odoo-testcontainers/lib/runner.py:203-209`). Fixture berisi model `tc.service.record` dengan field `name` wajib (`.agents/skills/odoo-testcontainers/tests/fixtures/tc_service_test/models/tc_service_record.py:4-8`). Runner membaca state `ir_module_module` dengan `psql`, bukan membuat model Odoo sendiri (`.agents/skills/odoo-testcontainers/scripts/run_test.py:175-183`).

## Alur eksekusi dan efek samping

1. CLI menerima repo, modul, mode, selector dan konfigurasi; validasi dan doctor gagal menghasilkan `BLOCKED`, sebelum provisioning (`.agents/skills/odoo-testcontainers/scripts/run_test.py:20-57`). Doctor juga mewajibkan image lokal `odoo:13.0` dan `postgres:10`, termasuk saat browser memakai image lain (`.agents/skills/odoo-testcontainers/scripts/doctor.py:56-62`).
2. `discover` menemukan tepat satu addon; `dependency_archive` menelusuri dependensi lokal transitif, membuat tar terbatas; dependensi yang tidak ditemukan diserahkan ke image (`.agents/skills/odoo-testcontainers/lib/runner.py:113-132`, `.agents/skills/odoo-testcontainers/lib/archive.py:11-67,95-99`). Dry-run berhenti sebelum Docker (`.agents/skills/odoo-testcontainers/scripts/run_test.py:58-84`).
3. Sesi membuat UUID, nama DB acak dan password acak; mengaktifkan Ryuk, membuat jaringan internal, PostgreSQL dan Odoo berlabel sesi, dengan batas resource; image lokal diresolusikan ke ID dan identitas image container dicek sebelum start (`.agents/skills/odoo-testcontainers/scripts/run_test.py:79-125,159-175`, `.agents/skills/odoo-testcontainers/lib/guard.py:9-16`). Source ditransfer melalui `put_archive` ke `/mnt/extra-addons`, bukan mount read-only (`.agents/skills/odoo-testcontainers/scripts/run_test.py:167-174`).
4. Periksa konflik nama arsip pada tiga path image standar termasuk `.zip`; konflik menghentikan run, tetapi path dinamis dan origin addon yang benar-benar dimuat tidak diverifikasi (`.agents/skills/odoo-testcontainers/lib/runner.py:165-191`). SHA-256 arsip dan ID image dicatat; keduanya bukan bukti origin yang dimuat atau provenance image (`.agents/skills/odoo-testcontainers/lib/runner.py:135-151`).
5. Command menginisialisasi modul, memilih native test dan mengaktifkan HTTP untuk browser. Setelah container berhenti runner membaca log terbatas dan state PostgreSQL, lalu menghitung bukti provisional (`.agents/skills/odoo-testcontainers/lib/runner.py:194-210,234-243`, `.agents/skills/odoo-testcontainers/scripts/run_test.py:175-184`).
6. `finally` membatalkan alarm sesi dan mencoba stop resource serta hapus jaringan. Timeout cleanup berarti `NOT_VERIFIED`, error berarti `CLEANUP_FAILED`; pembuatan dengan hasil tidak pasti juga dapat berarti `NOT_VERIFIED` (`.agents/skills/odoo-testcontainers/lib/runner.py:61-110`, `.agents/skills/odoo-testcontainers/scripts/run_test.py:185-209`). Ini best-effort, bukan pembuktian independen semua resource hilang.
7. Ringkasan allowlist dicetak dan ditulis; JUnit satu kasus sintetis, bukan per test. Log mentah ditahan (`.agents/skills/odoo-testcontainers/lib/reporter.py:8-57,60-84`). Exit 0 mensyaratkan result dan cleanup `PASS` serta laporan tidak gagal (`.agents/skills/odoo-testcontainers/scripts/run_test.py:210-226`).

## HttpCase dan status bukti

Fixture `TestBrowser` memiliki pemeriksaan larangan create ORM untuk portal serta `browser_js` dengan login, membuka action, mengisi dan menyimpan formulir, lalu memeriksa record (`.agents/skills/odoo-testcontainers/tests/fixtures/tc_service_test/tests/test_browser.py:5-49`). Pemeriksaan portal tersebut adalah ORM, bukan interaksi browser. Implementasi runner tidak mengikat identitas/hasil HttpCase terpilih pada bukti browser: hitungan native umum tidak membuktikannya (`.agents/skills/odoo-testcontainers/lib/runner.py:213-243`).

[UNVERIFIED / RUNTIME-DEPENDENT] Tidak ada tes Docker/browser nyata yang dijalankan dalam penelusuran ini; isolasi paralel, eksekusi HttpCase aktual, asal addon aktual, kelengkapan transport log, perilaku daemon, hasil cleanup serta sumber/digest registry dan kapasitas host daemon tidak terbukti dari kode. Konfigurasi direktori laporan juga tidak membuktikan keamanan terhadap penggantian filesystem bersamaan (`.agents/skills/odoo-testcontainers/lib/config.py:43-52`).
