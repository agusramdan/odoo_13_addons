# Rencana implementasi — disetujui dalam cakupan owner

1. Petakan runner dan kontrak hasil saat ini; susun addon uji khusus tepercaya dengan test native integrasi dan HttpCase Chromium, termasuk kasus sukses serta kegagalan terkontrol. Catat sumber/revisi addon, dependensi, image dan daemon tepercaya.
2. Dengan TDD, perbaiki verifikasi addon yang benar-benar dimuat, pemilihan dan eksekusi test, hasil serta bukti browser spesifik. Uji fail closed untuk ketidakpastian, nol test, skip, kesalahan dan timeout; jangan menyimpulkan PASS dari log atau hitungan generik saja.
3. Verifikasi isolasi per sesi, sesi bersamaan serta cleanup dan status tidak pasti; jangan hapus resource hanya berdasarkan label. Pertahankan penolakan retensi bila kepemilikan dan lifecycle aman belum terbukti.
4. Terapkan kebijakan bukti minimal: default tidak menyimpan log mentah atau screenshot; setiap retensi memerlukan persetujuan kebijakan eksplisit, pembatasan akses/ukuran/lokasi, masa simpan dan cleanup yang teruji. Jangan membangun retensi spekulatif.
5. Jalankan unit, integrasi dan browser nyata terhadap Odoo 13/PostgreSQL/Chromium tepercaya. Catat perintah, identitas image dan addon, hasil aktual, bukti eksekusi/origin, isolasi dan cleanup; simpan kegagalan secara aman. Tester menyiapkan otomasi Python dan lingkungan Docker terisolasi untuk UAT.
6. Review lalu verifikasi sesuai SDLC. Semua tes integrasi wajib lulus untuk ACCEPT; waiver hanya keputusan eksplisit owner, dengan status aktual dan tindak lanjut terpisah. Upgrade, versi lain dan Git baseline tidak dikerjakan.

## Riwayat rencana browser

Daftar berikut adalah konteks terdahulu; profil versi lain dan retensi tanpa kebijakan tidak termasuk komitmen cakupan saat ini.

1. Tambahkan uji RED lalu implementasi profil Odoo 13, image Chromium dan websocket yang dapat direproduksi; verifikasi versi dan binary di image.
2. Jalankan HttpCase asli pada jaringan internal; pastikan HTTP aktif dan kesiapan server sesuai implementasi Odoo 13. Uji login akun khusus, formulir, hasil, permission jika ada.
3. Bedakan test selesai, skip, nol test, assertion, timeout dan browser gagal; pastikan sinyal tidak dapat berubah menjadi PASS palsu.
4. Ekstraksi screenshot/log dibatasi ukuran, validasi path, hak akses dan kebijakan rahasia; uji kegagalan ekstraksi.
5. Rancang inventaris resource terautentikasi dan lifecycle retensi terpisah dari Ryuk; uji cleanup, sinyal, timeout dan concurrency sebelum membuka keep-on-failure.
6. Jalankan uji nyata sukses, gagal, skip, nol, timeout, dua sesi bersamaan serta cleanup. Catat image digest, perintah dan hasil; jangan naikkan status eksperimen sebelum semua terpenuhi.
