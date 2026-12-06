# Analisis Usulan `.devps` dan `devps-cli`

Status: draft untuk ditinjau Owner. Pengguna mengonfirmasi `.devcontainer/odoo-ctl.sh` sebagai CLI pembanding dan memprioritaskan pengelolaan workspace. Tidak ada implementasi atau pengujian baru yang dilakukan pada tahap analisis.

## Tujuan

Developer memilih dan mengonfigurasi lingkungan development VPS melalui `.devps`, lalu menggunakan satu CLI yang sama dari SSH langsung dan terminal devcontainer. CLI membantu memahami target aktif, menyiapkan dan mengoperasikan lingkungan, serta memperoleh status yang dapat dipercaya. Konfigurasi harus dapat disesuaikan tanpa mengandalkan domain, kredensial, atau path VPS tertentu dalam source.

## Perbandingan Kemampuan

| Area | `odoo-ctl.sh` saat ini | Usulan `devps-cli` |
| --- | --- | --- |
| Target dan konfigurasi | Menggunakan project Compose dari container saat ini dan `ODOO_DB` atau `odoo_dev`. | Memilih dan menampilkan konfigurasi serta target workspace/daemon/database secara jelas; validasi sebelum digunakan. |
| Pemeriksaan lingkungan | Tidak menyediakan perintah status atau diagnosis. | Pemeriksaan prasyarat, akses daemon tepercaya, konfigurasi, layanan dan penyebab status belum siap. |
| Odoo | `start`, `stop`, `init`, `debug`, `update`, `test`, `shell`. | Menyediakan kemampuan setara sesuai fitur yang disetujui, dengan pemilihan target yang jelas dan hasil yang jujur. Jalur debug saat ini memerlukan verifikasi. |
| SSH langsung | Mengandalkan identitas container saat ini (`docker inspect $(hostname)`), sehingga tidak terbukti bekerja di host via SSH. | Mendukung operasi yang disepakati melalui kedua jalur tanpa asumsi bahwa shell host berada dalam container. |
| Tes | `test` menggunakan database development terpilih. | Memilih jenis tes yang disetujui dan menggunakan lingkungan tes terisolasi; hasil provisional, gagal, dan blocked tidak diubah menjadi PASS. |
| Resource dan data | Tidak mendefinisikan mekanisme kepemilikan resource atau backup. | Menampilkan target dan status; tidak menghapus resource tanpa bukti kepemilikan. Backup/restore adalah usulan tambahan yang memerlukan keputusan lingkup dan kontrak keselamatan. |

Bukti: `.devcontainer/odoo-ctl.sh:4`, `:28`, `:40`, `:44`, `:51`, `:58`; `.devcontainer/devcontainer.json:3`, `:27`; `.devcontainer/docker-compose.yml:81`. Perilaku di atas berasal dari pembacaan source, belum diuji di VPS.

## Usulan Kontrak Fungsional

1. **Konfigurasi:** `.devps` menjadi lokasi konfigurasi dan dokumentasi proyek. Developer dapat membuat atau memilih konfigurasi, memeriksanya sebelum dipakai, dan mengetahui sumber nilai serta target aktif. Pemisahan konfigurasi bersama dan rahasia lokal perlu ditentukan; rahasia tidak boleh muncul dalam output atau file yang dilacak.
2. **Diagnosis:** CLI memberi ringkasan kesiapan workspace, Docker/Compose, layanan dan dependensi. Kegagalan izin, koneksi, konfigurasi atau bukti menghasilkan status gagal/blocked yang dapat ditindaklanjuti.
3. **Operasi Odoo dan workspace:** CLI menyediakan fungsi yang disetujui dari kontrol saat ini dan menampilkan workspace, daemon, database dan modul yang akan dipengaruhi. Operasi pada data, layanan host, konfigurasi SSH/firewall atau resource yang sudah ada membutuhkan otorisasi yang berlaku dan tidak terjadi secara diam-diam.
4. **Verifikasi:** CLI dapat memanggil workflow tes yang disetujui pada lingkungan terisolasi, menyimpan ringkasan aman, dan mempertahankan hasil aktual. Testcontainers saat ini melaporkan `UNKNOWN_ERROR` pada eksekusi sukses; jangan mengubahnya menjadi PASS. Tidak menyimpan log mentah atau screenshot.
5. **Pengelolaan workspace:** Developer dapat membuat atau mendaftarkan workspace development, melihat daftar dan status, memilih workspace aktif serta menjalankan dan menghentikan layanan yang terkait. Identitas workspace, lokasi, daemon, database dan resource terkait harus terlihat sebelum operasi; workspace yang tidak dapat dibedakan secara aman tidak boleh dioperasikan. Persistensi dan dampak start/stop harus dijelaskan. Penghapusan workspace atau datanya memerlukan aturan kepemilikan dan otorisasi; cakupan penghapusan belum diputuskan.
6. **Keamanan resource:** CLI mengidentifikasi resource yang dibuat dan melaporkan cleanup; tidak menghapus resource tanpa bukti kepemilikan memadai. Nama dan label saja tidak cukup; jika bukti tidak tersedia, laporkan resource yang memerlukan tindak lanjut manual.
7. **Konsistensi dua jalur:** Konfigurasi dan target yang dipilih dapat dipahami dari SSH langsung maupun terminal devcontainer; perbedaan path, akses socket dan daemon didiagnosis sebelum operasi, bukan diasumsikan setara.
8. **Setup VPS:** CLI menyediakan pemeriksaan prasyarat dan setup komponen host yang dipilih, dengan `.devcontainer/setup-vps.sh` sebagai sumber kemampuan yang perlu dievaluasi. Perubahan host dan hak akses ditampilkan sebelum dilakukan; konfigurasi dan layanan yang sudah ada diperiksa untuk konflik. Docker/Compose, akses developer, network, reverse proxy dan gateway AI dapat dipilih sesuai keputusan Owner. Hasil parsial tidak disebut siap dan secret tidak ditampilkan.
9. **Pembagian opsi:** `devps-cli setup` untuk persiapan VPS; `devps-cli init` untuk inisialisasi workspace. `init` tidak secara implisit melakukan setup host. Perintah `init` ini berbeda dari `odoo-ctl init` yang menginisialisasi modul base di database.

Selain opsi `setup` dan `init`, nama subperintah, format file, cara instalasi CLI, mekanisme ownership dan desain teknis belum ditetapkan. Jumlah workspace yang harus didukung dan fitur backup/restore, debugging, AI serta publikasi layanan perlu diputuskan Owner.

## Risiko dan Keputusan Terbuka

- Akses socket Docker memberi kontrol besar atas host; jangan menjanjikan keamanan atau isolasi host hanya karena CLI berjalan dalam container.
- Status layanan dan exit code saja tidak membuktikan keberhasilan tes atau keamanan image; verifikasi harus sesuai batas kepercayaan dan bukti yang tersedia.
- Konfigurasi yang salah dapat mengarah ke daemon atau database lain. CLI harus memperlihatkan target sebelum operasi berdampak; bentuk konfirmasi dan kebijakan otorisasi perlu dirancang.
- Tentukan OS VPS, cara distribusi CLI, format dan lokasi konfigurasi/secret, daftar kemampuan yang wajib melampaui CLI lama, tingkat kompatibilitas perintah, dan kebijakan data. Jangan mengasumsikan izin mengubah atau menghapus konfigurasi VPS yang sudah ada.
