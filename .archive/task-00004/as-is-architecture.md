# Arsitektur as-is: amr_resource

## Batas dan dependensi
- Resource server Odoo 13; bergantung pada `base`, `web`, `mail`, `base_setup`, Python `jwt` dan `cryptography` (`amr_resource/__manifest__.py:4-10,21`). Data dan tampilan dimuat pada `amr_resource/__manifest__.py:11-20`.
- Registry trust bersifat global: berkas aturan tidak mendefinisikan aturan company (`amr_resource/security/registry_rules.xml:3`); lookup runtime memakai `sudo` untuk issuer aktif berstatus production (`amr_resource/models/trust_registry.py:302-326`). Grup sistem mengimplikasikan trust admin (`amr_resource/security/res_groups.xml:4-12`).
- Model inti `oidc.issuer.register`: issuer unik, profil JWT/opaque, tiga endpoint, client ID, sumber kredensial, state dan relasi audience, binding, mapping, policy algoritma (`amr_resource/models/trust_registry.py:99-150`). Policy mengacu katalog `oidc.algorithm` (`amr_resource/models/trust_registry.py:877-888`).

## Entry point
| Entry point | Alur |
|---|---|
| Menu Resource Trust > Trusted Issuers | Dibatasi trust admin; action membuka daftar/form termasuk arsip (`amr_resource/views/menuitems.xml:4-7`, `amr_resource/views/trust_registry_views.xml:123-129`). Settings juga memeriksa ACL dan grup (`amr_resource/models/res_config_settings.py:49-54`). |
| Tombol Discover Endpoints | Form draft, grup trust admin; memanggil `action_discover_endpoints` (`amr_resource/views/trust_registry_views.xml:63-70`). |
| Supported Algorithms | Tombol pada tab Algorithm Policy membuka tree read-only, domain `supported`, grup trust admin (`amr_resource/views/trust_registry_views.xml:16-35,98-105`). |
| Transisi state / arsip | Tombol production, draft, disable, archive (`amr_resource/views/trust_registry_views.xml:40-46`). |
| HTTP GET `/redirect`, `/api/v1/access_token/url` | `auth=user_or_param`; mengembalikan redirect atau URL (`amr_resource/controllers/main.py:52-93`). |
| `/api/test/connection/machine`, JSON `/api/dataset/call_kw` | `auth=machine`; endpoint dataset mengecualikan model registry/policy dari dispatch (`amr_resource/controllers/main.py:95-114`). |
| Autentikasi HTTP | `machine` membaca Bearer; `user_or_param` mencoba sesi, Bearer, lalu parameter; keduanya masuk ke decode dan pemetaan user (`amr_resource/models/ir_http.py:62-95`). |

## Alur discovery aktual
1. Satu record; cek grup trust admin, ACL dan record rule write; record harus tersimpan. SQL `SELECT ... FOR UPDATE` berparameter mengunci baris, cache state/issuer diinvalidasi, rule dan state draft diperiksa ulang (`amr_resource/models/trust_registry.py:175-191`).
2. Hapus maksimal satu slash terakhir issuer untuk membangun `/.well-known/openid-configuration`; panggil `fetch_json` tanpa data maupun header kredensial. Transport error menjadi pesan generik; objek JSON harus punya `issuer` sama persis dengan issuer asli (`amr_resource/models/trust_registry.py:192-198`).
3. Untuk setiap `jwks_uri`, `token_endpoint`, `introspection_endpoint` yang bukan null, lakukan `preflight_endpoint`; kumpulkan nama field gagal, tanpa menulis bila ada yang gagal. Sebelum satu `write(values)`, ulangi rule, state dan exact issuer (`amr_resource/models/trust_registry.py:199-217`). Preflight hanya memvalidasi dan meresolusi, bukan menghubungi endpoint (`amr_resource/transport.py:189-197`).
4. Saat verifikasi JWT runtime, `decode` memakai issuer terdaftar dan `get_jwks_data`; bila JWKS tidak diisi, fallback `issuer + '/.well-known/jwks.json'`, bukan discovery konfigurasi (`amr_resource/models/trust_registry.py:474-509,669-683`).

## Transport dan batas keamanan
- `fetch_json` tanpa data memakai GET; POST bila ada data. URL dibatasi HTTPS port 443, tanpa userinfo, fragment, backslash; DNS harus seluruhnya publik, tanpa fallback alamat. Koneksi dipin ke alamat tervalidasi, TLS memeriksa hostname (`amr_resource/transport.py:35-83,86-126,164-186,224-250`).
- Timeout koneksi 3 detik, baca 5 detik, total 8 detik; respons maksimal 1 MiB. Respons harus 2xx, encoding identity, UTF-8 JSON; tidak mengikuti redirect, proxy atau retry; error generik (`amr_resource/transport.py:15-20,224-277`).
- ACL issuer dan child CRUD untuk trust admin, katalog read-only; code admin mendapat read/write issuer, tetapi action discovery tetap cek trust admin (`amr_resource/security/ir.model.access.csv:2-9`, `amr_resource/models/trust_registry.py:175-180`). Kredensial dibatasi pada field grup trust admin (`amr_resource/models/trust_registry.py:122-135`).

## Verifikasi dan batas bukti
- Tes discovery unit memakai stub; tes integrasi mem-mock fetch/preflight dan mencakup profil, issuer, ACL/rule, endpoint invalid dan policy (`amr_resource/tests/unit/test_discovery.py:43-67,80-157`, `amr_resource/tests/integration/test_discovery.py:18-44,85-128,130-190`). Ini bukti isi tes, bukan bukti tes dijalankan.
- [UNVERIFIED / RUNTIME-DEPENDENT] Keanggotaan grup aktual, record rules tambahan, DNS, isi registry, konfigurasi TLS dan hasil UI Odoo tidak dapat dipastikan dari source. Dokumen berdasarkan inspeksi statis; tidak ada pengujian runtime.
