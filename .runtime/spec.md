# Spesifikasi Stage 1 — Authorized Party

Status: draf analisis; memerlukan persetujuan pemilik. `intent.md` tetap berstatus draft. Sumber: `.runtime/intent.md`, `.runtime/as-is-architecture.md`, `.runtime/business-rules-extracted.md`. Temuan Stage 0 bersifat statis, bukan hasil uji runtime.

## Tujuan dan batas
Admin mengelola Authorized Party sebagai daftar `allow_list` One2many pada Resource, menyerupai daftar Audience, menggantikan konfigurasi string tunggal. Kompatibel Odoo 13 Community, tanpa dependensi Python eksternal baru; perubahan source produksi hanya `amr_resource`. Enforcement melalui RPC/ORM langsung di luar cakupan; jangan menyimpulkan seluruh RPC sudah dibatasi. Desain dan implementasi bukan bagian analisis ini.

## Kebutuhan fungsional
- **FR-001**: Admin dapat melihat dan mengelola daftar Authorized Party per issuer pada antarmuka Resource, dengan interaksi daftar menyerupai Audience. Pengelolaan melalui form mengikuti lifecycle draft/non-draft yang teramati; aturan nilai dan daftar kosong mengikuti Q2–Q3.
- **FR-002**: Validasi claim `azp` menggunakan konfigurasi daftar issuer, bukan semata string tunggal. Kecocokan exact, case-sensitive serta penanganan claim hilang dan tidak valid tetap mengikuti BR-001–003, kecuali perubahan eksplisit yang disetujui pemilik. Ketika daftar tidak kosong, claim yang hadir harus cocok persis dengan salah satu entri; huruf besar dan kecil dibedakan (Q1). Jika daftar kosong, pemeriksaan `azp` selalu lolos, termasuk claim absen atau tidak valid, sesuai Q3; validasi token lainnya tetap berlaku.
- **FR-003**: Data `azp` lama tidak perlu diperiksa atau dimigrasikan ke daftar baru (keputusan Q4/Q6). Field `azp` lama tidak dipertahankan; kompatibilitas pembacanya tidak diwajibkan (Q5).
- **FR-004**: Keamanan pada level model: hanya trust admin boleh menambah, mengubah, dan menghapus entri; pengguna internal lain hanya boleh membaca. Portal dan anonim tidak diberi akses. Pertahankan kontrol teramati pada BR-011–014. Perubahan custom machine RPC di luar cakupan.
- **FR-005**: Pertahankan perilaku validasi token, Audience, lifecycle, provenance, autentikasi dan discovery yang tidak secara eksplisit diubah intent, sebagaimana BR-004–014.

## Aturan bisnis teramati dan kontrak regresi
ID dan bukti mengikuti `.runtime/business-rules-extracted.md`:
- **BR-001** `azp` hadir: string nonkosong, tanpa ASCII <= spasi atau DEL, cocok exact dan case-sensitive; selain itu Unauthorized. Perbandingan tunggal harus disesuaikan dengan daftar sesuai keputusan Q1; bukan bukti origin request.
- **BR-002** `azp` absen ditolak kecuali `allow_missing_azp=True` (default false); hadir `None`, kosong, tipe salah atau tidak cocok tetap ditolak meski true.
- **BR-003** Konfigurasi `azp` lama opsional; nilai kosong tidak cocok dengan claim hadir yang valid. Perilaku baru daftar kosong mengikuti Q3; data lama tidak dimigrasikan.
- **BR-004** Audience token string menjadi list; list harus nonkosong dan semua elemennya string valid; konfigurasi tidak kosong dan unik; sedikitnya satu nilai exact cocok. JWT juga diverifikasi PyJWT.
- **BR-005** Nilai Audience wajib, nonkosong, tanpa ASCII <= spasi/DEL, unik per issuer; perubahan hanya pada draft, pemindahan memeriksa kedua parent.
- **BR-006** Menghapus atau memindahkan Audience terakhir dari parent yang masih ada gagal dan rollback; ini bukan kewajiban Audience saat issuer baru dibuat.
- **BR-007** Issuer baru draft; write biasa di luar draft ditolak; transisi melalui action trust admin; unlink hanya mengarsip issuer disabled. Action produksi tidak memeriksa keberadaan Audience atau `azp`.
- **BR-008** Issuer/client_id exact, `sub` dan `client_id` wajib; JWT wajib `jti`, `exp`, `iat`; opaque wajib `active is True`, `exp`; waktu finite dan berlaku.
- **BR-009** JWT memakai satu issuer production aktif berprofil JWT, `kid`, `typ=at+jwt`, algoritma enabled; header `jku`, `x5u`, `jwk`, `crit` ditolak; RSA minimal 2048 bit.
- **BR-010** Opaque memilih issuer production aktif dengan sequence terkecil yang unik; introspeksi harus lolos claims; ambiguitas atau exception menghasilkan Unauthorized.
- **BR-011** Trust admin memiliki CRUD issuer/Audience, system admin mengimplikasikan trust admin; form Audience non-draft terkunci; custom machine RPC menolak model issuer/Audience. Ini tidak membuktikan pembatasan semua RPC.
- **BR-012** Perubahan issuer/Audience menginvalidasi provenance/generasi request; klaim terverifikasi sebelumnya ditolak bila generasi berubah. Perubahan daftar Authorized Party tidak membatalkan verifikasi klaim yang sudah dilakukan dalam request sesuai keputusan Q8.
- **BR-013** `user_or_param` mendahulukan sesi, lalu Bearer, lalu parameter jika Bearer absen; Bearer salah tidak fallback.
- **BR-014** Discovery hanya trust admin untuk issuer tersimpan aktif draft; issuer metadata exact, endpoint lolos pemeriksaan, issuer tidak berubah selama operasi; kegagalan transport menghasilkan ValidationError umum.

