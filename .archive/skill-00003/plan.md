# Rencana — verifikasi addon Odoo 13

Status: READY UNTUK SPIKE; implementasi PASS bersyarat pembuktian TASK-001. Owner menyetujui intent, spec dan acceptance criteria untuk desain (`owner-approval.md`), meski teks lama dokumen menyatakan sebaliknya; bukan waiver, penerimaan, atau izin commit/push. Review iterasi 1 `CHANGES_REQUESTED` tetap terbuka. Ini rencana, bukan bukti runtime.

## Arsitektur dan keputusan

```mermaid
flowchart LR
 A[Admin: kapasitas dan provenance image] --> B[Runner: pin identitas, arsip, sesi]
 B --> C[Odoo 13: addon dan dependensi tepercaya]
 C --> D[Observer tepercaya: origin dan hasil test terstruktur]
 D --> E[Evaluasi fail closed]
 E --> F[Cleanup resource milik sesi]
 F --> G[Ringkasan aman dan exit status]
```

Asumsi eksplisit: seluruh kode yang dimuat termasuk addon fixture, dependensi image, Odoo, observer dan image serta daemon Docker tepercaya; observer dalam proses Odoo tidak independen dari kode itu. `--trust-addons` sendiri tidak membuktikan asumsi, asal, keutuhan observer atau transport. Tidak ada sandbox atau proteksi terhadap addon/daemon berbahaya. Identitas image harus ditafsirkan menurut objek dan daemon aktual, bukan diasumsikan selalu digest konfigurasi: bukti `.runtime/dev-notes.md` menunjukkan ID lokal yang diperiksa adalah hash manifest list, dengan hubungan descriptor dan config yang cocok secara konten; itu bukan verifikasi provenance. Hash arsip upload tidak membuktikan byte yang dijalankan. Jika sumber atau trust semua dependensi aktual tidak dapat dipetakan, hasil bukan PASS.

**Origin, desain kandidat:** sebelum start bangun manifest allowlist dari arsip target dan dependensi lokal, serta inventaris dependensi dari image tepercaya yang diidentifikasi administrator. Instrumentasi tepercaya dalam proses Odoo merekam resolusi path aktual setiap addon yang benar-benar dimuat, termasuk dependensi; kanonisasi path, ikuti origin modul Python yang relevan, bandingkan dengan direktori yang diharapkan dan hash byte terhadap manifest sumber atau inventaris image. Tolak duplikasi nama, path di luar allowlist, file berubah, origin tidak tersedia, zip/import hook/path dinamis yang tidak mampu dibuktikan, atau dependensi terlewat. Manifest perlu mengikat sumber/revisi lokal, daftar file dan hash; image-supplied perlu identitas image ter-pin dan bukti administrator, bukan menganggap semua path image otomatis tepercaya. Verifikasi aktual harus terjadi dalam proses pemuat, bukan sekadar pemeriksaan tiga path sebelum upload. Ini kandidat, bukan klaim API Odoo: TASK-001 harus membuktikan titik intersepsi pada source Odoo 13 yang dipakai, cakupan seluruh addon termuat, urutan load, canonical path, byte/TOCTOU dan dependensi transitive sebelum implementasi. Jika tidak bisa, `UNKNOWN_ERROR`, eskalasi; jangan longgarkan definisi.

**HttpCase, desain kandidat:** instrumentasi runner test Odoo/Python yang tepercaya mencatat identitas lengkap test terpilih, start, hasil sukses/gagal/error/skip dan completion; kaitkan identitas metode HttpCase tepat dengan pemanggilan serta penyelesaian `browser_js`/mekanisme Chromium yang relevan. Bukti browser harus berasal dari jalur eksekusi aktual, bukan marker buatan test, keberadaan binary, hitungan generik atau log saja. Selector contoh fixture `/tc_service_test:TestBrowser.test_authenticated_web_client` harus dikonfirmasi terhadap parser Odoo 13 yang sebenarnya. Event diserialisasi terstruktur, dibatasi ukuran, berurutan, terikat run ID/selector, dengan penanda selesai dan disilang dengan exit code, state modul dan hasil test; duplikasi, event hilang, truncated, skip, mismatch atau browser tidak selesai gagal tertutup. Kanal terstruktur dan log/SQL tetap dikendalikan lingkungan tepercaya, bukan pengamat independen atau autentikasi terhadap kode jahat. TASK-001 harus membuktikan hook, ketersediaan hasil per test dan browser completion pada versi aktual; bila tidak dapat dibedakan, tetap UNKNOWN_ERROR.

