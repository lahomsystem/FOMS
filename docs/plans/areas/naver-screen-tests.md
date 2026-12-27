# 옛 네이버 화면 파일의 글을 읽는 시험 (R18-q1)

옛 템플릿 · CSS · 스크립트를 글자로 읽어 확인하는 시험은 109개(35개 파일)다. 옛 파일이 있는 동안에는 그대로 둔다. 새 코드를 켜도 옛 파일은 남아 있으니 이 시험들은 옛 코드가 바뀌지 않았는지만 본다.

옛 파일을 지울 때는 이 시험들도 함께 정리한다. 새 코드에서 같은 것을 확인하는 자리는 이렇다.

| 읽는 파일 | 새 코드에서 같은 것을 보는 자리 |
|---|---|
| 스크립트(js) | `tests/frontend/naver_desk` · `naver_dock` · `naver_act`. 옛 스크립트와 새 스크립트를 나란히 돌려 누를 때마다 견준다 |
| 템플릿(html) | `tests/areas/naver/test_twin_u1.py` 와 발송 띠 견줌 시험. 같은 값으로 두 템플릿을 그려 견준다 |
| 모양(css) | `tools/qa/moved_same.py --kind css`. 규칙이 하나도 빠지지 않았는지 본다 |

자리만 바꾼 시험은 셋이다. 화면에 실리는 스크립트 이름을 보는 둘은 `tests/support/naver_dock_paths.py` 의 `DOCK_JS` 로 바꿨고, 함수의 글에서 이름을 찾는 하나는 밑줄 없는 이름을 찾게 했다.

나란히 견주는 시험은 옛 파일이 있어야 돈다. 옛 파일을 지우는 날에는 `tests/frontend/naver_*` 의 시험이 새 스크립트만 보고도 답을 확인하게 바꿔야 한다(지침서의 '옛것 지우기' 차례).

`…/` 는 `tests/services/integrations/` 다.

