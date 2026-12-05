# Kriteria penerimaan Stage 1 — Authorized Party

Status: draf; memerlukan persetujuan pemilik. Kondisi yang bergantung keputusan ditandai **BERSYARAT** dan belum merupakan keputusan bisnis. Given/When/Then memakai bahasa Indonesia: Diberikan/Ketika/Maka. Bukti Stage 0 merupakan analisis statis, bukan hasil uji.

## Matriks keterlacakan
| Kebutuhan | Kriteria |
|---|---|
| FR-001 | AC-001, AC-002, AC-003 |
| FR-002 | AC-004, AC-005, AC-006 |
| FR-003 | AC-007, AC-008 |
| FR-004 | AC-009, AC-010, AC-015 |
| FR-005 | AC-011–AC-016 |
| BR-001 | AC-004, AC-005 |
| BR-002 | AC-005, AC-006 |
| BR-003 | AC-006, AC-007 |
| BR-004 | AC-011 |
| BR-005 | AC-012 |
| BR-006 | AC-012 |
| BR-007 | AC-002, AC-013 |
| BR-008 | AC-014 |
| BR-009 | AC-014 |
| BR-010 | AC-014 |
| BR-011 | AC-009, AC-010 |
| BR-012 | AC-015 |
| BR-013 | AC-016 |
| BR-014 | AC-016 |

## Skenario
**AC-001 — Pengelolaan daftar** (FR-001)  
Diberikan trust admin dan issuer draft, ketika form Resource dibuka, maka tersedia daftar One2many Authorized Party yang dapat dilihat dan dikelola menyerupai Audience; setelah perubahan yang valid disimpan dan form dibuka ulang, daftar tersimpan pada issuer tersebut. Validitas entri mengikuti AC-003.

**AC-002 — Lifecycle form** (FR-001, BR-007)  
Diberikan issuer production atau disable, ketika admin membuka form, maka pengeditan biasa daftar tidak tersedia; issuer baru tetap draft dan transisi tetap melalui action trust admin. Enforcement RPC/ORM langsung tidak diuji sebagai perluasan cakupan.

**AC-003 — Batas konfigurasi** (FR-001)  
Daftar boleh kosong, entri terakhir boleh dihapus dan issuer dengan daftar kosong boleh masuk production. Entri wajib diisi; karakter ASCII <= 32 dan DEL ditolak seperti Audience. Duplikat dalam issuer yang sama ditolak; nilai disimpan persis, dengan huruf besar/kecil dibedakan. Pemindahan hanya diizinkan jika issuer asal dan tujuan draft. Operasi yang melanggar aturan ditolak tanpa perubahan parsial.

**AC-004 — Kecocokan daftar** (FR-002, BR-001)  
Diberikan daftar `app-a` dan `app-b`, ketika claim `azp` adalah `app-a` atau `app-b`, pemeriksaan `azp` lolos; ketika `app-c` atau `App-A`, pemeriksaan ditolak Unauthorized. Validasi token lainnya tetap berlaku.

**AC-005 — Claim hadir tidak valid** (FR-002, BR-001–002)  
Diberikan `allow_missing_azp` false maupun true, ketika claim `azp` hadir sebagai `None`, string kosong, tipe bukan string, mengandung ASCII <= spasi atau DEL, atau tidak cocok dengan konfigurasi yang berlaku, maka token ditolak Unauthorized ketika daftar tidak kosong. Jika daftar kosong, pemeriksaan `azp` lolos termasuk untuk nilai tersebut; validasi token lainnya tetap berlaku.

**AC-006 — Claim absen** (FR-002, BR-002–003)  
Diberikan issuer yang seluruh validasi token lainnya lolos dan daftar tidak kosong, ketika claim `azp` absen, maka validasi `azp` gagal jika `allow_missing_azp` false dan lolos jika true. Jika daftar kosong, pemeriksaan `azp` lolos meskipun claim absen, tanpa bergantung pada `allow_missing_azp`.

**AC-007 — Data lama** (FR-003, BR-003)  
Data `azp` lama tidak diperiksa atau dimigrasikan ke daftar baru; tidak ada kewajiban rekonsiliasi atau laporan migrasi.

**AC-008 — Field lama** (FR-003)  
Field `azp` lama tidak dipertahankan; kompatibilitas pembaca/penulis field lama, modul opsional, dan snapshot lama tidak diwajibkan sesuai Q5 dan Q8.

