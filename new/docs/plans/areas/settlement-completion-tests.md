# 정산 · 완료 시험 갈래 표

시범 구역 계획(`docs/plans/2026-12-24-p1-settlement-completion-plan.md`)의 P-1b-7 과 P-1f 가 쓰는 작업 목록이다. P-1f 가 끝나면 지운다.

잰 곳: 저장소 복제본 HEAD e6f4726f5. 시험 수는 함수 수다(매개변수로 늘어난 건수는 세지 않았다).
"옛 모듈 import" 는 정산 · 완료 두 구역 모듈을 불러오는 줄 수, "바꿔치기" 는 `monkeypatch.setattr` 수다(네이버 등 다른 구역 모듈을 겨눈 것도 센다).

## 1. 파일별

| 파일 | 갈래 | 시험 수 | 글자만 보는 시험 수 | 옛 모듈 import | 바꿔치기 | 까닭 |
|---|---|---|---|---|---|---|
| tests/domains/test_as_round_chart_completion.py | 그대로 쓴다 | 5 | 0 | 0 | 0 | AS 회차 함수를 불러 결과를 본다. 두 구역 옛 모듈은 부르지 않는다 |
| tests/domains/test_cash_receipt_issue_api.py | 그대로 쓴다 | 7 | 0 | 1 | 0 | 발행 API 를 부르고 저장된 값을 본다 |
| tests/domains/test_completion_as_cycle_done_rows.py | 그대로 쓴다 | 7 | 0 | 1 | 0 | 완료 API 결과를 본다 |
| tests/domains/test_completion_as_main_day_rows.py | 그대로 쓴다 | 5 | 0 | 1 | 0 | 4개는 크롬에 옛 JS 파일을 실어 화면 결과를 본다 |
| tests/domains/test_completion_as_visits.py | 그대로 쓴다 | 12 | 0 | 3 | 2 | 줄 읽는 함수와 API 결과를 본다. 바꿔치기는 `dash.as_visits_svc` 별칭을 거친다 |
| tests/domains/test_completion_cs_status_and_as_photos.py | 그대로 쓴다 | 3 | 0 | 0 | 0 | API 결과를 본다 |
| tests/domains/test_completion_installer_no_amounts.py | 그대로 쓴다 | 3 | 0 | 1 | 0 (환경변수 2) | 시공자에게 금액이 안 나가는지 응답으로 본다 |
| tests/domains/test_completion_redone_row_screen.py | 그대로 쓴다 | 1 | 0 | 0 | 1 | 크롬 화면 결과를 본다. 바꿔치기는 시험 도우미 `rows._payload` 를 겨눈다 |
| tests/domains/test_completion_remake_days.py | 그대로 쓴다 | 6 | 0 | 2 | 0 (환경변수 1) | 재시공 날짜 함수와 API 결과를 본다 |
| tests/domains/test_completion_tab_feed.py | 그대로 쓴다 | 9 | 0 | 1 | 3 | API 결과를 본다. 한도 상수 둘을 줄여 본다 |
| tests/domains/test_completion_work_day_rows.py | 그대로 쓴다 | 14 | 0 | 6 | 0 | 함수 결과와 크롬 화면 결과(9개)를 본다 |
| tests/domains/test_naversettle_expect_axis_index.py | 그대로 쓴다 | 5 | 0 | 1 | 0 | 마이그레이션을 불러 인덱스를 확인한다 |
| tests/domains/test_settlement_aggregation.py | 그대로 쓴다 | 58 | 0 | 3 | 0 | 집계 함수의 금액을 본다. test_partner_filter_all_tabs 가 여기 도우미를 가져다 쓴다 |
| tests/domains/test_settlement_channel_access.py | 그대로 쓴다 | 4 | 0 | 1 | 0 | 권한 판정 결과를 본다 |
| tests/domains/test_settlement_channel_api.py | 그대로 쓴다 | 73 | 0 | 6 | 7 | API 결과를 본다. 749줄 시험에 소스를 읽는 줄 하나(getsource)가 섞여 있어 그 줄만 새 모듈로 돌리거나 뗀다 |
| tests/domains/test_settlement_channel_export.py | 그대로 쓴다 | 61 | 0 | 2 | 0 | 엑셀 결과를 본다. 586·693·705·725·743·750·758줄은 소스를 읽지만 지켜야 할 규칙(표 계산 라이브러리 금지, 코드값 직접 적기 금지, 400일)이라 애매해서 남긴다 |
| tests/domains/test_settlement_channel_export_api.py | 그대로 쓴다 | 29 | 0 | 1 | 0 | 내려받기 API 결과를 본다 |
| tests/domains/test_settlement_channel_strip.py | 그대로 쓴다 | 23 | 0 | 2 | 0 | 띠 계산 결과를 본다 |
| tests/domains/test_settlement_dashboard_api.py | 그대로 쓴다 | 22 | 0 | 1 | 0 | API 와 그려진 화면을 본다 |
| tests/domains/test_settlement_deductions.py | 그대로 쓴다 | 19 | 0 | 6 | 1 | 공제 저장 결과를 본다 |
| tests/domains/test_settlement_deductions_notify.py | 그대로 쓴다 | 6 | 0 | 0 | 1 | 공제 알림이 만들어졌는지 본다 |
| tests/domains/test_settlement_forecast.py | 그대로 쓴다 | 21 | 0 | 2 | 0 | 예상 금액 결과를 본다 |
| tests/domains/test_settlement_products.py | 그대로 쓴다 | 13 | 0 | 4 | 2 | 제품별 집계 결과를 본다 |
| tests/domains/test_settlement_rows_api.py | 그대로 쓴다 | 34 | 0 | 3 | 0 | 목록 API 결과를 본다 |
| tests/domains/test_settlement_source.py | 그대로 쓴다 | 6 | 0 | 2 | 2 | 읽는 칸을 줄인 결과가 통째로 읽은 결과와 같은지 본다 |
| tests/postgres/test_completion_as_visits_pg.py | 그대로 쓴다 | 7 | 0 | 3 | 1 | PostgreSQL 에서 같은 줄이 나오는지 본다 |
| tests/postgres/test_completion_chosung_scan_pg.py | 그대로 쓴다 | 4 | 0 | 2 | 0 | PostgreSQL 초성 찾기 결과를 본다 |
| tests/postgres/test_naver_settle_sync_lock_pg.py | 그대로 쓴다 | 3 | 0 | 0 | 0 | 네이버 구역. 잠금 동작을 본다 |
| tests/postgres/test_settlement_source_pg.py | 그대로 쓴다 | 4 | 0 | 2 | 4 | PostgreSQL 에서 두 읽기 길의 결과를 견준다 |
| tests/security/test_freelancer_screen_completion.py | 그대로 쓴다 | 10 | 0 | 0 | 0 (환경변수 2) | 프리랜서에게 보이는 화면과 응답을 본다 |
| tests/security/test_partner_completion.py | 그대로 쓴다 | 9 | 0 | 0 | 0 | 협력사에게 보이는 응답을 본다 |
| tests/services/integrations/test_naver_claim_settled_clears.py | 그대로 쓴다 | 8 | 0 | 0 | 0 | 네이버 구역. 함수 결과를 본다 |
| tests/services/integrations/test_naver_dock_settled_household.py | 그대로 쓴다 | 8 | 0 | 0 | 0 | 네이버 구역. 함수 결과를 본다 |
| tests/services/integrations/test_naver_settle_client.py | 그대로 쓴다 | 22 | 0 | 0 | 0 | 네이버 구역. 요청과 응답 풀이를 본다 |
| tests/services/integrations/test_naver_settle_sync_lock.py | 그대로 쓴다 | 5 | 0 | 0 | 1 | 네이버 구역. 잠금 동작을 본다 |
| tests/domains/test_completion_as_after_done_photos.py | 섞였다 | 2 | 1 | 0 | 0 | 글자 1개, 크롬 화면 1개 |
| tests/domains/test_completion_confirm_hint_surfaces.py | 섞였다 | 9 | 4 | 0 | 0 (환경변수 2) | 글자 4개는 시공·생산 구역 파일을 읽으므로 이번에 지우지 않는다 |
| tests/domains/test_completion_phone_focus.py | 섞였다 | 5 | 2 | 0 | 0 | 글자 2개, 크롬 화면 3개 |
| tests/domains/test_completion_remake_tab.py | 섞였다 | 7 | 3 | 0 | 0 (환경변수 2) | 글자 3개, 나머지는 API 결과 |
| tests/domains/test_completion_search_api.py | 섞였다 | 13 | 2 | 6 | 0 | 글자 2개, 나머지는 찾기 API 결과 |
| tests/domains/test_settlement_channel_render.py | 섞였다 | 87 | 69 | 1 | 0 | 글자 69개, 나머지는 그려진 HTML. 도우미를 다른 시험이 가져다 쓴다 |
| tests/domains/test_settlement_commission_render.py | 섞였다 | 24 | 16 | 0 | 0 | 글자 16개는 이번에 옮기지 않는 수수료 탭 것이라 남긴다 |
| tests/domains/test_settlement_dashboard_render.py | 섞였다 | 82 | 41 | 0 | 0 | 글자 41개, 나머지는 그려진 HTML. 도우미를 다른 시험이 가져다 쓴다 |
| tests/domains/test_settlement_font_scale.py | 섞였다 | 12 | 10 | 0 | 0 | 글자 10개. 넷은 수수료 탭 CSS 도 함께 봐서 그 몫은 남긴다 |
| tests/domains/test_settlement_operations_render.py | 섞였다 | 58 | 42 | 0 | 0 | 글자 42개, 나머지는 그려진 HTML. 도우미를 다른 시험이 가져다 쓴다 |
| tests/domains/test_settlement_ops_channel_column.py | 섞였다 | 32 | 14 | 1 | 0 | 글자 14개 가운데 1개는 저장소 전체 규칙이라 남긴다 |
| tests/domains/test_settlement_products_render.py | 섞였다 | 14 | 9 | 0 | 0 | 글자 9개, 나머지는 그려진 HTML |
| tests/services/integrations/test_naver_ghost_repay_settled.py | 섞였다 | 7 | 1 | 0 | 0 | 네이버 구역. 글자 1개도 이번에 지우지 않는다 |
| tests/services/integrations/test_naver_settle_sync.py | 섞였다 | 41 | 1 | 0 | 15 | 네이버 구역. 글자 1개도 이번에 지우지 않는다 |
| tests/services/integrations/test_naver_settle_sync_loop.py | 섞였다 | 13 | 2 | 0 | 0 (환경변수 1) | 네이버 구역. 글자 2개도 이번에 지우지 않는다 |

