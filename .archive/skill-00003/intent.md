Nama: Verifikasi andal addon Odoo 13 dengan Testcontainers

Masalah:
Hasil pengujian belum membuktikan addon yang dimuat, eksekusi browser, isolasi sesi, atau cleanup. Runner belum dapat menyatakan PASS secara tepercaya.

Hasil yang diharapkan:
Pengguna dapat menjalankan tes native dan browser pada addon uji khusus. Hasil PASS hanya diberikan jika asal addon, tes terpilih, hasil browser, dan cleanup terverifikasi.

Pengguna dan sistem terdampak:
Pengembang dan tester; skill odoo-testcontainers, Odoo 13, PostgreSQL, Chromium, serta Docker.

Batasan:
- Gunakan addon, dependensi, image, dan daemon tepercaya.
- Bukti hilang atau tidak konsisten tidak boleh menghasilkan PASS.
- Retensi log mentah dan screenshot belum diperlukan; simpan hanya ringkasan aman. Jika kelak diperlukan, tetapkan kebijakan terpisah sebelum penyimpanan.
- Jangan hapus resource Docker tanpa bukti kepemilikan.

Di luar cakupan:
Upgrade, versi Odoo lain, Git baseline, dan retensi container gagal.

Keputusan owner:
- Verifikasi origin addon aktual terhadap sumber terpilih serta identitas dan hasil HttpCase; bukti hilang, tidak cocok, atau tidak pasti tidak boleh PASS. Metode teknis ditentukan pada tahap desain.
- Sebelum integrasi, administrator Docker memverifikasi kapasitas host daemon serta sumber dan digest image; tester mencatat bukti dalam ringkasan aman.
- Keputusan ini tidak menyatakan persetujuan keseluruhan dokumen.