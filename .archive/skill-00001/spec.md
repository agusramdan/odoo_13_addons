# Spesifikasi Perbaikan Skill `odoo-sdlc`

## Ringkasan

Skill `odoo-sdlc` sudah memiliki tahapan, batas remediasi, aturan waiver, dan kriteria handoff. Namun, beberapa ketentuan saling bertentangan atau belum cukup operasional. Perbaikan berfokus pada gerbang verifikasi yang dapat dicapai, definisi akhir alur PR, otorisasi commit, persetujuan Owner, dan ruang lingkup cakupan tes.

## Latar Belakang dan Masalah

1. **Status verifikasi Testcontainers tidak cocok dengan gerbang SDLC.** SDLC mengarahkan tester menggunakan `odoo-testcontainers` dan mensyaratkan hasil `PASSED` atau `PASSED_WITH_WAIVER`. Skill Testcontainers menyatakan eksekusi sukses tetap menghasilkan `UNKNOWN_ERROR` dan tidak membuktikan `PASS`. SDLC tidak menjelaskan bukti independen yang diterima atau bagaimana status tersebut memengaruhi gate. Ketentuan cakupan unit juga meminta bukti 80%, sementara hasil runner yang sama disebut provisional.
2. **Akhir lifecycle ambigu.** Deskripsi menyatakan workflow berjalan sampai PR terbuka, tetapi exit criteria hanya menyebut “PR Handoff” dan tidak menyatakan bahwa PR harus dibuat.
3. **Otorisasi commit tidak konsisten.** Workflow penuh meminta commit atomik pada setiap milestone hijau; workflow ringan hanya mengizinkan commit jika telah diotorisasi. Tidak dijelaskan apakah permintaan kerja pengguna sudah merupakan otorisasi atau bagaimana kebijakan repository berlaku.
4. **Persetujuan Owner belum dapat dioperasionalkan.** Artefak yang harus disetujui disebutkan, tetapi waktu persetujuan, bukti persetujuan, dan perilaku saat Owner tidak tersedia belum ditetapkan.
5. **Target cakupan kurang terdefinisi.** Target 80% berlaku per addon untuk sumber Python, tetapi prosedur belum menjelaskan file produksi yang masuk denominator, cara mengukur perubahan lintas addon, atau bukti yang wajib dicatat untuk pengecualian.

## Tujuan

- Membuat status verifikasi dan bukti yang diperlukan jelas serta konsisten dengan kemampuan runner saat ini.
- Menentukan apakah PR terbuka merupakan keluaran wajib atau langkah terpisah setelah handoff.
- Menetapkan aturan commit yang sama-sama menghormati otorisasi pengguna dan kebijakan repo.
- Membuat persetujuan Owner dapat dilacak dan menjadi gerbang hanya untuk keputusan yang memang memerlukannya.
- Membuat persyaratan cakupan terukur dan proporsional, tanpa menganggap hasil provisional sebagai bukti lulus.

## Di Luar Cakupan

- Mengubah implementasi runner `odoo-testcontainers` atau mengklaimnya sebagai sandbox/security boundary.
- Mengubah aturan keamanan, kontrol akses, kebijakan waiver yang sudah ada, atau kebijakan CI repository.
- Membuat PR, melakukan push, atau mengubah modul addon sebagai bagian dari spesifikasi ini.

## Persyaratan Fungsional

### FR-1: Klasifikasi bukti tes

- Skill harus membedakan bukti **terverifikasi**, **provisional**, **gagal**, **tidak dijalankan/terblokir**, dan **di-waive**.
- Keluaran `UNKNOWN_ERROR` dari Testcontainers tidak boleh diubah menjadi `PASS` hanya karena proses runner selesai dengan sukses atau hitungan tes tersedia.
- Testcontainers tetap dapat dipakai sebagai pemeriksaan diagnostik/provisional. Gate hanya dapat lulus dengan bukti independen yang sumbernya, commit yang diuji, cakupan tes, perintah, hasil, dan keterbatasannya dicatat.
- Skill harus mendefinisikan kriteria minimal agar suatu sumber disebut independen/terverifikasi. Kriteria harus mencakup kontrol atas runner dan pelaporan hasil oleh pihak/proses tepercaya di luar kode addon yang diuji.
- Jika bukti tepercaya tidak tersedia, status gate tetap terblokir kecuali ada waiver eksplisit yang valid. Waiver tidak mengubah hasil gagal atau provisional menjadi sukses; laporan tetap menyimpan hasil sebenarnya.
- Aturan yang sama harus berlaku pada klaim cakupan unit. Angka cakupan dari runner provisional tidak memenuhi target gate dengan sendirinya.

### FR-2: Definisi akhir workflow dan PR

- Skill harus memilih satu makna lifecycle yang konsisten: (a) workflow bertanggung jawab membuat PR terbuka, atau (b) workflow berakhir pada handoff dan pembuatan PR adalah pekerjaan lanjutan.
- Jika PR wajib, tambahkan langkah, pemilik, bukti URL/nomor PR, target branch, dan pemeriksaan bahwa PR memuat commit yang dimaksud.
- Jika PR bukan kewajiban, ubah deskripsi dan kriteria akhir agar jelas bahwa “PR Handoff” berarti paket siap diserahkan, bukan PR sudah dibuat.
- Jangan melakukan push atau membuat PR tanpa otorisasi yang sesuai dan akses yang tersedia.

