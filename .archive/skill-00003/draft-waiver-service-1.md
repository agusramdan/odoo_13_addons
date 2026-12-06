# Draft waiver hambatan service-1 — BELUM DISETUJUI

Keputusan tahap 4: **belum ada**. Dokumen ini bukan penerimaan atau otorisasi menjalankan tes. Owner saja yang dapat memutuskan waiver; setiap item memerlukan alasan risiko, cakupan tepat dan task Feature follow-up terpisah yang disetujui Owner. Task-task tersebut **belum ada**. Jangan tetapkan `ACCEPTED_WITH_WAIVER` sampai semua syarat terpenuhi. Alternatif yang disarankan: selesaikan hambatan dan jalankan tes sebelum meminta keputusan.

## Bukti pemeriksaan mandiri 2026-12-01 UTC

- HEAD `18d572a6afd53f60627f0bf915882bda29d77742`; working tree diotorisasi, bukan snapshot immutable. `git ls-files -z --cached --others --exclude-standard -- amr_resource | sort -z | xargs -0 sha256sum | sha256sum`: `12ca241f125a551b38b76e658124d2249138c4abb4fe3144b80d9b07e008a330`. Hash mencakup daftar file addon dan isi, bukan closure dependensi atau seluruh input runtime. `git diff --check`: exit 0, tanpa output.
- Python 3.14.10: `python3 -m unittest discover -s .agents/skills/odoo-integration-test/tests -q`: exit 0, 43 tests OK. `python3 -m unittest discover -s .agents/skills/odoo-browser-test/tests -q`: exit 0, 29 tests OK. Keluaran RUN/EVIDENCE, error dan cleanup browser adalah fixture/mock tes, bukan eksekusi browser atau bukti Docker lifecycle. Ini tes infrastruktur offline, bukan tes addon, ORM, integrasi atau UAT.
- Runner unit addon resmi **NOT RUN pada pemeriksaan ini**: skrip membangun image dan menginstal dependensi dari Dockerfile; provenance/paritas image cache belum diverifikasi, sehingga tidak melakukan build atau instalasi spekulatif. Hasil historis 67 passed/73% di `test-report.md` bukan verifikasi ulang kandidat sekarang. Image cache ID `sha256:aa04c5d0074d8422b9c2621d2fdaf89a8b7be9eff64b9b32f14c871493098b2c`; paritas belum dibuktikan.
- Ledger resmi `.runtime/service-1-attempts.ledger`: `0`, mode 0600; `/workspace` dan `.runtime` mode 0755. Tidak ada reservasi, eksekusi integrasi/browser atau reset; batas gabungan tiga, sisa tiga menurut otorisasi Owner dan ledger. Izin 0775 dalam catatan historis bukan keadaan pengamatan ini.
- Guard integrasi pada `.agents/skills/odoo-integration-test/scripts/run_odoo13_docker.py:349,353` eksplisit memblokir integritas transfer Docker dan cleanup secret yang belum terverifikasi. Browser `.agents/skills/odoo-browser-test/scripts/run.py:109-112` memblokir UAT tanpa controller terverifikasi. `.agents/skills/odoo-uat/SKILL.md` tidak tersedia. Jangan melewati guard atau membaca secret.

## Item usulan waiver — masing-masing NOT RUN

