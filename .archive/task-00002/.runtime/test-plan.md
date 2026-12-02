# Rencana uji dan UAT — task agent

Status: disetujui Owner. Docker sintetis, build dan pull diizinkan; default Odoo 13/PostgreSQL 10. Browser test dan verifikasi HttpCase dikecualikan Owner, NOT RUN; dukungan HttpCase tetap dalam cakupan. Bukti historis dipertahankan, bukan hasil terkini; status kasus menunggu verifikasi ulang.

| ID | AC | Uji dan oracle |
|---|---|---|
| U01 | 01–02 | Instalasi venv/CLI/agent discovery aktual; doctor JSON, exit, prioritas config, path/manifest invalid dan manifest berbahaya tidak dieksekusi; validasi gagal tidak membuat resource. |
| U02 | 03,07 | Unit mocks DB name panjang/tabrakan/invalid, resource ID dan kepemilikan; cleanup menolak sesi/label/ID asing; signal, exception, timeout, orphan dan keep-on-failure. Konfirmasi resource asing tidak berubah pada uji nyata terotorisasi. |
| U03 | 04,06 | Docker nyata: startup PostgreSQL/Odoo, install demo dan state modul; native test sukses dengan count > 0, test gagal eksplisit menghasilkan FAIL, selector nol menghasilkan NO_TESTS_EXECUTED; hitung exit, summary dan log, jangan hanya exit container. |
| U04 | 05 | Upgrade baseline eksplisit ke target pada DB yang sama dengan verifikasi migrasi/regresi; baseline tidak ada ditolak; smoke memeriksa seluruh health; tes security nyata mencakup ACL, record rules, multi-company dan operasi tidak berwenang. |
| U05 | 06,08 | Injeksi kategori kesalahan, timeout, cleanup gagal, retry dan fingerprint; tidak ulang assertion atau kondisi sama; validasi JSON/JUnit/log/Markdown, akurasi counts, provenance dan redaksi nilai sintetis. |
| U06 | 03,07,09 | Dua sesi paralel dengan repo independen, DB/network/container/report terpisah; satu cleanup tidak menghapus resource lainnya; setelah selesai baca ulang resource sesi berdasarkan ID/label. Uji limit resource dan kegagalan daemon tanpa global prune. |
| U07 | 09–10 | Uji unit seluruh kategori prompt §17 dengan Docker mock; real integration tidak digantikan mock. Uji Odoo 13 discovery/registrasi kelas TransactionCase/SavepointCase. Verifikasi HttpCase dikecualikan atas keputusan Owner; NOT RUN. Fixture gagal dipilih eksplisit. |
| U08 | 09–10 | Browser test dikecualikan Owner: NOT RUN. Jangan jalankan kecuali Owner mengubah keputusan secara eksplisit. Verifikasi HttpCase juga dikecualikan Owner. Keputusan gate dan waiver tidak diasumsikan. |
| U09 | 01,10 | UAT manusia: jalankan doctor lalu CLI independen, tinjau output dan instruksi troubleshooting, instalasi Hermes/Codex, batas dan arsitektur trusted runner; verifikasi tak ada klaim versi/keamanan tanpa bukti. |

## Prosedur dan bukti
Tester menggunakan DB sintetis sekali pakai, network internal tanpa port host dan image terverifikasi yang disetujui; Docker sintetis, unduhan image dan build sudah diizinkan; default Odoo 13/PostgreSQL 10. Batas resource belum ditentukan. Snapshot source dan identitas image, perintah, waktu, exit, test IDs/counts, laporan tersanitasi, resource ID dan readback cleanup direkam per kasus. Dokumentasikan sumber baseline upgrade dan pastikan tidak ada kredensial produksi. Pisahkan bukti pengujian runner dari hasil produk addon. Pertahankan FAIL, ERROR dan NOT RUN; kondisi runtime atau dependency yang belum tersedia adalah BLOCKED, bukan PASS.

SDLC memerlukan automation integration serta keputusan Owner atas UAT. Owner mengecualikan browser test dan verifikasi HttpCase; jangan menganggap uji CLI/mock sebagai browser. Keputusan gate dan waiver tidak diasumsikan; waiver hanya oleh Owner dengan alasan, cakupan dan follow-up terpisah.
