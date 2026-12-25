# 회사 지식 구역 — 옛 화면 파일을 읽는 시험 가르기

옛 `static/js/brain` · `static/css` · `templates/brain` 파일을 직접 읽거나 node 로 돌리는 시험이다. 새 화면은 파일이 다르므로
이 시험들은 스위치를 켜고 돌려도 **옛 화면 파일을 본다**. 켠 쪽이 초록이어도 새 화면이 맞다는 뜻이 아니다. 새 화면을 만드는 사람은
아래 '동작 시험으로 바꿀 것'을 새 화면의 시험으로 옮기고, 옛 화면을 지울 때 이 시험들도 함께 지운다.

파이썬 코드의 시험 목록은 `tools/qa/test_lists/knowledge.txt` 다. 여기 적은 시험 파일 가운데 파이썬 코드도 함께 보는 것은 그 목록에도 있다.

| 갈래 | 시험 함수 |
|---|---|
| 동작 시험으로 바꿀 것 — node 로 옛 스크립트를 돌린다 | 171 |
| 동작 시험으로 바꿀 것 — 파일의 글자만 본다 | 22 |
| 동작 시험으로 바꿀 것 — 태그를 글자로만 넣는지 본다 | 8 |
| 옛 코드와 함께 지울 것 | 10 |

## 동작 시험으로 바꿀 것

### node 로 옛 스크립트를 돌리는 시험

확인하는 내용은 이미 동작이다. 넣는 값과 나와야 하는 값을 그대로 두고 부르는 함수만 새 화면의 것으로 바꾼다.

- `tests/domains/test_brain3d_js.py`
  - `test_same_key_gives_the_same_position_across_runs`
  - `test_regions_follow_the_spec_table`
  - `test_software_renderer_and_phone_hide_the_tab`
  - `test_colours_brightness_and_point_decoding`
  - `test_neighbour_map_elements_chips_and_selection`

- `tests/domains/test_brain_answer_question_js.py`
  - `test_one_post_per_answer_with_the_real_decision_time`
  - `test_money_alert_is_shown_once_and_the_same_text_pressed_again_saves`
  - `test_old_screen_question_card_saves_in_one_call_too`
  - `test_card_without_related_knowledge_still_has_direct_write_box`
  - `test_card_without_found_knowledge_draws_no_fake_sides_and_only_two_buttons`
  - `test_card_with_found_knowledge_keeps_four_buttons_and_plain_words`

- `tests/domains/test_brain_ask_js.py`
  - `test_yes_goes_through_apply_or_pick`
  - `test_no_shows_reason_sentences_and_one_tap_rejects`
  - `test_no_with_own_line_and_recheck_no_is_pick_drop`
  - `test_unsure_posts_then_folds_card_and_server_flag_folds_on_load`
  - `test_unsure_failure_keeps_card`
  - `test_chain_single_candidate_yes_asks_both_then_sends_once`
  - `test_chain_no_asks_next_then_yes_picks_other`
  - `test_chain_no_all_the_way_opens_reject_box_and_sends_nothing`
  - `test_text_card_edit_makes_yes_save_edited_text_and_link_card_has_edit_link`
  - `test_card_without_ask_keeps_old_buttons`
  - `test_phone_link_card_has_no_yes`
  - `test_phone_ask_card_has_no_confirm_checkbox_and_yes_carries_confirm`
  - `test_pc_ask_card_has_no_confirm_checkbox_and_yes_carries_confirm`
  - `test_phone_ask_card_keeps_what_changes_as_text`

- `tests/domains/test_brain_card_polish_js.py`
  - `test_clock_counts_visible_time_only`
  - `test_clock_one_card_at_a_time`
  - `test_clock_same_height_goes_to_touched_card`
  - `test_clock_same_height_keeps_current_card`
  - `test_clock_remeasures_when_card_grows`
  - `test_clock_survives_rerender_by_change_id`
  - `test_apply_body_omits_missing_ms`
  - `test_link_card_buttons_name_targets`
  - `test_reject_send_needs_line`
  - `test_rules_bin_keeps_server_order`
  - `test_link_card_says_what_it_links`

- `tests/domains/test_brain_case_backrefs.py`
  - `test_card_lines_hide_when_empty`

- `tests/domains/test_brain_chat_js.py`
  - `test_answer_view_chips_links_and_confidence`
  - `test_feedback_body_url_and_lines`
  - `test_settings_changes_only_sends_changed_valid_fields`
  - `test_gap_rows_text`

