# Spesifikasi draft — odoo-testcontainers

Status: DRAFT; persetujuan sebelumnya tidak menyetujui penyelarasan atau perubahan kebutuhan ini. Task: `agent`. Sumber kebutuhan: `.runtime/prompt.md`; `.runtime/intent.md` tidak diubah. Lokasi source `.agents/skills/odoo-testcontainers/`; PostgreSQL 10 pada contoh prompt. Browser test dikecualikan Owner; Docker sintetis diizinkan.

## Tujuan dan cakupan
Skill portabel beserta CLI mandiri untuk menjalankan pengujian addon Odoo 13 Community yang terisolasi memakai Testcontainers, PostgreSQL dan tes native Odoo. Dukungan versi lain hanya melalui profil dan baru diklaim setelah diverifikasi. Seluruh kemampuan dan deliverable prompt §§4–19 dan 21–22 tetap dalam cakupan usulan; tidak ada penyempitan diam-diam.

- Doctor fail-closed, discovery repository/manifest tanpa eksekusi kode, konfigurasi tervalidasi dengan prioritas CLI > repo > profil > default; versi yang tidak pasti harus eksplisit.
- Mode install, integration, upgrade dengan baseline eksplisit dan database yang sama, smoke, security dengan tes proyek yang eksplisit; jangan menyamakan instalasi dengan pengujian keamanan atau upgrade.
- Sesi unik, database `test_odoo{version}_{module}_{run_id}` aman dan sesuai batas PostgreSQL, network/containers/volume terisolasi berlabel, mount terbatas read-only, batas resource, readiness, tanpa port database host secara default. Catat ID resource aktual; nama/label saja bukan bukti keamanan terhadap pengguna daemon lain.
- Verifikasi exit, inisialisasi, state modul, jumlah tes dan kegagalan dari bukti native; nol tes integration adalah `NO_TESTS_EXECUTED`, jumlah tak diketahui jangan dikarang. Status tes dan cleanup terpisah.
- Klasifikasi dan fingerprint kegagalan; retry terbatas hanya setelah perubahan kondisi yang dibenarkan; assertion tidak di-retry otomatis. Cleanup hanya sesi terpilih dengan bukti kepemilikan; dukung interupsi, timeout, orphan dan keep-on-failure.
- Laporan JSON, JUnit, log, diagnostik, lingkungan dan Markdown per run; dokumentasi `.runtime/testing/`; redaksi rahasia. Jangan ubah source proyek di luar direktori laporan yang ditetapkan.
- Uji unit bermock Docker, uji Docker nyata dengan addon sintetis, skenario gagal dipilih eksplisit, dokumentasi bootstrap, distribusi dan integrasi agent. Kontrak CLI dan file mengikuti prompt kecuali ada persetujuan perubahan.

## Temuan dan risiko
- Perubahan material terhadap prompt Git: hanya direktori source `.agent/skills/` menjadi `.agents/skills/`. Skill parsial sudah berada di lokasi baru; ini tidak menetapkan direktori instalasi/discovery Hermes atau Codex.
- Laporan `.runtime/testing/independent-report.md` mencatat probe Docker nyata Odoo 13/PostgreSQL 10: sukses, assertion gagal dan nol tes terdeteksi; 19 unit lulus saat itu. `.runtime/testing/developer-upgrade-report.md` mencatat 20 unit dan probe upgrade baseline direktori pada DB yang sama. Ini bukti parsial bertanggal, bukan penerimaan atau verifikasi ulang keadaan saat ini; laporan lama masih menyebut path `.agent/`.
- Laporan independen menyatakan gate NOT ACCEPTED; smoke/security, concurrency menyeluruh, cleanup abnormal/manual, reporting dan distribusi belum lengkap atau belum terverifikasi. Laporan awal mencatat sesi paralel, tetapi tidak membuktikan seluruh isolasi maupun memenuhi U06. Image lokal bertag belum membuktikan provenance/digest. Venv dan dependensi tercatat tersedia pada saat probe, bukan jaminan lingkungan kini.
- Disk `/workspace` tersisa sekitar 21 GB; memori available sekitar 3.8 GiB saat observasi, swap hampir penuh. Concurrency membutuhkan pembatasan; kapasitas dapat berubah.
- Docker daemon bersifat akses setara infrastruktur istimewa; container bukan sandbox addon tak tepercaya. DevPod/Coder dapat menggunakan daemon host berbeda sehingga bind path harus dapat diakses daemon. Jangan mount socket ke Odoo, gunakan VM terisolasi untuk kode tidak tepercaya.
- Output/log addon bisa mengandung rahasia dan dapat memalsukan ringkasan; redaksi serta tingkat kepercayaan bukti harus dinyatakan. Ketidakpastian counts, cleanup dan timeout daemon harus fail-closed dan direkonsiliasi.
- Panduan Odoo: tes native harus didaftarkan untuk discovery Odoo 13, test class/tag relevan diverifikasi terhadap versi; hanya modul terinstal dapat menjalankan tes. `HttpCase` browser memerlukan dependensi browser, tidak dibuktikan instalasi addon. Manifest demo harus sesuai konvensi dan deklarasi dependensi.

