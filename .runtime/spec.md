# Spesifikasi: setup endpoint OIDC

Status: **keputusan dan usulan analisis disetujui Owner; implementasi dan UAT belum dilakukan**. Sumber: `.runtime/intent.md` dan keputusan Owner.

## Tujuan dan ruang lingkup
Admin trust menjalankan discovery manual pada `oidc.issuer.register` draft untuk mengisi `jwks_uri`, `token_endpoint`, dan `introspection_endpoint`, serta melihat katalog algoritma lokal. Hanya modul `amr_resource`; tidak ada discovery otomatis saat verifikasi token. Kompatibel Odoo 13 Community tanpa dependensi Python eksternal baru.

## Discovery
- Tombol tersedia hanya bagi `amr_resource.group_oidc_trust_admin` pada record draft yang sudah tersimpan. Aksi server juga memeriksa grup dan state sebelum request atau penulisan. Record arsip boleh jika draft. Perubahan form yang belum disimpan mengikuti perilaku simpan form Odoo standar.
- URL discovery dibangun sesuai OIDC Discovery 1.0, termasuk issuer dengan path dan trailing slash. Gunakan `amr_resource.transport.fetch_json` sebagai GET tanpa body, authorization, atau kredensial. Respons wajib objek JSON; `issuer` respons wajib sama persis dengan nilai record tanpa normalisasi.
- Setiap endpoint yang ada dan bukan null wajib lolos validasi HTTPS publik port 443, termasuk resolusi DNS, sebelum disimpan. Gunakan kemampuan transport yang ada, bukan `_https_url` saja. Validasi saat setup tidak menjamin DNS tetap publik; transport tetap memvalidasi saat koneksi berikutnya.
- Endpoint valid menimpa nilai lama. Properti hilang atau null mempertahankan nilai lama. Tidak ada kewajiban endpoint tambahan berdasarkan profil `jwt` atau `opaque` saat discovery.
- Selesaikan semua validasi sebelum perubahan atomik. Jika satu atau lebih endpoint tidak valid, tolak seluruh hasil dan pertahankan semua nilai lama; notifikasi menyebut **semua nama field yang ditolak** tanpa URL atau detail internal/jaringan. Kegagalan transport, respons tidak valid, atau issuer tidak cocok juga menolak seluruh hasil dengan pesan aman tanpa detail internal/jaringan.

## Algoritma
Tampilkan katalog algoritma lokal yang didukung secara read-only, hanya untuk trust admin. Katalog saat ini hanya RS256. Discovery tidak menyimpan metadata tambahan atau mengubah/mengaktifkan policy. Policy aktif dan metadata kunci tetap membatasi penggunaan; metadata discovery tidak membuktikan dukungan verifikasi access token.

## Batas keamanan
Guard server berlaku khusus aksi discovery. Enforcement umum atas penulisan langsung melalui RPC/ORM di luar cakupan; jangan klaim konfigurasi sepenuhnya terlindungi. ACL dan record rule tetap berlaku; jangan gunakan `sudo` untuk melewati akses. Menyembunyikan tombol bukan batas keamanan.

## Lokasi kode relevan
- `amr_resource/models/trust_registry.py`: model issuer, fields, `_check_endpoints`, guard state, policy algoritma.
- `amr_resource/views/trust_registry_views.xml`: form, tab Static endpoints dan Algorithm Policy, kontrol grup dan state.
- `amr_resource/transport.py`: `fetch_json`, `preflight_endpoint`, validasi tujuan dan batas transport.
- `amr_resource/models/oidc_alogritma.py`, `data/oidc_algorithms.xml`, `security/ir.model.access.csv`: katalog dan hak akses.
- `tests/unit/test_transport.py`, `tests/unit/test_trust_state.py`, `tests/integration/test_lifecycle.py`, `tests/browser/test_browser.py`: pola pengujian yang ada.
