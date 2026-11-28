# MAJ-001 diagnostic — provisional

## Koreksi arah: runner skill

Owner meminta hanya runner `odoo-testcontainers`, bukan runner alternatif. Diagnostik kustom di bawah adalah eksperimen developer sebelumnya, bukan hasil runner skill dan tidak menutup MAJ-001. `.runtime/test_maj001.py` sudah ada sebelum pekerjaan; perubahan sementara belum dibersihkan, jangan gunakan sebagai runner pengganti.

Runner resmi `scripts/run_test.py`, Python venv `/home/dev/.hermes/cache/scratch/odoo-tc-stage3/bin/python`, `--repo /workspace --odoo-version 13 --postgres-version 10 --module amr_resource --timeout 300`:
- `--mode install`: run `1a322766288e4734bf2b1d492c8b369a`, `UNKNOWN_ERROR`, phase `target_evaluated`, bukti `NOT_VERIFIED`, cleanup `PASS`, exit 1.
- `--mode upgrade --baseline-dir <git archive bf16d9196d0b8bba0c88222b1696d011177f1b0a>/amr_resource`: run `568591e700c44adb817df58ecbeb121f`, `UNKNOWN_ERROR`, phase `baseline`, native test count null, cleanup `PASS`, exit 1; direktori baseline sementara dihapus.
- Kedua run memakai image ID base owner `sha256:487514270bff6f4a37cfb7532a2f513cfca7ea4ce996f628c6d9edd4502be2a6`. Hasil runner tidak mengungkap penyebab spesifik, jangan menyimpulkan penyebab dari UNKNOWN_ERROR. Image standar sebelumnya terbukti tidak memiliki jwt/cryptography; runner saat ini tidak mendukung pemilihan image turunan pada mode install/upgrade tanpa mengubah tag bersama. Tidak ada tag bersama diubah.
- Pengujian native migrasi/JWT lewat runner resmi belum berjalan; MAJ-001 tetap terbuka. Origin/provenans belum diverifikasi; tidak ada klaim PASS.

Perintah: `/home/dev/.hermes/cache/scratch/odoo-tc-stage3/bin/python .runtime/test_maj001.py` (exit 0). Bukan Stage 5, review masih CHANGES_REQUESTED.

- Build awal: pip 18.1 pada Python 3.7 tidak memilih wheel modern cryptography; build dependency cffi dari source gagal gcc, termasuk `invalid command 'bdist_wheel'`. Upgrade pip menjadi 24.0 memungkinkan instalasi PyJWT 2.8.0 dan cryptography 39.0.2. Dependensi transitif diambil dari jaringan tanpa hash lock; build tidak sepenuhnya reproducible dan provenans tidak diverifikasi.
- Baseline `git archive` dari commit `bf16d9196d0b8bba0c88222b1696d011177f1b0a`, bukan scratch yang tidak terlacak. Baseline bukan bukti versi produksi sebelumnya.
- Image base yang dipilih owner `sha256:487514270bff6f4a37cfb7532a2f513cfca7ea4ce996f628c6d9edd4502be2a6`; PostgreSQL `sha256:b2baf8998630663d21370da06387c950e587071bdd307ee34e661cdcc7442bcc`; image turunan terakhir `sha256:6fb89736ce6d5cf310e9fe4806b4e59fdd14acb2c4bbe669daa3583b7fcd7c6a`. ID dan digest lokal bukan validasi provenans registry atau dependensi.
- Odoo fresh install: kedua XML ID RS384/RS512, nilai seed, noupdate dan jumlah teramati. Baseline install, fixture policy RS256, upgrade dua kali: seed dan policy teramati tetap, tanpa duplikasi. Fixture memakai SQL langsung, bukan validasi ORM policy.
- Uji unit JWT bertanda tangan nyata RS256/384/512 berhasil dalam image Odoo, memakai ORM dan JWKS mock. JWT terhubung ORM/DB belum diuji; native origin addon tidak diverifikasi. Log dan state bukan bukti independen terhadap addon/daemon tidak terpercaya.
- Kesalahan sebelumnya: upload sebagai root membuat penghapusan sebagai user odoo gagal; fixture SQL tidak mengisi token_profile dan credential_source. Diperbaiki pada diagnostic.
- Cleanup akhir: app, postgres, network dan image turunan dilaporkan REMOVED; `docker ps -aq --filter label=maj001-run` dan `docker network ls -q --filter label=maj001-run` tidak mengembalikan hasil. Label bukan bukti kepemilikan; build cache dan outcome creation tak pasti tidak diverifikasi. Tidak ada tag bersama disentuh atau commit dibuat.
