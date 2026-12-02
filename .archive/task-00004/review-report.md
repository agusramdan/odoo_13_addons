---
iteration: 1
max_iterations: 3
status: CHANGES_REQUESTED
escalation_target: developer
---

# Stage 4 — review keamanan dan kualitas

**Keputusan:** CHANGES_REQUESTED. Review substantif dilanjutkan sesuai izin Owner; eskalasi coverage tidak menghalangi review. Bukti penting instalasi/upgrade dan integrasi belum memenuhi kontrak rencana. Tidak ada klaim bahwa upgrade pasti gagal. Stage 5 belum boleh dinyatakan lulus.

## Temuan

### [MAJ-001] Efek seed dan policy pada upgrade belum dibuktikan
- **Lokasi:** `amr_resource/data/oidc_algorithms.xml:3-24`, `amr_resource/tests/unit/test_rsa_algorithms.py:102-112`, `.runtime/plan.md:34`, `.runtime/plan.md:55-57`.
- **Reproduksi:** pada DB Odoo 13 dengan versi baseline terpasang dan policy issuer yang telah ada, upgrade working tree, periksa kedua XML ID dan nilai katalog, bandingkan policy sebelum/sesudah, lalu upgrade lagi pada DB yang sama dan periksa tidak ada duplikasi atau perubahan policy. Ulangi instalasi baru dan verifikasi JWT pada DB. Tes sekarang hanya mem-parsing XML, tidak mengeksekusi loader Odoo atau memeriksa DB.
- **Dampak:** tersedianya katalog dan kelangsungan policy setelah deployment belum dapat dipastikan; `noupdate` sendiri bukan bukti adanya cacat.
- **Perbaikan:** sediakan bukti DB terisolasi untuk semua pemeriksaan tersebut memakai image dan provenans yang disetujui. Judgement; Views, actions and data records; Tests.

### [MAJ-002] Guard arsip dan akses belum terverifikasi pada ORM nyata
- **Lokasi:** `amr_resource/models/trust_registry.py:175-216`, `amr_resource/tests/integration/test_discovery.py:46-60`, `.runtime/dev-notes.md:17`, `.runtime/plan.md:45-50`.
- **Reproduksi:** jalankan test discovery native pada Odoo 13/PostgreSQL, termasuk pemanggilan issuer arsip dengan `active_test=False`, reaktivasi, ACL/rule menolak, dan dua transaksi untuk perubahan state/active saat lock; pastikan tidak ada fetch/write sebelum otorisasi dan state valid. Run terdokumentasi menghasilkan `UNKNOWN_ERROR`, native test count null; tes unit memakai objek dan invalidasi cache palsu, bukan transaksi ORM.
- **Dampak:** perilaku lock, rule, dan cache yang menjadi batas keamanan perubahan belum terbukti pada framework. Ini kekurangan bukti, bukan klaim bypass yang teramati.
- **Perbaikan:** jalankan tes integrasi relevan pada lingkungan terpercaya; catat jumlah tes dan hasil aktual. Judgement; Transactions and exceptions; Tests; Access control.

## Cakupan dan pemeriksaan

- Basis `bf16d9196d0b8bba0c88222b1696d011177f1b0a`, branch `service`; diff tracked dan kedua tes Python untracked ditinjau. `.runtime/` dan `.test-results/` adalah artefak runtime, bukan source; jangan commit. Tidak ada commit dibuat sesuai instruksi Owner; commit atomik TASK belum tersedia.
- Guard menggunakan SQL berparameter, pemeriksaan grup/ACL/rule, lock, invalidasi `active`, dan penolakan sebelum fetch/write; tidak ada `sudo` baru. Katalog code-owned memperluas allowlist hanya ke RSA RS384/RS512; policy tetap opt-in. Tes RSA memakai tanda tangan nyata dengan JWKS dimock, bukan ORM atau jaringan nyata.
- ACL katalog hanya read untuk trust admin; registry bersifat global. Audit pola keamanan addon dilakukan; temuan yang terkonfirmasi pada perubahan maupun bukti terkait dicatat di atas. Kode lama di luar perubahan tidak dinyatakan bebas celah.
- Coverage dilaporkan parent dan `.runtime/dev-notes.md:13`: 87 unit lulus, total 85%, `trust_registry.py` 84%, `oidc_alogritma.py` 98%; tidak dijalankan ulang dalam review. Owner mengizinkan kelanjutan setelah eskalasi coverage.
- `git diff --check` dan `python3 -m compileall -q amr_resource/models amr_resource/tests` lulus. `ruff check` pada enam file Python terkait melaporkan 58 diagnostik, sebagian besar pada kode existing; dua `SIM117` pada tes RSA baru. Semgrep tidak tersedia. Tidak mengklaim lint bersih.
- `.runtime/odoo-dependency-image-evidence.md:4-9`: install dan upgrade masing-masing exit 0 pada image lokal, namun runner tetap `UNKNOWN_ERROR`, provenans image belum diverifikasi, seed/policy/upgrade kedua belum diperiksa. Bukti ini tidak diperlakukan sebagai PASS maupun kegagalan upgrade. Browser, concurrency, UAT dan seluruh AC belum dibuktikan.
- Scope: `README.md` dan kedua XML ditinjau terhadap kontrak; Python produksi dan tes dipetakan ke Imports, Naming, Recordsets, Transactions, Tests; XML ke Views/actions/data; README ke judgement dokumentasi. Tidak ada perubahan `static/`. Cabang `service` bukan cabang versi upstream; aturan stable dibaca sebagai konteks, bukan asumsi target stable.

## Handoff

Developer: penuhi MAJ-001 dan MAJ-002 tanpa menganggap exit 0 sebagai bukti efek DB. Setelah remediasi dan review disetujui, tester memverifikasi seluruh AC, browser, instalasi/upgrade dan cleanup sesuai Stage 5. Tidak mengubah kode atau tes dalam review ini.

Guidelines read: `odoo-review` process; `odoo-security` access control, field access, public methods, SQL, domains, sudo, routes, XSS, file access, eval, complex objects, getattr/setattr, pickle, timing, mutable defaults; `odoo-guidelines` Imports, Naming and model layout, Translate only static literals, Recordsets/domains/context, Computes/onchange/constraints, Methods and extension points, Transactions and exceptions, Views/actions/data, Tests, Module structure, Access rights, Comments, Changes in a stable version.