- `tests/domains/test_brain_ds_agents.py`
  - `test_recent_failure_codes_are_plain_words`

- `tests/domains/test_brain_ds_ask.py`
  - `test_read_view_from_a_real_erp_answer_shows_only_server_values`
  - `test_history_rows_from_the_real_history_api`
  - `test_history_item_text_for_each_kind_and_empty_list`
  - `test_no_erp_means_no_aside_and_labels`

- `tests/domains/test_brain_ds_fit_narrow.py`
  - `test_onto_table_turns_into_cards_only_when_it_is_wider_than_its_box`

- `tests/domains/test_brain_ds_inbox_change_js.py`
  - `test_text_diff_marks_only_what_changes`
  - `test_text_diff_shows_a_moved_sentence_once_not_as_removed_and_added`
  - `test_text_diff_size_guard_falls_back_to_whole_text_but_keeps_shared_ends`
  - `test_text_diff_keeps_every_space_and_line_break`
  - `test_outside_box_shows_what_changes_and_follows_typing`
  - `test_both_box_shows_the_new_line_as_added_at_the_end`

- `tests/domains/test_brain_ds_inbox_erp.py`
  - `test_pc_cards_three_then_more_counts_filter_and_link_card`
  - `test_detail_aside_approve_base_changed_then_executed`
  - `test_people_must_be_picked_before_approve`
  - `test_card_reject_chip_and_card_approve_read_the_detail_first`
  - `test_phone_cards_go_first_in_the_phone_list_and_only_phone_ok_can_approve`
  - `test_card_approve_with_a_customer_notice_opens_the_aside_instead`
  - `test_aside_approve_after_seeing_the_notice_posts_once`
  - `test_card_approve_without_a_hidden_notice_stays_one_click`
  - `test_only_same_origin_paths_become_links`
  - `test_actions_only_viewer_page_reads_only_the_erp_api`

- `tests/domains/test_brain_ds_inbox_erp_fix.py`
  - `test_decided_proposal_from_an_address_shows_who_when_and_no_buttons`
  - `test_open_proposal_buttons_share_one_row_and_the_rate_reads_two_weeks`
  - `test_unreadable_proposal_address_says_it_plainly_not_in_red`
  - `test_snoozed_ai_proposals_count_in_later_and_show_there`
  - `test_recheck_and_releases_views_fill_the_same_agent_counts`
  - `test_phone_counts_only_what_the_phone_can_approve_and_holds_the_rest_for_pc`

- `tests/domains/test_brain_ds_inbox_js.py`
  - `test_outside_is_right_box_starts_with_the_outside_text_and_keeps_the_rest_of_the_item`
  - `test_outside_draft_does_not_repeat_sentences_the_outside_text_already_has`
  - `test_strip_totals_add_up_like_the_board`
  - `test_bin_rows_peek_and_empty_line`
  - `test_side_nav_short_names_match_the_bins`
  - `test_address_and_query_keep_the_open_bin`
  - `test_phone_split_uses_the_review_judgement_and_summarises_the_pc_box`
  - `test_bulk_scope_follows_the_open_bin`
  - `test_when_text`
  - `test_overview_draws_bin_rows_nav_counts_strip_and_bulk`
  - `test_nothing_to_decide_draws_one_empty_line_and_no_table_or_button`
  - `test_name_table_rows_start_unchecked_and_one_confirm_guards_the_approval`
  - `test_phone_lists_one_field_cards_and_folds_the_rest_into_the_pc_box`
  - `test_phone_shows_three_cards_then_more`
  - `test_open_bin_is_kept_in_the_address_and_switched_from_the_nav`
  - `test_card_edit_reject_later_and_grade_b_confirm`
  - `test_edit_in_place_makes_one_approve_button_and_new_knowledge_shows_one_column`
  - `test_t8_contract_counts_aside_and_ready_event`

- `tests/domains/test_brain_ds_inbox_plain_js.py`
  - `test_scrub_removes_codes_and_keys`
  - `test_scrub_turns_maker_words_into_plain_words`
  - `test_gate_text_is_action_sentence`
  - `test_confirm_shows_changing_value`
  - `test_title_prefers_hangul_for_english_key`
  - `test_josa_skips_non_letter_tail_and_handles_digits`

