# Remediasi MAJ-001 dan MAJ-002 — iteration 1

**Status: BLOCKED; bukan PASS.** Review tetap CHANGES_REQUESTED; ini diagnostik developer, bukan Stage 5.

## MAJ-002: observasi native terbatas

Perintah:

```sh
/home/dev/.hermes/cache/scratch/odoo-tc-stage3/bin/python /home/dev/.hermes/cache/scratch/odoo-dependency-run.py --repo /workspace --odoo-version 13 --postgres-version 10 --module amr_resource --mode integration --test-tags /amr_resource:TestDiscoveryIntegration --trust-addons --timeout 240
```

Run `9d2b34cff6ae4021a5be88774f83050b`: Odoo exit 0, state `installed`, native test count 10, `OBSERVED_SUCCESS_NOT_VERIFIED`, runner `UNKNOWN_ERROR` (proses exit 1), cleanup `PASS`, durasi 30.41 detik. Evaluasi provisional internal `PASS` bukan putusan runner. Selector menyasar kelas berisi tes arsip `active_test=False`/reaktivasi dan penolakan ACL/rule sebelum fetch; output count tidak membuktikan identitas masing-masing tes atau hasilnya secara independen. Tidak ada pengujian dua transaksi untuk perubahan state/active saat lock dalam kelas ini. Tidak mengklaim MAJ-002 selesai.

Image Odoo ID `sha256:862c210cc3d63af568c16c615d608221284404b2993bc8ca1ccc88c63193f04f`; PostgreSQL ID `sha256:b2baf8998630663d21370da06387c950e587071bdd307ee34e661cdcc7442bcc`; archive addon ID `sha256:247ed9aaaf0b975c3f5a9ff3d6fba9f9d26c27b4df5e74724c60dcd79d07434c`. ID bukan bukti provenans atau origin addon ter-load. `--trust-addons` bukan boundary keamanan; image lokal belum disetujui Owner sebagai terpercaya. Log mentah/secrets tidak disimpan.

## MAJ-001: belum terbukti

Bukti sebelumnya di `.runtime/odoo-dependency-image-evidence.md`: instalasi, baseline dan satu upgrade exit 0, tetapi `UNKNOWN_ERROR` dan provenans belum diverifikasi. Belum ada fixture policy baseline, pemeriksaan XML ID/nilai/duplikasi pada DB, upgrade kedua pada DB yang sama, atau verifikasi JWT nyata pada DB. Runner standar mendukung satu upgrade dan membersihkan DB; tidak menyediakan verifikasi efek migrasi. Tidak ada klaim instalasi/upgrade PASS atau MAJ-001 selesai. Pengembangan runner tambahan tanpa image/provenans yang disetujui tidak akan memenuhi kontrak bukti terpercaya.

## Cleanup dan tindak lanjut

Runner melaporkan cleanup `PASS`. Pemeriksaan Docker setelah run tidak menemukan container atau network berlabel `test-session=9d2b34cff6ae4021a5be88774f83050b`; label bukan bukti kepemilikan. Image ID `unittest:odoo13-python373` dan `odoo:13.0` tetap masing-masing `sha256:862c210cc3d63af568c16c615d608221284404b2993bc8ca1ccc88c63193f04f` dan `sha256:487514270bff6f4a37cfb7532a2f513cfca7ea4ce996f628c6d9edd4502be2a6`; tidak ada retag atau commit.

Eskalasi ke Owner: tetapkan image/dependensi dan daemon yang dipercaya serta mekanisme verifikasi origin; sediakan runner terisolasi yang memeriksa fixture policy sebelum/sesudah dua upgrade pada DB yang sama, seed/idempotensi dan JWT, serta tes dua transaksi ORM. Ulangi native test dengan bukti identitas dan hasil tes; jangan anggap sinyal addon/DB sebagai pengamat independen terhadap kode tidak dipercaya.
