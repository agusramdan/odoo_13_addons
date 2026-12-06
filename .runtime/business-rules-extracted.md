# Aturan dan Perilaku yang Ditemukan

- **BR-001:** Workspace devcontainer berpusat pada `/workspace` dan menggunakan service Hermes; repository juga dipasang ke service Odoo (`.devcontainer/devcontainer.json:4`, `.devcontainer/docker-compose.yml:41`, `:81`).
- **BR-002:** PostgreSQL mempunyai volume data dan filestore Odoo mempunyai volume terpisah (`.devcontainer/docker-compose.yml:9`, `:44`, `:91`).
- **BR-003:** Post-create membuat database `odoo_dev` jika belum ada dan hanya mencoba inisialisasi base ketika tabel inti tidak ditemukan (`.devcontainer/post-create.sh:94`, `:101`). Ini adalah perilaku kode, bukan bukti berhasilnya inisialisasi.
- **BR-004:** Service Odoo menggunakan `sleep infinity`; developer menjalankan Odoo melalui perintah kontrol (`.devcontainer/docker-compose.yml:46`, `.devcontainer/odoo-ctl.sh:28`).
- **BR-005:** Workspace memperoleh akses ke daemon melalui socket Docker host (`.devcontainer/docker-compose.yml:84`). Ini bukan batas isolasi terhadap host dan perlu akses tepercaya.
- **BR-006:** Setup VPS yang ada dapat mengubah layanan host, SSH, firewall, dan menghapus container Caddy ketika opsi migrasi dipilih (`.devcontainer/setup-vps.sh:68`, `:81`, `:126`). Perilaku penghapusan tersebut bertentangan dengan batas intent jika kepemilikan tidak terbukti dan tidak boleh diwariskan sebagai persyaratan.
- **BR-007:** Skill Testcontainers tidak menganggap `UNKNOWN_ERROR` sebagai PASS; cleanup tidak terverifikasi harus tetap dilaporkan (`.agents/skills/odoo-testcontainers/SKILL.md`).

Ketergantungan pada host, data, izin, image, jaringan dan instalasi aktual belum diverifikasi. Keputusan mempertahankan perilaku selain batas intent harus mempertimbangkan risiko dan konfirmasi Owner.