## Inventaris implementasi aktual (inspeksi statis, bukan hasil uji)
- Seluruh source skill belum terlacak Git. `SKILL.md` masih menunjuk `.agent/skills/` dan memuat hasil historis; lokasi aktual mengikuti prompt `.agents/skills/`.
- `scripts/run_test.py` hanya menerima install/integration/upgrade, baseline direktori, bukan Git ref; smoke/security, opsi tag dan retry belum tersedia. Upgrade belum dapat PASS karena efek migrasi belum dibuktikan; semua hasil sukses akhir diblokir `trusted=False`, walaupun bukti provisional dapat berbeda. Kode menggunakan arsip addon dalam container, bukan mount read-only.
- Doctor memeriksa sebagian prasyarat, belum memory, seluruh konfigurasi/kompatibilitas PostgreSQL; konfigurasi hanya subset dan hard-coded Odoo 13/PostgreSQL 10, belum profil versi. Network internal dan limit resource hard-coded; label project/git-branch belum diterapkan.
- Cleanup manual sengaja dinonaktifkan, `--keep-on-failure` ditolak; timeout/cleanup abnormal dan kepemilikan belum terbukti. Laporan memakai JUnit sintetis tingkat sesi dan placeholder log, bukan log teredaksi; katalog diagnosis/fingerprint/retry dan provenance lengkap belum ada.
- Struktur yang diminta belum lengkap: README, CHANGELOG, pyproject, bootstrap, diagnose, konfigurasi profil, template dan references tidak ditemukan. Unit/integration ada namun tidak dijalankan pada analisis ini. Klaim 33 unit dan 2 skip dalam SKILL.md adalah historis, bukan status terkini.

## Inkonsistensi yang ditemukan sebelum penyelarasan draft ini
- AC-01 masih meminta persetujuan penyimpangan lokasi tanpa menyebut path terbaru; source `.agents/skills/` kini sesuai prompt, sementara instalasi agent tetap perlu diverifikasi.
- Test plan menyatakan kasus selain U08 NOT RUN hingga ada bukti; laporan independen dan developer mencatat hasil parsial nyata, bukan kelulusan seluruh U01–U07. Status kasus perlu direkonsiliasi tanpa menghapus kegagalan atau mengklaim penerimaan.
- Sebelum penyelarasan, U07 meminta verifikasi HttpCase dan U08 mengusulkan browser test. Owner kini mengecualikan keduanya; statusnya NOT RUN, bukan PASS. Pengecualian verifikasi tidak menghapus kebutuhan dukungan HttpCase dalam prompt; keputusan gate dan waiver tidak diasumsikan.
- Test plan meminta izin eksplisit sebelum uji, sementara Docker sintetis sudah diizinkan; cakupan unduhan/build dan batas resource masih perlu klarifikasi. Laporan probe lama memakai `.agent/`; perintah historis tidak otomatis berlaku pada path baru.

## Keputusan Owner terbaru
- Seluruh cakupan dikerjakan sekaligus.
- Unduhan image dan build Docker diizinkan; default Odoo 13 dan PostgreSQL 10. Batas CPU, memori dan concurrency belum ditentukan.
- Instalasi dan discovery skill mendukung Hermes dan Codex; verifikasi aktual tetap diperlukan.

## Pertanyaan untuk Owner sebelum persetujuan
1. Apakah ada image atau digest wajib selain default versi Odoo 13 dan PostgreSQL 10?
2. Apakah ada batas CPU, memori, concurrency atau waktu untuk Docker?
3. Bagaimana kebijakan trust addon/config, baseline Git, retensi laporan dan dukungan DevPod/Coder?
4. Apakah concurrency dibatasi per proses atau perlu koordinasi eksternal? Adakah batas tambahan untuk lokasi laporan?

Browser test dan verifikasi `HttpCase` dikecualikan; keduanya NOT RUN, bukan PASS. Keputusan gate dan waiver tidak diasumsikan.