합계: 그대로 쓴다 35개 파일 526시험, 섞였다 15개 파일 406시험, 글자만 본다(파일 통째) 0개. 글자만 보는 시험 217개 가운데 지울 것 192개, 남길 것 25개.

## 2. 지울 시험 함수 192개(P-1f)

지우기 전에 6번의 "먼저 동작 시험으로 바꿀 것" 을 본다.

### tests/domains/test_completion_as_after_done_photos.py (1개)

- `test_feed_counts_finished_construction_before_as_as_done` (22줄)

### tests/domains/test_completion_phone_focus.py (2개)

- `test_phone_focus_opens_viewer_with_same_media_query_as_css` (23줄)
- `test_feed_keeps_normal_list_on_phone_and_focus_only_on_desk` (33줄)

### tests/domains/test_completion_remake_tab.py (3개)

- `test_tabs_have_remake_for_field_and_sales` (117줄)
- `test_done_tab_leaves_out_open_as_and_remake` (144줄)
- `test_remake_visible_on_pc_and_above_as_for_boss` (154줄)

### tests/domains/test_completion_search_api.py (2개)

- `test_completion_api_bootstrap_forwards_global_mine_query` (125줄)
- `test_completion_scripts_renders_as_content_as_plain_text` (220줄)

### tests/domains/test_settlement_channel_render.py (69개)

