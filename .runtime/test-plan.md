# Rencana UAT — service

Sumber: `intent.md`, `spec.md`, `plan.md`, `acceptance-criteria.md` di `.runtime`. Spec, rencana dan kriteria mencatat persetujuan Owner; itu bukan bukti pelaksanaan atau penerimaan hasil. Intent tetap sumber kebutuhan. Seluruh kasus awal **NOT RUN**.

## Prasyarat tester
- Identifikasi kandidat dan hash sumber/tes, versi Odoo 13 Community, image dan dependensi; petakan setiap kasus ke metode/assertion aktif dan rantai discovery Odoo. Tinjau tes yang sudah ada sebelum menambah tes; keberadaannya bukan hasil. Tidak menambah dependensi Python eksternal.
- Gunakan data sintetis, Odoo/registry dan PostgreSQL terisolasi serta database disposable terverifikasi, tanpa port host atau akses produksi. Catat identitas resource, bukti dan pembersihan resource milik run. Jangan mengeksekusi sebelum kandidat, otorisasi, riwayat, ledger dan batas percobaan terikat serta diverifikasi.
- Maksimum tiga percobaan integration/browser. Sampai Owner memperjelas, gunakan batas konservatif tiga percobaan gabungan; jangan reset atau menganggap riwayat kosong tanpa verifikasi. Catat setiap percobaan aktual termasuk gagal dan setup yang mengonsumsi reservasi. `ledger.md` adalah laporan manusia, bukan ledger penghitung atomik runner; gunakan ledger penghitung yang sudah diotorisasi tanpa membuat/reset secara spekulatif.
- Ikuti `.agents/skills/odoo-integration-test/SKILL.md`, `odoo-browser-test/SKILL.md`, `odoo-uat/SKILL.md`. Browser UAT terblokir sampai controller terverifikasi mengikat kandidat dan ledger bersama. Preflight offline bukan izin atau bukti UAT. Tes browser sintetis bukan pengganti UAT pengguna.

## Matriks kasus dan oracle
| ID | Kriteria | Metode dan hasil yang diharapkan |
|---|---|---|
| I1 | AC1,5 | Integrasi Python Odoo: trust admin, draft tersimpan; panggil aksi eksplisit; spy `fetch_json` tanpa kredensial, respons issuer exact dan tiga endpoint valid. Semua nilai baru tersimpan setelah semua validasi. Uji overwrite, hilang/null mempertahankan nilai, respons tanpa endpoint sukses tanpa perubahan, profil JWT/opaque tanpa kewajiban endpoint tambahan, draft arsip sesuai ACL/rule. |
| I2 | AC2 | Integrasi tanpa `sudo` pada aksi: pengguna tanpa grup, admin non-draft, serta ACL/rule menolak; spy membuktikan tidak ada request atau penulisan. Fixture boleh memakai elevasi hanya untuk setup dengan batas jelas. Penulisan RPC/ORM umum di luar cakupan. |
| I3 | AC3 | Integrasi: issuer hilang/beda, JSON bukan objek, gagal jaringan/timeout, setiap endpoint invalid dan beberapa invalid sekaligus. Bandingkan seluruh nilai sebelum/sesudah, termasuk ketika endpoint awal valid; tidak ada perubahan parsial. Pesan aman tanpa URL/detail jaringan; periksa nama field dan catat perbedaan oracle yang menunggu Owner. Redirect dan ukuran diuji juga di T1. |
| I4 | AC6–7 | Integrasi: discovery tidak mengubah policy; verifikasi token tidak memanggil discovery/fetch. Periksa katalog lokal versus irisan efektif policy dan kunci; RS256 pada katalog tidak menjamin tersedia untuk semua issuer. Audit manifest/dependensi dan batas addon. |
| T1 | AC3–4 | Uji unit transport nyata terisolasi dengan DNS/socket fixture, bukan mock `fetch_json`/`preflight_endpoint`: HTTP, port bukan 443, loopback, privat, DNS campuran publik/privat ditolak; tanpa redirect/kredensial, timeout dan ukuran dibatasi. Uji kegagalan aman tanpa egress nyata. Tes aksi yang mem-mock transport tidak membuktikan T1. |
| T2 | AC1 | Uji bentuk URL issuer tanpa path, dengan path, dan trailing slash terhadap OIDC Discovery 1.0; catat URL aktual dan oracle standar dengan sumber. Jangan menganggap implementasi saat ini otomatis sesuai standar. |
| B1 | AC2,5 | Browser nyata: admin draft tersimpan melihat dan menjalankan tombol; non-admin/non-draft sesuai visibilitas dan guard. Periksa record baru serta perubahan belum disimpan menggunakan perilaku simpan form Odoo standar; catat state sebelum/sesudah. Uji ACL/rule secara terpisah di I2. |
| B2 | AC6 | Browser: trust admin membuka daftar katalog read-only, melihat RS256 bila ada pada kandidat; verifikasi tidak dapat mengedit melalui tampilan dan penjelasan pembatasan policy/kunci. Hak efektif diuji terpisah; jangan menyamakan katalog dengan kemampuan issuer. |
| U1 | AC1–7 | UAT pengguna pada kandidat dan lingkungan terotorisasi: jalankan alur setup manual, observasi endpoint, kesalahan aman dan daftar algoritma; catat bukti aktual. Owner sendiri memutuskan penerimaan/waiver; PASS teknis bukan persetujuan Owner. |

Integrasi ditempatkan di `<addon>/tests/integration/`, `tests/__init__.py` mengimpor modul tes langsung sesuai loader Odoo 13. Browser di `<addon>/tests/browser/test_browser.py`, didaftarkan sesuai panduan, `HttpCase.browser_js` dipanggil. Jalankan hanya setelah prasyarat terpenuhi; catat perintah, selector, jumlah dan identitas tes terkumpul, hasil, versi, hash, bukti aman serta cleanup. Tes tidak terkumpul tetap NOT RUN. Bukti tidak boleh mengandung kredensial atau data sensitif.

## Keputusan/klarifikasi Owner
1. AC3 meminta menyebut semua nama field invalid, sedangkan spec mengusulkan pesan nama field saja dan implementasi dapat berhenti pada invalid pertama. Tegaskan apakah semua nama wajib; jangan melemahkan AC secara sepihak.
2. Spec menyetujui URL seperti implementasi, tetapi AC1 juga mewajibkan kesesuaian OIDC Discovery 1.0 untuk issuer ber-path/trailing slash. Jika berbeda, minta keputusan Owner atas koreksi/penyelarasan; jangan ubah intent.
3. Tegaskan apakah batas tiga percobaan berlaku gabungan atau masing-masing jenis; sementara terapkan gabungan konservatif. Verifikasi riwayat dan identitas ledger resmi sebelum eksekusi.
4. Pastikan penjelasan pembatasan policy/kunci harus tampil di UI atau dapat disampaikan dalam dokumentasi; spec meminta penjelasan tetapi tidak merinci lokasi. Bila tidak tersedia, catat gap, bukan asumsi lulus.
