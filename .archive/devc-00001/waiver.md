# Waiver WVR-001 — Evaluasi Engram berdampingan

**Status:** DISETUJUI untuk cakupan terbatas WVR-001; tidak mengubah hasil pengujian dan tidak mencakup persyaratan lain yang belum terpenuhi.

**Keputusan yang diminta:** izinkan perubahan terbatas yang memasang Engram 0.29.1 untuk evaluasi berdampingan dengan Graphify, meskipun Engram belum memenuhi kemampuan graph dan update yang diperlukan untuk penggantian penuh. Ruang lingkupnya hanya image Hermes dan dokumentasi evaluasi pada branch `graphify-engram`; tidak mencakup aktivasi Engram sebagai default, penggantian Graphify, migrasi data pengguna otomatis, atau pemasangan hook otomatis.

**Persyaratan yang dikecualikan sementara:** bagian AC-03 dan AC-05 pada `.runtime/acceptance-criteria.md` yang memerlukan graph Engram yang dapat dipercaya untuk hubungan import Python dan pembaruan graph yang benar setelah perubahan sumber. Ini bukan pengecualian untuk keamanan data, privasi, atau perlindungan hook. Pemeriksaan lain yang belum dijalankan tetap harus dipenuhi atau dicakup keputusan terpisah.

**Bukti dan hasil aktual:** `.runtime/test-report.md` dan `.runtime/dev-notes.md` mencatat bahwa ekstraksi Engram 0.29.1 melaporkan 119 edge `imports_from` dengan target kosong pada 42 file. Pada fixture, setelah import diubah dari `models` ke `other`, `engram update` tetap menampilkan relasi lama ke `models`. Migrasi dan query fixture dua file berhasil, tetapi tidak membuktikan kompatibilitas graph repository atau pembaruan yang aman. Hook Engram yang diuji memodifikasi hook dan konfigurasi Git serta memanggil `graphify`, yang pada image ini menunjuk ke graphifyy; perilaku end-to-end belum terverifikasi.

**Risiko:** graph Engram dapat menghilangkan dependensi atau menampilkan hubungan yang sudah usang. Keputusan teknis berdasarkan graph tersebut dapat salah. Pemasangan hook dapat mengubah konfigurasi pengguna atau menjalankan executable yang berbeda dari yang diharapkan.

**Mitigasi wajib selama waiver:** Graphify tetap menjadi alur utama; Engram hanya untuk uji berdampingan. Verifikasi hubungan dengan pencarian dan kode sumber. Jangan menjalankan installer hook/integrasi Engram pada workspace pengguna atau menimpa graph lama secara otomatis. Pertahankan prefix instalasi terpisah dan peringatan dalam `.devcontainer/README.md`. Jangan menyebut hasil pengujian yang gagal sebagai lulus.

**Tindak lanjut:** investigasi perbaikan atau rilis Engram yang menangani import relatif dan invalidasi edge; uji ulang dengan fixture perubahan import dan repository Odoo, termasuk hook, persistensi dan migrasi. Sebelum mengganti Graphify, penuhi kembali kriteria yang dikecualikan dan lakukan review serta verifikasi sesuai kebijakan repository.

**Penanggung jawab tindak lanjut:** Agus Muhammad Ramdan, sesuai jawaban pengguna atas pertanyaan penanggung jawab. **Batas waktu:** 6 Januari 2027, sesuai draft yang disetujui Owner. Pada tanggal tersebut waiver kedaluwarsa kecuali diperbarui secara eksplisit.

**Persetujuan Owner:** Agus Muhammad Ramdan (Owner) menyatakan “saya setujui” setelah diminta menyetujui cakupan, mitigasi dan batas waktu WVR-001, pada 6 Desember 2026. Pengguna kemudian menyebutkan namanya sebagai jawaban atas pertanyaan penanggung jawab.