- `test_channel_sources_exist_and_are_not_empty` (220줄)
- `test_surface_does_not_reuse_other_tab_selectors` (292줄)
- `test_permanent_notices_are_not_autodismissed_alerts` (331줄)
- `test_shell_includes_the_partial_once_behind_the_gate` (438줄)
- `test_shell_links_the_asset_behind_the_gate` (450줄)
- `test_channel_script_tag_is_deferred` (464줄)
- `test_channel_sources_reference_no_external_host` (485줄)
- `test_template_has_no_inline_style_attribute_or_block` (496줄)
- `test_template_does_not_inline_parse_jinja_json` (509줄)
- `test_template_adds_no_script_block_of_its_own` (518줄)
- `test_shell_carries_the_strip_anchor_behind_the_gate` (551줄)
- `test_shell_strip_anchor_carries_no_korean_text` (564줄)
- `test_shell_strip_anchor_starts_hidden` (579줄)
- `test_channel_js_registers_no_new_document_listener` (612줄)
- `test_strip_is_mounted_from_the_existing_mount_all` (625줄)
- `test_strip_copy_never_says_sales` (636줄)
- `test_strip_opens_the_channel_tab_through_the_existing_tab_button` (645줄)
- `test_strip_failure_is_silent_and_stays_hidden` (656줄)
- `test_export_menu_navigates_instead_of_building_a_blob` (672줄)
- `test_export_menu_offers_every_kind_from_the_kernel` (684줄)
- `test_export_url_carries_the_current_filter_bar` (694줄)
- `test_exception_badge_knows_both_unmatched_kinds` (708줄)
- `test_holdback_kpi_tile_toggles_a_detail_panel_without_a_document_listener` (725줄)
- `test_holdback_detail_table_shows_both_naver_columns_and_a_total_row` (743줄)
- `test_axis_note_and_daily_head_never_follow_the_basis_select` (761줄)
- `test_ledger_axis_is_locked_per_ledger_kind_and_announced` (779줄)
- `test_backfill_banner_is_wired_through_the_existing_sync_path` (796줄)
- `test_switch_tools_hide_in_the_exceptions_view` (884줄)
- `test_switch_ledger_leaves_the_axis_to_the_server` (896줄)
- `test_select_adopts_the_server_effective_axis` (912줄)
- `test_rollback_sentence_names_the_requested_axis` (924줄)
- `test_axis_note_says_how_many_rows_left_the_window` (939줄)
- `test_case_columns_put_the_purchaser_before_the_product_name` (952줄)
- `test_search_placeholder_names_the_purchaser` (968줄)
- `test_export_menu_offers_the_settlement_sheet` (982줄)
- `test_export_url_pairs_the_search_term_with_the_ledger` (1004줄)
- `test_export_menu_says_when_the_search_term_is_dropped` (1026줄)
- `test_waterfall_says_the_total_is_settled_plus_unpaid` (1057줄)
- `test_unpaid_tile_says_the_unassigned_method_amount` (1068줄)
- `test_settled_tile_subtitle_matches_the_kernel_definition` (1081줄)
- `test_unpaid_tile_is_labelled_unpaid_not_expected` (1093줄)
- `test_reconcile_banner_names_the_compared_field` (1110줄)
- `test_ledger_head_carries_server_totals_and_the_amount_definition` (1126줄)
- `test_exception_head_says_shown_of_total_and_badge_reads_the_population` (1146줄)
- `test_match_tile_and_exception_head_carry_unmatched_amount_and_aging` (1167줄)
- `test_delta_label_names_the_previous_range` (1188줄)
- `test_holdback_tile_says_window_held_and_released` (1219줄)
- `test_holdback_detail_head_says_the_cumulative_balance_and_sign_rows` (1234줄)
- `test_stale_sentence_names_the_schedule_and_reads_the_server_threshold` (1254줄)
- `test_sync_header_has_a_failed_mode_that_stale_cannot_hide` (1272줄)
- `test_exception_badge_knows_sync_failed_as_danger` (1291줄)
- `test_waterfall_labels_wrap_into_two_tspans_instead_of_slicing` (1305줄)
- `test_ledger_group_has_min_width_zero_so_the_grid_cannot_overflow` (1327줄)
- `test_bucket_tooltip_says_partly_settled_when_mixed` (1339줄)
- `test_bucket_mixed_predicate_only_needs_a_settled_share` (1356줄)
- `test_sync_unavailable_503_goes_to_the_state_line_with_the_fixed_wording` (1374줄)
- `test_duplicate_wording_only_follows_queued_false` (1397줄)
- `test_exception_badge_knows_amount_diff` (1415줄)
- `test_final_before_line_carries_the_correction_note` (1430줄)
- `test_sync_starts_progress_polling_next_to_the_rev_poll` (1461줄)
- `test_progress_poll_is_stopped_with_the_rev_poll` (1469줄)
- `test_finishing_the_sync_repaints_the_state_line` (1478줄)
- `test_only_the_stop_helper_turns_the_sync_flag_off` (1495줄)
- `test_failed_run_says_why_on_the_state_line` (1507줄)
- `test_progress_bar_width_goes_through_a_custom_property` (1520줄)
- `test_progress_bar_is_indeterminate_when_the_denominator_is_unknown` (1530줄)
- `test_stamp_is_rendered_in_seoul_time_not_raw_utc` (1537줄)
- `test_rev_poll_window_outlasts_the_measured_run` (1551줄)
- `test_success_closes_the_wait_without_waiting_for_rev` (1567줄)

