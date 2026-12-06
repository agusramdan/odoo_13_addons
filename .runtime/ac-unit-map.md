# Pemetaan unit test ke acceptance criteria

Pemetaan ini menunjukkan contoh test aktif yang memeriksa sebagian perilaku setiap AC; bukan pernyataan bahwa seluruh AC lulus. Nama test berada di `.devps/tests/`. Test dengan adapter palsu tidak membuktikan perilaku VPS, Docker, database atau Odoo nyata. Test kondisi blocked tidak membuktikan fitur berhasil. Kriteria akses dan verifikasi lingkungan memerlukan uji integrasi/end-to-end.

| AC | Contoh test terkait | Batas yang belum dibuktikan |
| --- | --- | --- |
| 001 | `test_core.py::test_doctor_never_reports_readiness_from_partial_checks` | Pengaman parsial saja; jalur VS Code/devcontainer belum diuji. |
| 002 | `test_setup.py::test_capacity_failure_and_unavailable_ssh_are_not_hidden` | Pemeriksaan SSH parsial; workflow SSH langsung belum diuji. |
| 003 | `test_setup.py::test_inspects_supported_host_and_keeps_existing_network_unmodified` | Probe palsu; akses Docker dari dua jalur belum dibuktikan. |
| 004 | `test_setup.py::test_daemon_failure_is_not_mistaken_for_docker_readiness` | Tidak menguji akses nyata dari kedua jalur. |
| 005 | `test_workspace_readiness.py::test_reports_observations_without_claiming_application_readiness` | Observasi palsu; kesiapan aplikasi belum terbukti. |
| 006 | `test_workspace_template.py::test_write_is_exclusive_and_does_not_overwrite` | Penulisan template saja; setup ulang layanan belum dibuktikan. |
| 007 | `test_lifecycle.py::test_start_checks_targets_then_starts_database_before_odoo`; `test_addon_operation.py::test_install_uses_bound_containers_and_reports_provisional_evidence` | Adapter palsu; shell/debug dan layanan nyata memerlukan bukti terpisah. |
| 008 | `test_test_runner.py::test_runner_requires_explicit_trust_and_matching_daemon` | Tidak membuktikan isolasi database atau laporan lengkap di lingkungan nyata. |
| 009 | `test_test_runner.py::test_unknown_result_and_cleanup_are_preserved_without_raw_output` | Output runner palsu, bukan pelaksanaan nyata. |
| 010 | `test_setup.py::test_missing_docker_and_unsupported_os_are_actionable` | Setup lengkap belum tersedia. |
| 011 | `test_workspace_provision.py::test_each_uncertain_creation_stops_following_steps_without_cleanup` | Skenario sintetis; kepemilikan resource nyata belum dibuktikan. |
| 012 | `test_test_runner.py::test_malformed_or_too_large_output_never_leaks` | Redaksi output parsial; panduan dan kedua jalur memerlukan review tersendiri. |
| 013 | `test_core.py::test_workspace_selection_persists_and_detects_changed_target` | Konsistensi di kedua jalur belum diuji. |
| 014 | `test_core.py::test_invalid_config_and_ambiguous_workspace_fail_closed` | Hanya skenario invalid yang dicakup oleh test ini. |
| 015 | `test_odoo.py::test_init_install_update_and_shell_use_distinct_commands` | Pembuatan command saja; restore dan dua jalur belum lengkap. |
| 016 | `test_workspace_provision.py::test_created_workspace_registers_and_starts_with_bound_resources` | Adapter Docker palsu; kesiapan dan lifecycle nyata belum dibuktikan. |
| 017 | `test_workspace.py::test_mismatch_blocks_all_containers_before_mutation` | Target palsu; tidak membuktikan semua operasi/penghapusan. |
| 018 | `test_core.py::test_setup_preview_passes_selected_components_and_network` | Preview saja; setup seluruh komponen belum selesai. |
| 019 | `test_setup.py::test_existing_network_and_changed_daemon_never_create` | Konflik jaringan palsu saja; layanan lain belum dicakup. |
| 020 | `test_setup.py::test_failed_verification_reports_partial_without_cleanup` | Langkah jaringan palsu saja. |
| 021 | `test_setup.py::test_network_creation_uses_prechecked_daemon_and_returns_id` | Komponen jaringan palsu saja; setup VPS lengkap belum tersedia. |
| 022 | `test_workspace_provision.py::test_created_workspace_registers_and_starts_with_bound_resources` | Pembuatan dengan adapter palsu; readiness belum dibuktikan. |
| 023 | `test_workspace_template.py::test_write_is_exclusive_and_does_not_overwrite` | Proteksi template; konflik layanan nyata belum diuji. |
| 024 | `test_workspace_template.py::test_workspace_targets_and_secrets_are_separate` | Template dan secret sintetis; isolasi dua workspace nyata belum dibuktikan. |
| 025 | `test_core.py::test_workspace_secret_status_blocks_unsafe_permissions` | Test izin file; bukan bukti semua perilaku input dan penyimpanan. |
| 026 | `test_setup.py::test_inspects_supported_host_and_keeps_existing_network_unmodified` | Probe sintetis; host sebenarnya tidak diuji oleh unit test. |
| 027 | `test_setup.py::test_missing_docker_and_unsupported_os_are_actionable` | Instalasi Docker belum tersedia. |
| 028 | `test_addon_operation.py::test_install_uses_bound_containers_and_reports_provisional_evidence` | Adapter palsu; hasil instalasi Odoo nyata belum dibuktikan. |
| 029 | `test_addon_operation.py::test_failed_execution_is_partial_and_does_not_claim_state` | Kegagalan sintetis. |
| 030 | `test_test_runner.py::test_native_method_selector_is_passed_as_one_argument` | Selector diteruskan; eksekusi dan pemilihan nyata belum dibuktikan. |
| 031 | `test_test_runner.py::test_file_selection_and_invalid_or_wrong_addon_are_blocked` | Dukungan selector file belum tersedia. |
| 032 | `test_core.py::test_restore_preview_inspects_backup_without_restoring` | Preview saja; restore database dan filestore belum diimplementasikan. |
| 033 | `test_restore_plan.py::test_existing_targets_or_insufficient_capacity_block_actions` | Rencana blocked; eksekusi restore tidak tersedia. |
| 034 | `test_restore.py::test_missing_required_members_and_non_odoo_13_are_rejected` | Validasi arsip saja; kegagalan restore parsial belum dapat diuji. |
| 035 | `test_restore.py::test_valid_backup_is_inspected_but_never_claims_restore_ready` | Inspeksi saja; restore target baru dan kompatibilitas penuh belum tersedia. |
| 036 | `test_restore_plan.py::test_all_restore_steps_remain_blocked_even_with_positive_probe_claims` | Tidak menguji penonaktifan email/webhook/cron; mekanisme dan bukti belum tersedia. |
| 037 | `test_lifecycle.py::test_two_workspace_operations_use_only_the_selected_container_ids` | Operasi dua target palsu; isolasi kode, database, secret dan dua jalur nyata belum dibuktikan. |
| 038 | `test_core.py::test_workspace_remove_reports_target_and_never_deletes_unowned_resources` | Penghapusan tetap blocked; tindakan penghapusan data terpisah belum tersedia. |
| 039 | `test_setup.py::test_network_creation_uses_prechecked_daemon_and_returns_id` | Jaringan palsu; pemasangan Docker dan setup lengkap belum tersedia. |
| 040 | `test_setup.py::test_unselected_optional_services_and_host_settings_are_not_changed` | Preview palsu; Odoo berjalan tanpa komponen opsional belum dibuktikan. |
