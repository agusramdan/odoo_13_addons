# Kriteria penerimaan dan UAT

**Disetujui oleh Owner sebagai dasar pengujian.** Status persetujuan kriteria versi sebelumnya tidak diketahui. Skenario berikut adalah pengujian yang diwajibkan, bukan bukti hasil; analisis ini tidak menjalankan pengujian runtime.

1. **Discovery dan overwrite:** sebagai trust admin, buka issuer tersimpan draft dengan tiga nilai endpoint lama. Kembalikan objek discovery dengan `issuer` persis sama dan tiga endpoint HTTPS publik port 443 baru; tekan tombol. Ketiga nilai baru tersimpan menggantikan nilai lama. Ulangi dengan issuer ber-path dan trailing slash; URL discovery sesuai OIDC Discovery 1.0.
2. **Hilang/null dan profil:** dengan tiga nilai lama, kembalikan `jwks_uri` valid baru, `token_endpoint` hilang, dan `introspection_endpoint` null. Hanya `jwks_uri` berubah; dua nilai lainnya tetap. Ulangi pada profil `jwt` dan `opaque` tanpa mewajibkan endpoint tambahan saat discovery.
3. **Akses dan state:** tombol dan daftar algoritma hanya terlihat oleh grup `amr_resource.group_oidc_trust_admin`; tombol tidak tersedia pada state non-draft. Panggil aksi secara langsung sebagai pengguna tanpa grup dan sebagai trust admin pada record non-draft: keduanya ditolak sebelum request dan penulisan. Enforcement penulisan ORM/RPC umum di luar cakupan.
4. **Record dan form:** pada record draft yang diarsipkan, discovery ditolak sampai admin mengaktifkannya kembali. Pada record baru atau form berisi perubahan belum disimpan, verifikasi perilaku simpan standar Odoo sebelum aksi; discovery hanya bekerja pada record tersimpan.
5. **Endpoint tidak valid:** isi semua nilai lama, lalu kembalikan satu endpoint tidak valid dan endpoint lain valid. Seluruh hasil ditolak; semua nilai lama tetap. Ulangi untuk masing-masing `jwks_uri`, `token_endpoint`, dan `introspection_endpoint`, termasuk HTTP, port selain 443, DNS privat, loopback dan campuran publik-privat. Kembalikan beberapa endpoint tidak valid sekaligus: notifikasi menyebut semua nama field yang ditolak, tanpa URL atau detail internal/jaringan, dan tidak ada perubahan parsial.
6. **Kegagalan discovery:** uji JSON bukan objek, issuer hilang atau berbeda satu karakter, redirect, timeout, respons melebihi batas dan error jaringan. Setiap aksi gagal dengan pesan aman tanpa detail internal/jaringan; seluruh nilai lama tetap.
7. **Transport:** verifikasi request discovery memakai `amr_resource.transport.fetch_json`, GET tanpa body, authorization atau kredensial, tanpa redirect/proxy. Endpoint tersimpan lolos validasi HTTPS publik port 443 termasuk DNS; transport tetap memvalidasi pada koneksi berikutnya.
8. **Katalog:** sebagai trust admin, lihat katalog lokal read-only dengan RS256, RS384, dan RS512 sebagai algoritma yang didukung. Discovery tidak menyimpan metadata tambahan atau mengubah/mengaktifkan policy; algoritma tidak didukung tidak ditampilkan sebagai dapat dipakai. Policy dan kunci tetap membatasi verifikasi.
9. **Regresi:** verifikasi token runtime tidak memicu discovery. Perubahan terbatas pada `amr_resource`, kompatibel Odoo 13 Community, tanpa dependensi Python eksternal baru.

## Matriks dan skenario Given / When / Then
Nomor di atas dipertahankan sebagai rincian kasus; skenario berikut menjadi kontrak terlacak. BR merujuk `.runtime/business-rules-extracted.md:5-17`.

