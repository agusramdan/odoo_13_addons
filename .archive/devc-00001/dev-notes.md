# Investigasi Engram

- 0.29.1 dari registry npm, integritas SHA-512 dicatat dari metadata; Node host 24.22.3. Belum diuji pada image Node 22.
- Instalasi di /tmp/engram-eval berhasil; `engram --version` 0.29.1. Integrasi Hermes/Codex diuji di /tmp/engram-fixture: installer mengubah AGENTS.md; Codex juga .codex/hooks.json, sehingga tidak aman dijalankan membabi buta di repository.
- `extract` fixture Python murni tanpa backend dan dengan --no-description --no-label menghasilkan graph dan query fungsi berhasil. Pada addon campuran, extract tanpa backend menolak dokumen; mengecualikan *.md dan *.txt menghasilkan 497 node dan 717 edge tetapi memperingatkan 20 masalah validasi edge.
- Extract seluruh repo dengan mengecualikan *.md, *.txt, *.yml, *.yaml, *.png menghasilkan 2944 node dan 4314 edge, query ServiceClient menunjuk kode aktual, namun memperingatkan 119 masalah validasi edge, pertama `Edge 0 target must be a non-empty string`. Paket melanjutkan build meski validasi melaporkan masalah; kualitas dan hubungan hilang belum ditentukan. Ini menghalangi klaim penggantian Graphify yang mempertahankan hubungan kode.
- Detect/extract membuat cache .engram di root input walaupun output diarahkan ke /tmp. Cache yang dihasilkan pada root dan addon selama percobaan dihapus; graph lama tidak ditemukan pada root dan tidak diubah.
- Belum diuji migrasi graphifyy, hook yang ada, persistensi container, build Hermes, atau integrasi produksi. Tidak ada file implementasi yang diubah. Hindari mengaktifkan penggantian otomatis sebelum masalah edge didiagnosis dan diverifikasi.

## Kelanjutan: uji berdampingan

- Engram menghasilkan 119 edge dengan target kosong; seluruhnya `imports_from` pada 42 file, termasuk `from . import models`. Ini membuktikan graph yang dibangun langsung kehilangan relasi yang valid dan belum memenuhi tujuan penggantian penuh.
- Graphify 0.9.127 membuat graph fixture 2 file berisi `from . import models`; Engram 0.29.1 `migrate-state --dry-run` lalu migrasi pada salinan menghasilkan graph yang dapat di-query, termasuk relasi `__init__.py` ke `models.py`. Ini bukti fixture kecil, bukan kompatibilitas semua graph atau update selanjutnya.
- Menambahkan instalasi Engram dengan prefix terpisah pada Dockerfile Hermes dan mempertahankan Graphify. Instalasi global bersama gagal EEXIST karena kedua paket menyediakan executable `graphify`; prefix terpisah menghindarinya. README menjelaskan penggunaan eksperimental dan risiko.
- Build asli gagal pada CA proxy cloud saat clone Git. Build Dockerfile salinan sementara yang memasang CA sesi lewat BuildKit secret selesai; pengujian container sebagai `dev` menunjukkan engram 0.29.1, graphify 0.9.127, codex 0.174.0 serta executable yang berbeda. Sertifikat tetap diverifikasi. Build asli tanpa penyesuaian CA sesi belum lulus di cloud ini.
- Integrasi Engram otomatis, update graph, pengujian persistensi dan hook aman belum dikerjakan karena penggantian penuh akan menghasilkan graph dengan relasi import tidak valid. Tidak ada commit atau push.

## Diagnostik lanjutan

- npm dist-tag latest tetap 0.29.1. `engram update . --all --no-description --no-label` pada graph fixture yang dimigrasikan memperingatkan target edge kosong. Setelah `__init__.py` diubah dari `from . import models` menjadi `from . import other`, query tetap menampilkan relasi `__init__.py` -> `models.py`; ini adalah relasi usang pada fixture, bukan bukti bahwa semua update rusak.
- Pada repository Git sementara dengan post-commit yang sudah ada, `engram hook install` menambahkan kode pada hook tersebut, membuat hook lain, `.gitattributes`, dan konfigurasi merge driver. Instalasi kedua melaporkan already installed. Hook dan merge driver memanggil `graphify`; pada image ini nama itu menuju graphifyy Python, bukan Engram. Kompatibilitas runtime hook tersebut belum terbukti, maka tidak dipasang pada checkout pengguna.
- `.devcontainer/README.md` diperbarui untuk memperingatkan hasil update usang dan efek installer hook. Tidak ada perubahan implementasi otomatis karena bug extractor dan konflik hook yang terbukti.