### FR-3: Aturan commit dan otorisasi

- Satukan aturan commit alur penuh dan alur ringan dalam satu kebijakan yang menjelaskan perbedaan tingkat workflow.
- Nyatakan bahwa perubahan commit hanya dilakukan jika diotorisasi pengguna atau kebijakan tugas/repository yang berlaku; permintaan implementasi tidak otomatis berarti izin push atau publikasi.
- Jika commit tidak diotorisasi atau tidak memungkinkan, jelaskan bagaimana milestone hijau dicatat dan bagaimana status handoff dilaporkan tanpa mengklaim exit criteria commit telah terpenuhi.
- Pertahankan commit atomik untuk milestone hijau bila commit diizinkan, serta ikuti konvensi git repository.

### FR-4: Persetujuan Owner

- Tentukan artefak/titik keputusan yang memerlukan persetujuan eksplisit dan waktu persetujuan tersebut, minimal sebelum tahap berikutnya bergantung pada keputusan itu.
- Tentukan bentuk bukti persetujuan yang dicatat di artefak workflow, termasuk identitas Owner, keputusan, dan waktu atau konteks persetujuan.
- Jika Owner belum menyetujui, tahap yang bergantung pada persetujuan harus menunggu atau ditandai blocked; agen tidak boleh menyimpulkan persetujuan dari diamnya Owner.
- Persetujuan untuk waiver harus tetap memenuhi ketentuan waiver yang ada dan tidak dapat mengesampingkan instruksi atau kebijakan berprioritas lebih tinggi.

### FR-5: Definisi cakupan unit dan cakupan kode

- Definisikan cara menentukan addon yang terdampak serta daftar sumber produksi yang masuk/keluar dari denominator cakupan. Test, fixture, dan file non-produksi dikecualikan secara eksplisit.
- Jelaskan pengukuran untuk perubahan pada lebih dari satu addon dan catat hasil per addon, bukan hanya satu angka gabungan.
- Catat perintah, runtime/interpreter, file yang dihitung/dikecualikan, jumlah tes, angka cakupan, hasil, dan sumber bukti.
- Pertahankan target 80% sebagai kebijakan default saat terukur dengan alat tepercaya. Bila target tidak dapat diterapkan atau dipenuhi, gunakan waiver berscope dengan bukti dan mitigasi sesuai aturan yang ada.
- Bedakan target cakupan keseluruhan addon dari cakupan baris yang diubah; jangan mengganti salah satunya diam-diam.

## Kriteria Penerimaan

- **AC-1:** Tidak ada jalur dalam skill yang menyebut eksekusi Testcontainers berstatus `UNKNOWN_ERROR` sebagai `PASS` tanpa bukti independen yang memenuhi kriteria FR-1.
- **AC-2:** Alur dokumentasi memberi jawaban tunggal dan konsisten apakah workflow wajib menghasilkan PR terbuka; exit criteria sejalan dengan jawaban itu.
- **AC-3:** Aturan commit penuh dan ringan konsisten mengenai otorisasi, commit atomik, dan kondisi saat commit tidak diizinkan/tidak tersedia.
- **AC-4:** Pembaca dapat menentukan kapan persetujuan Owner dibutuhkan, di mana persetujuan dicatat, dan apa yang terjadi sebelum persetujuan diterima.
- **AC-5:** Dua pelaksana dapat menentukan denominator cakupan yang sama untuk addon yang sama, serta mencatat hasil per addon dengan bukti yang dapat ditinjau.
- **AC-6:** Status failed, skipped, unrun, provisional, blocked, dan waived tetap dilaporkan apa adanya dan tidak disamarkan sebagai sukses.
- **AC-7:** Semua perubahan tetap berada dalam cakupan dokumentasi skill dan tidak melemahkan aturan keamanan, perlindungan rahasia, atau kontrol akses.

## Risiko dan Mitigasi

- **Risiko:** Kriteria bukti independen terlalu ketat sehingga workflow sering blocked. **Mitigasi:** Definisikan sumber CI/runner yang tersedia di repo dan dokumentasikan jalur waiver yang sempit serta dapat ditinjau.
- **Risiko:** Perincian cakupan menambah beban pencatatan. **Mitigasi:** Gunakan format ringkas yang dapat dipakai ulang di laporan tes.
- **Risiko:** Memilih handoff tanpa PR dapat menyimpang dari tujuan awal skill. **Mitigasi:** Putuskan berdasarkan kapabilitas dan kebijakan repo sebelum mengedit kriteria akhir; jangan membiarkan kedua interpretasi tetap berlaku.

## Keputusan yang Perlu Dibuat Saat Implementasi

1. Apakah siklus skill berakhir dengan PR yang benar-benar terbuka atau dengan handoff siap-PR.
2. Sumber mana di repository/CI yang memenuhi definisi verifikasi independen untuk unit coverage dan behavioral tests.
3. Apakah persetujuan eksplisit untuk intent/spec/acceptance criteria diperlukan selalu atau hanya saat keputusan mengubah scope, perilaku, risiko, atau kriteria penerimaan.

Keputusan yang belum tersedia harus dicatat sebagai asumsi atau pertanyaan terbuka dalam artefak analisis; jangan mengarang kebijakan repository.