| 시험 파일 | 시험 | 읽는 것 |
|---|---|---|
| `tests/domains/test_ept_b7_profile.py` | `test_template_marks_are_balanced_pairs` | html |
| `tests/domains/test_review_followup_1108.py` | `test_naver_workbench_repay_label_plain` | html |
| `tests/domains/test_tablet_touch_targets_zoom.py` | `test_4차_실측_네이버_발송처리_띠_머리와_작은_단추` | html |
| `…/test_naver_amount_total.py` | `test_both_surfaces_render_the_total_row` | html |
| `…/test_naver_app_expiry_route.py` | `test_js_wires_the_save_button_to_the_route` | js |
| `…/test_naver_auto_dispatch.py` | `test_both_strips_speak_about_the_schedule` | html |
| `…/test_naver_backfill_route.py` | `test_workbench_has_backfill_form_and_progress_line` | html |
| `…/test_naver_backfill_route.py` | `test_backfill_script_polls_progress_and_never_calls_naver` | js |
| `…/test_naver_backfill_route.py` | `test_strip_templates_speak_about_unsendable_orders` | html |
| `…/test_naver_bulk_dispatch_result_ui.py` | `test_button_reports_result_in_the_strip_not_in_an_alert` | html |
| `…/test_naver_bulk_dispatch_result_ui.py` | `test_button_keeps_the_irreversible_confirmation` | html |
| `…/test_naver_bulk_dispatch_result_ui.py` | `test_run_button_is_gated_by_can_run` | html |
| `…/test_naver_bulk_dispatch_result_ui.py` | `test_retry_wiring_uses_the_existing_single_household_route` | html |
| `…/test_naver_bulk_dispatch_result_ui.py` | `test_retry_button_shares_the_can_act_gate_on_the_measurement_dashboard` | html |
| `…/test_naver_candidate_evidence.py` | `test_pane_template_renders_both_evidence_columns` | html |
| `…/test_naver_claim_badge_red.py` | `test_template_reads_the_server_axis_instead_of_rebuilding_the_chain` | html |
| `…/test_naver_claim_phase.py` | `test_claim_badge_classes_all_have_css_rules` | css · html |
| `…/test_naver_coupon_view.py` | `test_screen_slots_exist_on_pc_and_mobile_and_script_is_loaded` | css · js |
| `…/test_naver_coupon_visibility.py` | `test_pane_template_says_coupon_either_way` | html |
| `…/test_naver_coupon_visibility.py` | `test_dock_js_says_coupon_either_way` | js |
| `…/test_naver_dock.py` | `test_dock_payload_addon_only_keeps_wording_untouched` | js |
| `…/test_naver_dock.py` | `test_dock_js_says_repay_separately_and_asset_pin_moved` | css · js |
| `…/test_naver_dock.py` | `test_dock_js_marks_the_opened_household_only_when_there_are_two` | js |
| `…/test_naver_dock.py` | `test_dock_js_renders_workbench_anchor_and_asset_pin_moved` | css · js |
| `…/test_naver_dock.py` | `test_dock_mains_follow_erp_item_order` | js |
| `…/test_naver_dock_amounts.py` | `test_group_total_is_main_plus_attributed_options` | js |
| `…/test_naver_dock_amounts.py` | `test_zero_amount_row_is_counted_not_skipped` | js |
| `…/test_naver_dock_amounts.py` | `test_missing_amount_is_unknown_never_added_as_zero` | js |
| `…/test_naver_dock_amounts.py` | `test_option_price_is_never_added_on_top_of_amount` | js |
| `…/test_naver_dock_amounts.py` | `test_group_header_labels_what_it_summed` | js |
| `…/test_naver_dock_amounts.py` | `test_group_header_says_partial_and_refunded_totals` | js |
| `…/test_naver_dock_amounts.py` | `test_row_amount_chip_keeps_zero_and_adds_unknown` | js |
| `…/test_naver_dock_amounts.py` | `test_deposit_hint_is_optional_and_card_is_the_relation_word_plus_amount` | js |
| `…/test_naver_dock_amounts.py` | `test_deposit_sentence_no_longer_rides_the_fact_lines` | js |
| `…/test_naver_dock_amounts.py` | `test_deposit_card_sits_outside_the_scrolling_row_list` | js |
| `…/test_naver_dock_amounts.py` | `test_dock_js_never_touches_the_order_form` | js |
| `…/test_naver_dock_amounts.py` | `test_dock_css_added_the_new_rules_without_dropping_the_old_ones` | css |
| `…/test_naver_dock_amounts.py` | `test_dock_css_dropped_the_deposit_explainer_rules` | css |
| `…/test_naver_dock_deposit_match.py` | `test_the_dock_no_longer_reads_or_watches_the_deposit_field` | js |
| `…/test_naver_dock_deposit_match.py` | `test_the_card_carries_no_explainer_nodes_and_no_autofill_target` | js |
| `…/test_naver_dock_deposit_match.py` | `test_the_deposit_explainer_words_are_gone_from_the_dock_source` | js |
| `…/test_naver_dock_household_split.py` | `test_dock_js_dims_previous_rows_by_class_not_inline_style` | js |
| `…/test_naver_dock_household_split.py` | `test_dock_css_has_the_previous_household_treatment` | css |
| `…/test_naver_dock_household_split.py` | `test_dock_assets_are_loaded_by_the_order_form` | css · js |
| `…/test_naver_dock_household_split.py` | `test_dock_gate_counts_only_live_rows` | js |
| `…/test_naver_dock_household_split.py` | `test_dock_gate_does_not_claim_done_when_every_row_is_dead` | js |
| `…/test_naver_dock_width_live.py` | `test_width_follows_the_person_moving_the_attribution_dropdown` | js |
| `…/test_naver_dock_width_live.py` | `test_screen_never_widens_the_total_with_a_non_length_option` | js |
| `…/test_naver_dock_width_live.py` | `test_screen_says_the_same_mismatch_sentence_as_the_server` | js |
| `…/test_naver_dock_width_live.py` | `test_screen_and_server_agree_on_the_load_time_grouping` | js |
| `…/test_naver_dock_width_live.py` | `test_old_payload_without_row_parts_falls_back_to_the_server_hint` | js |
| `…/test_naver_dock_width_live.py` | `test_panel_groups_width_with_the_same_rows_as_the_amount` | js |
| `…/test_naver_dock_width_live.py` | `test_width_fallback_and_payload_default_are_kept` | js |
| `…/test_naver_dock_width_live.py` | `test_screen_assembles_but_never_reparses_lengths` | js |
| `…/test_naver_fulfillment_err_at.py` | `test_every_watch_caller_passes_the_base_error_time` | js |
| `…/test_naver_fulfillment_err_at.py` | `test_every_origin_watch_caller_passes_the_base_error_time` | js |
| `…/test_naver_fulfillment_err_at.py` | `test_origin_watch_compares_against_the_base_error_time` | js |
| `…/test_naver_fulfillment_err_at.py` | `test_the_plan_approve_done_text_does_not_promise_an_open_gate` | js |
| `…/test_naver_fulfillment_err_at.py` | `test_the_undefined_fallback_is_gone` | js |
| `…/test_naver_fulfillment_err_at.py` | `test_the_cancel_failure_note_points_at_the_approve_button` | html |
| `…/test_naver_ghost_orders.py` | `test_pane_button_reuses_the_existing_route` | js |
| `…/test_naver_origin_cleanup.py` | `test_strip_return_modal_has_the_scope_line_wired` | js |
| `…/test_naver_origin_cleanup.py` | `test_approve_warning_stays_hidden_until_it_is_checked` | css · html |
| `…/test_naver_partial_claim_ui.py` | `test_workbench_loads_its_css_and_js` | css · js |
| `…/test_naver_post_action_refresh.py` | `test_every_watch_caller_passes_the_base_sync_time` | js |
| `…/test_naver_post_action_refresh.py` | `test_the_watcher_waits_for_the_follow_up_refresh` | js |
| `…/test_naver_post_action_refresh.py` | `test_the_watcher_stops_when_the_action_itself_is_the_refresh` | js |
| `…/test_naver_post_action_refresh.py` | `test_a_failed_action_does_not_wait_for_a_refresh_that_never_comes` | js |
| `…/test_naver_post_action_refresh.py` | `test_the_timeout_message_does_not_deny_a_finished_action` | js |
| `…/test_naver_refresh_all.py` | `test_tooltip_and_modal_say_the_same_eta` | js |
| `…/test_naver_refresh_all.py` | `test_screen_follows_a_running_refresh_from_any_browser` | js |
| `…/test_naver_repay_followup.py` | `test_success_screen_lists_the_refund_and_the_deposit_together` | js |
| `…/test_naver_repay_followup.py` | `test_old_payment_line_shows_the_order_number_count_and_money` | js |
| `…/test_naver_repay_followup.py` | `test_approve_result_does_not_promise_that_reconcile_will_open` | js |
| `…/test_naver_repay_followup.py` | `test_approve_result_says_which_action_it_sent` | js |
| `…/test_naver_workbench.py` | `test_bulk_send_is_out_of_reach_until_something_is_selected` | css · js |
| `…/test_naver_workbench_async_result.py` | `test_polling_has_a_deadline_and_race_guards` | js |
| `…/test_naver_workbench_async_result.py` | `test_bulk_and_retry_never_poll_per_household` | js |
| `…/test_naver_workbench_async_result.py` | `test_bulk_progress_is_batched_and_bounded` | js |
| `…/test_naver_workbench_async_result.py` | `test_single_actions_wait_for_the_worker` | js |
| `…/test_naver_workbench_async_result.py` | `test_soft_refresh_replaces_the_whole_workbench_root` | js |
| `…/test_naver_workbench_async_result.py` | `test_soft_refresh_keeps_the_find_word_and_the_scroll_place` | js |
| `…/test_naver_workbench_async_result.py` | `test_history_find_is_left_to_the_server` | js |
| `…/test_naver_workbench_async_result.py` | `test_history_card_dropped_the_three_lines_of_prose` | html |
| `…/test_naver_workbench_async_result.py` | `test_review_done_does_not_reload_the_whole_page` | js |
| `…/test_naver_workbench_async_result.py` | `test_run_now_waits_with_its_own_token_and_a_deadline` | js |
| `…/test_naver_workbench_async_result.py` | `test_bulk_note_exists` | html |
| `…/test_naver_workbench_async_result.py` | `test_locked_checkbox_passes_the_tap_to_the_row` | css |
| `…/test_naver_workbench_history_detail.py` | `test_detail_trigger_is_bound_by_class_not_id` | html · js |
| `…/test_naver_workbench_history_detail.py` | `test_detail_template_keeps_styles_in_the_workbench_css` | css · html |
| `…/test_naver_workbench_history_detail.py` | `test_failed_detail_load_does_not_leave_an_empty_modal` | js |
| `…/test_naver_workbench_mobile.py` | `test_phone_css_rules_live_in_the_phone_media_query` | css |
| `…/test_naver_workbench_mobile.py` | `test_phone_js_toggles_banner_and_reveals_pane` | js |
| `…/test_naver_workbench_mobile.py` | `test_new_markup_adds_no_inline_style` | html |
| `…/test_naver_workbench_mobile.py` | `test_phone_pane_has_back_to_list_outside_swapped_fragment` | css · js |
| `…/test_naver_workbench_mobile.py` | `test_row_product_line_is_block_so_ellipsis_applies` | css |
| `…/test_naver_workbench_mobile.py` | `test_phone_back_button_lives_in_the_layer_bar` | css |
| `…/test_naver_workbench_mobile.py` | `test_primary_buttons_meet_aa_contrast_on_every_viewport` | css |
| `…/test_naver_workbench_mobile.py` | `test_primary_button_rule_never_touches_global_selector` | css |
| `…/test_naver_workbench_mobile_p0.py` | `test_ask_copy_matches_the_pane_titles` | html |
| `…/test_naver_workbench_mobile_reaudit.py` | `test_pretendard_is_loaded_for_phone_width_only` | css |
| `…/test_naver_workbench_row_sync.py` | `test_every_row_kind_has_its_own_colour_band` | css |
| `…/test_naver_workbench_row_sync_js.py` | `test_apply_row_view_swaps_the_label_and_the_colour_band` | js |
| `…/test_naver_workbench_row_sync_js.py` | `test_apply_row_view_repaints_the_badge_strip_from_the_server_list` | js |
| `…/test_naver_workbench_row_sync_js.py` | `test_pick_row_for_view_matches_by_link_membership_not_by_the_lead_id` | js |
| `…/test_naver_workbench_row_sync_js.py` | `test_swapping_the_pane_also_repaints_the_left_row` | js |
| `…/test_naver_workbench_snapshot_facts.py` | `test_new_styles_live_in_the_workbench_css` | css · html |
| `…/test_naver_workbench_v3_followup.py` | `test_every_workbench_font_size_follows_the_scale` | css |
| `…/test_naver_workbench_v3_followup.py` | `test_font_scale_steps_and_storage_key_exist` | js |
