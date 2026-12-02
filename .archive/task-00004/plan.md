# Rencana Stage 2 — setup endpoint OIDC

Status: rencana revisi berdasarkan intent, spesifikasi dan kriteria yang disetujui Owner; belum diimplementasikan atau diuji. Rencana lama yang mengizinkan discovery arsip dan melarang perubahan verifikasi token digantikan. Tidak ada perubahan kode atau commit pada tahap ini.

## Arsitektur dan keputusan

```mermaid
flowchart LR
    U[Trust admin: form issuer] --> A[action_discover_endpoints]
    A --> G[Grup, ACL, rule, draft, active, lock]
    G --> F[fetch_json: discovery GET]
    F --> V[Exact issuer dan preflight tiga endpoint]
    V --> W[Satu write atomik]
    U --> C[Katalog supported read-only]
    P[Policy enabled dan metadata JWK] --> J[Verifikasi JWT RS256/384/512]
    C --> J
```

Discovery dan katalog sudah ada: pertahankan desain, bukan membangun ulang. Perubahan utama: guard `active` yang konsisten pada record terkunci; penambahan katalog dan seed RS384/RS512 beserta pembuktian verifikasi JWT nyata. `decode` sudah meneruskan `header['alg']` ke PyJWT setelah policy dan pemeriksaan kunci; jangan mengubahnya jika tes kriptografi membuktikan jalur yang ada bekerja. Seed baru harus tersedia pada instalasi baru dan upgrade modul. Tidak ada discovery otomatis, policy otomatis, metadata discovery baru, dependensi baru, atau perluasan enforcement ORM/RPC umum.

## Matriks keterlacakan

| Kebutuhan | Kriteria | Komponen | Tugas |
|---|---|---|---|
| FR-001, BR-003 dengan pengecualian arsip | AC-001, AC-002 | action, form, ACL/rule | TASK-001, TASK-003 |
| FR-002, BR-004–006 | AC-003–005 | action, transport | TASK-003 |
| FR-003, BR-008–009 dengan tambahan RS384/512 | AC-006 | katalog, seed, policy, JWT, view | TASK-002, TASK-003 |
| FR-004 | AC-007 | decode dan transport | TASK-002, TASK-003 |
| BR-001, BR-002, BR-007 | AC-008 | registry, lifecycle | TASK-003 |
| BR-010–013 | AC-009 | JWT, claims, opaque, resolusi | TASK-002, TASK-003 |

## Kontrak teknis

- **Data:** tidak ada field, tabel, indeks atau migrasi skema baru. Tambah dua record XML ID stabil `amr_resource.algorithm_rs384` dan `amr_resource.algorithm_rs512`, dengan RSA, 2048 bit, `access_token_verification`, `supported`; samakan dengan konstanta `ALGORITHM_CATALOG`. `noupdate` dan `create`/`write` katalog immutable perlu diuji pada instalasi baru, upgrade dan upgrade ulang tanpa duplikasi atau perubahan policy yang ada. Jangan mengubah record existing melalui ORM `write` yang dilarang.
- **Aksi:** `action_discover_endpoints(self)` tetap tanpa argumen, satu record; cek grup, write ACL/rule, ID tersimpan; pertahankan SQL berparameter `FOR UPDATE`. Invalidasi cache `active` bersama `state` dan `issuer`, cek draft dan active setelah lock, sebelum fetch, dan cek ulang sebelum write. Jangan `sudo`; record arsip ditolak meski context mengikutsertakan arsip. Form boleh menyembunyikan tombol saat `active=False` dengan `attrs` Odoo 13 tanpa melemahkan guard server; perilaku save standar diverifikasi di browser.
- **Discovery:** pertahankan path issuer OIDC dengan menghapus maksimal satu slash terminal sebelum `/.well-known/openid-configuration`; respons `issuer` cocok persis termasuk slash. Gunakan `fetch_json(url)` tanpa data/header; semua endpoint non-null melewati `preflight_endpoint`, kumpulkan seluruh nama field invalid, lalu satu `write(values)` saja. Tidak ada write jika gagal atau semua hilang/null. Tidak ada URL, token, respons mentah, exception internal atau detail jaringan pada pesan/log. Transport tetap memvalidasi DNS saat koneksi berikutnya.
- **Katalog dan JWT:** hanya supported ditampilkan melalui tree read-only, action dan halaman khusus grup trust admin. Policy tetap opt-in; intersect enabled, katalog dan metadata kunci; himpunan kosong ditolak. Pertahankan validasi RSA publik >=2048, `kid`, `typ`, metadata, signature dan claims. RS384/RS512 harus dibuktikan dengan token RSA ditandatangani sungguhan, bukan mock `jwt.decode` atau sekadar nama katalog. Jangan memperluas ACL.
- **Transaksi/kinerja:** pertahankan lock dan satu write setelah semua validasi, penolakan sebelum request untuk guard; bila tes menangkap exception di dalam transaksi Odoo gunakan savepoint agar rollback dapat diamati. Lock selama DNS/network adalah trade-off as-is; timeout dan batas ukuran transport tetap berlaku. Tidak ada cache atau pekerjaan latar belakang baru.
- **Python/Odoo:** sintaks dan API Python 3.7, Odoo 13 Community; verifikasi interpreter 3.7.3 runner repositori dan versi dependency PyJWT/cryptography yang benar, tanpa instalasi dependensi aplikasi baru. Mock unit bukan bukti perilaku ORM/browser.