**Kontrak:** tidak ada model, migrasi database, route atau API publik Odoo baru. CLI dan report eksisting dipertahankan; perubahan internal signature serta skema event ditentukan dan diuji setelah spike, bukan mengarang API upstream. Report hanya field allowlist tervalidasi: versi, identitas image dan digest manifest yang disahkan admin, sumber/revisi/hash aman, identitas test yang divalidasi, status dan hitungan, origin dan cleanup; jangan salin path arbitrer, log, screenshot, kredensial, token atau exception mentah. Penanganan transaksi test mengikuti Odoo; jangan mengubah business model. Jangan menambah retensi atau mematikan Ryuk. Upgrade tetap tidak dapat PASS.

## Traceability

Spec tidak memiliki FR ID; AC berikut adalah nomor stabil berdasarkan urutan delapan butir `.runtime/acceptance-criteria.md:5-12`, bukan ID yang diklaim ada di sumber.

| AC | Komponen | Tugas |
|---|---|---|
| AC-1 instalasi, native test dan jumlah | observer, runner, fixture | 001, 002, 003, 007 |
| AC-2 HttpCase dan browser | observer test, fixture browser | 001, 003, 007 |
| AC-3 identitas dan origin | arsip, observer, report | 001, 002, 005, 007 |
| AC-4 administrator | proses prasyarat, report | 005, 007 |
| AC-5 fail closed | evaluator, event, cleanup | 002–005, 007 |
| AC-6 paralel dan cleanup | lifecycle sesi | 004, 007 |
| AC-7 ringkasan aman | reporter | 005, 007 |
| AC-8 bukti aktual | dokumentasi, tester | 006, 007 |

BR-001–014 as-is tetap berlaku kecuali perubahan eksplisit verifikasi sukses; khusus BR-002/009/012 tidak dilemahkan. CRIT-001 ditangani 001–003, CRIT-002 oleh disiplin TDD/coverage dan 006, MAJ-001 oleh 004–007. Kriteria historis versi lain dan retensi bukan scope.

## Urutan tugas

Setiap tugas kode: RED test dahulu, GREEN minimum, refactor, jalankan regresi, catat perintah/hasil dan commit atomik pada branch non-main setelah hijau sesuai AGENTS.md. Permintaan saat ini tidak mengizinkan planner commit; developer perlu otorisasi tindakan commit terpisah. Bila tidak ada izin, catat gate commit tertunda; jangan mengklaim SDLC selesai. Semua modul Python baru/diubah harus ≥80% coverage masing-masing, dibuktikan laporan term-missing yang reproducible atau waiver coverage eksplisit owner; coverage belum tersedia/angka belum diketahui, bukan 0%. Unit/mock bukan pengganti integrasi. Gunakan dependensi coverage yang disetujui lingkungan; bila tidak tersedia, blocker bukan penggantian dengan jumlah test.

