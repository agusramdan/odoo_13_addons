# Kriteria Penerimaan: Development di VPS

Status: **draft, belum disetujui Owner**. Lingkungan, daftar fitur dan metode verifikasi final bergantung pada pertanyaan terbuka di `spec.md`.

| Persyaratan | Kriteria |
| --- | --- |
| FR-001 | AC-001, AC-002 |
| FR-002, BR-102 | AC-003, AC-004 |
| FR-003, BR-101 | AC-005, AC-006 |
| FR-004 | AC-007 |
| FR-005, BR-103 | AC-008, AC-009 |
| FR-006 | AC-010 |
| FR-007, BR-101 | AC-011 |
| FR-008, BR-102 | AC-012 |
| FR-009 | AC-013, AC-014 |
| FR-010 | AC-015 |
| FR-011 | AC-016, AC-017, AC-037, AC-038 |
| FR-012 | AC-018, AC-019, AC-020 |
| FR-013 | AC-021, AC-022, AC-023 |
| FR-014 | AC-024, AC-025 |
| FR-015 | AC-026, AC-027 |
| FR-016 | AC-028, AC-029 |
| FR-017 | AC-030, AC-031 |
| FR-018 | AC-032, AC-033, AC-034 |
| FR-019 | AC-035, AC-036 |
| FR-020 | AC-039, AC-040 |

## Skenario

**AC-001:** Diberikan developer berwenang dan prasyarat yang terpenuhi, ketika membuka workspace melalui VS Code Remote SSH dengan devcontainer, maka developer dapat mengakses kode dan menjalankan workflow yang telah disetujui; kegagalan setup ditampilkan sebagai belum siap.

**AC-002:** Diberikan developer yang sama dan prasyarat yang terpenuhi, ketika masuk melalui SSH langsung, maka developer dapat mencapai kode dan menjalankan workflow yang disetujui untuk jalur itu melalui langkah terdokumentasi.

**AC-003:** Diberikan daemon dan image tepercaya tersedia, ketika developer memeriksa akses Docker dari masing-masing jalur, maka koneksi berhasil, daemon yang digunakan dapat diidentifikasi, dan operasi yang disepakati dapat dilakukan.

**AC-004:** Diberikan akses Docker ditolak atau daemon/dependensi tidak tersedia, ketika pemeriksaan dijalankan, maka hasil menunjukkan kegagalan atau blocked dan tidak menyatakan workspace siap.

**AC-005:** Diberikan prasyarat dan konfigurasi yang disetujui, ketika layanan development disiapkan, maka Odoo 13, PostgreSQL, workspace dan penyimpanan yang diperlukan tersedia dan kesiapan tiap layanan dibuktikan.

**AC-006:** Diberikan data development yang sudah ada, ketika setup diulang, maka data tidak dihapus atau ditimpa diam-diam dan hasil pemeriksaan menunjukkan setiap konflik yang memerlukan keputusan.

**AC-007:** Diberikan layanan siap, ketika developer menjalankan operasi start/stop, shell dan operasi addon yang disetujui, maka operasi mencapai target yang dinyatakan; operasi yang mengubah database mengidentifikasi target sebelum dijalankan. Uji fitur debug jika termasuk ruang lingkup yang disetujui.

**AC-008:** Diberikan pemeriksaan yang relevan, ketika verifikasi dijalankan, maka database bersama/produksi tidak digunakan dan ringkasan mencatat perintah, lingkup, lingkungan, hasil, dan keterbatasannya.

**AC-009:** Diberikan hasil `UNKNOWN_ERROR`, bukti yang hilang/tidak konsisten, tes gagal atau tidak dijalankan, ketika laporan dibuat, maka hasil aktual tetap terlihat dan tidak dilaporkan sebagai PASS. Bukti independen yang memadai harus dinilai terpisah.

**AC-010:** Diberikan prasyarat yang tidak terpenuhi atau setup parsial, ketika setup diperiksa, maka status belum siap dan langkah diagnosis disampaikan; perubahan host hanya dilakukan dengan otorisasi yang berlaku.

**AC-011:** Diberikan resource dengan kepemilikan tidak terbukti atau hasil pembuatan tidak pasti, ketika cleanup dipertimbangkan, maka resource tidak dihapus dan status serta tindak lanjut manual dicatat. Nama atau label saja tidak dianggap bukti kepemilikan.

**AC-012:** Diberikan ringkasan hasil dan panduan penggunaan, ketika ditinjau, maka tidak ada log mentah, screenshot atau secret yang disimpan; kedua jalur, prasyarat dan risiko akses Docker dijelaskan tanpa mewajibkan domain atau kredensial host tertentu.

**AC-013:** Diberikan konfigurasi `.devps` yang valid, ketika developer memilih dan memeriksanya dari masing-masing jalur akses, maka konfigurasi dan target aktif ditampilkan secara konsisten sebelum operasi dijalankan.