### tests/domains/test_settlement_dashboard_render.py (41개)

- `test_settlement_assets_exist` (395줄)
- `test_settlement_assets_are_not_empty` (406줄)
- `test_dashboard_script_tag_is_deferred_in_template` (440줄)
- `test_settlement_surface_adds_no_synchronous_script` (462줄)
- `test_settlement_sources_reference_no_external_host` (479줄)
- `test_no_chart_library_globals_in_dashboard_js` (494줄)
- `test_settlement_templates_have_no_inline_style_attribute` (512줄)
- `test_settlement_templates_have_no_inline_style_block` (525줄)
- `test_settlement_templates_do_not_inline_parse_jinja_json` (534줄)
- `test_dashboard_js_marks_mount_idempotently` (571줄)
- `test_settlement_css_is_namespaced_and_touches_no_global_selector` (580줄)
- `test_settlement_sources_have_no_mockup_leftovers` (636줄)
- `test_dashboard_js_binds_every_api_key` (707줄)
- `test_empty_state_notice_is_not_an_autodismissed_alert` (775줄)
- `test_dashboard_js_toggles_empty_state_on_all_zero` (816줄)
- `test_granularity_change_refetches_with_server_param` (855줄)
- `test_dashboard_js_bounds_comparison_series_to_axis_groups` (899줄)
- `test_dashboard_js_draws_no_series_bar_for_zero_value` (922줄)
- `test_zero_floor_stub_is_opt_in_and_neutral_colored` (945줄)
- `test_dashboard_js_distinguishes_403_from_generic_error` (1006줄)
- `test_stage_labels_are_not_hardcoded_in_surface` (1016줄)
- `test_dashboard_js_guards_fetch_with_try_catch_and_success_check` (1032줄)
- `test_dashboard_js_has_singleton_init_guard` (1054줄)
- `test_dashboard_js_reinitializes_on_fragment_swap` (1069줄)
- `test_non_ready_states_hide_both_period_tab_grids` (1264줄)
- `test_filter_bar_is_shared_by_every_tab_and_only_chart_controls_hide` (1319줄)
- `test_tab_activation_rerenders_charts_through_the_resize_render_path` (1346줄)
- `test_arrow_keys_move_between_tabs_without_global_listeners` (1376줄)
- `test_tab_state_is_established_inside_the_per_root_mount` (1397줄)
- `test_analytics_manager_card_guards_on_key_presence` (1522줄)
- `test_analytics_stage_and_department_labels_come_from_the_api` (1576줄)
- `test_aggregate_bar_ramp_is_a_separate_scale_from_single_order_edges` (1603줄)
- `test_analytics_kpi_deltas_come_from_prev_totals` (1632줄)
- `test_analytics_reads_the_new_aggregate_keys` (1648줄)
- `test_channel_average_guards_against_zero_count` (1665줄)
- `test_analytics_renders_through_the_single_render_entry_point` (1678줄)
- `test_analytics_bars_use_css_custom_properties_for_width` (1758줄)
- `test_trend_chart_is_one_function_called_with_two_element_sets` (1800줄)
- `test_analytics_table_wrapper_is_scoped_to_its_own_card` (1821줄)
- `test_comparison_line_cannot_dominate_the_axis` (1839줄)
- `test_clipped_comparison_points_are_marked_not_silently_flattened` (1860줄)