**AC-009 — Hak admin** (FR-004, BR-011)  
Diberikan trust admin, system admin dan pengguna tanpa hak trust admin, ketika masing-masing mengakses form registry dan Audience, maka hak trust admin dan implikasi system admin tetap berlaku, dan pengguna tanpa hak tidak memperoleh akses pengelolaan tersebut. Pada level model daftar baru, trust admin dapat membaca, membuat, mengubah dan menghapus entri; pengguna internal lain, termasuk code admin tanpa hak trust admin, hanya dapat membaca dan ditolak saat membuat, mengubah atau menghapus. Pengguna portal dan anonim tanpa hak internal atau trust admin ditolak akses model.

**AC-010 — Batas machine RPC** (FR-004, BR-011)  
Diberikan custom machine RPC yang ada, ketika meminta model issuer atau Audience, maka permintaan tetap ditolak. Perubahan custom machine RPC untuk model daftar baru di luar cakupan; tidak mengklaim pembatasan seluruh RPC/ORM.

**AC-011 — Audience token** (FR-005, BR-004)  
Diberikan konfigurasi Audience valid, ketika claim `aud` berisi string cocok atau list dengan minimal satu nilai cocok, maka pemeriksaan Audience lolos; list kosong, elemen invalid, konfigurasi kosong/duplikat atau tidak ada kecocokan ditolak. JWT tetap menjalankan pemeriksaan Audience PyJWT.

**AC-012 — Lifecycle Audience** (FR-005, BR-005–006)  
Diberikan Audience pada issuer draft, ketika nilai invalid/duplikat ditambahkan, parent non-draft disentuh saat pemindahan, atau Audience terakhir dihapus/dipindahkan dari parent yang masih ada, maka operasi ditolak dan perubahan di-rollback; membuat issuer baru tanpa Audience tidak otomatis melanggar aturan terakhir ini.

**AC-013 — Lifecycle issuer** (FR-005, BR-007)  
Diberikan issuer baru atau issuer non-draft, ketika issuer dibuat, diubah biasa, ditransisikan, atau dihapus, maka create menghasilkan draft, write biasa non-draft ditolak, transisi mengikuti action yang ada, dan unlink hanya mengarsip issuer disabled; action produksi tidak menambah kewajiban Audience/`azp` tanpa keputusan pemilik.

**AC-014 — Regresi token** (FR-005, BR-008–010)  
Diberikan token JWT dan opaque dengan konfigurasi issuer valid, ketika masing-masing syarat issuer/client_id, claim wajib, waktu, header JWT, ukuran RSA dan pemilihan issuer opaque diuji satu per satu, maka kasus valid lolos pemeriksaan terkait dan setiap pelanggaran BR-008–010 ditolak; ambiguitas opaque dan exception menghasilkan Unauthorized.

**AC-015 — Provenance dan kerahasiaan** (FR-004–005, BR-012)  
Diberikan klaim telah diverifikasi dalam request, ketika issuer atau Audience berubah, maka pemeriksaan provenance klaim sebelumnya gagal. Ketika hanya daftar Authorized Party berubah, termasuk melalui form parent, verifikasi klaim yang sudah dilakukan dalam request tetap berlaku; verifikasi berikutnya menggunakan daftar baru sesuai keputusan Q8. Jika daftar dan field issuer lain berubah bersamaan, verifikasi sebelumnya dibatalkan. Ketika kegagalan dicatat, maka token, kredensial dan header sensitif tidak tersimpan dalam log.

**AC-016 — Autentikasi dan discovery** (FR-005, BR-013–014)  
Diberikan `user_or_param`, ketika sesi tersedia maka sesi didahulukan; ketika Bearer hadir namun salah maka permintaan ditolak tanpa fallback parameter. Diberikan discovery, ketika pihak tidak berwenang, issuer bukan aktif draft tersimpan, metadata issuer tidak cocok, endpoint gagal pemeriksaan, atau issuer berubah selama operasi, maka perubahan endpoint tidak diterapkan; kegagalan transport menghasilkan ValidationError umum.

## Pertanyaan terbuka dan gerbang
Q1–Q8 telah dijawab; persetujuan keseluruhan dokumen masih diperlukan. Pemilik harus menyetujui intent, spesifikasi dan kriteria sebelum finalisasi planning; tidak ada persetujuan yang diasumsikan. Verifikasi runtime, inventaris DB/deployment dan hasil migrasi belum tersedia.