## Validasi, migrasi, keamanan dan risiko
Validasi claim mempertahankan BR-001–002 saat daftar tidak kosong; daftar kosong mengikuti pengecualian Q3. Aturan entri mengikuti Q2. Data produksi, distribusi nilai lama, ACL tambahan, snapshot dan ekstensi deployment belum diverifikasi; jangan menganggap field lama selalu valid atau kosong. Risiko utama: kehilangan akses token akibat migrasi salah, perubahan semantik izin, pembaca eksternal rusak, perubahan policy tanpa invalidasi request, dan form integrasi opsional memakai field lama. `amr_oidc_resource` memiliki view yang menyebut `azp`, tetapi pemuatannya tidak terbukti; perubahan source modul tersebut di luar batas intent. Snapshot payload aktual dan dampaknya belum diketahui. Jangan menyimpan token, kredensial, atau header sensitif dalam log kegagalan.

## Pertanyaan pemilik
Q1–Q8 telah dijawab. Persetujuan keseluruhan intent, spesifikasi dan kriteria penerimaan masih diperlukan.
- **Q1 — Keputusan pemilik**: Jika daftar tidak kosong, claim `azp` yang hadir harus cocok persis dengan salah satu entri; perbandingan membedakan huruf besar dan kecil, tanpa pengecualian tambahan. Daftar kosong mengikuti Q3.
- **Q2 — Keputusan pemilik**: Entri wajib diisi; karakter terlarang mengikuti validasi Audience: ASCII <= 32 dan DEL ditolak. Nilai duplikat pada issuer yang sama ditolak. Nilai disimpan persis seperti dimasukkan, dengan huruf besar/kecil dibedakan. Pemindahan hanya boleh jika issuer asal dan tujuan draft. Penyimpanan yang melanggar aturan ditolak; entri terakhir boleh dihapus sesuai Q3.
- **Q3 — Keputusan pemilik**: Daftar boleh kosong dan entri terakhir boleh dihapus. Jika daftar kosong, pemeriksaan `azp` selalu lolos, termasuk claim absen atau tidak valid. Issuer dengan daftar kosong boleh masuk production.
- **Q4 — Keputusan pemilik**: Data `azp` lama tidak perlu dimigrasikan ke daftar baru.
- **Q5 — Keputusan pemilik**: Field `azp` lama tidak perlu dipertahankan; kompatibilitas pembaca/penulis field lama tidak diwajibkan.
- **Q6 — Keputusan pemilik**: Data lama tidak perlu diperiksa atau dimigrasikan; rekonsiliasi dan laporan migrasi tidak diperlukan.
- **Q7 — Keputusan pemilik**: Pada level security model, hanya trust admin boleh menambah, mengubah dan menghapus entri; pengguna internal lain hanya boleh membaca. Portal dan anonim tidak diberi akses. Perubahan RPC di luar cakupan pekerjaan.
- **Q8 — Keputusan pemilik**: Perubahan daftar saja, termasuk melalui form parent, tidak membatalkan hasil verifikasi klaim yang sudah dilakukan dalam request; daftar baru berlaku pada verifikasi berikutnya. Jika field issuer lain diubah bersamaan, verifikasi sebelumnya dibatalkan seperti perubahan issuer biasa. Kompatibilitas modul opsional dan snapshot yang memakai field lama tidak diwajibkan. Field lama tidak dipertahankan sesuai Q5.
