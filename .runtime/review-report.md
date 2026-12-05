---
iteration: 1
max_iterations: 3
status: CHANGES_REQUESTED
escalation_target: developer
---

## Ringkasan
Review substantif baru atas `38b2c9752b20754bcc41fac3cb22cce66f5bb006` terhadap `49b9eca8cdfd12efc84c56975e205823cdf370c5`, branch `task/authorized-party-baseline`. Otorisasi pengguna memungkinkan review ulang walaupun eskalasi lingkungan masih tercatat di `.runtime/dev-notes.md:4`. Temuan lifecycle dan kekurangan tes menghalangi persetujuan. Integrasi, browser, upgrade dan ACL efektif belum dinyatakan lulus.

## Temuan

### [MAJ-001] Default context melewati pemeriksaan draft saat create
`amr_resource/models/trust_registry.py:753-757`: pemeriksaan hanya mengambil `issuer_id` yang eksplisit dalam `vals_list`, sebelum ORM menerapkan `default_issuer_id`. Trust admin dapat menjalankan `env['oidc.issuer.register.authorized.party'].with_context(default_issuer_id=production_id).create({'value': 'client'})`; daftar issuer production berubah tanpa melewati `_check_draft_state`, bertentangan dengan AC-003 dan `.runtime/plan.md:41`. ACL tidak mencegah trust admin melakukan operasi ini. Terapkan default sebelum memeriksa semua parent efektif, termasuk batch, lalu uji context default dan rollback pada Odoo 13. Dasar: judgement, Computes/onchange/constraints.

### [MAJ-002] Bukti tes penting untuk kontrak baru tidak tersedia
`amr_resource/tests/integration/test_lifecycle.py:46-84` hanya menguji sebagian lifecycle dan ACL; tidak menguji duplikat SQL, pemindahan dari/ke parent non-draft, batch rollback, atau mutasi daftar melalui parent dan child dengan klaim terverifikasi. `amr_resource/tests/unit/test_trust_state.py:207-229` hanya memeriksa pemanggilan mock, bukan provenance aktual atau efek One2many. `amr_resource/tests/unit/test_authorized_party.py:42-79` menguji `claims()` dengan profil mock, bukan JWT/opaque penuh dengan daftar terisi. Tambahkan uji ORM/request untuk AC-003 dan AC-015, JWT/opaque positif-negatif, serta form simpan/buka ulang dan readonly AC-001–002; jalankan pada lingkungan Odoo 13 yang tepercaya. Dasar: Tests; `.runtime/plan.md:41-53`.

## Audit dan keterlacakan
- AC-004–006: logika `amr_resource/models/trust_registry.py:411-426` secara statis sesuai exact/case-sensitive, missing dan pengecualian daftar kosong; unit mock mencakup variasi utama. Validasi audience tetap mendahului azp. Bukti end-to-end belum tersedia.
- AC-001–003: field, constraint SQL, validasi dan form ada di `amr_resource/models/trust_registry.py:142,742-767` dan `amr_resource/views/trust_registry_views.xml:71-77`; MAJ-001/002 berlaku. `trim=False` dan `_sql_constraints` perlu pembuktian aktual pada Odoo 13, bukan asumsi dari mock.
- AC-007–008: field lama dihapus; migrasi dan kompatibilitas modul opsional tidak diwajibkan. Daftar kosong melewati pemeriksaan azp (`amr_resource/models/trust_registry.py:419-425`): risiko deployment eksplisit `.runtime/plan.md:62-65`.
- AC-009–010: ACL lokal `amr_resource/security/ir.model.access.csv:2-5` memberi trust CRUD dan internal read; system mengimplikasikan trust (`amr_resource/security/res_groups.xml:10-11`). Portal/public tidak diberi ACL lokal. ACL aditif eksternal dan efektivitas runtime belum diverifikasi; perubahan machine RPC di luar scope.
- AC-011–016: diff tidak mengubah logika audience, JWT/opaque lainnya, auth atau discovery kecuali percabangan azp dan invalidasi parent. `amr_resource/models/trust_registry.py:262-264,685-687,753-767` menunjukkan pengecualian invalidasi daftar dan invalidasi child audience; Q8 belum dibuktikan pada ORM/request nyata. Payload campuran secara statis menginvalidasi. Tidak ditemukan logging baru pada diff; keamanan log keseluruhan belum dibuktikan.
- Audit keamanan diff: tidak ada sudo, SQL mentah, route, eval, akses file atau logging baru. Constraint SQL deklaratif. Hak eksternal dan skenario lintas addon belum terbukti aman. Modul eksternal dan snapshot lama dikecualikan sesuai `.runtime/spec.md:33,44`.

## Gerbang dan bukti
- Satu commit baseline menggabungkan tugas; urutan commit atomik per TASK dan TDD lengkap tidak terbukti (`.runtime/dev-notes.md:14`; `.runtime/plan.md:36-37`). Source dan tes tidak diubah selama review. Perubahan skill testcontainers di working tree di luar scope.
- Verifikasi independen: `sh .agents/skills/odoo-unit-test/scripts/run_tests_in_docker.sh --coverage --coverage-min 80 --addon amr_resource`: **92 passed**, total **85%**, `trust_registry.py` **84%**, Python 3.7.3. Mock bukan bukti ORM/DB. Baris create/write/unlink baru `trust_registry.py:755-767` tercatat belum tercakup.
- Alternatif host `python3 -m unittest discover -s amr_resource/tests/unit -q` gagal: 28 tes, 11 errors, `ModuleNotFoundError: No module named 'werkzeug'`; ini keterbatasan lingkungan host, bukan diagnosis defect source.
- `ruff check` pada enam file Python berubah menghasilkan 66 diagnostik, termasuk banyak temuan lama dan aturan modern yang tidak selalu cocok Odoo 13; bukan clean. `semgrep` tidak tersedia. Pemeriksaan image `odoo:13.0` mengonfirmasi `BaseModel.with_user` tersedia.
- Dua percobaan integrasi sebelumnya `UNKNOWN_ERROR`, bukan lulus (`.runtime/dev-notes.md:16`). Tidak menjalankan integrasi/browser/upgrade pada review ini. Coverage tidak membuktikan ACL, constraint SQL, rollback, provenance atau seluruh AC.

## Tindak lanjut
Developer: perbaiki MAJ-001; lengkapi tes MAJ-002 dan bukti TDD/commit sesuai tata kelola. Setelah review disetujui, tester memverifikasi seluruh AC, instalasi, upgrade, ACL efektif, rollback, provenance dan browser secara terisolasi. Jangan menyimpulkan integrasi lulus dari unit mock.

Guidelines read: Imports; Naming and model layout; Translate only static literals; Recordsets/domains/context; Computes/onchange/constraints; Methods and extension points; Transactions/exceptions; Fields; Views/actions/data; Access rights; Batch ORM calls; Performance conventions; Tests; Plain ASCII punctuation; Changes in a stable version (dibaca sebagai referensi, branch target bukan branch rilis); odoo-security audit. File yang berubah dipetakan ke Python/ORM/Fields, security, XML, dan Tests; tidak ada perubahan static/.
