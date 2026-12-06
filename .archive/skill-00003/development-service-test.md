# Development service-test

## Identitas image dan sumber — 2026-12-03

- RED/GREEN: `test_identity.py` berturut-turut gagal karena `local_image_id`, `archive_id`, field laporan dan integrasi identitas runner belum ada; setiap kasus lulus setelah implementasi. Test integrasi wiring memeriksa sumber, bukan runtime Docker.
- Runner mengunci ID konten image lokal PostgreSQL dan Odoo sebelum provisioning; mencatat ID dan SHA-256 arsip addon/dependensi lokal pada laporan. Image ID adalah digest konfigurasi, bukan digest manifest registry atau bukti provenance; hash arsip bukan bukti addon yang dimuat. Dependensi dari image dan revisi sumber tidak teridentifikasi. Origin aktual tetap tidak diverifikasi; sukses tetap `UNKNOWN_ERROR`.
- `/home/dev/.hermes/cache/scratch/service-test-venv/bin/python -m unittest discover -s .agents/skills/odoo-testcontainers/tests/unit -q`: exit 0, 76 test OK, 11.439 detik. Unit/mock bukan bukti Docker.
- Doctor exit 2, `memory=false`, `images=false`; runner integration exit 2 `BLOCKED/DOCTOR_FAILED`. Tidak ada resource Docker baru; tidak ada bypass doctor. Integrasi, browser, origin, digest registry, isolasi dan cleanup nyata tetap NOT RUN; belum ACCEPT.

- RED: `python -m unittest discover -s .agents/skills/odoo-testcontainers/tests/unit -p test_fixture_addon.py -v` gagal pada `test_fixture_exercises_form_save_and_permissions`: fixture belum memuat alur form/model.
- GREEN: `/home/dev/.hermes/cache/scratch/service-test-venv/bin/python -m unittest discover -s .agents/skills/odoo-testcontainers/tests/unit -q`: 71 test, OK. Test fixture ini memeriksa struktur/sumber, bukan eksekusi Odoo atau browser. XML diparse Python: OK.
- Fixture: model, ACL Odoo 13, view/action/menu, HttpCase dengan user internal, navigasi action, isi/simpan form, verifikasi ORM, penolakan create untuk portal. Perilaku dan selector browser belum diverifikasi nyata.
- Doctor `/home/dev/.hermes/cache/scratch/service-test-venv/bin/python .agents/skills/odoo-testcontainers/scripts/doctor.py --repo /workspace --odoo-version 13 --module tc_service_test`: exit 2, `ok=false`, `memory=false`, `images=false`. Docker tidak dijalankan; integrasi, Chromium, isolasi dan cleanup NOT RUN.
- Verifikasi identitas image/addon/dependensi, origin yang dimuat dan bukti browser spesifik belum diimplementasikan. Runner tetap fail closed: keberhasilan tetap UNKNOWN_ERROR; hitungan generik tidak membuktikan browser. Jangan gunakan test struktur sebagai bukti penerimaan.
- Tidak menyentuh intent.md atau resource Docker, tidak commit. Lingkungan development tidak menyediakan modul Odoo untuk analisis statis; instalasi dan kompatibilitas fixture belum terbukti.