- `tests/domains/test_brain_ds_onto.py`
  - `test_nav_model_draws_erp_parts_only_when_the_api_sends_them`
  - `test_score_change_and_left_questions_from_the_api`
  - `test_state_chips_and_lines_read_the_right_way`
  - `test_erp_detail_text_uses_the_api_columns_as_is`
  - `test_pick_in_the_address_and_nav_filter`
  - `test_fillable_rows_skip_covered_erp_only_and_cannot_fill`
  - `test_health_line_reads_plain`

- `tests/domains/test_brain_ds_onto_linking.py`
  - `test_split_rows_hide_zero_rows_and_keep_the_order`
  - `test_effect_rows_and_texts`
  - `test_wait_line_shows_only_under_thirty`
  - `test_render_draws_the_screen_words_of_the_mockup`
  - `test_render_hides_table_two_without_server_field_and_the_wait_line_after_thirty`
  - `test_pick_kind_linking_reads_and_writes_the_address`

- `tests/domains/test_brain_ds_plain_words.py`
  - `test_dictionary_turns_developer_words_into_owner_words`
  - `test_unlisted_company_name_has_no_meaning_dash_not_a_repeated_label`
  - `test_dictionary_covers_every_standard_and_tool_name`
  - `test_details_box_is_closed_by_default_and_keeps_original_words`

- `tests/domains/test_brain_ds_request.py`
  - `test_pure_helpers`

- `tests/domains/test_brain_ds_search.py`
  - `test_row_model_labels_tones_and_flags`
  - `test_name_flags_split_waiting_edits_and_conflicts`
  - `test_status_and_grade_tones_are_never_achromatic`
  - `test_start_type_numbers_positions_and_steps`
  - `test_usage_bars_tones_and_erp_chips`
  - `test_link_summary_key_fields_pager_and_page_query`

- `tests/domains/test_brain_ds_unlinked.py`
  - `test_ask_turn_script_marks_followed_chips`

- `tests/domains/test_brain_fix_inbox_js.py`
  - `test_nothing_to_decide_draws_no_empty_table_or_button`
  - `test_name_table_rows_start_unchecked_and_one_confirm_guards_the_approval`
  - `test_mark_table_uses_the_same_checked_rows_button`
  - `test_phone_folds_cards_it_cannot_decide_into_the_pc_box`
  - `test_open_bin_is_kept_in_the_address_and_reopened_from_it`
  - `test_edit_button_stays_and_toggles_between_open_and_close`

- `tests/domains/test_brain_fix_names_js.py`
  - `test_value_text_uses_choice_labels_for_single_list_and_joined_values`
  - `test_inbox_card_hides_machine_evidence_and_shows_choice_labels`

- `tests/domains/test_brain_fix_perm_releases.py`
  - `test_release_screen_uses_korean_names_and_says_what_rollback_undoes`

- `tests/domains/test_brain_group_ui_js.py`
  - `test_group_card_leads_the_table_and_yes_saves_whole_group`
  - `test_no_marks_wrong_rows_then_saves_without_them`
  - `test_unsure_posts_each_card_to_server_and_reloads_without_session_storage`
  - `test_no_mode_without_any_mark_does_not_save`
  - `test_failed_rows_are_told_after_save`
  - `test_phone_card_shows_question_yes_and_unsure_and_keeps_groups_on_pc`
  - `test_nameless_row_shows_both_front_texts_and_named_row_keeps_one`

- `tests/domains/test_brain_group_undo_js.py`
  - `test_after_a_group_approval_the_undo_line_posts_the_group_number`
  - `test_a_group_saved_with_only_rejections_offers_no_undo`

- `tests/domains/test_brain_inbox_boot_js.py`
  - `test_inbox_scripts_boot_without_errors_in_load_order`

- `tests/domains/test_brain_inbox_no_knowledge.py`
  - `test_no_knowledge_text_keeps_server_order_top_three`

- `tests/domains/test_brain_merge_js.py`
  - `test_merge_lines_draw_inside_the_card_and_skip_empty_parts`
  - `test_after_approving_a_merge_card_the_undo_line_offers_merge_undo`

- `tests/domains/test_brain_polish_e_ui.py`
  - `test_head_box_selects_usable_rows_follows_rows_and_approval_still_needs_the_confirm`
  - `test_mark_table_has_the_same_head_box_and_an_all_blocked_table_disables_it`
  - `test_confirm_line_drops_long_values_and_keeps_short_ones`
  - `test_phone_pc_only_line_says_knowledge_and_connection`
  - `test_inbox_intro_and_counts_use_one_word_and_failures_point_to_cards`
  - `test_table_approval_result_counts_with_the_same_word`
  - `test_delete_proposal_title_says_ai_and_staff_can_no_longer_use_it`
  - `test_type_map_head_counts_knowledge_types_like_the_table_and_chips`

