# Rencana tersisa

1. Tambahkan uji RED lalu implementasi profil Odoo 13, image Chromium dan websocket yang dapat direproduksi; verifikasi versi dan binary di image.
2. Jalankan HttpCase asli pada jaringan internal; pastikan HTTP aktif dan kesiapan server sesuai implementasi Odoo 13. Uji login akun khusus, formulir, hasil, permission jika ada.
3. Bedakan test selesai, skip, nol test, assertion, timeout dan browser gagal; pastikan sinyal tidak dapat berubah menjadi PASS palsu.
4. Ekstraksi screenshot/log dibatasi ukuran, validasi path, hak akses dan kebijakan rahasia; uji kegagalan ekstraksi.
5. Rancang inventaris resource terautentikasi dan lifecycle retensi terpisah dari Ryuk; uji cleanup, sinyal, timeout dan concurrency sebelum membuka keep-on-failure.
6. Jalankan uji nyata sukses, gagal, skip, nol, timeout, dua sesi bersamaan serta cleanup. Catat image digest, perintah dan hasil; jangan naikkan status eksperimen sebelum semua terpenuhi.
