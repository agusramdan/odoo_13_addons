# Spesifikasi: Migrasi Graphify ke Engram di devcontainer

Status: draf untuk ditinjau; belum disetujui dan belum diimplementasikan.

## Tujuan

Menyediakan knowledge graph kode untuk agen Hermes dan Codex dengan Engram dari https://github.com/rhanka/engram pada lingkungan development repository Odoo 13. Migrasi harus mempertahankan kemampuan menemukan struktur dan hubungan kode, sekaligus menjaga data graph dan konfigurasi pengguna yang sudah ada.

## Kondisi saat ini

- `.devcontainer/Dockerfile.hermes` memasang paket Python `graphifyy` melalui `uv` dan menyediakan Node.js 22.
- `.devcontainer/post-create.sh` memasang integrasi Graphify untuk Hermes, menginisialisasi `graphify-out/` dengan `--no-llm`, dan mencoba memasang Git hook. Sebagian kegagalan diabaikan.
- `AGENTS.md` dan beberapa instruksi agen menyebut Graphify dan penggunaan graph untuk navigasi kode.
- Dokumentasi Engram menyatakan paketnya `@sentropic/engram`, memerlukan Node.js 20+, mendukung Hermes dan Codex, menyimpan graph di `.engram/`, dan menyediakan ekstraksi AST kode tanpa LLM.
- Kompatibilitas graph dari paket `graphifyy` dengan migrasi Engram belum diverifikasi. Dokumentasi Engram membahas migrasi dari lini `@sentropic/graphify`, bukan menjamin kompatibilitas setiap varian Graphify.

## Cakupan dan kebutuhan

1. **Instalasi:** image Hermes menyediakan Engram versi tetap yang telah diuji, tersedia untuk pengguna dev dan kompatibel dengan Node yang disediakan. Instalasi mempertahankan tool lain dalam image.
2. **Integrasi:** siapkan integrasi Hermes dan cara penggunaan Codex yang didukung. Periksa efek installer pada file pengguna dan repository; jangan menimpa konfigurasi yang ada tanpa penanganan yang aman.
3. **Inisialisasi:** sediakan prosedur yang dapat diulang untuk menghasilkan graph kode repository. Buktikan metode noninteraktif dan ekstraksi AST tanpa LLM sebelum mengganti inisialisasi otomatis saat ini; jika tidak tersedia, dokumentasikan langkah manual dan kegagalan secara jelas.
4. **Data dan migrasi:** jangan hapus atau ubah graph lama secara destruktif. Uji `engram migrate-state --dry-run` pada salinan dan verifikasi hasilnya sebelum mengklaim kompatibilitas. Bila migrasi tidak berhasil, buat graph baru dan pertahankan graph lama. Pastikan lokasi dan kebijakan persistensi `.engram/` jelas serta data tidak terhapus saat container dibuat ulang.
5. **Pembaruan graph:** evaluasi hook Engram dan cara memperbarui graph. Pertahankan hook atau konfigurasi Git pengguna; jangan mengganti secara diam-diam. Pastikan perubahan kode tercermin dalam graph dengan prosedur yang dipilih.
6. **Instruksi:** sesuaikan referensi Graphify yang relevan di `AGENTS.md`, instruksi agen, dan dokumentasi dengan kemampuan Engram yang benar-benar telah diuji. Sediakan fallback pencarian repository saat graph tidak tersedia atau tidak mutakhir.
7. **Kegagalan dan privasi:** tampilkan kegagalan instalasi, inisialisasi, dan hook secara dapat ditindaklanjuti; jangan menyatakan sukses saat langkah gagal. Ekstraksi kode default tidak boleh mengirim konten ke layanan LLM. Pemrosesan dokumen berbasis model hanya dilakukan dengan konfigurasi dan otorisasi yang sesuai.

## Di luar cakupan

Perubahan fungsi addon Odoo, deployment, konfigurasi layanan produksi, penghapusan graph lama, dan migrasi otomatis data yang kompatibilitasnya belum dibuktikan. Tidak ada klaim bahwa semua fitur atau perintah Graphify identik dengan Engram.

## Kriteria penerimaan

- Image Hermes dibangun dan `engram --version` berhasil sebagai pengguna dev; versi yang digunakan dicatat.
- Integrasi Hermes dan instruksi penggunaan Codex diuji pada konfigurasi terisolasi; file yang dibuat atau diubah dan dampaknya dicatat.
- Graph baru memuat simbol Python dari addon representatif. Query terhadap simbol tersebut menghasilkan referensi yang dapat diperiksa terhadap kode sumber.
- Prosedur inisialisasi dan pembaruan diuji dua kali; graph tetap dapat dibaca setelah pembuatan ulang container sesuai mekanisme persistensi yang dipilih.
- Graph lama dan hook pengguna tetap utuh pada skenario migrasi, kegagalan, dan instalasi ulang. Hasil dry-run migrasi dan keputusan migrasi atau rebuild dicatat.
- Instruksi agen menunjuk lokasi dan perintah yang telah diuji, dengan fallback ketika graph tidak tersedia.
- Pemeriksaan relevan untuk startup devcontainer lulus; hasil yang gagal, tidak dijalankan, atau bergantung pada layanan eksternal dilaporkan secara terpisah.

## Hal yang harus dibuktikan sebelum implementasi final

- Versi npm Engram yang dipilih, integritas artefak, dependensi native, dan kompatibilitas dengan image Hermes.
- Perintah CLI yang benar untuk build awal tanpa LLM, pembaruan, dan query; perilaku installer serta hook pada repository ini.
- Kompatibilitas data graph lama, cakupan file default dan aturan pengecualian, serta kebutuhan penyimpanan dan waktu build untuk repository ini.
- Dampak mode ekstraksi dokumen dan akses jaringan; tidak menganggap semua pemrosesan bersifat lokal hanya karena ekstraksi AST lokal.

## Sumber

- https://github.com/rhanka/engram — README, instalasi, migrasi, dan integrasi agen; perlu diverifikasi kembali terhadap versi yang dipilih.
- `.devcontainer/Dockerfile.hermes`, `.devcontainer/post-create.sh`, `AGENTS.md` — konfigurasi repository saat analisis.

## Persetujuan Owner

Pengguna (Owner) menyatakan “saya setuju” dalam percakapan setelah diminta menyetujui ketiga dokumen sebagai dasar rencana pada 6 Desember 2026. SHA-256 isi sebelum catatan persetujuan: `651698657003372c3f02848f23bdb7d84600272b5ec1e671a01e603f4c0b1866`.