### tests/domains/test_settlement_font_scale.py (10개)

- `test_every_settlement_font_size_follows_the_scale` (235줄)
- `test_scaled_font_size_rules_cover_the_screen` (254줄)
- `test_scale_token_is_declared_on_the_root` (266줄)
- `test_scale_var_always_has_a_fallback` (283줄)
- `test_control_keeps_fixed_px_for_itself` (290줄)
- `test_font_scale_constants_and_functions_exist` (312줄)
- `test_font_scale_is_wired_through_the_existing_delegation` (340줄)
- `test_dashboard_js_registers_no_new_global_listener` (362줄)
- `test_control_block_has_no_forbidden_markup` (380줄)
- `test_shell_links_each_chain_asset_once` (400줄)

### tests/domains/test_settlement_operations_render.py (42개)

- `test_operations_sources_exist_and_are_not_empty` (244줄)
- `test_js_renders_overpaid_only_when_non_zero` (370줄)
- `test_js_distinguishes_unknown_amount_from_zero` (380줄)
- `test_department_codes_are_not_hardcoded_in_surface` (397줄)
- `test_department_only_labels_are_not_hardcoded_in_surface` (411줄)
- `test_sources_have_no_mockup_leftovers` (467줄)
- `test_template_has_no_inline_style_attribute_or_block` (484줄)
- `test_template_does_not_inline_parse_jinja_json` (502줄)
- `test_sources_reference_no_external_host` (516줄)
- `test_no_chart_library_or_jquery_globals` (527줄)
- `test_persistent_notices_are_not_autodismissed_alerts` (536줄)
- `test_css_is_namespaced_and_touches_no_global_selector` (552줄)
- `test_surface_does_not_reuse_summary_tab_selectors` (571줄)
- `test_failure_hides_the_stale_kpi_and_aging_numbers` (604줄)
- `test_navigation_clears_a_stale_action_notice` (620줄)
- `test_js_owns_its_own_state_switching` (638줄)
- `test_js_guards_fetch_with_try_catch_and_success_check` (651줄)
- `test_js_sends_every_api_filter_param` (666줄)
- `test_js_binds_every_api_response_key` (678줄)
- `test_js_binds_every_exposed_row_field` (695줄)
- `test_js_uses_channel_label_not_raw_code` (706줄)
- `test_js_does_not_hardcode_aging_bucket_codes_or_labels` (714줄)
- `test_js_does_not_call_the_aggregates_api` (723줄)
- `test_payment_confirm_button_is_one_click_with_the_right_payload` (738줄)
- `test_settlement_issue_sends_all_three_required_fields` (748줄)
- `test_settlement_issue_validates_before_sending` (764줄)
- `test_mutations_are_same_origin_session_auth_without_csrf_header` (774줄)
- `test_mutation_success_refreshes_the_row_data` (788줄)
- `test_pagination_is_a_numbered_pager_not_infinite_scroll` (801줄)
- `test_footer_reports_the_true_total_count` (810줄)
- `test_csv_quotes_cells_that_contain_separators` (840줄)
- `test_js_has_singleton_init_guard` (852줄)
- `test_js_reinitializes_on_fragment_swap_and_marks_mount` (865줄)
- `test_js_binds_listeners_inside_the_root_not_on_document` (873줄)
- `test_first_load_is_deferred_until_the_ops_tab_is_active` (888줄)
- `test_aging_bar_uses_css_width_not_measured_svg` (904줄)
- `test_zero_bucket_draws_no_bar_at_all` (917줄)
- `test_wired_shell_includes_the_partial_once_with_deferred_assets` (942줄)
- `test_wired_shell_puts_the_partial_inside_the_ops_mount` (963줄)
- `test_js_draws_the_aging_strip_from_the_list_response` (985줄)
- `test_js_has_exactly_one_read_call_site` (992줄)
- `test_render_all_includes_the_aging_strip` (1005줄)

### tests/domains/test_settlement_ops_channel_column.py (13개)

- `test_column_render_sits_behind_the_server_rendered_flag` (577줄)
- `test_the_flag_comes_from_the_server_marker_not_from_row_data` (591줄)
- `test_the_template_marker_and_the_header_share_one_jinja_gate` (610줄)
- `test_the_column_renders_pay_settle_amount_beside_shipping_price` (626줄)
- `test_the_column_uses_only_the_channel_owned_badge_classes` (652줄)
- `test_the_column_labels_are_exactly_the_agreed_vocabulary` (664줄)
- `test_csv_headers_and_rows_grow_under_the_same_condition` (680줄)
- `test_csv_base_column_count_matches_between_headers_and_rows` (701줄)
- `test_csv_exports_the_status_word_only` (711줄)
- `test_the_new_column_name_is_in_both_the_header_and_the_csv` (750줄)
- `test_forbidden_words_never_reach_the_ops_surface` (760줄)
- `test_badge_classes_are_defined_in_the_channel_stylesheet` (776줄)
- `test_diff_modifier_is_defined_in_the_channel_stylesheet` (790줄)

