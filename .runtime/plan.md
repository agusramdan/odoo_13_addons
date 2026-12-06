# Rencana Implementasi `devps-cli`

## Dasar dan Status

- Input: `intent.md`, `spec.md`, `acceptance-criteria.md`, `as-is-architecture.md`, `business-rules-extracted.md`, dan `devps-analysis.md` di direktori ini.
- Owner telah menerima keputusan per topik dan meminta penyusunan plan pada percakapan ini. Permintaan tersebut menjadi dasar untuk merencanakan kontrak yang dibahas; pertanyaan terbuka di bawah belum dianggap terjawab. Label draft lama pada input belum diubah dan tidak berarti pilihan teknis di bawah sudah disetujui.
- Target adalah Ubuntu 22.04/24.04, Odoo 13, kedua jalur akses SSH langsung dan VS Code Remote SSH dengan devcontainer, serta beberapa workspace. Upgrade Odoo, Git baseline, dan retensi container gagal di luar cakupan.
- Ini rencana, bukan izin untuk mengeksekusi setup pada VPS, mengubah SSH/firewall, menghapus data/resource, atau menggunakan instance sumber tanpa otorisasi tindakan yang sesuai.

## Arsitektur Usulan

Gunakan direktori `.devps/` sebagai rumah konfigurasi bersama non-rahasia, executable `devps-cli`, kode, template, dokumentasi dan tes milik fitur ini. Usulan struktur berikut adalah dasar implementasi yang dapat disesuaikan setelah pemeriksaan dependensi dan runtime, tanpa mengubah kontrak Owner:

```text
.devps/
  devps-cli                 # entry point
  config.example.yaml       # contoh non-rahasia
  config.yaml               # konfigurasi bersama non-rahasia
  src/                      # CLI, konfigurasi, target, adapter dan operasi
  tests/                    # unit dan integrasi terisolasi
  README.md                 # penggunaan dan batas operasional
```

Pisahkan parser/validasi dan perencanaan tindakan dari adapter filesystem, SSH, Docker/Compose dan Odoo agar kegagalan dapat diuji tanpa menyentuh host. Simpan status konfigurasi lokal dan secret per workspace di luar repository pada `~/.config/devps/` secara default; lokasi boleh diubah. Jangan memasukkan nilai secret ke argumen proses, konfigurasi bersama, laporan, atau output. Periksa pemilik dan izin file secret, termasuk symlink/path yang tidak aman, sebelum membaca atau menulis.

Jalur SSH host dan devcontainer menggunakan kontrak CLI dan identitas workspace yang sama, tetapi masing-masing menyelesaikan path dan akses daemon secara eksplisit. Sebelum operasi, ikat workspace ke lokasi kode, project layanan, daemon, database dan secret; kegagalan membuktikan target menghentikan operasi. Identitas dan label daemon yang dilaporkan adalah informasi diagnostik, bukan bukti autentikasi atau kepemilikan resource.

### Antarmuka yang direncanakan

Nama `setup` dan `init` mengikuti keputusan Owner. Nama lain adalah usulan untuk desain, bukan kontrak yang sudah disetujui:

```text
devps-cli setup [pilihan komponen]
devps-cli init [identitas workspace]
devps-cli workspace list|status|select|start|stop|remove
devps-cli odoo start|stop|init|install|update|test|debug|shell|restore
devps-cli doctor
```

`setup` memeriksa host dan hanya menerapkan perubahan yang dipilih dan diotorisasi. `init` menginisialisasi workspace, tidak melakukan setup host. `odoo init` menangani database Odoo. CLI menampilkan identitas target sebelum tindakan yang mengubah state. Operasi penghapusan data dan penggantian target restore dipisahkan dari operasi biasa; bila bukti kepemilikan atau prosedur recovery belum ditetapkan, implementasi harus menolak operasi tersebut, bukan mengandalkan label/nama.

## Keputusan Teknis dan Dependensi yang Belum Final