### TASK-001 — Spike API dan bukti, tanpa menyalakan PASS
- Target: `.runtime/dev-notes.md` untuk bukti; source Odoo 13 dalam image tepercaya untuk inspeksi; `.agents/skills/odoo-testcontainers/lib/runner.py`, `scripts/run_test.py`, `tests/fixtures/tc_service_test/tests/test_browser.py` sebagai titik integrasi kandidat. Tidak mengubah source produksi pada spike.
- Dependensi: persetujuan owner di `owner-approval.md`.
- **Triage aktual:** ekstrak selektif image dan path/simbol pada `.runtime/dev-notes.md` sudah tersedia; `13.0-20221005` adalah versi yang dinyatakan source, revisi commit dan kesetaraan filesystem runtime belum terbukti. Parser menerima sintaks selector secara statis, bukan bukti seleksi runtime. Hook `load_openerp_module` sendiri terlambat/tidak lengkap. Status TASK-001 tetap BLOCKED untuk implementasi PASS; jangan ulangi pencarian source seolah belum tersedia.
- **Spike developer, bukan tester:** pertama analisis source ekstrak dan buat harness/fixture sintetis di scratch tanpa mengubah kode produksi, Docker, jaringan atau resource bersama. Uji pemasangan observer sebelum import, modul yang sudah dimuat, subimport, dependensi transitif, path dinamis/zip, perubahan byte antara ukur/pakai, selector, zero/skip/error/subtest, browser tidak dipanggil/gagal/return, event hilang/duplikat/parsial. Catat perintah, hasil dan keterbatasan; uji sintetis hanya menolak atau mendukung kandidat, bukan membuktikan perilaku image runtime.
- Jika masih perlu perilaku Odoo aktual, ajukan **izin eksplisit terpisah** untuk spike runtime developer yang dibatasi: scope image/daemon, resource dan batas waktu, isolasi, cleanup berbasis ID yang dibuat, larangan menyentuh resource lain, ringkasan aman, kondisi abort dan penanggung jawab. Sebelum provisioning, administrator harus memverifikasi kapasitas host daemon aktual, sumber/digest dan kecocokan identitas image yang dipakai; tidak mengasumsikan laporan lama, trust owner atau inspeksi metadata sebagai penggantinya. Tanpa izin dan bukti, spike runtime NOT RUN. Jika disetujui, jalankan hanya eksperimen kandidat positif/negatif minimal untuk observer, bukan matriks TASK-007, penerimaan, atau bukti E2E tester. Hasilnya dapat mendukung review, tidak menghasilkan PASS atau APPROVED.
- **Keputusan minimum:** izinkan investigasi scratch non-Docker sekarang; runtime spike hanya setelah izin dan prasyarat di atas. Developer dokumentasikan titik pemasangan sebelum kode relevan, cakupan import dan deteksi yang tak terobservasi, pengikatan byte/TOCTOU dalam batas trust, serta kelengkapan event dan kasus negatif. Reviewer menilai bukti dan kode pada review ulang; reviewer tidak mensyaratkan TASK-007 sebelum APPROVED. Jika kelengkapan atau keamanan tak dapat dibuktikan, tetap `UNKNOWN_ERROR`, TASK-002/003 yang menyalakan PASS tertahan dan eskalasi ke planner/owner; tidak mengganti bukti dengan marker atau hitungan log.
- Setelah bukti kandidat memadai, TASK-002/003 mengikuti TDD; bukti spike bukan bukti penerimaan. Setelah review `APPROVED`, tester independen menjalankan TASK-007 beserta seluruh prasyatnya.

### TASK-002 — Origin aktual
- Target: `.agents/skills/odoo-testcontainers/lib/archive.py`, `lib/runner.py`, `scripts/run_test.py`, test terkait di `.agents/skills/odoo-testcontainers/tests/unit/`; file observer baru hanya bila TASK-001 membuktikan kebutuhan dan path didokumentasikan.
- Dependensi: 001; BR-004–006 dipertahankan. Implementasikan manifest serta observer terbukti, bandingkan setiap addon aktual dengan sumber terpilih; cakup dependensi image dan lokal. Urutan pemeriksaan harus menutup perubahan antara pengukuran dan pemuatan dalam batas trust yang dinyatakan; bila tidak dapat ditutup, non-PASS. Jangan menganggap daftar dependensi manifest target sama dengan daftar seluruh addon termuat.
- Verifikasi RED/GREEN: test cocok, mismatch, nama ganda, file diubah, symlink/zip/path dinamis, origin hilang, dependensi image tidak terinventarisasi dan event terpotong; semuanya selain cocok non-PASS. Jalankan `python3 -m unittest discover -s .agents/skills/odoo-testcontainers/tests/unit -v` dan coverage per modul.

### TASK-003 — Hasil native dan HttpCase
- Target: `.agents/skills/odoo-testcontainers/lib/runner.py`, `scripts/run_test.py`, fixture `tests/fixtures/tc_service_test/tests/test_browser.py`, test terkait `tests/unit/`; observer sesuai hasil 001.
- Dependensi: 001, 002. Integrasikan bukti selector serta identitas test, start/result/completion dan browser sukses sesungguhnya; browser test fixture sudah memakai login, navigasi, simpan, verifikasi DB. Izin portal saat ini hanya ORM: jangan klaim tes browser izin; tambahkan hanya jika izin UI relevan/tersedia. PASS hanya pada semua bukti valid, trust eksplisit, exit 0 dan state konsisten; upgrade tetap non-PASS. Install hanya boleh PASS bila kontraknya juga terbukti tanpa mengklaim test; scope penerimaan di sini integration/browser.
- Verifikasi RED/GREEN: test tepat, selector lain, nol/skip-only, mixed skip, assertion/error, browser gagal/tidak dipanggil, timeout, identitas palsu/tidak cocok, event duplikat/terpotong, exit/state bertentangan; semua kasus meragukan non-PASS. Jalankan unit lengkap dan coverage per modul. Skips campuran diperlakukan non-PASS demi fail closed sampai kontrak lebih spesifik disetujui.

