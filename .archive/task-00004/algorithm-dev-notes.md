---
iteration: 1
max_iterations: 3
status: IN_PROGRESS
---

# TASK-002 algoritma

- Katalog code-owned dan seed `noupdate` menambahkan RS384/RS512; policy tetap opt-in. README diperbarui. Jalur decode existing tidak diubah.
- TDD: `sh .agents/skills/odoo-unit-test/scripts/run_tests_in_docker.sh --addon amr_resource` RED 3 gagal, 84 lulus setelah fixture request dikoreksi: katalog/seed RS384 tidak tersedia dan decode menolak algoritma baru. GREEN melalui runner coverage di bawah.
- Tes memakai RSA 2048 sintetis dan PyJWT sungguhan untuk RS256/RS384/RS512, JWKS transport mock saja; memeriksa tanda tangan berubah, kunci salah, policy nonaktif, metadata alg salah, policy efektif kosong/tidak dikenal dan claims expired. JWKS fetch tepat satu kali; policy tidak berubah. Tes seed XML statis bukan bukti instalasi/upgrade ORM.
- `sh .agents/skills/odoo-unit-test/scripts/run_tests_in_docker.sh --coverage --coverage-min 80 --addon amr_resource`: 87 lulus, 3 warning deprecation Werkzeug; exit 0. Python 3.7.3; total 85% (1172 statements, 173 missed); `oidc_alogritma.py` 98% (44, 1 missed baris 63); `trust_registry.py` 84% (670, 104 missed). Coverage mengecualikan tes; daftar file lain dan baris missing ada pada output runner. Hasil mencakup tes agen lain yang ada saat run.
- Belum diverifikasi: instalasi Odoo, upgrade dua kali, idempotensi XML ID/policy, ACL/read-only ORM dan browser pada DB nyata. Review dan Testcontainers tahap tester belum dijalankan; tidak menyatakan AC/UAT lulus.
- Tidak mengubah `trust_registry.py` atau tes discovery; tidak commit sesuai instruksi. `graphify update .` dijalankan.
