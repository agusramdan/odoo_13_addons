# Rencana pengujian dan UAT — `service-test`

## Persiapan tester

Gunakan otomasi Python dan lingkungan Docker terisolasi, daemon, image Odoo 13/Chromium, PostgreSQL, addon uji khusus serta dependensi yang tepercaya. Catat perintah, versi, digest, sumber/revisi addon dan dependensi, selector serta identitas sesi tanpa kredensial. Tidak ada klaim sandbox; isolasi dan bukti bergantung pada lingkungan tepercaya. Siapkan resource pembanding yang aman untuk membuktikan cleanup tidak menyentuh sesi lain.

## Matriks wajib — NOT RUN untuk perubahan yang direncanakan

| Jenis | Skenario dan hasil yang diharapkan |
| --- | --- |
| Unit | Validasi selector, pemetaan hasil, origin, parsing bukti, batas path/ukuran, error dan cleanup; ketidakpastian tidak PASS. |
| Integrasi nyata | Install addon uji, jalankan test sukses dan assertion gagal; cocokkan selector, jumlah benar-benar berjalan, exit status dan hasil. Verifikasi sumber addon aktual dan dependensi; konflik/asal tak dikenal tidak PASS. |
| Integrasi nyata | Nol test, skip saja, timeout, bukti hilang/tidak konsisten, kegagalan infrastruktur dan cleanup: masing-masing tidak PASS, status aktual dicatat. |
| Browser nyata | HttpCase Chromium sukses: login pengguna khusus, navigasi, formulir, simpan dan verifikasi; izin bila tersedia. Bukti khusus browser dan test terpilih wajib ada. |
| Browser negatif | Assertion gagal, browser tidak tersedia/gagal, skip, selector tanpa test dan timeout: masing-masing tidak PASS; hitungan native generik saja tidak membuktikan browser. |
| Isolasi/cleanup | Dua sesi bersamaan: DB, jaringan dan resource terpisah; hentikan salah satu, pastikan sesi lain dan resource pembanding tetap ada. Uji cleanup gagal/tidak pasti dan pembentukan resource berstatus tidak pasti tanpa penghapusan berdasarkan label saja. |
| Bukti/retensi | Pastikan default menahan log mentah dan screenshot; jika kebijakan retensi eksplisit disetujui, uji akses, lokasi, ukuran, masa simpan, penghapusan dan kegagalan ekstraksi. Retensi container yang tidak aman tetap ditolak. |

## UAT dan keputusan

Petakan setiap kriteria penerimaan ke hasil aktual dan bukti aman; catat FAIL/NOT RUN dan keterbatasan tanpa mengubahnya menjadi PASS. Simpan kegagalan tanpa rahasia sesuai kebijakan. ACCEPT hanya jika seluruh tes integrasi wajib lulus dan kriteria terpenuhi; hanya owner dapat menyetujui ACCEPTED_WITH_WAIVER, menyebut setiap deviasi, status aktual, alasan, cakupan dan task tindak lanjut terpisah. Review dan verifikasi tetap mendahului PR terbuka; belum ada keputusan penerimaan pada tahap analisis.

## Riwayat hasil terdahulu

Hasil berikut historis, bukan hasil verifikasi perubahan yang direncanakan.

TDD: `test_selection.py` pertama gagal karena `odoo_command` belum menerima selector, kemudian lulus; test CLI gagal karena opsi belum ada, kemudian lulus; penolakan selector pada install gagal sebelum validasi ditambahkan.

- `/home/dev/.hermes/cache/scratch/odoo-tc-env/bin/python -m unittest discover -s .agents/skills/odoo-testcontainers/tests/unit -q`: 68 test lulus. Test regresi hitungan browser gagal sebelum perbaikan, lulus setelahnya.
- Doctor: `.../bin/python .agents/skills/odoo-testcontainers/scripts/doctor.py --repo /workspace --odoo-version 13`: `ok: true`; pemeriksaan awal bukan bukti browser.
- `/home/dev/.hermes/cache/scratch/odoo-tc-venv/bin/python -m unittest discover -s .agents/skills/odoo-testcontainers/tests/integration -p test_dependencies.py -v`: 3 test, 2 berhasil, 1 skip; bukti provisional bukan PASS skill.
- Docker aktual: selector `/amr_resource:TestIssuerBrowser.test_discovery_visibility`, image lokal `odoo-browser-eae8581e88134621a7c53d6651aaade0:local`: `UNKNOWN_ERROR`, native count 1, cleanup `PASS`, 35.5 detik. Hitungan tersebut bukan bukti browser berjalan atau assertion berhasil.
- Screenshot, concurrency, retensi: belum diverifikasi pada perubahan ini.

Host Python awal tidak memiliki PyYAML/docker; venv scratch memakai requirements skill. Jangan gunakan hasil unit/mock sebagai pengganti uji browser nyata.
