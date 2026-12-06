# Laporan verifikasi sementara `devps-cli`

Status pengembangan: **belum selesai**. Laporan ini mencatat bukti sementara, bukan penerimaan versi pertama.

- Perintah: `python3 -m unittest discover -s .devps/tests -q`.
- Lingkup: validasi CLI, konfigurasi, secret, setup dan jurnal, target workspace, command builder Odoo, selector runner, pemeriksaan ZIP serta SFTP menggunakan file sementara dan adapter palsu.
- Hasil terakhir: 291 tes lulus dengan Python 3.12.3 di luar sandbox. Termasuk test untuk kegagalan provisioning, perubahan target, inisialisasi database, readiness, dua workspace sintetis, pengaman restore dan opsi setup, menggunakan adapter palsu. Tes ini tidak membuktikan perilaku layanan Odoo atau Docker nyata.
- Pemetaan contoh test dan keterbatasan untuk AC-001–040 tersedia di `ac-unit-map.md`; semua referensi nama test di sana diperiksa terhadap berkas test. Pemetaan sebagian bukan kelulusan AC.
- Setiap modul sumber `.devps/src` selain `__init__.py` memiliki berkas unit test. Persentase coverage CLI belum diukur karena modul `coverage` tidak tersedia; keberadaan berkas test tidak membuktikan seluruh cabang atau fitur yang belum diimplementasikan telah diuji.
- Di sandbox, suite yang sama mengalami 10 kegagalan dan 25 error karena pemilik direktori sistem dipetakan sebagai `nobody`; pemeriksaan keamanan path kemudian menolak path sementara. Suite dijalankan ulang di luar sandbox dengan izin yang telah diberikan dan seluruh 234 tes lulus.
- `docker compose config -q` berhasil untuk template dan secret sintetis; pemeriksaan ini tidak memulai layanan atau membuktikan kesiapan daemon dan image.
- `python3 -m py_compile .devps/devps-cli .devps/src/*.py` berhasil pada kode saat dijalankan.
- Integrasi SSH terpisah menggunakan server localhost sementara, kunci dan ZIP sintetis: host key benar diterima dan transfer berhasil; host key salah ditolak. Proses dihentikan dan file sementara dibersihkan. Pengujian ini tidak memverifikasi instance sumber pengguna.
- Docker host dapat diakses di luar sandbox dan image Odoo 13/PostgreSQL 10 tersedia. Dengan izin pengguna, paket `uidmap` dan dependensi `libsubid4` dipasang; daemon rootless privat kemudian berhasil dimulai. Image PostgreSQL hasil salin cocok berdasarkan layer dan konfigurasi, tetapi container sintetis gagal start karena izin atau namespace; satu percobaan ulang menghasilkan hasil yang sama. Dua container sintetis dibersihkan berdasarkan ID-nya dari daemon privat. Image dan direktori privat dibersihkan setelah memverifikasi daemon terpisah, inventaris dan fingerprint image. Tidak ada container host yang diubah atau dihapus.
- Docker/Odoo/PostgreSQL nyata, isolasi egress, restore database dan koneksi dari VS Code belum dibuktikan. Tes palsu tidak menggantikan bukti tersebut.
- Owner menyetujui waiver terbatas atas hambatan pengujian integrasi Docker privat; lingkup, risiko dan tindak lanjut terdapat di `waiver.md`. Hasil aktual tetap tidak lulus/belum dijalankan dan fitur yang belum ada tidak tercakup waiver.
- Coverage Python addon Odoo: tidak berlaku karena tidak ada Python addon Odoo yang diubah. Tidak ada laporan mentah, screenshot, backup nyata atau kredensial yang disimpan.

Kriteria AC-001–040 belum dinyatakan lulus. Cakupan parsial meliputi penolakan target ambigu (AC-014/017), penyimpanan dan pemeriksaan secret (AC-024/025), diagnosis setup (AC-020/026/027), validasi selektor (AC-031), dan pemeriksaan arsip (AC-034/035). Kriteria yang mensyaratkan operasi layanan Odoo, beberapa workspace yang beroperasi, restore, kedua jalur akses, atau bukti integrasi tetap belum terpenuhi. Tes negatif atau unit saja tidak cukup untuk menyatakan seluruh skenario lulus.

