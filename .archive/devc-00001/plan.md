# Rencana migrasi Graphify ke Engram

Status: rencana, belum diimplementasikan. Dasar: `.runtime/intent.md`, `.runtime/spec.md` dan `.runtime/acceptance-criteria.md`; Owner menyetujui isi ketiganya dalam percakapan pada 6 Desember 2026. Lihat hash isi yang disetujui dalam setiap dokumen. Urutan pekerjaan berikut bersifat bergantung pada hasil investigasi; perintah spesifik tidak boleh diasumsikan tersedia sebelum diverifikasi.

## TASK-001 — Inventaris dan pembuktian Engram (AC-01, 02, 03, 08)

- Inventaris konfigurasi devcontainer, pengguna dev, Node/npm, graph lama, ignore, hook dan file integrasi; jangan mencetak rahasia atau mengubah state pengguna.
- Pilih versi `@sentropic/engram` yang tersedia dan cocok dengan Node 22; catat versi, sumber, integritas dan dependensi native. Gunakan environment terisolasi dengan TLS dan pemeriksaan integritas tetap aktif.
- Dalam direktori sementara, periksa CLI versi tersebut dan uji integrasi Hermes serta Codex; inventaris semua file yang diubah. Buktikan cara menghasilkan graph kode tanpa LLM dan query simbol Python representatif. Catat mode jaringan dan pemrosesan dokumen.
- Jika build noninteraktif tanpa LLM tidak tersedia, dokumentasikan langkah manual dan batasan; jangan menggantikan perintah otomatis dengan asumsi.

## TASK-002 — Migrasi dan persistensi aman (AC-04, 05, 06)

- Identifikasi lokasi graph dan hook yang ada tanpa mengubahnya. Uji `migrate-state --dry-run` pada salinan graph `graphifyy`; periksa hasil dan query, bukan sekadar exit code. Jika tidak kompatibel atau tidak ada graph lama, pilih rebuild dan pertahankan data asli.
- Tentukan penyimpanan `.engram/` pada workspace atau volume yang bertahan saat container dibuat ulang; dokumentasikan aturan ignore, kepemilikan dan backup. Uji kasus graph tidak ada, sudah ada, rusak, serta menjalankan setup dua kali.
- Uji installer hook dalam repository sementara dengan hook yang sudah ada. Jangan menimpa hook atau konfigurasi pengguna; jika integrasi aman tidak terbukti, gunakan prosedur update eksplisit dan laporkan keterbatasannya.

## TASK-003 — Integrasi devcontainer (AC-01, 02, 03, 05, 06, 08)

- Berdasarkan TASK-001/002, ubah `.devcontainer/Dockerfile.hermes` untuk memasang versi Engram yang teruji, mempertahankan tool lain. Ubah `.devcontainer/post-create.sh` agar inisialisasi, integrasi dan pembaruan mengikuti mekanisme yang terbukti, idempoten dan melaporkan kegagalan.
- Jangan hapus graph lama atau mengganti hook yang ada. Hindari instalasi otomatis yang menimpa instruksi agen; lakukan perubahan yang diperlukan secara eksplisit dan terukur.
- Terapkan pengujian terarah sebelum dan sesudah perubahan untuk skenario state kosong, state ada, kegagalan dan pemanggilan ulang. Catat bukti red/green dan hasil masing-masing.

## TASK-004 — Instruksi dan dokumentasi (AC-02, 07, 08)

- Sesuaikan `AGENTS.md` dan referensi agen terkait hanya setelah perintah dan perilakunya dibuktikan; sertakan lokasi graph, pemakaian Hermes/Codex, update dan fallback ke pencarian kode saat graph hilang atau stale.
- Dokumentasikan instalasi, versi, persistensi, keputusan migrasi/rebuild, privasi serta pemulihan tanpa kehilangan graph lama. Pertahankan instruksi lain yang tidak terkait.

## TASK-005 — Review dan verifikasi (AC-01–09)

- Review diff terhadap spec, keamanan data dan efek pada file/hook pengguna; catat verdict pada `.runtime/review-report.md` sebelum verifikasi final.
- Bangun image dan jalankan startup devcontainer yang relevan dalam lingkungan terisolasi; uji `engram --version` sebagai dev, integrasi, query terhadap kode Python nyata, pembaruan dan pembuatan ulang container. Jalankan skenario aman/migrasi dan idempotensi; bandingkan graph/hook sebelum dan sesudah.
- Catat versi, perintah, lingkungan, hasil dan keterbatasan dalam `.runtime/test-report.md`; bedakan lulus, gagal dan tidak dijalankan. Bersihkan hanya resource yang dibuat oleh pengujian.
- Tidak ada perubahan Python addon yang direncanakan: coverage addon tidak berlaku bila scope tetap demikian. Pengujian database/browser addon tidak direncanakan kecuali dampak berubah; evaluasi ulang jika scope meluas.

## Risiko dan keputusan

Kompatibilitas `graphifyy` dengan Engram, dukungan build tanpa LLM, side effect installer/hook, dan persistensi masih belum terbukti. Jangan mengklaim migrasi atau kesiapan sampai masing-masing diverifikasi. Jika prerequisite tidak tersedia, selesaikan pekerjaan independen dan catat blocker dengan bukti; jangan menggunakan `|| true` untuk menyembunyikan kegagalan yang menentukan readiness.

Commit, push, publikasi dan deployment tidak termasuk dalam permintaan membuat rencana ini; ikuti otorisasi terpisah yang berlaku pada saat implementasi.
