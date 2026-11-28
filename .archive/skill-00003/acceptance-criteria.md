# Kriteria penerimaan — verifikasi addon Odoo 13

Dasar kebutuhan: `.runtime/intent.md` terbaru. Perubahan kriteria ini belum dinyatakan disetujui owner. Semua kriteria berikut belum diverifikasi; status historis bukan penerimaan. Lingkup hanya addon uji khusus, Odoo 13, PostgreSQL dan Chromium dengan kode, dependensi, image dan daemon tepercaya.

- [ ] Unit test relevan lulus; integrasi nyata menginstal addon uji khusus dan menjalankan test terpilih pada PostgreSQL/Odoo 13 terisolasi, dengan hasil dan jumlah aktual dibuktikan.
- [ ] HttpCase nyata menggunakan Chromium headless berjalan pada addon yang sama: login pengguna khusus, navigasi, formulir, simpan dan verifikasi; izin diuji bila tersedia. Identitas dan hasil HttpCase terpilih diverifikasi; bukti spesifik browser membedakannya dari test native generik.
- [ ] Identitas/sumber/revisi addon dan dependensi serta identitas/digest image dicatat; asal addon yang benar-benar dimuat diverifikasi cocok dengan sumber terpilih. Konflik atau origin tidak diketahui tidak PASS.
- [ ] Sebelum integrasi, administrator Docker memverifikasi kapasitas host daemon serta sumber dan digest image; tester mencatat bukti verifikasi dalam ringkasan aman. Bukti tidak tersedia atau tidak konsisten tidak menghasilkan PASS.
- [ ] Hasil, exit status dan bukti eksekusi konsisten; assertion gagal, browser gagal, timeout, nol test, skip saja, bukti hilang/tidak konsisten, kegagalan atau ketidakpastian infrastruktur/cleanup tidak menghasilkan PASS. Asumsi kepercayaan dan keterbatasan bukti dinyatakan.
- [ ] Dua sesi nyata bersamaan memiliki DB, jaringan dan resource terpisah; cleanup berhasil tanpa menyentuh resource lain. Kegagalan cleanup dan pembuatan resource tak pasti dilaporkan eksplisit; label saja bukan bukti kepemilikan.
- [ ] Hanya ringkasan aman disimpan; retensi log mentah dan screenshot belum diperlukan. Jika kelak diperlukan, kebijakan terpisah harus disetujui sebelum penyimpanan, mencakup batas ukuran, lokasi, akses, masa simpan, penghapusan dan pengujian kegagalan. Retensi container gagal di luar cakupan; tidak ada klaim keamanan absolut.
- [ ] Tester mencatat perintah, versi/digest, sumber addon, hasil aktual dan bukti eksekusi, origin, isolasi, cleanup pada tugas; kegagalan dipertahankan tanpa membocorkan rahasia. Unit/mock tidak menggantikan integrasi atau browser nyata.

Upgrade, versi lain, Git baseline dan retensi container gagal di luar cakupan. Penerimaan memerlukan seluruh kriteria wajib terverifikasi; hanya owner dapat memberi waiver eksplisit dengan status aktual dan tindak lanjut terpisah.

## Keputusan owner dan desain

Owner menerima keputusan yang tercermin pada kriteria origin addon aktual, identitas dan hasil HttpCase, fail closed, verifikasi administrator Docker dan ringkasan aman. Metode teknis ditentukan pada tahap desain; keputusan ini bukan persetujuan keseluruhan dokumen.

## Riwayat kriteria browser

Butir historis berikut dibaca sesuai cakupan dan kebijakan bukti di atas; bukan kewajiban menyimpan artefak atau mendukung versi lain.

- [ ] Browser HttpCase Odoo 13 sungguh berjalan headless pada sesi jaringan terisolasi; test login, navigasi, simpan, verifikasi dan izin bila tersedia berjalan nyata.
- [ ] `--mode browser` dan selector memilih test dengan tepat; skip atau nol test tidak PASS.
- [ ] Diagnosis kegagalan tersedia sebagai ringkasan aman; timeout/assertion/browser error terklasifikasi. Log mentah dan screenshot tidak diretensi.
- [ ] Sesi paralel terisolasi; cleanup tidak menyentuh resource lain. Retensi container gagal di luar cakupan, bukan kriteria penerimaan.
- [ ] Profil versi terpisah; hanya Odoo 13 yang diklaim setelah diverifikasi.
- [ ] Semua kriteria dibuktikan eksekusi nyata; origin, integritas laporan dan batas kepercayaan terdokumentasi.

Status: semua kriteria browser NOT RUN / belum diimplementasikan. Selector CLI parsial tersedia untuk integration/upgrade; ini bukan penerimaan browser.