| Item | Cakupan dan alasan faktual | Follow-up terpisah yang perlu disetujui Owner |
|---|---|---|
| I1 | Discovery, overwrite, nilai hilang/null, profil dan draft arsip; runner integrasi diblokir. | Feature I1: pulihkan prasyarat, jalankan selector dan catat assertion serta hasil. Belum dibuat/disetujui. |
| I2 | Grup, state, ACL/rule dan tidak ada request/write sebelum penolakan; ORM nyata belum diuji. | Feature I2: verifikasi fixture ACL/rule dan jalankan tes akses tanpa sudo pada aksi. Belum dibuat/disetujui. |
| I3 | Validasi atomik, semua field invalid, pesan aman dan kegagalan discovery; assertion integrasi belum dieksekusi. | Feature I3: lengkapi matriks/oracle dan sanitasi; jalankan integrasi. Belum dibuat/disetujui. |
| I4 | Policy, katalog, metadata, regresi runtime dan audit dependensi; runtime Odoo belum diuji. | Feature I4: lengkapi audit baseline/closure dan jalankan tes policy/regresi. Belum dibuat/disetujui. |
| T1 | Gate transport, proxy, DNS, redirect, timeout dan batas ukuran; bukti offline historis parsial bukan gate lengkap. | Feature T1: lengkapi gap proxy/revalidasi, jalankan suite transport terisolasi sesuai oracle dan catat batas mock. Belum dibuat/disetujui. |
| T2 | Gate URL issuer root/path/trailing slash; oracle OIDC independen belum diverifikasi. | Feature T2: verifikasi OIDC Discovery 1.0 §4.1 terhadap URL aktual; selesaikan perbedaan bersama Owner dan jalankan tes. Belum dibuat/disetujui. |
| B1 | Visibilitas, aksi dan perilaku save form; controller browser diblokir, selector dan fixture lintas HTTP belum terbukti. | Feature B1: verifikasi controller, selector, fixture dan jalankan browser terisolasi. Belum dibuat/disetujui. |
| B2 | Katalog read-only dan hak efektif; browser belum dijalankan. Dokumentasi bukan bukti UI. | Feature B2: verifikasi selector serta jalur edit dan jalankan browser terisolasi. Belum dibuat/disetujui. |
| U1 | UAT pengguna dan keputusan Owner belum ada; seluruh observasi pengguna NOT RUN. | Feature U1: atur UAT terotorisasi, simpan bukti dan keputusan Owner. Belum dibuat/disetujui. |

Risiko dan justifikasi penerimaan setiap item belum diberikan Owner. Baris di atas menjelaskan penyebab NOT RUN, bukan alasan yang telah disetujui untuk menerima risiko.

## Prosedur handoff Owner / model AI lain

1. Baca `.runtime/test-plan.md`, `.runtime/acceptance-criteria.md`, `.runtime/test-report.md`, `.runtime/crosswalk-service-1.md` dan audit prasyarat. Periksa ulang working tree, hash kandidat dan ledger resmi tanpa mengubahnya; jangan gunakan snapshot scratch historis tanpa validasi ulang.
2. Pulihkan atau sediakan workflow UAT yang diwajibkan; verifikasi controller mengikat kandidat/selector/ledger resmi dan batas gabungan. Buktikan transfer kandidat lengkap, secret cleanup termasuk kegagalan/interupsi, ownership dan cleanup resource dengan fixture sintetis; pertahankan guard sampai bukti memadai. Pastikan izin direktori aman pada saat run. Jangan mencetak/membaca secret.
3. Ikat snapshot lengkap dan immutable termasuk tes dan dependensi; audit image Odoo/PostgreSQL, provenance dan closure. Selesaikan gap fixture lintas HTTP, selector, sanitasi log, crosswalk dan oracle standar. Gunakan lingkungan sintetis disposable terisolasi; jangan mengakses produksi.
4. Hanya setelah semua prasyarat dan otorisasi berlaku, lakukan reservasi atomik sah pada ledger resmi sebelum setiap percobaan integrasi/browser; maksimal tiga gabungan, tanpa reset. Catat identitas tes terkumpul, hasil aktual, resource dan cleanup terverifikasi. Jangan menjalankan integrasi/browser jika guard masih memblokir.
5. Jalankan unit addon pada runner dan interpreter yang diwajibkan setelah provenance/paritas dependensi terpenuhi; catat hasil aktual terpisah dari gate integrasi/browser. Pertahankan semua NOT RUN atau FAIL yang sebenarnya.
6. Jika Owner memilih waiver, buat Feature follow-up **terpisah per item**, dapatkan persetujuan Owner atas setiap task, alasan risiko dan cakupan, lalu catat keputusan eksplisit Owner serta tautan task. Jika tidak, tetap tanpa keputusan tahap 4. Buka PR hanya sesuai otorisasi dan workflow; penerimaan PR, merge dan deployment terpisah.