### tests/domains/test_settlement_products_render.py (9개)

- `test_products_asset_is_linked_once_in_the_shell` (136줄)
- `test_js_reads_every_top_level_api_key` (158줄)
- `test_js_follows_shell_range_and_tab_activation` (164줄)
- `test_js_fetch_is_guarded_and_distinguishes_403` (174줄)
- `test_js_mount_is_idempotent_and_survives_fragment_swap` (184줄)
- `test_js_has_no_jquery_or_html_injection` (196줄)
- `test_partial_has_no_inline_style_jinja_json_or_mockup_leftovers` (220줄)
- `test_products_css_is_scoped_prefixed_and_font_scaled` (230줄)
- `test_chart_only_filter_controls_hide_on_the_products_tab` (249줄)

`test_settlement_font_scale.py` 의 235 · 254 · 266 · 283줄 시험은 `settlement-commission.css` 도 본다. 수수료 탭을 옮기기 전에는 함수를 지우지 말고 그 파일만 보도록 줄인다.

## 3. 글자만 보지만 남길 시험 25개

- `tests/domains/test_completion_confirm_hint_surfaces.py::test_construction_confirm_builders_read_the_row_note` : 시공·생산 구역 파일을 읽는다
- `tests/domains/test_completion_confirm_hint_surfaces.py::test_production_confirm_builders_append_the_split_note` : 시공·생산 구역 파일을 읽는다
- `tests/domains/test_completion_confirm_hint_surfaces.py::test_production_split_note_is_only_added_to_complete_action` : 시공·생산 구역 파일을 읽는다
- `tests/domains/test_completion_confirm_hint_surfaces.py::test_no_new_endpoint_or_js_file_for_the_hint` : 시공·생산 구역 파일을 읽는다
- `tests/domains/test_settlement_commission_render.py::test_shell_includes_the_partial_once` : 수수료 탭은 이번에 옮기지 않는다
- `tests/domains/test_settlement_commission_render.py::test_asset_is_linked_once_in_the_shell` : 수수료 탭은 이번에 옮기지 않는다
- `tests/domains/test_settlement_commission_render.py::test_scripts_load_parts_before_the_entry_point` : 수수료 탭은 이번에 옮기지 않는다
- `tests/domains/test_settlement_commission_render.py::test_js_uses_the_api_contract` : 수수료 탭은 이번에 옮기지 않는다
- `tests/domains/test_settlement_commission_render.py::test_close_js_uses_the_closing_contract` : 수수료 탭은 이번에 옮기지 않는다
- `tests/domains/test_settlement_commission_render.py::test_cancel_is_offered_only_on_the_latest_open_closing` : 수수료 탭은 이번에 옮기지 않는다
- `tests/domains/test_settlement_commission_render.py::test_js_watches_the_tab_attribute_and_mounts_once` : 수수료 탭은 이번에 옮기지 않는다
- `tests/domains/test_settlement_commission_render.py::test_fetch_is_guarded_by_try_catch_and_success_check` : 수수료 탭은 이번에 옮기지 않는다
- `tests/domains/test_settlement_commission_render.py::test_saves_are_queued_per_order` : 수수료 탭은 이번에 옮기지 않는다
- `tests/domains/test_settlement_commission_render.py::test_ui_words_cover_states_and_deal_types` : 수수료 탭은 이번에 옮기지 않는다
- `tests/domains/test_settlement_commission_render.py::test_no_inline_style_or_innerhtml_or_jquery` : 수수료 탭은 이번에 옮기지 않는다
- `tests/domains/test_settlement_commission_render.py::test_no_mockup_leftover_words` : 수수료 탭은 이번에 옮기지 않는다
- `tests/domains/test_settlement_commission_render.py::test_css_rules_stay_under_the_settlement_root` : 수수료 탭은 이번에 옮기지 않는다
- `tests/domains/test_settlement_commission_render.py::test_js_files_stay_under_300_lines` : 수수료 탭은 이번에 옮기지 않는다
- `tests/domains/test_settlement_commission_render.py::test_peek_reuses_the_shared_viewer_and_the_single_save_path` : 수수료 탭은 이번에 옮기지 않는다
- `tests/domains/test_settlement_commission_render.py::test_fold_columns_match_between_head_and_rows` : 수수료 탭은 이번에 옮기지 않는다
- `tests/domains/test_settlement_ops_channel_column.py::test_the_old_column_name_is_gone_repo_wide` : templates/ 와 static/js 전체를 훑는 규칙. 새 코드가 있는 frontend/ 까지 넓혀야 한다
- `tests/services/integrations/test_naver_ghost_repay_settled.py::test_the_buttons_are_wired` : 네이버 구역
- `tests/services/integrations/test_naver_settle_sync.py::test_runner_exposes_expected_cli_flags` : 네이버 구역
- `tests/services/integrations/test_naver_settle_sync_loop.py::test_run_loop_records_the_day_only_after_a_returned_result` : 네이버 구역
- `tests/services/integrations/test_naver_settle_sync_loop.py::test_run_loop_asks_monthly_backfill_before_sync_once_and_cli_value_wins` : 네이버 구역

