# Spesifikasi: setup endpoint OIDC

Status: **disetujui ulang oleh Owner**. Status persetujuan versi sebelumnya tidak diketahui. Tidak ada pengujian runtime pada analisis ini. Sumber: `.runtime/intent.md:4-32`, `.runtime/as-is-architecture.md:19-32`, `.runtime/business-rules-extracted.md:3-23`.

## Tujuan dan ruang lingkup
Admin trust menjalankan discovery manual pada `oidc.issuer.register` draft untuk mengisi `jwks_uri`, `token_endpoint`, dan `introspection_endpoint`, serta melihat katalog algoritma lokal. Hanya modul `amr_resource`; tidak ada discovery otomatis saat verifikasi token. Kompatibel Odoo 13 Community tanpa dependensi Python eksternal baru.

## Discovery
- Tombol tersedia hanya bagi `amr_resource.group_oidc_trust_admin` pada record draft yang sudah tersimpan. Aksi server juga memeriksa grup dan state sebelum request atau penulisan. Record arsip tidak boleh discovery; admin harus mengaktifkannya kembali terlebih dahulu. Perubahan form yang belum disimpan mengikuti perilaku simpan form Odoo standar.
- URL discovery dibangun sesuai OIDC Discovery 1.0, termasuk issuer dengan path dan trailing slash. Gunakan `amr_resource.transport.fetch_json` sebagai GET tanpa body, authorization, atau kredensial. Respons wajib objek JSON; `issuer` respons wajib sama persis dengan nilai record tanpa normalisasi.
- Setiap endpoint yang ada dan bukan null wajib lolos validasi HTTPS publik port 443, termasuk resolusi DNS, sebelum disimpan. Gunakan kemampuan transport yang ada, bukan `_https_url` saja. Validasi saat setup tidak menjamin DNS tetap publik; transport tetap memvalidasi saat koneksi berikutnya.
- Endpoint valid menimpa nilai lama. Properti hilang atau null mempertahankan nilai lama. Tidak ada kewajiban endpoint tambahan berdasarkan profil `jwt` atau `opaque` saat discovery.
- Selesaikan semua validasi sebelum perubahan atomik. Jika satu atau lebih endpoint tidak valid, tolak seluruh hasil dan pertahankan semua nilai lama; notifikasi menyebut **semua nama field yang ditolak** tanpa URL atau detail internal/jaringan. Kegagalan transport, respons tidak valid, atau issuer tidak cocok juga menolak seluruh hasil dengan pesan aman tanpa detail internal/jaringan.

## Algoritma
Tampilkan katalog algoritma lokal yang didukung secara read-only, hanya untuk trust admin. Owner meminta penambahan RS384 dan RS512 selain RS256; dukungan verifikasi dan pengujian harus diimplementasikan, bukan sekadar menambahkan nama. Discovery tidak menyimpan metadata tambahan atau mengubah/mengaktifkan policy. Policy aktif dan metadata kunci tetap membatasi penggunaan; metadata discovery tidak membuktikan dukungan verifikasi access token.

## Batas keamanan
Guard server berlaku khusus aksi discovery. Enforcement umum atas penulisan langsung melalui RPC/ORM di luar cakupan; jangan klaim konfigurasi sepenuhnya terlindungi. ACL dan record rule tetap berlaku; jangan gunakan `sudo` untuk melewati akses. Menyembunyikan tombol bukan batas keamanan.

## Kebutuhan terlacak dan regresi
- **FR-001:** Discovery manual, akses dan state sesuai bagian Discovery dan Batas keamanan. Bukti: `.runtime/intent.md:18-24`, `.runtime/business-rules-extracted.md:7`.
- **FR-002:** Validasi issuer, tiga endpoint, kegagalan atomik dan transport sesuai bagian Discovery. Bukti: `.runtime/intent.md:20-24`, `.runtime/business-rules-extracted.md:8-10`.
- **FR-003:** Tampilkan algoritma lokal yang didukung sesuai bagian Algoritma. Bukti: `.runtime/intent.md:7-12`, `.runtime/business-rules-extracted.md:12-13`.
- **FR-004:** Tidak ada discovery runtime; kompatibilitas dan ruang lingkup sesuai Tujuan. Bukti: `.runtime/intent.md:23-30`.
- **BR-001–BR-013:** Pertahankan aturan as-is pada `.runtime/business-rules-extracted.md:5-17` kecuali larangan discovery pada record arsip serta penambahan RS384 dan RS512, termasuk validasi issuer, lifecycle, ACL, discovery, policy, JWT, claims, opaque dan resolusi user; intent tidak mencabutnya. Keterbatasan validasi endpoint manual BR-007 bukan jaminan keamanan DNS; enforcement RPC/ORM umum tetap di luar cakupan.

## Keputusan terbuka untuk Owner
- **OQ-001 [DISETUJUI]:** Owner mengonfirmasi endpoint yang hilang atau bernilai null mempertahankan nilai lama; seluruh nama field bermasalah disebutkan; discovery boleh menyimpan endpoint valid lain meskipun endpoint yang tidak diberikan tetap kosong, pada profil JWT maupun opaque (`.runtime/business-rules-extracted.md:9-10`).
- **OQ-002 [DISETUJUI]:** Owner meminta hanya algoritma terdaftar, termasuk RS384 dan RS512; daftar read-only dan discovery tidak mengaktifkan atau mengubah policy (`.runtime/business-rules-extracted.md:9,12-13`).
- **OQ-003 [DISETUJUI]:** Record arsip harus diaktifkan kembali sebelum discovery. Perubahan form boleh disimpan terlebih dahulu; record baru harus disimpan sebelum discovery. Perilaku UI tetap memerlukan verifikasi (`.runtime/business-rules-extracted.md:7`, `.runtime/as-is-architecture.md:30-32`).
- **OQ-004 [DISELESAIKAN]:** Owner tidak yakin tentang persetujuan versi sebelumnya dan menyetujui ulang spesifikasi terbaru.

## Lokasi kode relevan
- `amr_resource/models/trust_registry.py`: model issuer, fields, `_check_endpoints`, guard state, policy algoritma.
- `amr_resource/views/trust_registry_views.xml`: form, tab Static endpoints dan Algorithm Policy, kontrol grup dan state.
- `amr_resource/transport.py`: `fetch_json`, `preflight_endpoint`, validasi tujuan dan batas transport.
- `amr_resource/models/oidc_alogritma.py`, `data/oidc_algorithms.xml`, `security/ir.model.access.csv`: katalog dan hak akses.
- `tests/unit/test_transport.py`, `tests/unit/test_trust_state.py`, `tests/integration/test_lifecycle.py`, `tests/browser/test_browser.py`: pola pengujian yang ada.