### TASK-004 — Isolasi dan cleanup
- Target: `.agents/skills/odoo-testcontainers/lib/runner.py`, `lib/session.py`, `scripts/run_test.py`, test terkait `tests/unit/` dan `tests/integration/`.
- Dependensi: 002–003. Simpan handle/ID resource yang benar-benar dibuat sesi pada daemon yang sama; cleanup hanya menggunakan identitas tercatat dari proses pembuatan, bukan pencarian atau penghapusan berbasis label. Konfirmasi ketidakhadiran resource yang diketahui melalui inspeksi daemon tepercaya; jika create outcome tidak pasti, timeout, gagal inspeksi/hapus atau proses mati, `NOT_VERIFIED`/`CLEANUP_FAILED` dan non-PASS. Jangan mengklaim bukti independen atau menghapus resource tak dikenal. Tetap tolak keep-on-failure dan cleanup manual berbasis label.
- Verifikasi RED/GREEN: mock dua sesi, handle salah, create ambigu, timeout, delete/inspect gagal dan resource asing; tidak ada penghapusan resource asing. Bukti konkurensi Docker nyata hanya TASK-007.

### TASK-005 — Ringkasan aman dan prasyarat
- Target: `.agents/skills/odoo-testcontainers/lib/reporter.py`, `scripts/run_test.py`, `scripts/doctor.py` hanya bila diperlukan, test terkait `tests/unit/`.
- Dependensi: 002–004. Validasi allowlist dan ukuran sebelum serialisasi; simpan ringkasan aman saja. Hubungkan bukti administrator pada identitas image yang benar-benar di-pin dan daemon target; tanpa bukti yang cocok gate integrasi/browser non-PASS. Administrator memverifikasi kapasitas host daemon sebenarnya, sumber/digest manifest image Odoo/browser/PostgreSQL serta hubungan dengan ID image lokal; doctor lokal bukan substitusi. Bentuk mekanisme input bukti tidak ditentukan di spec: tentukan cara minimal bersama administrator, jangan menyimpan kredensial atau menganggap input pengguna bukti autentik. Jika hubungan image ID–digest atau identitas daemon tak dapat diverifikasi, BLOCKED. Output error sanitasi; jangan klaim sanitasi sempurna.
- Verifikasi RED/GREEN: bukti hilang/usang/tidak cocok, daemon remote, report write error, nilai berbahaya/panjang, rahasia dalam log/exception, cleanup tidak pasti; non-PASS dan tidak bocor. Pemeriksaan manual oleh admin tetap prasyarat, bukan klaim dapat diotomatisasi sepenuhnya.

### TASK-006 — Coverage, dokumentasi, review
- Target: `.runtime/dev-notes.md`, `.agents/skills/odoo-testcontainers/SKILL.md`, `.agents/skills/odoo-testcontainers/README.md`, test relevan.
- Dependensi: 002–005. Catat TDD per task, commit hijau jika diizinkan, hasil coverage ≥80% setiap modul Python baru/diubah, batas trust, konfigurasi, keterbatasan dan status upgrade. Jalankan `python3 -m unittest discover -s .agents/skills/odoo-testcontainers/tests/unit -v`; jalankan `python -m coverage run --source=<daftar_modul_yang_diubah> -m unittest discover -s .agents/skills/odoo-testcontainers/tests/unit` lalu `python -m coverage report -m --fail-under=80` serta periksa angka masing-masing modul, bukan hanya agregat; gunakan interpreter lingkungan yang memiliki coverage. Jika modul Odoo fixture tidak dapat diukur lewat unittest host, ukur pada proses Odoo dalam integrasi dengan alat yang sesuai atau minta waiver owner, jangan menghilangkan dari perhitungan. Reviewer audit seluruh diff dan temuan keamanan, bukan hanya regresi; laporkan CRIT-001/002 dan MAJ-001, proses scanner yang tidak tersedia dan sisa risiko. Tester menunggu `review-report.md` APPROVED.
- Verifikasi: laporan dan notes dapat direproduksi; review APPROVED adalah gerbang berikutnya, bukan asumsi rencana.

