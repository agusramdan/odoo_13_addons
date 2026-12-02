# Waiver service-test — persetujuan owner tercatat

Status: OWNER MENYETUJUI USULAN WAIVER untuk penggunaan manual terbatas, melalui pesan «waiver diterima». Keputusan gerbang `ACCEPTED_WITH_WAIVER` belum dapat diterbitkan: Feature task terpisah untuk setiap deviasi belum dibuat atau ditautkan, dan PR belum terbuka. Status pengujian tetap seperti tercatat di bawah.

## Penggunaan yang diusulkan

Skill berstatus INCOMPLETE / EKSPERIMENTAL untuk eksplorasi manual terbatas oleh pengguna teknis pada lingkungan dan addon tepercaya. Bukan test gate, bukti penerimaan, sandbox, atau jaminan cleanup. Doctor tetap wajib; jangan bypass `memory=false`. Pada pemeriksaan terakhir doctor gagal, sehingga penggunaan runner saat itu terhalang, bukan siap dijalankan. Hasil sukses tetap `UNKNOWN_ERROR`; jangan tafsirkan sebagai PASS. Log mentah dan screenshot ditahan secara default, retensi container ditolak.

## Deviasi dan tindak lanjut yang diperlukan

Setiap butir memerlukan Feature task terpisah dengan ID/link sebelum keputusan waiver final. Belum ada task yang dibuat.

1. Integrasi Odoo/PostgreSQL dan skenario negatif: NOT RUN; tertahan kapasitas dan bukti runtime. Tindak lanjut: Feature task terpisah untuk menjalankan matriks integrasi dan mencatat hasil. ID: BELUM DIBUAT.
2. Browser Chromium, selector dan skenario negatif: NOT RUN; image browser belum dibangun, bukti khusus browser belum tersedia. Tindak lanjut: Feature task terpisah untuk image tepercaya, HttpCase dan matriks browser. ID: BELUM DIBUAT.
3. Provenance image/dependensi dan origin addon yang dimuat: NOT VERIFIED; ketidaksesuaian identitas image belum dijelaskan. Tindak lanjut: Feature task terpisah untuk verifikasi identitas, provenance dan origin runtime. ID: BELUM DIBUAT.
4. Isolasi paralel dan cleanup nyata: NOT RUN; kepemilikan dan cleanup tidak boleh diasumsikan. Tindak lanjut: Feature task terpisah untuk dua sesi dan pengujian cleanup termasuk kegagalan/ketidakpastian. ID: BELUM DIBUAT.
5. Konsistensi hasil dan bukti aman end-to-end: NOT VERIFIED; unit/mock bukan bukti runtime. Tindak lanjut: Feature task terpisah untuk verifikasi matriks hasil serta kebijakan bukti default. ID: BELUM DIBUAT.

Unit terakhir: 87 lulus. Doctor terakhir: `memory=false`; Odoo image tersedia, browser image belum disiapkan. Rincian dan bukti aktual: `verification-service-test.md`.

## Keputusan owner

Owner menyetujui usulan waiver melalui pesan «waiver diterima». Tautan Feature task terpisah untuk setiap deviasi masih diperlukan sebelum keputusan gerbang dapat difinalkan. Waiver tidak mengubah status tes menjadi PASS, tidak membuktikan skill berfungsi, tidak mengizinkan bypass doctor, dan tidak berarti PR diterima/merge atau deployment. Handoff SDLC juga membutuhkan PR terbuka setelah gate terpenuhi; jangan commit/push tanpa izin.
