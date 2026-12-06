# Rencana Perbaikan Skill `odoo-sdlc`

## Tujuan dan Ruang Lingkup

Menindaklanjuti [spec.md](spec.md) dengan memperjelas bukti verifikasi, akhir workflow, otorisasi commit, persetujuan Owner, dan cakupan unit. Sasaran perubahan adalah `.agents/skills/odoo-sdlc/SKILL.md` beserta dokumen pendukung skill jika diperlukan. Perubahan runner, addon, kebijakan CI, push, dan pembuatan PR tidak termasuk pekerjaan ini.

## Keadaan dan Keputusan Terbuka

- **Akhir workflow:** tentukan apakah hasilnya PR terbuka atau paket siap-PR setelah memeriksa kebijakan repository dan maksud Owner. Jangan menganggap akses atau otorisasi push sebagai sesuatu yang sudah tersedia.
- **Bukti independen:** periksa konfigurasi CI dan alat yang tersedia. Jangan menyatakan sumber tertentu tepercaya atau independen tanpa bukti. Pisahkan kemampuan alat coverage unit langsung dari status runner Testcontainers dan catat batas masing-masing.
- **Persetujuan Owner:** skill saat ini meminta persetujuan untuk intent, spec, dan acceptance criteria. Tentukan apakah aturan ini dipertahankan atau diubah berdasarkan kebijakan dan keputusan Owner; jangan menghapusnya hanya karena belum praktis.

Keputusan yang belum dapat diambil dengan bukti dan otorisasi yang tersedia dicatat sebagai terbuka. Lanjutkan pekerjaan yang tidak bergantung padanya; jangan mengklaim bagian yang bergantung sudah selesai.

## Urutan Pekerjaan

1. **TASK-1 — Telusuri konteks dan tetapkan dasar keputusan** (FR-1–FR-5)
   - Baca kembali skill SDLC, skill Testcontainers dan unit test, skrip coverage terkait, serta kebijakan Git/CI repository yang relevan.
   - Catat kemampuan aktual alat, batas kepercayaan, kebijakan yang ditemukan, dan keputusan terbuka. Bedakan fakta dari usulan.
   - Hasil: catatan dasar keputusan yang dapat dirujuk dalam laporan kerja.

2. **TASK-2 — Rancang aturan bukti dan status** (FR-1, AC-1, AC-6)
   - Definisikan bukti terverifikasi, provisional, gagal, tidak dijalankan/terblokir, dan waiver; status bukti dan keputusan gate dicatat terpisah.
   - Tentukan syarat minimum sumber independen, informasi identitas kode dan lingkungan yang diuji, serta cara mencatat hasil dan keterbatasan. Jangan menjamin independensi hanya dari nama CI atau jenis runner.
   - Jelaskan bahwa `UNKNOWN_ERROR` tetap provisional, angka coverage provisional tidak dengan sendirinya memenuhi gate, dan waiver tidak mengubah hasil aktual.
   - Hasil: aturan yang mencakup behavioral verification dan unit coverage, termasuk kondisi blocked.

3. **TASK-3 — Selaraskan lifecycle, commit, dan persetujuan** (FR-2–FR-4, AC-2–AC-4)
   - Terapkan keputusan akhir workflow secara konsisten pada deskripsi, tahapan, dan exit criteria. Jika PR diwajibkan, tentukan bukti PR dan prasyarat otorisasi; jika handoff dipilih, definisikan isi paket handoff.
   - Satukan aturan commit untuk kedua jalur; catat milestone hijau dan status handoff ketika commit tidak diizinkan atau tidak tersedia. Pertahankan commit atomik bila diotorisasi.
   - Tetapkan titik persetujuan, bukti identitas/keputusan/konteks, dan status pekerjaan yang bergantung pada persetujuan. Jangan menyimpulkan persetujuan dari tidak adanya jawaban.
   - Hasil: aturan yang dapat dijalankan tanpa menyamakan izin implementasi dengan izin push atau publikasi.

4. **TASK-4 — Perjelas pengukuran coverage** (FR-5, AC-5)
   - Definisikan addon terdampak dan denominator yang dapat direproduksi, termasuk sumber Python produksi yang belum terimpor serta pengecualian tests, fixtures, dan file non-produksi.
   - Tentukan pelaporan per addon, target 80% untuk keseluruhan sumber yang ditetapkan, dan perbedaan dengan coverage baris yang berubah. Periksa apakah alat yang dipilih benar-benar menghitung denominator tersebut; jika tidak, catat keterbatasan dan blokir gate atau gunakan waiver yang valid.
   - Definisikan data laporan: revisi atau identitas perubahan yang diuji, perintah, interpreter, daftar file dan pengecualian, jumlah tes, persentase, sumber bukti, dan hasil.

5. **TASK-5 — Tinjau konsistensi dan siapkan handoff** (AC-1–AC-7)
   - Tinjau seluruh skill hasil perubahan, termasuk tabel tahapan, loop remediasi, alur ringan, exit criteria, waiver, dan referensi alat; pastikan tidak ada aturan lama yang bertentangan dengan aturan baru.
   - Periksa setiap kriteria penerimaan terhadap teks akhir menggunakan skenario di bawah. Rekam temuan, pemeriksaan yang dilakukan, keputusan terbuka, dan batas bukti di `.runtime/review-report.md` dan `.runtime/test-report.md` sesuai kebutuhan workflow.
   - Jangan membuat commit, push, atau PR tanpa otorisasi yang sesuai. Laporkan gate yang belum terpenuhi secara eksplisit.

## Pemeriksaan Penerimaan

| Kriteria | Pemeriksaan yang direncanakan |
| --- | --- |
| AC-1, AC-6 | Telusuri semua aturan `UNKNOWN_ERROR`, `PASS`, waiver, dan blocked; simulasikan hasil provisional, kegagalan, tes tidak dijalankan, dan waiver untuk memastikan hasil asli tetap terlihat. |
| AC-2 | Bandingkan deskripsi, tahap, dan exit criteria; pastikan semuanya mensyaratkan hasil PR yang sama dan menyebut bukti yang diperlukan. |
| AC-3 | Ikuti jalur penuh dan ringan dengan dan tanpa otorisasi commit; pastikan status milestone dan handoff jelas. |
| AC-4 | Ikuti alur dengan persetujuan, penolakan, dan tanpa jawaban; pastikan titik tunggu dan bukti keputusan jelas. |
| AC-5 | Terapkan definisi denominator pada contoh satu addon dan beberapa addon, termasuk file produksi yang belum terimpor; pastikan hasil per addon dan pengecualian dapat direproduksi. |
| AC-7 | Periksa diff terhadap ruang lingkup dan aturan keamanan, rahasia, akses, dan waiver yang ada. |

Perubahan yang direncanakan berupa instruksi dokumentasi; pemeriksaan utama adalah peninjauan diff dan skenario di atas. Jalankan pemeriksaan tambahan hanya jika perubahan akhir atau tooling repository membuatnya relevan. Catat pemeriksaan yang tidak dilakukan beserta alasannya; jangan menyatakan tes yang tidak dijalankan sebagai lulus.

## Ketergantungan dan Risiko

TASK-1 mendahului penetapan aturan pada TASK-2 sampai TASK-4; ketiganya dapat disusun bersamaan setelah keputusan yang relevan tersedia. TASK-5 memerlukan teks akhir. Bukti CI yang tidak memadai atau keputusan Owner yang belum tersedia dapat memblokir bagian terkait; hal tersebut harus terlihat dalam laporan dan tidak diselesaikan dengan asumsi kebijakan baru.
