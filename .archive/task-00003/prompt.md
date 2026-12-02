# Task: Tambahkan Browser Testing ke Odoo Testcontainers Skill

Lanjutkan pengembangan skill `odoo-testcontainers` di workspace ini. Baca
`prompt.txt`, `SKILL.md`, README, dan implementasi yang sudah ada sebelum
melakukan perubahan.

## Tujuan

Tambahkan kemampuan pengujian antarmuka Odoo melalui browser otomatis yang
terisolasi dan dapat dijalankan oleh AI agent maupun pengguna melalui CLI.

Skill saat ini masih berupa prototipe. Jangan menganggap provisioning Odoo,
PostgreSQL, atau mode pengujian yang ada sudah berfungsi. Implementasikan
prasyarat yang diperlukan agar pengujian browser benar-benar dapat dijalankan.

## Dukungan awal

- Target awal: Odoo 13 Community.
- Verifikasi kompatibilitas browser, dependensi, dan opsi pengujian terhadap
  dokumentasi atau source code resmi Odoo 13.
- Utamakan `HttpCase` dan fasilitas native Odoo jika sesuai.
- Jika menggunakan Playwright atau browser terpisah, jelaskan alasan dan batas
  kompatibilitasnya. Jangan mengklaim kompatibilitas yang belum diuji.
- Rancang profil agar versi Odoo lain dapat ditambahkan tanpa mengubah inti
  runner, tetapi jangan mengklaim dukungan untuk versi yang belum diverifikasi.

## Kemampuan yang diminta

1. Menjalankan Odoo dan PostgreSQL dalam sesi terisolasi menggunakan
   Testcontainers.
2. Menjalankan browser headless yang dapat mengakses Odoo dalam jaringan sesi
   yang sama.
3. Menguji alur UI yang disediakan proyek, termasuk:
   - Membuka halaman login.
   - Login menggunakan akun yang dibuat khusus untuk pengujian.
   - Membuka menu atau halaman addon.
   - Mengisi dan menyimpan formulir.
   - Memverifikasi hasil yang terlihat atau perubahan data.
   - Menjalankan skenario izin akses jika proyek menyediakannya.
4. Mendukung pemilihan test atau tag secara eksplisit.
5. Menyimpan screenshot, log browser, dan informasi kegagalan. Simpan trace
   atau video hanya jika didukung oleh pendekatan yang dipilih.
6. Mendeteksi timeout, kegagalan browser, kegagalan assertion, dan kondisi
   ketika tidak ada test yang dijalankan.
7. Menjalankan beberapa sesi secara bersamaan tanpa nama resource, database,
   port, atau direktori laporan yang saling bertabrakan.
8. Membersihkan resource milik sesi setelah selesai, kecuali pengguna
   memilih `--keep-on-failure`.

## CLI

Tambahkan mode atau opsi yang konsisten dengan CLI yang sudah ada. Contoh:

```bash
python scripts/doctor.py \
  --repo /workspace/project \
  --odoo-version 13

python scripts/run_test.py \
  --repo /workspace/project \
  --odoo-version 13 \
  --module target_module \
  --mode browser \
  --test-tags /target_module:TestBrowser \
  --timeout 900
```  