- `tests/domains/test_brain_question_stale_js.py`
  - `test_changed_card_fills_only_the_current_text_and_says_so`
  - `test_unchanged_card_fills_exactly_as_before`

- `tests/domains/test_brain_recheck_links_js.py`
  - `test_link_rows_draw_lines_and_buttons_then_keep_posts_the_answer`
  - `test_a_stale_screen_says_it_will_reload`
  - `test_after_todays_share_one_line_says_come_back_tomorrow`

- `tests/domains/test_brain_reopen.py`
  - `test_reject_chip_offers_one_undo_line_and_the_button_reopens`
  - `test_question_answers_offer_undo_with_the_edit_they_made`

- `tests/domains/test_brain_rest_g_names.py`
  - `test_review_lines_use_shown_names_and_the_word_knowledge`

- `tests/domains/test_brain_rest_h_words.py`
  - `test_card_propose_failure_line_uses_field_names_and_polite_endings`
  - `test_every_server_problem_reads_as_people_words_on_the_card`
  - `test_failure_line_keeps_the_fixed_message_and_param_names_follow_the_action_list`

- `tests/domains/test_brain_review_js.py`
  - `test_diff_rows_summary_and_gates`
  - `test_phone_shows_only_one_field_apply_and_stale_proposals_cannot_be_applied`
  - `test_apply_body_echoes_the_confirm_value_and_sends_only_changed_edits`
  - `test_bulk_ids_warnings_links_and_lines`
  - `test_typed_fields_changed_after_and_registry_labels`
  - `test_edits_use_the_schema_datatype_and_editable_flag`
  - `test_unchanged_text_row_is_editable_but_not_a_diff_row`

- `tests/domains/test_brain_screens_js.py`
  - `test_type_colour_state_shapes_and_badges`
  - `test_table_params_pager_item_href_and_counts_text`
  - `test_map_elements_compress_whole_groups_and_merge_parallel_lines`
  - `test_js_and_python_compress_the_same_way`
  - `test_map_style_is_plain_data_with_the_page_font`

### 파일의 글자만 보는 시험

글자가 있는지 대신, 화면을 띄워 그 글자가 지키려던 일이 일어나는지 본다.

- `tests/domains/test_brain3d_assets.py`
  - `test_three_loads_only_through_import_when_the_tab_opens`

- `tests/domains/test_brain_ask_past_team.py`
  - `test_team_ask_link_opens_on_the_old_screen_for_people_with_the_new_screen_off`

- `tests/domains/test_brain_ds_ask.py`
  - `test_ask_scripts_hide_the_aside_without_erp_and_bind_once`

- `tests/domains/test_brain_ds_fit_narrow.py`
  - `test_onto_cards_css_hides_head_row_for_eyes_only_and_shows_labels`
  - `test_old_browsers_without_container_queries_get_the_narrow_phone_layout`

- `tests/domains/test_brain_ds_inbox.py`
  - `test_inbox_view_has_the_number_strip_the_knowledge_section_and_the_t8_places`

- `tests/domains/test_brain_ds_inbox_erp.py`
  - `test_phone_approve_button_leaves_its_height_to_the_44px_shell_rule`

- `tests/domains/test_brain_ds_onto.py`
  - `test_onto_scripts_bind_once_and_draw_bars_without_inline_style`
  - `test_fill_link_sits_under_the_question_only_when_the_page_allows_it`

- `tests/domains/test_brain_ds_plain_words.py`
  - `test_body_code_does_not_draw_developer_words`

- `tests/domains/test_brain_ds_scope.py`
  - `test_every_design_system_selector_is_scoped`

- `tests/domains/test_brain_ds_shell.py`
  - `test_urgent_red_popup_and_notice_popup_are_wired`
  - `test_search_box_hint_names_only_what_it_finds`
  - `test_phone_breakpoint_is_one_rule_for_css_and_scripts`
  - `test_tabbar_height_is_one_token`
  - `test_phone_header_subtitle_block_renders_inside_the_white_header`

- `tests/domains/test_brain_fix_inbox_js.py`
  - `test_phone_tab_row_wraps_instead_of_scrolling_sideways`

