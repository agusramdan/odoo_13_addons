# Diagnostik provenance Docker MAJ-001/MAJ-002

Status: provenance lokal **BELUM TERVERIFIKASI**; gate tetap BLOCKED. Pemeriksaan read-only, tanpa pull, build, container, perubahan daemon/image/secrets, atau penyimpanan token.

## Bukti

- `docker version`: client 29.10.1, server Engine 29.9.0, API 1.56, linux/amd64; server melaporkan containerd v2.4.1 dan runc 1.5.2.
- `docker info`: Ubuntu 24.04.5 LTS, x86_64, overlayfs, driver-type `io.containerd.snapshotter.v1`, default runtime runc. Ini laporan daemon, bukan autentikasi atau bukti bahwa emulator tidak ada.
- HTTPS Docker Hub, hash SHA-256 dihitung atas byte respons: index `487514270bff6f4a37cfb7532a2f513cfca7ea4ce996f628c6d9edd4502be2a6`; descriptor linux/amd64 `1ff1503a157dd7af6bd63f165a270fde7f8e69b4fced636f68589ec9497a5697`; hash manifest amd64 sama dengan descriptor. Manifest menunjuk config `7f1c9323e40597bf7e5636f57b70fc176e09c8668239b940181fe9cb0c9fe653`; hash byte blob config cocok. Kesembilan `rootfs.diff_ids` config cocok dengan `RootFS.Layers` dari inspect referensi owner; `created` juga cocok. Kecocokan metadata bukan verifikasi isi layer lokal.
- `docker image inspect` referensi owner melaporkan ID dan RepoDigest index `sha256:487514270bff6f4a37cfb7532a2f513cfca7ea4ce996f628c6d9edd4502be2a6`; inspect referensi manifest amd64 melaporkan ID dan RepoDigest `sha256:1ff1503a157dd7af6bd63f165a270fde7f8e69b4fced636f68589ec9497a5697`. Keduanya linux/amd64, sembilan diff ID identik, timestamp identik.

## Interpretasi

Index, manifest platform, config, layer terkompresi, dan diff ID adalah objek berbeda; tidak semestinya semua digest disamakan. Namun pada daemon ini `.Id` sama dengan digest index atau manifest sesuai referensi, bukan digest config registry. Dengan containerd image store dilaporkan aktif, perilaku tersebut konsisten dengan semantik ID image store berbasis manifest/index; membandingkan `.Id` dengan config sebagai syarat universal adalah asumsi interpretasi yang tidak valid. Bukti tidak membuktikan emulator atau kerusakan daemon; juga tidak membuktikan daemon asli/tepercaya atau perilaku ID tersebut sebagai jaminan universal. Dua ID berbeda tidak membuktikan dua isi image berbeda. Kecocokan metadata tidak membuktikan bytes lokal, asal, atau integritas runtime.

## Alternatif aman

1. Operator gunakan host/daemon terpercaya terpisah, tanpa mengubah daemon bersama; verifikasi digest index, descriptor platform, config dan blob/layer dari registry atau OCI layout dengan alat yang dipercaya. Pin referensi owner dan platform linux/amd64. Validasi hasil terhadap content store secara independen; jangan memperlakukan metadata yang dilaporkan daemon sebagai bukti independen.
2. Alternatif lain: owner menyediakan image/OCI archive terverifikasi dan bukti rantai digest/signature dari sumber tepercaya; validasi bytes dan kebijakan kepercayaan sebelum digunakan. Persetujuan operator diperlukan sebelum import, pull, build, atau menjalankan tes.
3. Setelah provenance dan trust disetujui, ulangi verifikasi serta gate instalasi/upgrade/ORM sesuai SDLC. Tidak ada tes tersebut dijalankan dalam diagnostik ini.
