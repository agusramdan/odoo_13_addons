# Rencana — task agent

Status: disetujui Owner, termasuk seluruh cakupan. Unduhan image dan build Docker diizinkan; default Odoo 13/PostgreSQL 10. Instalasi dan discovery Hermes dan Codex tetap dalam cakupan. Commit dan push dilarang. Prompt terbaru menjadi sumber kebutuhan. Browser test dan verifikasi HttpCase dikecualikan Owner; keduanya NOT RUN, bukan PASS. Dukungan HttpCase tetap dalam cakupan.

1. Catat delta prompt: lokasi source sekarang `.agents/skills/odoo-testcontainers/`, bukan `.agent/skills/`; jangan pindahkan atau timpa pekerjaan parsial. Tinjau parameter operasional yang masih terbuka di `spec.md`; AC dan test plan disetujui Owner.
2. Developer inventarisasi implementasi skill integration yang sudah ada, konvensi penemuan Hermes/Codex dari sumber otoritatif dan Odoo 13 CLI/runtime aktual. Tetapkan desain kompatibilitas, schema, keamanan, lifecycle dan bukti hasil tanpa menyalin asumsi versi baru. Pertahankan seluruh kontrak prompt kecuali penyimpangan disetujui.
3. TDD: mulai dari konfigurasi, discovery, identitas sesi, guard dan cleanup ownership; lanjut provisioning, mode install/integration/smoke/security/upgrade baseline nyata, diagnosis, retry, pelaporan dan concurrency. Uji setiap lapisan, jalur gagal dan redaksi. Gunakan dependensi versi/digest yang diverifikasi. Source repo target hanya dibaca kecuali direktori laporan yang ditetapkan.
4. Buat addon sintetis, uji unit dan Docker integration; pisahkan fixture gagal yang hanya dijalankan eksplisit. Jalankan doctor dan test pada lingkungan yang diotorisasi; catat perintah, hasil, ID image, jumlah tes, bukti cleanup, keterbatasan. Jangan menganggap mock membuktikan Docker.
5. Dokumentasikan skill, CLI, konfigurasi, instalasi agent terverifikasi, ancaman Docker, arsitektur trusted runner terpisah, batas dan output. Lakukan review independen termasuk keamanan dan kesesuaian AC.
6. Tester menjalankan integration sesuai AC/test-plan yang disetujui dalam lingkungan terisolasi; pertahankan FAIL/NOT RUN. Keputusan `ACCEPT` hanya bila seluruh tes wajib lulus; `ACCEPTED_WITH_WAIVER` hanya keputusan eksplisit Owner dengan alasan, status dan follow-up per item. PR hanya sesuai instruksi kemudian; task saat ini melarang commit/push.

Risiko utama dan keputusan terbuka dicatat di `spec.md`. Jangan menjalankan container atau mengubah source pada tahap ini.