**AC-014:** Diberikan konfigurasi hilang, tidak valid atau mengandung nilai target yang tidak dapat ditentukan, ketika developer meminta operasi melalui `devps-cli`, maka CLI menjelaskan masalah dan tidak menjalankan operasi yang bergantung pada target tersebut; secret tidak ditampilkan.

**AC-015:** Diberikan konfigurasi dan prasyarat valid, ketika `devps-cli` digunakan dari kedua jalur, maka kemampuan Odoo wajib versi pertama dalam FR-010 tersedia sesuai kontrak terkait; akses atau bukti yang tidak memadai dilaporkan sebagai gagal/blocked.

**AC-016:** Diberikan konfigurasi valid dan otorisasi yang sesuai, ketika developer membuat atau mendaftarkan workspace, memilihnya, lalu melihat daftar dan statusnya, maka identitas, lokasi dan target yang terkait dapat diperiksa serta layanan workspace tersebut dapat dimulai dan dihentikan sesuai kontrak yang disetujui.

**AC-017:** Diberikan target workspace ambigu atau kepemilikan resource tidak terbukti, ketika developer mencoba operasi yang bergantung pada target atau penghapusan, maka CLI memblokir operasi terkait, menjelaskan alasannya dan tidak menghapus resource atau data.

**AC-018:** Diberikan komponen setup VPS yang telah disetujui dan prasyarat terpenuhi, ketika developer menjalankan setup melalui `devps-cli`, maka CLI menunjukkan target, perubahan yang direncanakan dan hak akses yang diperlukan, lalu melaporkan hasil setiap komponen yang dipilih.

**AC-019:** Diberikan layanan, konfigurasi, atau resource yang sudah ada dan kepemilikan atau dampaknya belum jelas, ketika setup dijalankan, maka CLI melaporkan konflik dan tidak menimpa, menghentikan atau menghapusnya secara diam-diam. Perubahan host hanya dilakukan dengan otorisasi yang berlaku.

**AC-020:** Diberikan prasyarat setup gagal atau salah satu langkah tidak berhasil, ketika setup berakhir, maka CLI melaporkan status parsial atau gagal, menyebut langkah yang belum selesai tanpa membocorkan secret, dan tidak menyatakan VPS siap.

**AC-021:** Diberikan komponen VPS yang dipilih dan otorisasi yang berlaku, ketika developer menjalankan `devps-cli setup`, maka CLI menangani persiapan VPS sesuai FR-012 dan melaporkan hasilnya.

**AC-022:** Diberikan VPS siap dan konfigurasi workspace valid, ketika developer menjalankan `devps-cli init`, maka CLI menampilkan identitas, lokasi dan target workspace sebelum membuat atau mendaftarkan serta menginisialisasinya; hasilnya dapat diperiksa melalui status workspace.

**AC-023:** Diberikan prasyarat VPS belum terpenuhi atau workspace yang berisi data sudah ada, ketika developer menjalankan `devps-cli init`, maka CLI melaporkan blocker atau konflik, tidak menjalankan setup host secara implisit, dan tidak menimpa data atau konfigurasi secara diam-diam.

**AC-024:** Diberikan dua workspace, ketika konfigurasi dan secret disiapkan, maka konfigurasi bersama tidak berisi secret, setiap workspace menggunakan penyimpanan secret terpisah di luar Git, dan lokasi default di bawah `~/.config/devps/` dapat diganti melalui konfigurasi lokal.

**AC-025:** Diberikan file secret dengan izin yang memungkinkan pengguna lain membacanya, ketika CLI mencoba menggunakannya, maka penggunaan diblokir dan masalah izin dilaporkan tanpa menampilkan nilai secret. Saat input atau pemeriksaan ketersediaan secret, nilainya tidak ditampilkan dan secret yang ada tidak ditimpa diam-diam.

**AC-026:** Diberikan Ubuntu 22.04 atau 24.04 LTS, ketika `setup` memeriksa prasyarat, maka versi OS, Docker Engine, Compose, status daemon, dan akses pengguna diperiksa dan hasil masing-masing ditampilkan. Keberadaan executable Docker saja tidak dinyatakan sebagai akses daemon yang berhasil.

**AC-027:** Diberikan Docker belum tersedia, izin daemon ditolak, atau OS/konfigurasi daemon tidak didukung, ketika `setup` dijalankan, maka CLI melaporkan blocker dan langkah tindak lanjut; instalasi hanya berjalan dengan otorisasi yang berlaku dan hak akses tidak diubah diam-diam.

**AC-028:** Diberikan workspace dan database development yang valid serta addon yang tersedia, ketika developer meminta instalasi addon, maka CLI menampilkan target workspace, daemon, database dan nama teknis addon sebelum operasi, menjalankan instalasi, dan melaporkan hasil berdasarkan bukti status instalasi yang relevan.

