# Spesifikasi perbaikan skill Odoo 13 — analisis

## Dasar kebutuhan dan cakupan

`.runtime/intent.md` terbaru berisi masalah, hasil yang diharapkan, batasan, dan keputusan owner; dokumen tersebut menjadi dasar analisis ini. Cakupan mencakup skill `.agents/skills/odoo-testcontainers`, uji unit, integrasi dan browser nyata untuk addon uji khusus pada Odoo 13, PostgreSQL dan Chromium. Upgrade, versi Odoo lain, Git baseline dan retensi container gagal di luar cakupan. Riwayat browser di bawah adalah konteks, bukan bukti penerimaan. Perubahan spesifikasi dan kriteria penerimaan ini belum dinyatakan disetujui owner.

## Kontrak hasil dan kepercayaan

- Gunakan hanya kode addon dan dependensi, image serta daemon Docker tepercaya. Sebelum integrasi, administrator Docker memverifikasi kapasitas host daemon serta sumber dan digest image; tester mencatat bukti verifikasi tersebut dalam ringkasan aman. Catat identitas dan digest image, versi, sumber dan revisi addon uji serta dependensinya. Verifikasi asal addon yang benar-benar dimuat terhadap sumber addon terpilih dan dependensinya; konflik, asal tidak cocok atau tidak dapat diverifikasi menggagalkan PASS. Daemon dan kode tepercaya tetap merupakan asumsi, bukan sandbox atau jaminan keamanan absolut.
- Verifikasi eksekusi test yang dipilih dan hasilnya: test yang benar-benar berjalan, jumlah dan kegagalan/skip, exit status dan bukti browser khusus HttpCase. Hitungan native generik, log saja, atau keberadaan Chromium tidak membuktikan browser berjalan. Nol test, skip saja, kegagalan, timeout, bukti hilang/tidak konsisten, atau origin tidak pasti tidak boleh PASS. Kegagalan cleanup atau status cleanup tidak pasti juga tidak boleh PASS.
- Pisahkan PostgreSQL, Odoo dan jaringan per sesi; uji sesi paralel serta pastikan cleanup hanya menyasar resource sesi yang dapat dibuktikan kepemilikannya. Label Docker dapat dipalsukan dan bukan otorisasi penghapusan. Proses mati mendadak, daemon gagal, dan resource hasil pembuatan tak pasti harus dilaporkan sebagai belum terverifikasi, bukan dianggap bersih.
- Bukti diagnosis dapat mengandung rahasia. Retensi log mentah dan screenshot belum diperlukan; simpan hanya ringkasan aman. Jika kelak diperlukan, tetapkan kebijakan terpisah yang disetujui sebelum penyimpanan, termasuk batas ukuran, lokasi, akses, retensi, penghapusan aman dan uji kegagalan. Jangan menjanjikan redaksi sempurna. Retensi container gagal di luar cakupan; jangan menonaktifkan Ryuk global.

## Keputusan owner dan desain

Owner menerima keputusan verifikasi origin addon aktual terhadap sumber terpilih, identitas dan hasil HttpCase, fail closed, tanggung jawab administrator Docker serta kebijakan ringkasan aman di atas. Metode teknis verifikasi ditentukan pada tahap desain. Keputusan ini bukan persetujuan keseluruhan dokumen.

## Riwayat dan status awal browser — belum selesai

Target: HttpCase native, Chromium headless dalam container Odoo pada jaringan sesi terisolasi, PostgreSQL terpisah. Proyek menyediakan test login dengan pengguna khusus, navigasi, formulir, verifikasi, serta izin bila ada. CLI memilih mode browser dan test/tag eksplisit. Simpan bukti kegagalan secara aman; jangan bocorkan rahasia. Jangan klaim PASS tanpa bukti test berjalan dan hasil terverifikasi.

Keputusan: utamakan HttpCase daripada browser eksternal; Odoo 13 menjalankan Chromium lokal melalui Chrome DevTools, bukan endpoint Playwright. Source resmi [common.py](https://github.com/odoo/odoo/blob/13.0/odoo/tests/common.py) mendeteksi google-chrome/chromium/chromium-browser, melewati test bila browser tidak ditemukan; websocket Python juga diperlukan. [config.py](https://github.com/odoo/odoo/blob/13.0/odoo/tools/config.py) mendefinisikan `--test-tags`, `--screenshots`, `--screencasts`. Tag native berformat `[-][tag][/module][:class][.method]`. Jangan anggap skip sebagai sukses browser. Tidak ada klaim dukungan versi lain.

Status: `--mode browser --browser-image IMAGE --test-tags SELECTOR` menjalankan native test dalam container Odoo dengan HTTP aktif. Image lokal disediakan pengguna; provisioning reproducible, preflight Chromium, ekstraksi screenshot, log browser, video, retensi kegagalan, profil versi, verifikasi hitungan browser dan origin belum diimplementasikan. Hitungan native umum bukan bukti browser; hasil sukses tetap UNKNOWN_ERROR. Log maupun gambar berpotensi mengandung rahasia; kebijakan saat ini menahan log mentah. `--keep-on-failure` tetap ditolak: Ryuk dapat menghapus container, cleanup manual belum memiliki inventaris terautentikasi. Jangan menonaktifkan Ryuk secara global sebagai solusi.