## Tugas implementasi berurutan

Untuk setiap tugas developer: RED dengan tes yang benar-benar gagal karena perilaku sasaran, GREEN perubahan minimal, REFACTOR, ulangi suite relevan, commit atomik pada branch non-main/non-master. Jangan commit `.runtime/`. Catat hasil aktual dan coverage di `dev-notes.md`.

### TASK-001 — Tolak issuer arsip
- **Target:** `amr_resource/models/trust_registry.py`, `amr_resource/views/trust_registry_views.xml`, `amr_resource/tests/unit/test_discovery.py`, `amr_resource/tests/integration/test_discovery.py`.
- **Dependensi:** tidak ada. **Lacak:** FR-001, AC-002, BR-003 sebagaimana diubah OQ-003.
- **RED:** ganti ekspektasi lama yang mengizinkan arsip, bukan hapus tes keamanan; fixture unit default harus `active=True`. Tambah tes arsip dengan context `active_test=False`: tidak ada fetch/write, nilai tetap; reaktivasi lalu discovery berhasil. Uji juga cache `active` stale setelah lock dan perubahan active sebelum write. Pertahankan tes non-objek/issuer/error yang sebelumnya digabung dengan kasus arsip.
- **GREEN:** tambahkan invalidasi dan guard `active` sesuai kontrak; sembunyikan tombol untuk arsip jika view mendukung. Pertahankan urutan pemeriksaan hak sebelum request dan akses aktual, tanpa bypass.
- **Verifikasi:** `scripts/run_tests_in_docker.sh --addon amr_resource -- amr_resource/tests/unit/test_discovery.py` pada runner/interpreter terverifikasi; integrasi native Odoo `test_discovery` pada DB terisolasi membuktikan ORM/ACL/lock. Browser di TASK-003 membuktikan form. Jika selector runner tidak didukung, gunakan entrypoint runner terdokumentasi dan catat perintah aktual.

### TASK-002 — Katalog dan verifikasi RS384/RS512 nyata
- **Target:** `amr_resource/models/oidc_alogritma.py`, `amr_resource/data/oidc_algorithms.xml`, tes relevan di `amr_resource/tests/unit/` dan `amr_resource/tests/integration/`; `amr_resource/models/trust_registry.py` hanya jika tes membuktikan jalur verifikasi belum mendukung algoritma baru; `amr_resource/README.md` dan tes dokumentasinya bila deskripsi RS256 saja menjadi usang.
- **Dependensi:** TASK-001. **Lacak:** FR-003, FR-004, AC-006, AC-007, AC-009, BR-008–011.
- **RED:** untuk masing-masing RS256, RS384, RS512 buat kunci RSA sintetis >=2048, JWK publik, claims valid dan token tertandatangani sungguhan; jalankan jalur decode/verifikasi sebenarnya dengan policy enabled dan `alg` JWK cocok. Uji signature rusak, kunci lain, policy disabled, JWK `alg` berbeda, set efektif kosong, algoritma tak didukung dan regresi header/kunci/claims. Pastikan discovery tidak dipanggil dan policy tidak berubah. Mock hanya sumber JWKS/transport, bukan kriptografi. Uji katalog read-only, seed baru, instalasi dan upgrade ulang; coverage sesuai gate.
- **GREEN:** tambah entri code-owned dan XML; manfaatkan verifikasi PyJWT existing bila lulus. Jangan menyatakan supported bila dependensi terpasang tidak memverifikasi; eskalasi incompatibility alih-alih menambah dependensi tanpa izin. Perbarui dokumentasi yang menyebut hanya RS256, pertahankan penjelasan policy dan metadata.
- **Verifikasi:** runner unit Python 3.7.3 untuk tes kriptografi/policy terkait; Odoo 13 DB terisolasi untuk instalasi, upgrade dua kali, XML ID, policy lama dan JWT nyata. Hasil negatif maupun positif harus diamati, bukan disimpulkan dari konfigurasi.