## 4. 한 함수에 그려진 화면 확인과 옛 소스 읽기가 섞인 것 10개(함수는 두고 글자 줄만 뗀다)

- `tests/domains/test_settlement_channel_render.py::test_channel_surface_has_no_mockup_leftovers` (361줄)
- `tests/domains/test_settlement_channel_render.py::test_the_only_expected_word_is_the_settlement_expect_date` (367줄)
- `tests/domains/test_settlement_commission_render.py::test_construction_date_column_only_for_measurement_basis` (172줄)
- `tests/domains/test_settlement_dashboard_render.py::test_focus_mode_controls_are_wired_but_are_not_tabs` (1193줄)
- `tests/domains/test_settlement_dashboard_render.py::test_analytics_omits_the_cards_without_backing_data` (1715줄)
- `tests/domains/test_settlement_operations_render.py::test_period_chips_are_replaced_by_the_shell_date_range` (296줄)
- `tests/domains/test_settlement_operations_render.py::test_csv_export_is_labelled_as_current_page_only` (826줄)
- `tests/domains/test_settlement_products_render.py::test_partial_is_included_once_inside_the_products_pane` (112줄)
- `tests/domains/test_settlement_products_render.py::test_root_carries_the_products_api_url` (123줄)
- `tests/domains/test_settlement_font_scale.py::test_font_size_control_is_absent_from_pane_partials` (218줄)
- 이 밖에 `test_settlement_channel_api.py` 749줄 시험의 `inspect.getsource(api_module)` 한 줄

## 5. 바꿔치기(setattr 40곳, 12개 파일)

| 겨눈 모듈 | 수 | 이름 |
|---|---|---|
| foms.services.jobs.queue | 11 | enqueue_naver_settle_sync 5, get_rq_queue 3, _settle_sync_in_flight 3 |
| foms.services.integrations.naver_commerce.settle_sync | 9 | PROGRESS_MIN_INTERVAL_SECONDS 4, _publish_progress 2, DEFAULT_ROLLING_DAYS, DEFAULT_FUTURE_DAYS, _open_run |
| foms.services.settlement_source | 4 | project_settlement_sd |
| foms.api.cs.dashboard | 4 | as_visits_svc.load_as_visits 2, _COMPLETION_RECENT_LIMIT, _COMPLETION_BROWSE_LIMIT |
| foms.services.settlement_aggregation | 2 | fetch_settlement_rows |
| foms.services.settlement_rows | 2 | fetch_settlement_rows |
| foms.api.cs.settlement_channel | 2 | _enqueue |
| 하나씩 | 6 | settlement_deduction_service.lock_order_row, api.files.order_routes.get_storage, sales_commission.deduction_notify.fan_out_new_notification, erp_permissions.is_list_freelancer, db.engine, 시험 도우미 test_completion_work_day_rows._payload |

두 구역 옛 모듈을 겨눈 것은 15곳, 7개 파일이다. 환경변수 바꾸기(setenv)는 10곳.

50개 밖에서 두 구역 옛 모듈을 바꿔치기하는 시험: test_partner_filter_all_tabs 184줄(foms.api.cs.settlement 의 aggregate_settlement · list_settlement_rows · aggregate_products), test_tablet_t2_contract 839 · 906줄(완료 화면 모듈의 _completion_construction_photos), services/test_kst_boundary_stamps 27줄(settlement_channel.now_utc_naive).

옛 모듈마다 시험이 쓰는 이름 수(괄호는 밑줄로 시작하는 안쪽 이름): api.cs.dashboard 9(7), api.cs.settlement_channel 5(4), completion_as_visits 10(2), completion_chosung_scan 2, completion_feed 1, completion_remake_days 1, completion_work_days 1, settlement_aggregation 12(1), settlement_channel 14(8), settlement_channel_access 4, settlement_channel_export 22(8), settlement_deduction_service 4, settlement_deductions 3, settlement_product_rules 4, settlement_products 4(1), settlement_rows 8(3), settlement_source 7(1), web.cs.completion_dashboard 8(7).

## 6. 지우기 전에 동작 시험으로 바꿀 것

글자만 보는 시험이지만 직원이 보는 금액이나 잘못 누르는 일을 막는 규칙이 걸려 있다. 같은 화면 규칙을 동작으로 지키는 시험이 다른 데 있는지 전부 찾아보지는 않았다. 지울 때 한 번 더 찾는다.

