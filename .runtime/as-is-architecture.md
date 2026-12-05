# Stage 0 — Arsitektur as-is amr_resource

## Batas dan dependensi
- Resource Server Odoo 13 memvalidasi access token; bergantung pada `base`, `web`, `mail`, `base_setup`, Python `jwt` dan `cryptography` (`amr_resource/__manifest__.py:4-21`). Tidak ada graph `graphify-out/graph.json`; navigasi memakai pencarian sumber. Investigasi statis; tidak ada DB atau uji runtime yang dijalankan.
- Integrasi opsional `amr_oidc_resource` bergantung pada `amr_oidc` dan `amr_resource`, tetapi manifest-nya tidak memuat file data (`amr_oidc_resource/__manifest__.py:11-14`). File view terpisah yang memuat `azp` dan `audience_ids` ada, namun tidak terbukti dimuat (`amr_oidc_resource/views/trust_registry_views.xml:5-16,43-49`).

## Model dan data
- `oidc.issuer.register` (`oidc_issuer_register`) menyimpan issuer unik, profil, `client_id`, `azp` Char opsional tunggal, boolean `allow_missing_azp` default false, endpoint, credentials, resolver, serta relasi anak (`amr_resource/models/trust_registry.py:99-150`). Tidak ada validasi khusus konfigurasi `azp` pada constraint endpoint (`:152-167`).
- `audience_ids` One2many ke `oidc.issuer.register.audience`; anak punya `value` required dan `issuer_id` required, cascade, indeks, SQL unique per issuer (`amr_resource/models/trust_registry.py:145,737-751`). Binding, mapping, policy algoritma anak masing-masing di `:779-788`, `:819-835`, `:877-888`.
- `oidc.issuer.policy.snapshot` menyimpan payload teks dan digest; operasi create/write/unlink publik ditolak, invalidasi memerlukan trust admin (`amr_resource/models/trust_registry.py:690-734`). Tidak ditemukan jalur pembuatan snapshot dalam modul ini; keberadaan payload/rekaman aktual [UNVERIFIED / RUNTIME-DEPENDENT].
- Data manifest memuat katalog algoritma, security dan views; tidak mencantumkan seed issuer/audience (`amr_resource/__manifest__.py:11-20`). Isi DB, nilai `azp` lama, jumlah issuer dan konfigurasi produksi [UNVERIFIED / RUNTIME-DEPENDENT].

## Entry point
| Entry point | Perilaku |
|---|---|
| Resource Trust > Trusted Issuers | Menu dan action trust admin; form mengedit `azp` tunggal dan daftar audience, readonly di luar draft (`amr_resource/views/menuitems.xml:4-7`; `amr_resource/views/trust_registry_views.xml:36-55,72-77,123-128`). |
| Settings > Trusted Issuers | Tombol trust admin, action memeriksa ACL read dan grup (`amr_resource/views/res_config_settings_views.xml:10-19`; `amr_resource/models/res_config_settings.py:49-54`). |
| Form issuer | Tombol state, archive, discovery, daftar audience/binding/mapping/algorithm (`amr_resource/views/trust_registry_views.xml:40-46,63-105`). Discovery mengambil metadata HTTPS dan menulis endpoint yang lolos validasi (`amr_resource/models/trust_registry.py:175-217`). |
| GET `/redirect`, GET `/api/v1/access_token/url` | `user_or_param`; redirect atau pembuatan URL via user (`amr_resource/controllers/main.py:52-93`). |
| `/api/test/connection/machine` | auth machine (`amr_resource/controllers/main.py:95-97`). |
| JSON `/api/dataset/call_kw` | auth machine; menolak daftar model trust tertentu sebelum `call_kw` (`amr_resource/controllers/main.py:100-114`). |
| Hooks auth `machine`, `params`, `user_or_param` | Memanggil validasi token atau sesi Odoo (`amr_resource/models/ir_http.py:61-95`). Tidak ditemukan definisi cron pada sumber modul yang ditelusuri. |

## Alur eksekusi
1. Auth machine membaca Bearer; `user_or_param` mencoba sesi terlebih dahulu, lalu Bearer, lalu parameter bila Bearer tidak ada. Header Bearer tidak valid langsung ditolak (`amr_resource/models/ir_http.py:11-28,61-95`).
2. `_authenticate_token` memanggil `decode` dan `get_user_match`, menetapkan UID dan payload bila UID berubah; semua exception diubah menjadi `Unauthorized` (`amr_resource/models/ir_http.py:61-76`).
3. JWT: issuer belum diverifikasi dipakai hanya sebagai petunjuk lookup issuer aktif production; header dan algoritma diverifikasi, JWKS diambil, PyJWT memverifikasi issuer dan audience, kemudian `claims` memvalidasi audience dan `azp`. Opaque: pilih issuer opaque prioritas unik lalu introspeksi dan `claims` (`amr_resource/models/trust_registry.py:302-326,370-374,384-426,474-509`).
4. Claims dibungkus dengan provenance request, UID dan generasi; resolver memilih fixed user, binding subject atau mapping, lalu memeriksa eligibility (`amr_resource/models/trust_registry.py:50-56,545-564,589-667`).
5. Discovery/JWKS/introspeksi memanggil transport HTTPS; transport memeriksa alamat publik, TLS, timeout dan batas respons (`amr_resource/models/trust_registry.py:175-217,370-374,672-680`; `amr_resource/transport.py:15-18,54-83,118-126,164-183`).

## Keamanan dan state
- ACL memberi CRUD issuer dan audience kepada trust admin; system admin mengimplikasikan trust admin. Code admin mendapat read/write issuer, bukan ACL audience. Tidak ada company record rule yang didefinisikan (`amr_resource/security/ir.model.access.csv:2-9`; `amr_resource/security/res_groups.xml:4-15`; `amr_resource/security/registry_rules.xml:1-4`). Grup tambahan/record rule eksternal [UNVERIFIED / RUNTIME-DEPENDENT].
- `create` issuer memaksa draft; edit biasa hanya draft; transisi via action, unlink melakukan archive hanya untuk disable (`amr_resource/models/trust_registry.py:168-173,219-281`). Audience create/write/unlink memeriksa draft dan menginvalidasi provenance request (`:685-687,754-776`).
- Custom machine RPC memblokir model issuer dan audience (`amr_resource/controllers/main.py:100-114`); ini bukan bukti pembatasan semua RPC Odoo. `check_scope` masih `pass` (`amr_resource/models/ir_http.py:103-112`).

## Bukti tes dan batas
- Unit menguji exact issuer/client/audience/azp, perubahan nilai dan claim wajib hilang; opaque active/expiry (`amr_resource/tests/unit/test_trust_security.py:18-67`).
- Integration menguji CRUD anak di draft/non-draft, larangan hapus audience terakhir, modifier UI dan ACL user biasa (`amr_resource/tests/integration/test_lifecycle.py:112-153,155-181,221-228`). Browser menguji editor daftar pada lifecycle (`amr_resource/tests/browser/test_browser.py:277-278,320-337`). Suite Odoo mendaftarkan integration dan browser (`amr_resource/tests/__init__.py:1-2`). Ini bukti isi tes, bukan hasil eksekusi.