1. **Kepemilikan:** catat resource yang dibuat per workspace beserta identitas daemon dan resource sebagai bantuan audit. Catatan, label, nama dan daemon ID saja tidak membuktikan kepemilikan. Sampai mekanisme kepemilikan yang dapat diaudit disepakati dan diuji, cleanup destruktif diblokir dan resource dilaporkan untuk penanganan manual.
2. **Restore dan isolasi keluar:** pulihkan database dan filestore dalam lingkungan terisolasi tanpa akses jaringan keluar. Jangan mulai Odoo pada salinan sampai penghalang jaringan dan penonaktifan email, cron dan webhook dapat diverifikasi; jika tidak terbukti, hasil tetap blocked dan data dipertahankan untuk diagnosis sesuai kebijakan yang disepakati. Tetapkan format ZIP Odoo 13 yang diterima, cara membuat backup sumber SSH secara konsisten, penyimpanan sementara yang aman, kapasitas dan recovery parsial. Penggantian target tetap blocked sampai prosedur recovery dan otorisasi spesifik disepakati.
3. **Selector tes:** runner Testcontainers menerima `--test-tags` native untuk mode yang didukung; pemilihan file bukan kemampuan yang telah dibuktikan. Pilih mekanisme yang membuktikan file/fungsi terpilih atau laporkan blocked; jangan beralih diam-diam ke seluruh addon. `UNKNOWN_ERROR` tetap provisional.
4. **Runtime dan distribusi:** pilih bahasa, versi interpreter, parser konfigurasi, format final dan dependensi yang tersedia pada kedua jalur. Hindari bergantung pada Python 3.7 milik image Odoo jika CLI berjalan di host Ubuntu tanpa verifikasi. Putuskan cara instalasi CLI tanpa mengubah konfigurasi global secara diam-diam.
5. **Lingkungan dan akses:** konfirmasi OS aktual, batas jaringan, otorisasi Docker, DNS/TLS, lokasi kode per workspace dan kapasitas minimum. Docker socket memberikan hak istimewa terhadap host; tidak ada klaim sandbox terhadap daemon atau addon yang tidak tepercaya.
6. **Operasi pilihan:** detail reverse proxy, gateway AI, backup terpisah, penghapusan data dan matriks fitur editor belum diputuskan. Versi pertama harus menyediakan opsi proxy/AI ketika dipilih sesuai FR-020; jangan menganggap spesifikasi implementasinya final tanpa data yang diperlukan.

## Rencana Tugas

### TASK-001 — Kontrak dasar dan inventaris dependensi

- **Target:** `.devps/README.md`, `.devps/config.example.yaml`, `.devps/tests/` dan catatan `.runtime/`.
- **Dependensi:** tidak ada.
- Tentukan dan dokumentasikan format konfigurasi, versi runtime, exit status (`success`, `failed`, `blocked` dan hasil provisional), jenis target, aturan dua jalur, serta daftar perintah. Ikuti keputusan Owner untuk `.devps`, secret per workspace dan `setup`/`init`; jelaskan cara file konfigurasi bersama dan lokal diselesaikan.
- Periksa kemampuan aktual `.devcontainer/odoo-ctl.sh`, `.devcontainer/setup-vps.sh`, runner unit dan Testcontainers; jangan menggunakan ulang perilaku hapus Caddy atau test pada database development tanpa perubahan kontrak.
- **Verifikasi:** review contoh konfigurasi dan matriks perintah terhadap FR-001–FR-020; pastikan tidak ada secret atau asumsi VPS spesifik. Catat pilihan yang masih blocked.

### TASK-002 — Fondasi CLI, konfigurasi dan secret

- **Target:** `.devps/devps-cli`, `.devps/src/`, `.devps/config.yaml`, `.devps/config.example.yaml`, `.devps/tests/`.
- **Dependensi:** TASK-001.
- Implementasikan parser, `--help`, validasi konfigurasi, target eksplisit dan output aman; hanya gunakan subprocess dengan argumen terpisah, bukan interpolasi shell untuk input pengguna. Validasi nama/path, kebijakan override, dan error sebelum mutasi. Atur penyimpanan lokal secret terpisah per workspace, default `~/.config/devps/`, input tanpa echo dan pemeriksaan izin/kepemilikan sebelum akses.
- **Verifikasi:** unit dan tes CLI pada direktori sementara untuk konfigurasi valid/hilang/ambigu, path berbahaya, secret per workspace, izin terlalu terbuka, input tanpa echo dan redaksi output (AC-012–014, AC-024–025).

### TASK-003 — `doctor` dan `setup` VPS