- operations_render: `test_js_renders_overpaid_only_when_non_zero`, `test_js_distinguishes_unknown_amount_from_zero`, `test_payment_confirm_button_is_one_click_with_the_right_payload`, `test_settlement_issue_sends_all_three_required_fields`, `test_settlement_issue_validates_before_sending`, `test_csv_quotes_cells_that_contain_separators`
- dashboard_render: `test_dashboard_js_distinguishes_403_from_generic_error`
- channel_render: 동기화 진행 표시와 내려받기 주소를 보는 시험들
- completion_search_api: `test_completion_scripts_renders_as_content_as_plain_text`(AS 내용을 글자로만 그리는지)

## 7. 이름에 네 낱말이 없지만 두 구역과 닿는 시험

옛 모듈을 부른다
- contracts/runtime/foms_namespace_surface_tests.py : 완료 API · 화면 모듈과 템플릿 이름
- domains/settlement_source_helpers.py : 시험 도우미. 옛 aggregation · rows 의 안쪽 함수를 부른다
- domains/test_list_thumb_more_slots.py : 193줄 `_serialize_completion_orders`, 완료 카드 JS 글자
- domains/test_main_installer_mine.py : completion_feed 와 완료 API
- domains/test_mine_filter_scoped_screens.py : 89줄 `cs_dashboard._apply_mine_filter`
- domains/test_orderer_freelancer_option.py : settlement_aggregation 의 브랜드 함수
- domains/test_partner_filter_all_tabs.py : 정산 집계 · 제품 · 목록 함수와 주소
- domains/test_tower_price_projection.py, postgres/test_tower_price_projection_pg.py, postgres/test_sales_commission_source_pg.py : settlement_source
- services/test_kst_boundary_stamps.py : settlement_channel

옛 화면 파일을 글자로 읽는다(옛 파일을 지우면 깨진다)
- contracts/test_shell_fragment_script_parity.py : 완료 템플릿 둘, completion_dashboard.py
- test_auth_finance.py : completion_dashboard_body.html, 주소도 부른다
- test_erp_permissions.py : 610줄 api/cs/dashboard.py, 주소도 부른다
- test_foms_theme.py : completion_styles.html, foms-completion-mobile.css
- test_freelancer_menus.py : settlement_dashboard_body.html
- test_notification_alert_entry_mark.py : completion-feed.js, completion-desk.js
- test_remake_shipment_pay_screen.py : settlement_dashboard_body.html
- test_shell_fragment_css_fouc_audit.py : 완료 템플릿 넷
- test_tablet_t2_contract.py : 746~749줄 태블릿 완료 격자 템플릿 · CSS, completion_dashboard.py
- test_tablet_touch_targets_zoom.py : foms-tablet-completion-grid.css
- harness/test_feature_list.py : operations.js 이름, /api/settlement/channel
- visual/test_p1_mockup_structure.py : 735~754줄

크롬에서 옛 JS 를 돌린다
- test_upload_screens_other_real_browser.py : 186줄 cs/completion-*.js
- test_phone_sheet_close_gestures_real_browser.py : /erp/completion

기준 목록에 옛 파일 이름이 있다
- contracts/runtime/layer_dependency_baseline.json, harness/file_size_baseline.json

주소를 부르거나 라우트 이름을 확인한다
- test_ept_b7_route_coverage.py, test_menu_config.py : 라우트 이름 `erp_completion_dashboard` 를 확인한다. 새 함수 이름이 다르면 깨진다
- test_admin_audit_trail, test_auth_enforcement, test_security_log_structured, security/test_freelancer_redteam_regressions : 정산 발행 · 현금영수증 주소
- test_alert_entry_partner_screens, test_construction_team_own_only_tabs, test_partner_filter_off_for_installer, test_search_word_rules, test_production_team_p1 : 완료 API · 화면
- test_erp_shell_fragment_contract, test_response_headers, visual/test_fixture_installer_pay, test_production_rail_menu_1127 : 주소
- 메뉴나 주소 글자만: test_menu_choice_day_one, test_erp_shell_nav_cache, support/erp_shell_nav_cache_node_checks.js, test_foms_search_overlay, test_graft_cells_fix3, test_installer_pay_inquiry_notices, test_notification_link_focus_1218, test_shipment_dashboard_filters, test_split_side_items, test_tablet_rail_contract, harness/test_mockup_compare_fill

닿지 않는다(주문 폼의 칸 이름 `erp-cash-receipt` 가 걸렸을 뿐): test_erp_order_shared_form_scripts, visual/test_erp_order_edit_mobile_form

## 8. 어떻게 확인했나

- 글자만 보는 217개: 화면 그리기, 요청 보내기, 다른 프로그램 실행을 막고 돌려 363 passed(매개변수 포함). 막아도 통과하므로 정말 글자만 본다.
- 섞인 화면 시험에서 남길 쪽 135개 함수: 옛 소스 읽기를 막고 돌려 266 passed, 16 failed, 9 errors. 깨진 것은 4번의 10개와 옛 JS 를 싣는 크롬 시험뿐이다.
- 나머지 파일은 코드 분석으로만 갈랐다. 막지 않은 보통 상태로 50개를 돌려 보지는 않았다.
- 파일 이름을 조각으로 이어 붙이거나 static/ · templates/ 전체를 훑는 시험은 7번 찾기에서 빠졌을 수 있다.