| Kebutuhan | Kriteria |
|---|---|
| FR-001, BR-003 | AC-001, AC-002 |
| FR-002, BR-004–BR-006 | AC-003, AC-004, AC-005 |
| FR-003, BR-008, BR-009 | AC-006 |
| FR-004 | AC-007 |
| BR-001, BR-002, BR-007 | AC-008 |
| BR-010–BR-013 | AC-009 |

- **AC-001:** Given trust admin dan issuer draft tersimpan, When discovery valid dijalankan manual, Then tiga endpoint valid menggantikan nilai lama; field hilang/null tetap, termasuk pada profil JWT dan opaque. Given issuer ber-path dan slash akhir, When discovery diminta, Then URL mengikuti OIDC Discovery 1.0 dan issuer respons cocok persis, termasuk slash.
- **AC-002:** Given pengguna tanpa grup, issuer non-draft atau diarsipkan, atau ACL/record rule menolak write, When aksi dipanggil, Then aksi ditolak sebelum request dan penulisan; tombol hanya tersedia untuk grup dan draft. Given form baru atau perubahan belum tersimpan, When tombol digunakan, Then verifikasi penyimpanan standar Odoo dan hanya record tersimpan diproses.
- **AC-003:** Given endpoint lama, When respons berisi endpoint HTTP, port non-443, privat, loopback atau DNS campuran publik-privat, Then seluruh nilai lama tetap; untuk beberapa endpoint invalid pesan menyebut semua nama field tanpa URL atau detail jaringan.
- **AC-004:** Given endpoint lama, When JSON bukan objek, issuer hilang/tidak cocok, redirect, timeout, batas ukuran terlampaui atau jaringan gagal, Then tidak ada perubahan endpoint dan pesan aman tanpa detail internal/jaringan.
- **AC-005:** Given discovery manual, When request dibuat, Then `amr_resource.transport.fetch_json` digunakan sebagai GET tanpa kredensial/body, redirect atau proxy, dengan batas timeout dan ukuran; semua endpoint yang disimpan lolos validasi HTTPS publik port 443 termasuk DNS. Given koneksi endpoint berikutnya, When DNS berubah menjadi privat, Then transport menolak koneksi.
- **AC-006:** Given trust admin, When katalog dibuka, Then hanya algoritma lokal supported ditampilkan read-only, termasuk RS256, RS384, dan RS512; verifikasi token tiap algoritma berhasil dengan kunci dan policy valid serta menolak tanda tangan atau policy tidak valid; discovery tidak mengubah policy. Given policy disabled atau metadata kunci tidak cocok, When algoritma dievaluasi, Then algoritma tidak efektif; himpunan kosong ditolak.
- **AC-007:** Given verifikasi token runtime, When token diproses, Then discovery konfigurasi tidak dipanggil. Given perubahan, When ditinjau, Then hanya `amr_resource`, Odoo 13 Community tetap kompatibel dan tidak ada dependensi Python eksternal baru.
- **AC-008:** Given issuer baru atau duplikat/tidak valid, When dibuat, Then state draft dipaksakan dan batas keunikan, HTTPS serta client ID ditegakkan. Given issuer non-draft, When diedit atau dihapus, Then lifecycle dan arsip mengikuti BR-002. Given endpoint manual, When diperiksa, Then batas sintaks BR-007 dipertahankan tanpa mengklaim validasi DNS menyeluruh.
- **AC-009:** Given token JWT dengan header, kunci atau claims melanggar BR-010/BR-011, When diverifikasi, Then ditolak. Given issuer opaque dan respons introspeksi, When diproses, Then seleksi issuer dan validasi BR-012 berlaku. Given mapping dan binding user, When diresolusikan, Then batas user dan aturan BR-013 berlaku; resolver `code` tidak dianggap terimplementasi.

## Keputusan terbuka
Keputusan OQ-001–OQ-004 dicatat pada `.runtime/spec.md`. Skenario bukan bukti pelaksanaan pengujian.

UAT: jalankan pengujian integrasi Python yang relevan; catat lingkungan, hasil aktual, bukti, kegagalan dan keputusan Owner. Persetujuan kriteria bukan penerimaan hasil UAT.
