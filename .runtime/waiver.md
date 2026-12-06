# Waiver pengujian integrasi Docker privat

- **Keputusan Owner:** disetujui oleh pengguna/Owner dalam percakapan pada 2026-12-06 (Asia/Shanghai): “untuk test ini di jadikan wiver. lanjutkan development beriktunya.” Identitas nama pribadi Owner tidak diberikan.
- **Persyaratan dan lingkup:** pengujian integrasi Docker/Odoo/PostgreSQL pada daemon rootless privat untuk perubahan `.devps` yang sedang dikembangkan. Waiver berlaku untuk hambatan lingkungan uji yang dijelaskan di bawah; tidak mencakup implementasi AC yang belum ada, review, verifikasi lain, atau pengamanan target dan data.
- **Alasan dan bukti:** daemon rootless privat dapat dimulai setelah pemasangan `uidmap` dan `libsubid4`, tetapi container PostgreSQL sintetis gagal start akibat izin atau namespace dalam dua percobaan. Rincian dan cleanup tercatat pada `test-report.md` dan `dev-notes.md`. Ini adalah kegagalan infrastruktur, bukan tes perilaku yang lulus.
- **Risiko:** perilaku nyata Docker, Odoo, PostgreSQL, resource, kesiapan dan isolasi belum dibuktikan. Unit test dan simulasi tidak menggantikan bukti tersebut.
- **Mitigasi:** pertahankan hasil aktual sebagai gagal infrastruktur atau belum dijalankan; operasi yang belum dapat memverifikasi target dan pengamanan tetap diblokir atau dilaporkan provisional/partial; lakukan unit test, review keamanan dan verifikasi lain yang tersedia.
- **Tindak lanjut:** jalankan kembali integrasi pada lingkungan Docker terisolasi yang dapat menjalankan container sebelum mengandalkan bukti perilaku nyata. Tanggal jatuh tempo tidak ditetapkan oleh Owner.
- **Status:** disetujui untuk hambatan uji yang diidentifikasi; tidak mengonversi hasil uji menjadi PASS dan tidak menyetujui fitur yang belum selesai.