| Kriteria | Status sementara | Bukti atau pekerjaan tersisa |
| --- | --- | --- |
| AC-001 | UNRUN | Jalur VS Code/devcontainer belum diuji. |
| AC-002 | UNRUN | Workflow SSH langsung belum diuji end-to-end. |
| AC-003 | PARTIAL | Pemeriksaan daemon dan pembuatan resource tersedia; kedua jalur dan operasi nyata belum diuji. |
| AC-004 | PARTIAL | Tes palsu akses daemon gagal; kedua jalur belum diuji. |
| AC-005 | PARTIAL | Start/stop dan pemeriksaan database, modul base serta port TCP tersedia; kesiapan aplikasi Odoo dan akses nyata belum dibuktikan. |
| AC-006 | PARTIAL | Penulisan eksklusif diuji; setup ulang layanan belum diuji. |
| AC-007 | PARTIAL | Start/stop, shell, addon dan debug diimplementasikan; perilaku pada layanan Odoo nyata belum diuji. |
| AC-008 | PARTIAL | CLI memanggil runner yang dirancang memakai database terisolasi; perilaku dan cleanup nyata belum dibuktikan. |
| AC-009 | PARTIAL | Status runner diuji dengan output palsu, belum bukti eksekusi nyata. |
| AC-010 | PARTIAL | Diagnosis awal diuji; setup belum lengkap. |
| AC-011 | PARTIAL | Tidak ada cleanup otomatis; siklus resource nyata belum diuji. |
| AC-012 | PARTIAL | Panduan dan redaksi ada; kedua jalur belum diverifikasi. |
| AC-013 | PARTIAL | Pemilihan konfigurasi diuji; konsistensi dua jalur belum. |
| AC-014 | PARTIAL | Konfigurasi tidak valid dan secret diuji dalam unit/CLI. |
| AC-015 | PARTIAL | Operasi Odoo, debug dan runner tes ada dengan keterbatasan; restore belum tersedia. |
| AC-016 | PARTIAL | Pembuatan resource baru, pendaftaran dan start/stop ada; layanan nyata belum diuji. |
| AC-017 | PARTIAL | Target ambigu diblokir; operasi resource lengkap belum ada. |
| AC-018 | PARTIAL | Preview dan jaringan tersedia; komponen lain belum selesai. |
| AC-019 | PARTIAL | Konflik jaringan diuji palsu; setup lengkap belum tersedia. |
| AC-020 | PARTIAL | Status parsial jaringan diuji palsu; setup lengkap belum tersedia. |
| AC-021 | BLOCKED | Setup seluruh komponen belum tersedia. |
| AC-022 | PARTIAL | `init --create` membuat dan mendaftarkan resource serta dapat meminta start; kesiapan layanan nyata belum dibuktikan. |
| AC-023 | PARTIAL | Preflight dan jurnal mencegah penggunaan ulang registrasi dan volume bernama; skenario layanan nyata belum diuji. |
| AC-024 | PARTIAL | Penyimpanan terpisah dan penerusan secret diuji dengan adapter palsu; layanan nyata belum diuji. |
| AC-025 | PARTIAL | Izin, input tersembunyi dan larangan overwrite diuji. |
| AC-026 | PARTIAL | Pemeriksaan OS/Docker/Compose/daemon diuji; kesiapan lengkap belum. |
| AC-027 | PARTIAL | Jalur kegagalan diuji; instalasi belum tersedia. |
| AC-028 | PARTIAL | Instalasi dan pemeriksaan status modul diuji dengan adapter palsu; asal addon dan integrasi nyata belum dibuktikan. |
| AC-029 | PARTIAL | Target yang belum terbukti diblokir; instalasi gagal nyata belum diuji. |
| AC-030 | PARTIAL | CLI meneruskan selector addon/kelas/metode ke runner; eksekusi dan bukti seleksi belum diverifikasi. |
| AC-031 | PARTIAL | Selector invalid dan file yang tidak terbukti diblokir. |
| AC-032 | BLOCKED | Restore database dan filestore belum ada. |
| AC-033 | PARTIAL | Tidak ada operasi overwrite; restore belum ada. |
| AC-034 | PARTIAL | Preview arsip tidak valid dan bukti kurang diblokir. |
| AC-035 | PARTIAL | Preview ZIP lokal/SSH dan staging privat, pemeriksaan kapasitas serta integritas file tercatat tersedia; restore target belum. |
| AC-036 | BLOCKED | Penghalang egress dan penonaktifan integrasi belum dibuktikan. |
| AC-037 | BLOCKED | Isolasi dan operasi multi-workspace nyata belum dibuktikan. |
| AC-038 | PARTIAL | Perintah remove menunjukkan target dan menolak penghapusan tanpa bukti kepemilikan; tindak lanjut manual diperlukan. |
| AC-039 | PARTIAL | Pemeriksaan dan pembuatan jaringan tersedia; setup lengkap belum. |
| AC-040 | BLOCKED | Odoo tanpa komponen opsional belum terbukti berjalan. |
