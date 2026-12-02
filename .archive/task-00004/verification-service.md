# Verifikasi service

## Status

**BLOCKED** — integrasi Odoo, browser wajib, dan UAT belum dijalankan; tidak ada keputusan penerimaan atau waiver. Persetujuan test plan bukan penerimaan hasil maupun otorisasi operasional lengkap.

## Kandidat dan lingkungan

- `DEVPOD_WORKSPACE_ID=service`; HEAD `c7f59c9bdf13b231eff77d382e8d5c0307c2f20e`.
- Status awal: branch `service` ahead 4; perubahan lokal `.runtime/acceptance-criteria.md`, `amr_resource/tests/browser/test_browser.py`; `.runtime/test-plan.md` untracked. Tidak mengubah perubahan tersebut.
- Docker client 29.10.1, server 29.9.0, Compose 5.8.0. Host Python 3.14.9 bukan runtime unit yang diwajibkan.
- Dockerfile unit memakai `odoo:13.0` tanpa digest pada definisi dan mensyaratkan Python 3.7.3; build memakai cache image `584c027b24cd`. Resolusi lengkap dan persetujuan digest/dependency untuk UAT belum dibuktikan.
- Tidak membuat lingkungan Odoo/PostgreSQL UAT, database, atau resource Compose; cleanup UAT tidak diperlukan.

## Perintah dan hasil aktual

1. `git status --short --branch`: berhasil; status awal di atas.
2. `docker --version; docker compose version; docker info --format '{{.ServerVersion}}'; python3 --version; git rev-parse HEAD`: berhasil; versi dan HEAD di atas.
3. `sh .agents/skills/odoo-unit-test/scripts/run_tests_in_docker.sh --addon /workspace/amr_resource`: exit 0; build image dari cache, guard runner memeriksa Python 3.7.3; **71 passed, 3 warnings, 0.28s**. Ini tes unit terisolasi/bermock, bukan bukti ORM, transaksi, database, browser atau UAT. Perintah ini dieksekusi sebelum pemeriksaan menyeluruh persyaratan otorisasi terpisah pada `tests/UAT-ENVIRONMENT-TEMPLATE.md`; jangan anggap pelaksanaannya membuktikan otorisasi UAT. Tidak ada pengujian tambahan dimulai setelah gap otorisasi diketahui.
4. Inspeksi `tests/docker-compose-uat.yml`, `tests/run-uat.sh`, dan `tests/UAT-ENVIRONMENT-TEMPLATE.md`: template mensyaratkan envelope Owner terkini untuk kandidat/diff tepat, kasus, image digest dan dependency, resource, aksi, batas percobaan, masa berlaku, serta cleanup. Wrapper membatasi maksimal tiga percobaan total dan memerlukan konfigurasi eksplisit. Persetujuan test plan tidak memuat envelope lengkap tersebut. Tidak bypass guard, tidak menggunakan layanan/database bersama.
5. Inspeksi `amr_resource/tests/integration/test_discovery.py` dan `amr_resource/tests/browser/test_browser.py`: tes ada, tetapi keberadaan kode bukan hasil eksekusi. Test browser untuk kegagalan discovery yang menampilkan pesan aman dan mempertahankan nilai tidak ditemukan dalam bagian tes discovery yang diperiksa; perlu dilengkapi dan dijalankan. Tidak membuat perubahan pada tes lokal user.

## Gap per AC

Semua status berikut **NOT RUN** untuk integrasi/browser/UAT; unit 71 lulus tidak menggantikan skenario tersebut.

| AC | Gap bukti wajib |
|---|---|
| 1 | Overwrite ketiga endpoint, issuer path/trailing slash, tombol dan reload browser. |
| 2 | Missing/null pada profil jwt dan opaque; hasil form. |
| 3 | Guard grup/state sebelum request/write, visibilitas dua pengguna dan state di browser. |
| 4 | Draft arsip, form baru dan dirty, penyimpanan standar Odoo. |
| 5 | Matriks endpoint invalid/DNS, atomisitas dan sanitasi; pesan browser. |
| 6 | Respons invalid dan tiap kegagalan transport, atomisitas dan sanitasi; pesan browser. |
| 7 | GET/headers/body, redirect/proxy, DNS/preflight dan validasi ulang; unit yang lulus tidak dipetakan per subkasus di laporan ini. |
| 8 | Katalog read-only RS256, akses browser, policy dan pembatasan kunci. |
| 9 | Regresi verifikasi runtime tanpa discovery, kompatibilitas Odoo 13 dan audit cakupan/dependensi menyeluruh. |

## Tindak lanjut

Owner/maintainer perlu memberikan envelope operasional eksplisit sesuai template, termasuk kandidat dan diff saat ini, image immutable/dependency terverifikasi, DB/resource sintetis terisolasi, perintah, batas maksimal tiga percobaan, expiry dan cleanup. Lengkapi cakupan browser yang belum ada; jalankan integrasi dan browser wajib pada Odoo/PostgreSQL terisolasi sesuai batas runner, lalu catat hasil aktual per AC. Tidak ada commit atau push.
