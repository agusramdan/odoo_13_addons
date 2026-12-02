# Kriteria penerimaan

- [ ] Browser HttpCase Odoo 13 sungguh berjalan headless pada sesi jaringan terisolasi; test login, navigasi, simpan, verifikasi dan izin bila tersedia berjalan nyata.
- [ ] `--mode browser` dan selector memilih test dengan tepat; skip atau nol test tidak PASS.
- [ ] Screenshot, log browser, diagnosis kegagalan aman tersedia sesuai dukungan native; timeout/assertion/browser error terklasifikasi.
- [ ] Sesi paralel terisolasi; cleanup tidak menyentuh resource lain; retensi kegagalan bertahan setelah proses keluar dan cleanup eksplisit aman.
- [ ] Profil versi terpisah; hanya Odoo 13 yang diklaim setelah diverifikasi.
- [ ] Semua kriteria dibuktikan eksekusi nyata; origin, integritas laporan dan batas kepercayaan terdokumentasi.

Status: semua kriteria browser NOT RUN / belum diimplementasikan. Selector CLI parsial tersedia untuk integration/upgrade; ini bukan penerimaan browser.
