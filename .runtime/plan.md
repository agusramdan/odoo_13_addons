# Stage 2 — Rencana Authorized Party

## Gerbang dan konflik
- Pemilik secara eksplisit menyetujui intent, spesifikasi dan kriteria serta meminta perencanaan dalam instruksi sesi. Metadata pada ketiga dokumen masih menyatakan draft/belum disetujui; jangan mengubahnya atau menganggap persetujuan tidak ada. Persetujuan sesi menjadi dasar rencana ini.
- **[RESOLVED] Q2/AC-003**: Pemilik mengonfirmasi validasi karakter sama seperti Audience: ASCII <= 32 dan DEL ditolak; jangan menambahkan larangan Unicode yang tidak diterapkan Audience.
- **[RESOLVED] AC-009**: Pemilik menyetujui read untuk pengguna internal; portal dan anonim tidak diberi akses. Trust admin memiliki CRUD. ACL eksternal bersifat aditif dan belum diverifikasi.
- **[RESOLVED] AC-015/Q8**: Pemilik menyetujui perubahan daftar saja, termasuk melalui form parent, tidak menginvalidasi provenance. Perubahan campuran daftar dan field issuer lain tetap menginvalidasi. Uji kedua jalur.
- Ketiga klarifikasi pemilik telah dicatat pada spesifikasi dan AC. Implementasi belum dimulai.

## Arsitektur dan keputusan teknis
```mermaid
flowchart LR
  UI[Form Resource] --> I[Issuer]
  I --> L[allow_list: entri per issuer]
  ACL[ACL model] --> L
  T[JWT / opaque] --> C[claims]
  L --> C
  C --> P[Provenance request]
```
- Odoo 13 Community; hanya source produksi `amr_resource`; tanpa dependensi Python baru. Tidak ada endpoint atau cron baru.
- `oidc.issuer.register.allow_list`: One2many `oidc.issuer.register.authorized.party`, inverse `issuer_id`. Anak: `value` Char required, `issuer_id` Many2one required, indexed, cascade; SQL unique `(issuer_id, value)`. Simpan exact tanpa trim/normalisasi; pastikan perilaku field Char Odoo 13 tidak memangkas nilai sebelum validasi. Constraint validasi mengikuti jawaban blocker Unicode. Nama ini keputusan desain, bukan klaim implementasi saat ini.
- `azp` Char dihapus dari model dan view; `allow_missing_azp` dipertahankan. Tidak ada pembacaan, pemeriksaan, pemindahan atau laporan data lama. Upgrade DB dapat menyisakan kolom fisik yatim: bukan API field yang dipertahankan; verifikasi secara terpisah tanpa memigrasikan isinya. Modul opsional, snapshot dan pembaca/penulis lama tidak dijamin kompatibel; `amr_oidc_resource` tidak diubah.
- `claims(self, claims, opaque=False, require_jti=True)`: daftar kosong melewati hanya pemeriksaan `azp`, termasuk claim tidak valid/absen; semua validasi token lain tetap berlaku. Daftar tidak kosong: claim hadir wajib `_string` dan tepat sama dengan satu `value`, case-sensitive; claim absen diterima hanya `allow_missing_azp=True`. JWT dan opaque memakai jalur yang sama.
- ACL model baru: trust admin CRUD, non-trust read saja dalam cakupan yang diklarifikasi; system admin mewarisi trust admin. Jangan gunakan `sudo()` untuk melewati ACL. ACL bersifat aditif, sehingga hak dari addon lain harus dievaluasi sebagai risiko deployment. Lifecycle form non-draft readonly; validasi anak seperti Audience memeriksa parent asal dan tujuan draft, tanpa aturan larangan penghapusan entri terakhir. Ini bukan klaim pembatasan RPC/ORM menyeluruh; perubahan custom machine RPC tidak termasuk cakupan. Pertahankan blok issuer/Audience yang ada.
- Anak langsung berubah tidak memanggil `_invalidate_request_policy`; tangani jalur One2many melalui parent sesuai klarifikasi Q8. Perubahan issuer lain dan Audience tetap menginvalidasi. Validasi dalam transaksi Odoo; gunakan savepoint untuk uji kegagalan dan buktikan rollback, jangan commit parsial. Tidak log token, kredensial atau header sensitif. ORM tanpa SQL mentah; lookup nilai per issuer, hindari query per entri.