- **Target:** `.devps/src/`, `.devps/tests/`, `.devps/README.md`.
- **Dependensi:** TASK-002.
- Deteksi Ubuntu 22.04/24.04, Docker Engine, Compose, daemon, izin, SSH, firewall, kapasitas dan konflik. Rencanakan komponen dan hak akses sebelum menjalankan perubahan yang diotorisasi. Sediakan langkah instalasi Docker/Compose, jaringan workspace, opsi reverse proxy dan AI; tidak otomatis mengubah akses, SSH, firewall atau konfigurasi layanan yang sudah ada. Laporkan setiap langkah dan kegagalan parsial.
- **Verifikasi:** tes dengan adapter palsu untuk sistem yang didukung/tidak, binary ada tetapi daemon tidak tersedia, izin ditolak, konflik, instalasi dibatalkan, serta komponen opsional tidak dipilih (AC-003–004, AC-010, AC-018–021, AC-026–027, AC-039–040). Validasi integrasi hanya pada host/VM terisolasi yang diotorisasi.

### TASK-004 — Inisialisasi dan lifecycle multi-workspace

- **Target:** `.devps/src/`, `.devps/` template Compose yang diperlukan, `.devps/tests/`.
- **Dependensi:** TASK-002, TASK-003.
- Implementasikan `init`, daftar/status/pilih dan start/stop layanan dengan pemetaan workspace ke kode, Compose, database, filestore dan secret tersendiri. `init` memeriksa setup tanpa mengubah host secara implisit. Atasi tabrakan nama, path, port dan daemon; rerun harus mempertahankan data. Hapus workspace tidak menghapus database/filestore secara otomatis; mekanisme hapus resource bergantung keputusan kepemilikan.
- **Verifikasi:** uji dua workspace, isolasi target, akses dari dua konteks path, konfigurasi bentrok, rerun dan status readiness; uji bahwa tanpa bukti kepemilikan tidak ada penghapusan (AC-001–006, AC-016–017, AC-022–023, AC-037–038).

### TASK-005 — Operasi Odoo dan addon

- **Target:** `.devps/src/`, `.devps/tests/`, `.devps/README.md`.
- **Dependensi:** TASK-004.
- Implementasikan start/stop Odoo, init database, shell, debug, install dan update addon dengan target terikat ke workspace. Bandingkan perilaku dengan `odoo-ctl.sh`, termasuk argumen debug yang saat ini meragukan; verifikasi kontrak Odoo 13 sebelum menyalin perintah. Tampilkan workspace/daemon/database/addon sebelum mutasi dan buktikan status instalasi, bukan hanya exit code.
- **Verifikasi:** unit tes pemetaan argumen dan penolakan target salah, serta integrasi Odoo 13 pada database disposable untuk init/install/update/shell/start/stop/debug (AC-007, AC-015, AC-028–029). Simpan hanya ringkasan aman.

### TASK-006 — Tes Odoo dan selector

- **Target:** `.devps/src/`, `.devps/tests/`, `.devps/README.md`.
- **Dependensi:** TASK-004, TASK-005.
- Sediakan test pada database/container terisolasi; dukung selector native yang sesuai runner dan mekanisme pemilihan file/fungsi yang dapat dibuktikan. Validasi mode, selector dan test yang ditemukan; bila pemetaan file atau eksekusi tidak dapat dibuktikan, blocked. Pertahankan `UNKNOWN_ERROR`, gagal, skipped, unrun dan status cleanup secara terpisah.
- **Verifikasi:** tes seleksi satu file, satu metode, tidak ada tes, selector tidak valid/tidak didukung, dan `UNKNOWN_ERROR`; gunakan bukti independen yang sesuai untuk klaim eksekusi (AC-008–009, AC-030–031). Pastikan tidak menyentuh database development bersama.

### TASK-007 — Restore ZIP lokal dan sumber SSH

- **Target:** `.devps/src/`, `.devps/tests/`, `.devps/README.md`.
- **Dependensi:** TASK-002, TASK-004 dan keputusan terbuka nomor 2.
- Validasi sumber yang diotorisasi, ZIP database+filestore, identitas, kompatibilitas yang dapat dibuktikan dan kapasitas. Batasi extraction dan path, tolak input berbahaya, lindungi secret dan file sementara, serta jangan menimpa target; restore ke database baru. Sumber SSH harus menghasilkan snapshot konsisten dan diproses melalui validasi yang sama. Terapkan penghalang integrasi keluar sebelum database hasil restore dapat berjalan; bila tidak terbukti, jangan klaim siap. Recovery parsial dan penggantian target memerlukan desain dan otorisasi yang disepakati.
- **Verifikasi:** uji ZIP valid/tidak lengkap/berbahaya, kapasitas kurang, source SSH gagal/tidak sah, database atau filestore target ada, kegagalan parsial, cleanup sementara, serta pembuktian email/cron/webhook terblokir sebelum akses; uji integrasi hanya dengan data sintetis dan lingkungan terisolasi (AC-032–036).

