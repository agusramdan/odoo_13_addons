# Rencana dan hasil pengujian

TDD: `test_selection.py` pertama gagal karena `odoo_command` belum menerima selector, kemudian lulus; test CLI gagal karena opsi belum ada, kemudian lulus; penolakan selector pada install gagal sebelum validasi ditambahkan.

- `/home/dev/.hermes/cache/scratch/odoo-tc-env/bin/python -m unittest discover -s .agents/skills/odoo-testcontainers/tests/unit -q`: 68 test lulus. Test regresi hitungan browser gagal sebelum perbaikan, lulus setelahnya.
- Doctor: `.../bin/python .agents/skills/odoo-testcontainers/scripts/doctor.py --repo /workspace --odoo-version 13`: `ok: true`; pemeriksaan awal bukan bukti browser.
- `/home/dev/.hermes/cache/scratch/odoo-tc-venv/bin/python -m unittest discover -s .agents/skills/odoo-testcontainers/tests/integration -p test_dependencies.py -v`: 3 test, 2 berhasil, 1 skip; bukti provisional bukan PASS skill.
- Docker aktual: selector `/amr_resource:TestIssuerBrowser.test_discovery_visibility`, image lokal `odoo-browser-eae8581e88134621a7c53d6651aaade0:local`: `UNKNOWN_ERROR`, native count 1, cleanup `PASS`, 35.5 detik. Hitungan tersebut bukan bukti browser berjalan atau assertion berhasil.
- Screenshot, concurrency, retensi: belum diverifikasi pada perubahan ini.

Host Python awal tidak memiliki PyYAML/docker; venv scratch memakai requirements skill. Jangan gunakan hasil unit/mock sebagai pengganti uji browser nyata.