### TASK-003 — Regresi, keamanan dan UAT
- **Target:** tes yang sudah ada di `amr_resource/tests/unit/test_transport.py`, `amr_resource/tests/unit/test_discovery.py`, `amr_resource/tests/integration/test_discovery.py`, `amr_resource/tests/integration/test_lifecycle.py`, `amr_resource/tests/browser/test_browser.py`, serta tes JWT/opaque/user terkait di `amr_resource/tests/` yang diinventarisasi developer; hanya tambah/ubah kasus yang belum tercakup.
- **Dependensi:** TASK-001–002. **Lacak:** AC-001–009, BR-001–013.
- **RED/GREEN:** tutup setiap gap yang benar-benar ditemukan. Uji tiap field: HTTP, port salah, loopback, privat, DNS campuran; beberapa field invalid sekaligus menyebut semua nama, tanpa detail dan tanpa perubahan parsial. Uji issuer exact/path/slash, respons bukan objek, redirect, timeout, ukuran, jaringan, missing/null dan kedua profil. Periksa GET tanpa body/kredensial/redirect/proxy, validasi DNS koneksi ulang setelah rebinding. Uji grup, ACL, rule, non-draft, arsip sebelum fetch/write, save form baru/dirty dan visibilitas katalog/tombol pada browser nyata. Jalankan regresi lifecycle, manual endpoint, JWT claims/header, opaque, binding/mapping; `code` tidak diklaim tersedia. Periksa metadata discovery dan policy tidak berubah.
- **Verifikasi unit:** `scripts/run_tests_in_docker.sh --coverage --coverage-min 80 --addon amr_resource`; pastikan runner, image, dependency, interpreter 3.7.3 dan cakupan file yang dimodifikasi sebelum eksekusi; laporkan denominator dan `term-missing`, jangan menyamakan mock dengan integrasi. Jika runner tidak menyediakan laporan per modul yang dimodifikasi, jalankan juga `pytest --cov=<module> --cov-report=term-missing --cov-fail-under=80` di lingkungan terisolasi yang sama untuk setiap modul Python yang diubah. Setup tidak tersedia = blocked, bukan lulus.
- **Stage 4–5:** reviewer audit diff, akses, sanitasi, anti-SSRF dan bukti TDD; setelah `APPROVED`, tester menjalankan setiap AC pada Odoo 13/PostgreSQL dan browser nyata via Testcontainers sesuai `.agents/skills/odoo-testcontainer/SKILL.md`, termasuk instalasi/upgrade dan cleanup container. Catat perintah, lingkungan, hasil, bukti sanitasi dan UAT aktual di `.runtime/test-report.md`; belum dijalankan bukan PASS. Dokumentasi end-user Stage 6 hanya setelah lulus sesuai governance.

## Risiko, rollback, pertanyaan

- **Upgrade katalog:** `noupdate`, XML ID existing, immutable `write` dan data lama dapat menghambat seed; tes install/upgrade/idempotensi dan policy lama adalah gate, bukan asumsi.
- **Dukungan kripto:** ketersediaan RS384/512 tergantung versi PyJWT/cryptography runtime; tes signing/verification nyata Python 3.7.3 wajib, eskalasi bila gagal.
- **Race/SSRF:** cache `active` stale dan DNS rebinding dapat melewati asumsi setup; invalidate setelah lock, validasi ulang sebelum write dan setiap koneksi, uji DNS campuran. Request memegang row lock selama jaringan, pertahankan timeout.
- **UI/akses:** tombol tersembunyi bukan keamanan; ACL/rule dan guard server wajib diuji langsung, termasuk arsip dalam context eksplisit. Perilaku simpan form bergantung browser Odoo nyata.
- **Rollback:** revert commit kode/data pada branch, pulihkan backup DB bila upgrade telah diterapkan; record katalog baru mungkin tetap ada karena `noupdate`/immutability dan policy dapat mereferensikannya. Jangan hapus atau downgrade data secara otomatis; evaluasi dampak token dan rencana rollback DB sebelum deployment.
- **Pertanyaan terbuka:** tidak ada keputusan Owner yang belum selesai; lingkungan atau dependensi yang tidak memenuhi gate dieskalasikan, bukan dikerjakan dengan workaround atau klaim lulus.