### TASK-007 — Tester: integrasi dan browser nyata
- Target: `.agents/skills/odoo-testcontainers/tests/integration/`, `.runtime/test-report.md`; dokumentasi bukti di `.runtime/` tanpa log mentah/screenshot.
- Dependensi: 006 dan review APPROVED; izin Docker eksplisit; administrator sebelumnya mencatat kapasitas host daemon sebenarnya serta sumber/digest image dan verifikasi kecocokan dengan ID image yang dipakai. Jika tidak ada, BLOCKED/NOT RUN. Gunakan skill Testcontainers, image Odoo 13 dengan Chromium dan websocket tepercaya, PostgreSQL terisolasi, fixture `tc_service_test`, selector yang dibuktikan TASK-001. Jalankan native serta browser sukses; kontrol negatif assertion, browser gagal, selector tidak ada, skip, timeout, origin salah/hilang, event tidak lengkap, kegagalan cleanup. Jalankan dua sesi benar-benar bersamaan; bandingkan ID DB, jaringan, container dan hasil, buktikan resource asing tetap ada; pastikan cleanup handle tercatat tanpa mengandalkan label. Skenario pembuatan ambigu memerlukan injeksi aman; bila tidak dapat dibuktikan, laporkan NOT VERIFIED, bukan PASS. Catat perintah konkret yang benar-benar dijalankan, versi, identitas image/digest dan bukti admin, sumber/revisi addon/dependensi, selector, jumlah/hasil, origin, isolasi dan cleanup dalam ringkasan aman. Unit bukan bukti integrasi.
- Verifikasi: setiap AC terpetakan dengan bukti aktual; tidak ada integrasi dijalankan pada tahap planner. Kegagalan infrastruktur retry sekali lalu human; defect ke developer, konflik spesifikasi ke analyst/planner. Cleanup gagal atau tidak pasti membuat keseluruhan non-PASS dan perlu pemeriksaan admin aman.

## Risiko, blocker, rollback

- [BLOCKER / TEKNIS] Source selektif sudah diperiksa; cakupan observer sebelum import, origin seluruh dependensi, byte/TOCTOU, integritas kanal dan event HttpCase runtime belum terbukti. Jika tak terbukti, tetap UNKNOWN_ERROR dan eskalasi, bukan pemalsuan marker atau hitungan log.
- [BLOCKER / ADMIN] Hubungan konten manifest list, manifest dan config telah diamati sesuai dev-notes; verifikasi administrator atas sumber/digest dan kecocokan image pada daemon sasaran, kapasitas host terkini, serta izin eksplisit Docker untuk kegiatan yang diminta belum tersedia. Trust owner bukan verifikasi independen provenance. Tester mencatat bukti aman dan kecocokan pada sesi.
- [BLOCKER / COVERAGE] Coverage per modul belum diketahui, bukan kegagalan terukur; environment review tidak memiliki `coverage`. Tidak ada waiver coverage sah. Perlu alat/waiver owner.
- [BLOCKER / COMMIT] Owner approval desain bukan izin commit. Developer perlu izin commit sesuai governance; planner tidak commit.
- Laporan tidak melindungi dari manipulasi kode tepercaya yang ternyata jahat, daemon palsu, penggantian filesystem bersamaan, atau terminasi mendadak. Tidak ada retensi bukti sensitif atau penghapusan resource berdasar label.
- Rollback kode per commit pada branch tugas; pertahankan fail-closed, report status non-PASS, dan jangan menyentuh resource yang kepemilikannya tidak terbukti. DB/container bersifat sementara; sisa resource diperiksa administrator secara independen.
- Maksimum tiga iterasi; dua kegagalan fix untuk defect sama atau konflik plan eskalasi; iterasi ≥2 hanya temuan terbuka dan invariants regresi. Owner saja menetapkan waiver eksplisit, status aktual tetap dicatat.