## Matriks keterlacakan
| Kebutuhan | Komponen | Tugas |
|---|---|---|
| FR-001; AC-001–003; BR-007 | model, validasi, form | TASK-001, TASK-003 |
| FR-002; AC-004–006; BR-001–003 | `claims` | TASK-002 |
| FR-003; AC-007–008 | hapus field lama, batas upgrade | TASK-002, TASK-003, TASK-004 |
| FR-004; AC-009–010, AC-015; BR-011–012 | ACL, provenance, machine RPC tetap | TASK-001, TASK-003, TASK-004 |
| FR-005; AC-011–016; BR-004–014 | regresi audience, lifecycle, token, provenance, auth, discovery | TASK-001–004 |

## Tugas berurutan
Setiap tugas: Red (tes gagal), Green (implementasi minimum), Refactor, tes ulang, commit atomik hijau pada branch non-main/master; jangan commit `.runtime/`. Target tes mungkin perlu disesuaikan setelah memeriksa runner aktual, tanpa memperluas source produksi. Gerbang blocker di atas berlaku sebelum bagian yang terdampak.

### TASK-001 — Model dan keamanan
- **Target:** `amr_resource/models/trust_registry.py`, `amr_resource/security/ir.model.access.csv`, `amr_resource/tests/integration/test_lifecycle.py`; bila perlu registrasi `amr_resource/tests/integration/__init__.py`. **Dependensi:** klarifikasi Q2, cakupan read AC-009, Q8.
- Tambah One2many dan model anak sebagaimana desain; constraint unik SQL dan validasi nilai; `create`, `write`, `unlink` memeriksa parent draft, termasuk kedua parent saat reparent, tetapi hapus terakhir diperbolehkan. Jangan menyalin larangan Audience terakhir atau invalidasi provenance anak. Tes batch gagal tanpa perubahan parsial menggunakan `self.env.cr.savepoint()`.
- Tes required, invalid sesuai klarifikasi, duplikat sama issuer, case berbeda, nilai exact, issuer berbeda, reparent draft/non-draft, hapus terakhir, read/CRUD trust/system/non-trust/code admin, akses tambahan yang teramati. Tes direct child serta One2many parent untuk Q8; payload campuran tetap invalidasi issuer. Perhatikan parent `write` dan cache ORM.
- **Verifikasi:** jalankan tes lifecycle melalui runner Testcontainers Odoo 13 pada TASK-004; jalankan suite unit `python3 -m unittest discover -s amr_resource/tests/unit -v`. Tidak mengklaim ACL deployment eksternal terverifikasi.

### TASK-002 — Claim dan penghapusan field
- **Target:** `amr_resource/models/trust_registry.py`, `amr_resource/tests/unit/test_trust_security.py`, tes terkait dalam `amr_resource/tests/unit/` yang menggunakan `azp` lama. **Dependensi:** TASK-001.
- Ubah `claims` sesuai tabel desain; hapus definisi field `azp`, tanpa migrasi data. Sesuaikan fixture untuk recordset `allow_list`. Pastikan pemeriksaan audience dan claim lain tidak dilewati.
- **Verifikasi:** `python3 -m unittest discover -s amr_resource/tests/unit -v`; uji dua entri cocok, salah case/tidak cocok, nilai hadir invalid dengan kedua boolean, claim absen dengan kedua boolean, daftar kosong dengan semua variasi serta token lain invalid; JWT dan opaque. Jalankan coverage sesuai kebijakan `pytest --cov=<module> --cov-report=term-missing --cov-fail-under=80`, menggunakan target modul yang benar untuk harness repo; minimal 80% atau waiver pemilik. Jangan mengklaim coverage sebelum hasil nyata.

