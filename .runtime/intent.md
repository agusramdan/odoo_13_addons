# Intent: Endpoint enhancement and algoritma information.
Author: Agus Muhammad Ramdan
Date: 2026-11-29
Status: approved

## Problem
Mempermudah setup untuk endpoint.
Menampilkan daftar algoritma yang bisa di pakai.

## Proposed Outcome
Menambahkan button untuk mengisi endpoint.
Menampilkan daftar algoritma yang bisa di pakai.

## Affected Users & Systemsbagi
- **Users:** admin
- **Systems:** amr_resource

## Constraints
- Hanya dapat dijalankan oleh user dalam grup `amr_resource.group_oidc_trust_admin` dan hanya saat record `oidc.issuer.register` berstatus `draft`.
- Request discovery ke `/.well-known/openid-configuration` wajib menggunakan `amr_resource.transport.fetch_json` (HTTPS publik port 443, anti-SSRF/tanpa IP privat atau loopback, tanpa redirect, batas timeout & ukuran respons ketat, serta tanpa mengirim kredensial).
- Nilai `issuer` pada JSON hasil discovery wajib cocok persis (*exact match*) dengan field `issuer` pada record (sesuai standar OIDC Discovery 1.0).
- Setiap endpoint yang diambil (`jwks_uri`, `token_endpoint`, `introspection_endpoint`) wajib lolos validasi HTTPS publik port 443 sebelum disimpan ke record.
- Discovery hanya berjalan secara manual/eksplisit saat setup melalui tombol (tidak boleh ada *auto-discovery* saat runtime verifikasi token).
- Jika pengambilan gagal atau respons tidak valid, proses harus *fail-closed* (tidak mengubah data sebagian) dan menampilkan pesan validasi yang aman tanpa membocorkan detail internal/jaringan.
- Kompatibel dengan Odoo 13.0 Community tanpa menambah dependensi Python eksternal baru.
- Agent menulis document directory .runtime
- hanya untuk amr_resource.

## Out of Scope
- Pembatasan enforcement melalui RPC/ORM langsung 

## Open Questions
Tidak ada
