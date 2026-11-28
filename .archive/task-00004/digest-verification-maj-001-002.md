# Verifikasi digest MAJ-001/MAJ-002

Status: BLOCKED. Bukan PASS; tidak menjalankan instalasi, upgrade, atau tes ORM.

- Owner menetapkan `odoo:13.0@sha256:487514270bff6f4a37cfb7532a2f513cfca7ea4ce996f628c6d9edd4502be2a6`.
- Registry Docker Hub: respons manifest list yang diunduh langsung memiliki SHA-256 `487514270bff6f4a37cfb7532a2f513cfca7ea4ce996f628c6d9edd4502be2a6`. Manifest amd64 `sha256:1ff1503a157dd7af6bd63f165a270fde7f8e69b4fced636f68589ec9497a5697` juga cocok dengan hash byte respons registry; config yang dinyatakan manifest adalah `sha256:7f1c9323e40597bf7e5636f57b70fc176e09c8668239b940181fe9cb0c9fe653`.
- `docker image inspect` pada referensi Owner melaporkan image ID `sha256:487514270bff6f4a37cfb7532a2f513cfca7ea4ce996f628c6d9edd4502be2a6`, bukan config digest registry. Setelah `docker pull odoo@sha256:1ff1503a157dd7af6bd63f165a270fde7f8e69b4fced636f68589ec9497a5697`, inspect referensi tersebut melaporkan ID `sha256:1ff1503a157dd7af6bd63f165a270fde7f8e69b4fced636f68589ec9497a5697`, juga bukan config digest registry. Ketidaksesuaian ini menghalangi verifikasi bahwa bytes image lokal cocok dengan manifest resmi. Penyebab belum diketahui; jangan mengasumsikan daemon tepercaya.
- `docker buildx` tidak tersedia; `docker manifest inspect` dan permintaan HTTPS langsung ke registry berhasil. Token registry tidak disimpan.
- Tidak membuat image turunan, container, network, atau commit. Pull referensi manifest amd64 dilaporkan berhasil; tidak menghapus image/referensi bersama karena kepemilikan dan status sebelumnya tidak diketahui. Cleanup resource yang dibuat: tidak ada container/network yang dibuat; cache image hasil pull mungkin tersisa.
- Tindak lanjut: Owner/operator verifikasi daemon dan content store atau sediakan daemon terpercaya yang memetakan manifest ke config digest registry; ulangi verifikasi sebelum build dan tes. Review tetap `CHANGES_REQUESTED`; gate Stage 5 belum terpenuhi.