**AC-029:** Diberikan target ambigu, addon tidak ditemukan, izin tidak memadai, atau instalasi gagal, ketika developer meminta instalasi addon, maka CLI melaporkan gagal/blocked tanpa mengklaim sukses dan tanpa menjalankan operasi pada target lain.

**AC-030:** Diberikan addon dan lingkungan tes terisolasi yang valid, ketika developer memilih file atau fungsi/metode tes, maka CLI menampilkan pilihan dan target, menggunakan mekanisme selector yang sesuai dengan mode, dan melaporkan bukti serta hasil aktual untuk pilihan tersebut. Selector native addon/kelas/metode mengikuti kemampuan Odoo 13 dan runner. Tanpa selector, cakupan default yang didokumentasikan digunakan.

**AC-031:** Diberikan selector tidak valid, tidak didukung mode, pemetaan file tidak dapat dibuktikan, atau tidak ada tes yang dapat dibuktikan berjalan, ketika operasi tes diminta, maka CLI melaporkan gagal/blocked atau tidak dijalankan sesuai hasil sebenarnya, tidak diam-diam menjalankan seluruh addon, dan tidak menyatakan PASS.

**AC-032:** Diberikan file backup yang didukung atau instance sumber yang diotorisasi dan kompatibel, serta target development yang valid, ketika restore diminta, maka CLI menampilkan sumber, target dan cakupan yang dapat diverifikasi sebelum perubahan, lalu melaporkan hasil serta bukti pemeriksaan hasil tanpa mengungkap secret.

**AC-033:** Diberikan database atau filestore tujuan sudah ada, ketika restore diminta tanpa otorisasi eksplisit untuk menggantinya, maka CLI menghentikan operasi dan mempertahankan data yang ada. Penggantian hanya dapat dilanjutkan sesuai prosedur pemulihan yang disepakati.

**AC-034:** Diberikan sumber tidak tersedia, tidak diotorisasi atau tidak kompatibel, target ambigu, bukti tidak lengkap, atau restore gagal sebagian, ketika restore diminta atau selesai, maka CLI melaporkan status aktual dan tidak mengklaim PASS atau menulis ke target lain.

**AC-035:** Diberikan ZIP Odoo yang didukung dengan database dan filestore, baik dari file lokal maupun diambil melalui SSH yang diotorisasi, ketika restore diminta, maka CLI memeriksa sumber, kapasitas, kompatibilitas dan filestore serta secara default membuat database tujuan baru. Bila target ada atau pemeriksaan yang diperlukan tidak dapat dipastikan, operasi berhenti tanpa menimpa target.

**AC-036:** Diberikan salinan hasil restore, ketika kesiapan untuk digunakan dinilai, maka integrasi keluar seperti email, webhook dan cron harus terbukti tidak aktif sebelum developer memeriksa konfigurasi. Jika penonaktifan atau buktinya tidak tersedia, status siap digunakan tidak diberikan. Backup dan file sementara ditangani sesuai kebijakan data sensitif yang disepakati.

**AC-037:** Diberikan satu VPS dengan prasyarat yang disetujui, ketika developer membuat atau mendaftarkan beberapa workspace dan memilih serta mengoperasikannya melalui kedua jalur akses, maka setiap workspace memiliki identitas, kode, layanan, database dan secret tersendiri; operasi pada satu workspace mencapai targetnya sendiri.

**AC-038:** Diberikan workspace dengan database dan filestore, ketika developer meminta penghapusan workspace, maka database dan filestore tidak otomatis dihapus. Tindakan penghapusan data terpisah menampilkan target dan memerlukan otorisasi eksplisit; resource Docker dengan kepemilikan yang tidak terbukti tidak dihapus dan dilaporkan untuk tindak lanjut manual.

**AC-039:** Diberikan VPS dengan prasyarat yang dapat diperiksa, ketika setup dasar dijalankan, maka status Docker Engine, Compose dan akses developer dilaporkan, langkah instalasi ditawarkan jika diperlukan, dan jaringan workspace disiapkan sesuai otorisasi tanpa perubahan diam-diam pada jaringan yang sudah ada.

**AC-040:** Diberikan reverse proxy dan gateway AI tidak dipilih, ketika setup dijalankan, maka keduanya tidak disiapkan dan development Odoo tetap tersedia setelah prasyaratnya terpenuhi. Kebutuhan SSH/firewall dilaporkan; perubahan host hanya dilakukan dengan persetujuan eksplisit dan setelah konflik diperiksa.

## Pertanyaan Terbuka

Kondisi VPS aktual, matriks fitur untuk masing-masing jalur, rincian pengelolaan workspace dan kompatibilitas CLI, model akses Docker, akses jaringan dan definisi bukti kepemilikan masih menunggu keputusan Owner. Skenario yang bergantung pada keputusan tersebut belum dapat dinyatakan lulus.