### TASK-003 — Form dan provenance
- **Target:** `amr_resource/views/trust_registry_views.xml`, `amr_resource/models/trust_registry.py`, `amr_resource/tests/integration/test_lifecycle.py`, `amr_resource/tests/browser/test_browser.py`. **Dependensi:** TASK-001–002, klarifikasi Q8.
- Ganti field form lama dengan editor `allow_list` seperti Audience, readonly di luar draft. Pastikan perubahan daftar saja lewat parent/anak menjaga klaim request, tetapi perubahan issuer lain, payload campuran dan Audience tetap membatalkan. Jangan menambah perubahan RPC; pertahankan blok existing. Sertakan pengujian simpan/buka ulang, readonly, transisi production daftar kosong, provenance dan log bebas rahasia.
- **Verifikasi:** integration dan browser Odoo 13 pada TASK-004, termasuk pemeriksaan modifier dan interaksi form sebenarnya; ulangi suite unit TASK-002.

### TASK-004 — Review dan verifikasi independen
- **Target:** `.runtime/dev-notes.md`, `.runtime/review-report.md`, `.runtime/test-report.md`; tes produksi hanya dalam `amr_resource/tests/` bila cakupan AC kurang. **Dependensi:** TASK-001–003 committed hijau. Reviewer read-only; tester hanya tes, sesuai persona.
- Reviewer audit diff, ACL aditif, akses model, batas RPC, field lama dan kompatibilitas, validasi serta rollback, parent/anak provenance, rahasia, traceability dan coverage; tulis `APPROVED` atau `CHANGES_REQUESTED`. Tester mulai setelah `APPROVED`.
- Tester petakan bukti setiap AC-001–016; jalankan suite unit dan integrasi/DB/browser terisolasi dengan `.agents/skills/odoo-testcontainers/SKILL.md`, Odoo 13 dan PostgreSQL; uji instalasi dan upgrade baseline terpisah tanpa memeriksa/memigrasikan isi `azp`. Verifikasi regresi JWT/opaque, Audience, issuer, auth, discovery, ACL, provenance dan rollback. Catat hasil per kasus dan cleanup resource; jangan simpan log mentah berisi rahasia.
- **Keterbatasan runner aktual:** skill menyatakan hasil sukses masih `UNKNOWN_ERROR` karena origin addon belum diverifikasi; upgrade dan browser tidak dapat membuktikan PASS dengan runner ini. Jangan menyatakan `PASSED` hanya dari hitungan tes atau `--trust-addons`. Tester harus memperoleh mekanisme bukti independen yang tepercaya, termasuk eksekusi browser dan efek upgrade, atau laporkan `FAILED`/terblokir dan eskalasi manusia. Upgrade tidak memerlukan pemeriksaan nilai lama; pastikan kompatibilitas tidak diklaim.
- Klasifikasikan `[CODE_DEFECT]` ke developer, `[INFRA_ERROR]` coba ulang sekali lalu manusia, `[SPEC_CONFLICT]` ke Analyst/planner. Maksimum tiga iterasi, dua kegagalan fix untuk satu defect/finding kritis eskalasi; iterasi >=2 hanya temuan terbuka dan regresi.

## Risiko dan rollback
- Upgrade tanpa migrasi membuat daftar awal kosong sehingga pemeriksaan `azp` lolos: perlu kesiapan operasional pemilik sebelum deployment. Tidak menyiratkan validasi token lain dilewati.
- Penghapusan field dapat merusak pembaca eksternal, view opsional dan snapshot lama; tidak dijamin kompatibel. Data/konfigurasi nyata dan ACL deployment tidak diverifikasi. Jangan modifikasi modul eksternal untuk menutupi risiko.
- Rollback deployment lewat backup DB dan versi addon yang konsisten sesuai prosedur operator; tidak mengasumsikan kolom yatim atau nilai lama tetap tersedia. Koordinasikan pemulihan dengan operator; tanpa migrasi balik otomatis.
- Status tes pada tahap ini: belum dijalankan. Source dan discovery statis bukan bukti runtime.