- `tests/domains/test_brain_fix_perm_releases.py`
  - `test_rollback_note_matches_what_the_rollback_service_does`

- `tests/domains/test_brain_inbox_bins.py`
  - `test_answer_codes_are_known_reject_codes_and_hidden_from_plain_reject_chips`

- `tests/domains/test_brain_owner_edit_direct.py`
  - `test_submit_button_says_save_only_for_text_edits`

- `tests/domains/test_brain_screens_assets.py`
  - `test_vendor_files_load_only_through_import_in_the_map_tab`
  - `test_one_colour_per_type_in_css_matches_the_display_table`

### 태그를 글자로만 넣는지 보는 시험

지키려던 것은 지식 글에 든 태그가 화면에서 실행되지 않는 것이다. 새 화면에는 태그가 든 글을 넣고 글자 그대로 보이는지 확인하는
시험을 둔다. 함께 있던 줄 수 · 인라인 스타일 확인은 옮기지 않는다. 새 구역은 `tools/qa/clean_area.py` 가 본다.

- `tests/domains/test_ai_staff_eval_grow_api.py`
  - `test_the_grow_script_follows_the_screen_rules`

- `tests/domains/test_ai_staff_eval_marks.py`
  - `test_the_grading_script_follows_the_screen_rules`

- `tests/domains/test_brain_card_polish_js.py`
  - `test_textcontent_only_no_inline_style`

- `tests/domains/test_brain_ds_onto_linking.py`
  - `test_source_reads_only_through_the_dom_helper_and_the_screen_words_are_plain`

- `tests/domains/test_brain_group_undo_js.py`
  - `test_the_undo_files_write_text_only_and_stay_small`

- `tests/domains/test_brain_merge_js.py`
  - `test_the_merge_script_writes_text_only_and_stays_small`

- `tests/domains/test_brain_recheck_links_js.py`
  - `test_the_recheck_script_writes_text_only_and_stays_small`

- `tests/domains/test_brain_screens_assets.py`
  - `test_scripts_follow_the_frontend_rules`

## 옛 코드와 함께 지울 것

옛 파일의 꼴만 본다. 새 구역의 파일은 `tools/qa/clean_area.py` 와 화면 빌드가 보므로 옮기지 않는다.

- `tests/domains/test_ai_staff_evals_api.py`
  - `test_new_files_have_no_inline_style_and_stay_small` — 인라인 스타일 0 · 줄 수

- `tests/domains/test_brain3d_assets.py`
  - `test_render_files_are_classic_scripts_without_inline_style` — 인라인 스타일 0

- `tests/domains/test_brain_card_polish_js.py`
  - `test_new_files_under_300_lines` — 줄 수

- `tests/domains/test_brain_ds_agents.py`
  - `test_new_files_have_no_inline_style_and_stay_small` — 인라인 스타일 0 · 줄 수

- `tests/domains/test_brain_ds_request.py`
  - `test_scripts_parse_and_stay_small` — 문법 · 줄 수

- `tests/domains/test_brain_ds_scope.py`
  - `test_the_four_spec_fixes_and_the_source_line` — 옛 CSS 파일의 머리글과 고친 자리
  - `test_shell_layout_selectors_are_prefixed` — 옛 CSS 이름 머리
  - `test_only_new_brain_templates_load_the_design_system` — 옛 템플릿이 부르는 CSS

- `tests/domains/test_brain_screens_assets.py`
  - `test_templates_have_no_inline_style_or_script_and_pin_assets` — 인라인 스타일 0 · 화면 파일 번호

- `tests/domains/test_brain_screens_js.py`
  - `test_node_check_passes_for_every_brain_script` — 문법

## 이 구역 것이 아니라서 뺀 시험

옛 brain 파일 이름이 나오지만 저장소 전체나 다른 구역을 보는 시험이다. 옛 화면 파일을 지울 때 그 안의 목록에서 이름만 뺀다.

- `tests/contracts/assets/test_hand_pins.py` · `tests/harness/test_broken_refs.py` — 저장소 전체의 화면 파일
- `tests/contracts/test_propose_create_callers.py` · `tests/domains/test_audit_coverage_inventory.py` — 저장소 전체의 파이썬 파일
- `tests/domains/test_graft_cells.py` · `tests/domains/test_graft_cells_fix3.py` — 주문 화면의 칸
- `tests/domains/test_cs_admin_panel_api.py` — 상담 관리 화면
