# Kriteria penerimaan: migrasi Graphify ke Engram

Status: draf; menunggu persetujuan eksplisit.

- **AC-01:** Image Hermes dibangun dengan versi Engram yang dipin; `engram --version` berhasil sebagai pengguna dev dan tool image lainnya tetap tersedia.
- **AC-02:** Integrasi Hermes dan penggunaan Codex diuji secara terisolasi; perubahan file installer dicatat dan konfigurasi pengguna tidak ditimpa diam-diam.
- **AC-03:** Prosedur build graph kode noninteraktif tanpa LLM dibuktikan atau keterbatasannya dilaporkan dengan langkah manual; graph memuat simbol Python addon yang dapat diverifikasi dengan query dan kode sumber.
- **AC-04:** Graph lama dilindungi; dry-run migrasi dilakukan pada salinan dan kompatibilitas diverifikasi, atau graph baru dibuat tanpa menghapus data lama.
- **AC-05:** Inisialisasi dan update dapat diulang; graph tetap terbaca setelah container dibuat ulang melalui mekanisme persistensi yang didokumentasikan.
- **AC-06:** Hook Git dan konfigurasi yang sudah ada dipertahankan; instalasi ulang dan kegagalan diuji tanpa kehilangan data.
- **AC-07:** Instruksi agen dan dokumentasi sesuai dengan perintah yang diuji, menyertakan fallback, serta kegagalan setup dilaporkan dengan jelas.
- **AC-08:** Ekstraksi kode default tidak mengirim isi ke LLM; kebutuhan jaringan dan pemrosesan dokumen dijelaskan.
- **AC-09:** Hasil build dan pemeriksaan startup yang relevan dicatat; pemeriksaan gagal atau tidak dijalankan dibedakan dari yang lulus.

## Persetujuan Owner

Pengguna (Owner) menyatakan “saya setuju” dalam percakapan setelah diminta menyetujui ketiga dokumen sebagai dasar rencana pada 6 Desember 2026. SHA-256 isi sebelum catatan persetujuan: `bd8eba86f30dc328915fe5d6de438637982571bbac70218333588bd61b11713b`.