### TASK-008 — Dokumentasi, review dan penerimaan

- **Target:** `.devps/README.md`, dokumentasi yang diperlukan dan `.runtime/` laporan.
- **Dependensi:** TASK-001–007; bagian yang blocked tetap dilaporkan.
- Dokumentasikan kedua jalur, setup, workspace, operasi Odoo, pilihan selector, restore, kredensial, diagnosis, batas Docker dan cleanup. Review keamanan target, akses data, secret, subnet/port dan operasi destruktif; review diff dan tes sebelum verifikasi final.
- Buat matriks AC-001–040 dengan bukti per jalur dan per jenis tes. Jalankan unit serta integrasi/DB/browser yang relevan sesuai risiko dan alat yang tersedia. Uji dua workspace pada VPS/VM terisolasi yang disetujui; jangan menganggap simulasi lokal membuktikan akses VS Code atau SSH nyata. Catat tidak berlaku, failed, skipped, unrun, blocked dan provisional secara terpisah. Catat cleanup beserta bukti atau status tidak terverifikasi.
- **Verifikasi:** `.runtime/review-report.md` dan `.runtime/test-report.md` berisi revisi yang diperiksa, perintah, lingkungan, hasil, batas bukti, blocker dan waiver jika ada. Coverage 80% addon Python **tidak berlaku** jika tidak ada Python addon yang berubah; uji kode CLI tetap diperlukan sesuai risiko.

## Peta Persyaratan ke Tugas

| Kebutuhan | Tugas | Kriteria |
| --- | --- | --- |
| Dua akses, Docker dan layanan | 002–005, 008 | AC-001–006, AC-015, AC-037 |
| Operasi dan pengelolaan workspace | 004–005 | AC-007, AC-016–017, AC-022–023, AC-028–029, AC-037–038 |
| Konfigurasi dan secret | 001–002 | AC-012–014, AC-024–025 |
| Setup, diagnosis dan opsi komponen | 003–004 | AC-010, AC-018–021, AC-026–027, AC-039–040 |
| Bukti tes, isolasi dan selector | 006, 008 | AC-008–009, AC-030–031 |
| Restore dan pencegahan efek keluar | 007 | AC-032–036 |
| Kepemilikan, cleanup dan keamanan | 002–004, 007–008 | AC-011–012, AC-017, AC-019, AC-038 |

## Urutan, Gate dan Risiko

Urutan dasar: TASK-001 → TASK-002 → TASK-003 → TASK-004 → TASK-005 → TASK-006; TASK-007 bergantung pada TASK-004 dan keputusan restore, lalu TASK-008 meninjau seluruh hasil. Jangan menyamakan mock dengan bukti integrasi nyata, dan jangan melakukan tes destruktif pada VPS bersama atau instance sumber yang belum diotorisasi.

Risiko utama adalah kendali Docker terhadap host, pemilihan target salah, paparan data/secret, restore yang menjalankan integrasi keluar, serta cleanup tanpa bukti kepemilikan. Pengaman utama adalah target eksplisit, pemeriksaan sebelum mutasi, default non-destruktif, pemisahan data dan bukti, serta status blocked saat pengaman tidak dapat dibuktikan. Tidak ada waiver atau otorisasi tindakan destruktif yang diasumsikan dari persetujuan plan.

## Keputusan Owner

- Dalam percakapan setelah plan dibuat, Owner menerima urutan implementasi bertahap dan usulan mencatat resource per workspace tanpa menganggap catatan tersebut sebagai bukti yang cukup untuk penghapusan otomatis.
- Owner menerima usulan restore dalam lingkungan tanpa akses jaringan keluar, dengan hasil tetap blocked jika isolasi dan penonaktifan integrasi tidak dapat diverifikasi. Rincian teknis, kebijakan penyimpanan data diagnosis, dan otorisasi tindakan terkait masih harus ditetapkan.
