# 망가뜨려 보기 결과

- 커밋 `a5c26fe9649e868ba06697de2b462c6587720be6`
- 망가뜨리지 않은 상태: 시험 1214개, 빨간 것 0개, 80.8초
- 망가뜨린 것 45건, 잡은 것 45건, 아무도 못 잡은 것 0건
- 건마다 바탕 시험 파일 32개와 그 건을 지키는 시험 파일, 더 찾아본 시험 파일을 함께 돌렸다.
- 시험 파일 이름은 앞의 `test_production_` 을 떼고 적었다. 이름 뒤 숫자는 빨개진 시험 수다.

## 지금 아무도 못 잡는 것

없음

## 시험 하나만 잡는 것(이 시험을 지우거나 합칠 때 특히 조심)

- **6b** [제작 완료]로 보류까지 푸는 요청에서 반장 검사를 뺀다 — `tests/domains/test_production_complete_release_hold_lead_only_1129.py::test_검수_직원이_실은_보류_풀기는_거절되고_아무것도_안_바뀐다`
- **6g** 작업 시트의 [제작 완료] 단추에서 '보류를 못 푸는 사람' 표시를 뺀다 — `tests/domains/test_production_hold_lead_only_1129.py::test_검수_직원은_보류_물음_창_없이_안내_글만_Node`
- **6h** 날짜별 완료 취소에서 반장 검사를 뺀다 — `tests/domains/test_production_date_done_api.py::test_undo_lead_only`
- **7c** 공장 완료에서 검수까지 끝났는지 보는 조건을 뺀다 — `tests/domains/test_production_factory_done.py::test_gates`
- **8b** 도면 고치는 중에도 공장 완료가 되게 한다 — `tests/domains/test_production_revising_blocks_complete.py::test_factory_done_is_refused_like_hold_including_the_last_factory`
- **9c** 마지막 날 완료를 같은 키로 다시 보낼 때 지금 단계를 넘긴다 — `tests/domains/test_production_date_done_replay.py::test_last_day_same_key_replays_200`
- **11a** 펜 기록을 저장할 때 잠근 뒤 버전을 다시 보는 줄을 뺀다 — `tests/domains/test_production_drawing_notes_save_race.py::test_save_that_loses_during_compose_is_note_changed_and_drops_the_picture`
- **11c** 펜 그림을 합치기 전에 버전을 먼저 보는 줄을 뺀다 — `tests/domains/test_production_drawing_notes_save_race.py::test_stale_version_is_refused_before_any_heavy_work`
- **11d** 펜 기록을 지울 때 버전을 보는 줄을 뺀다 — `tests/domains/test_production_drawing_notes_api.py::test_delete_removes_row_and_picture`
- **13c** 크게 보기의 '도면 수정 요청' 단추를 '도면 수정 요망'으로 바꾼다 — `tests/domains/test_production_pen_record_screen.py::test_켬_기록_있는_카드는_속성_넷과_딱지_바뀌기_전은_data_note_old`
- **15d** 펜 기록의 감사 기록을 남기지 않는다 — `tests/domains/test_production_drawing_notes_api.py::test_events_and_audit_carry_no_note_body`
- **15f** 공정 칸을 누른 사건 줄을 쓰지 않는다 — `tests/domains/test_production_steps_api.py::test_order_event_recorded`
- **15g** 보류 걸기 · 풀기의 감사 기록만 남기지 않는다 — `tests/domains/test_audit_action_coverage.py::test_production_hold_and_release_are_distinct_actions`
- **15h** 제작 시작의 감사 기록만 남기지 않는다 — `tests/domains/test_audit_action_coverage.py::test_production_start_and_complete_are_recorded`
- **15i** 공정 칸을 누른 감사 기록만 남기지 않는다 — `tests/domains/test_production_step_expand.py::test_control_mixed_order_without_block_turns_on_with_one_first_factory_lead`

## 건마다

| 번호 | 망가뜨린 것 | 자리 | 지키는 시험이 잡았나 | 바탕 시험 파일에서 잡은 것 | 더 찾아본 파일에서 잡은 것 |
|---|---|---|---|---|---|
| 1 | 공정 차례에서 재단과 엣지를 바꾼다 | `foms/services/production/part_constants.py:37` | 잡음: part_marks_model 3<br>안 잡은 파일: edge_view_only_1210 · steps_api · sheet_page · home_step_panel | 11개: multi_parts 10 · part_start_label_1127 1 |  |
| 2 | 엣지를 '보기만 하는 공정'에서 뺀다 | `foms/services/production/part_constants.py:47` | 잡음: edge_view_only_1210 3 | 14개: multi_parts 6 · part_marks_sync 2 · lead_direct_done_1127 1 · multi_holder_board 1 · part_board 1 · part_start_label_1127 1 · part_steps_sync 1 · pc_sheet 1 |  |
| 3 | '기본' 처리를 할 수 있는 공정에 검수를 더한다 | `foms/services/production/part_constants.py:69` | **못 잡음** | 없음 | assemble_none_1128 2 · part_marks_api 2 · seams_1128 1 |
| 4 | 엣지 쓰기를 거절하는 줄을 뺀다 | `foms/api/production/part_marks.py:138` | 잡음: edge_view_only_1210 1 | 4개: multi_parts 3 · part_steps_sync 1 |  |
| 5 | 누구나 생산 일을 쓸 수 있게 한다 | `foms/services/production/write_access.py:52` | 잡음: write_access 48 | 22개: pc_viewer 10 · multi_parts 9 · home_step_panel 2 · crit_a_fixes 1 |  |
| 6a | 보류 걸기 · 풀기에서 반장 검사를 뺀다 | `foms/api/production/orders.py:1418` | 잡음: lead_gate_1129 6<br>안 잡은 파일: hold_lead_only_1129 | 없음 |  |
| 6b | [제작 완료]로 보류까지 푸는 요청에서 반장 검사를 뺀다 | `foms/services/production/complete_order.py:292` | 잡음: complete_release_hold_lead_only_1129 1<br>안 잡은 파일: hold_lead_only_1129 · lead_gate_1129 | 없음 |  |
| 6c | 공장 완료 취소에서 반장 검사를 뺀다 | `foms/services/production/factory_complete.py:115` | 잡음: factory_undo_lead_only_1128 6 | 없음 |  |
| 6d | 제작 완료 취소에서 반장 검사를 뺀다 | `foms/api/production/orders.py:996` | 잡음: revert_lead_only_1128 6<br>안 잡은 파일: lead_gate_1129 | 없음 |  |
| 6e | 수정 제작에서 반장 검사를 뺀다 | `foms/api/production/orders.py:716` | 잡음: revert_lead_only_1128 5<br>안 잡은 파일: lead_gate_1129 | 없음 |  |
| 6f | 제작 시작 취소에서 반장 검사를 뺀다 | `foms/api/production/orders.py:898` | 잡음: lead_gate_1129 6 | 없음 |  |
| 6g | 작업 시트의 [제작 완료] 단추에서 '보류를 못 푸는 사람' 표시를 뺀다 | `templates/production/sheet.html:251` | 잡음: hold_lead_only_1129 1 | 없음 |  |
| 6h | 날짜별 완료 취소에서 반장 검사를 뺀다 | `foms/services/production/date_complete.py:140` | 잡음: date_done_api 1 | 없음 |  |
| 7a | [제작 완료]에서 검수까지 끝났는지 보는 조건을 뺀다 | `foms/services/production/complete_order.py:304` | 잡음: complete_requires_inspect 7 | 없음 |  |
| 7b | 다른 화면에서 시공으로 넘길 때 보는 검수 조건을 뺀다 | `foms/services/production/complete_move.py:43` | 잡음: complete_requires_inspect 3 | 없음 |  |
| 7c | 공장 완료에서 검수까지 끝났는지 보는 조건을 뺀다 | `foms/services/production/factory_complete.py:229` | 잡음: factory_done 1<br>안 잡은 파일: complete_requires_inspect | 없음 |  |
| 8a | 도면 고치는 중에도 [제작 완료]가 되게 한다 | `foms/services/production/complete_order.py:297` | 잡음: revising_blocks_complete 4 | 1개: drawing_request_api 1 |  |
| 8b | 도면 고치는 중에도 공장 완료가 되게 한다 | `foms/services/production/factory_complete.py:225` | 잡음: revising_blocks_complete 1 | 없음 |  |
| 8c | 도면 고치는 중에도 공정 칸을 켤 수 있게 한다 | `foms/services/production/part_mark_gates.py:293` | 잡음: revising_blocks_steps 4 | 없음 |  |
| 8d | 도면 고치는 중에도 도면 카드를 누를 수 있게 한다 | `foms/services/production/part_mark_gates.py:150` | 잡음: revising_blocks_steps 2 | 없음 |  |
| 9a | [제작 완료]를 같은 키로 다시 보낼 때 지금 단계를 넘긴다 | `foms/services/production/complete_order.py:259` | 잡음: same_key_replay_1129 2 | 없음 |  |
| 9b | [완료 취소]를 같은 키로 다시 보낼 때 지금 단계를 넘긴다 | `foms/api/production/orders.py:1054` | 잡음: same_key_replay_1129 2 | 없음 |  |
| 9c | 마지막 날 완료를 같은 키로 다시 보낼 때 지금 단계를 넘긴다 | `foms/services/production/date_complete.py:229` | 잡음: date_done_replay 1 | 없음 |  |
| 10a | 첫 화면을 그릴 때 주문마다 한 번씩 더 조회한다 | `foms/web/production/home.py:360` | 잡음: home_query_count 7 | 3개: crit_a_fixes 1 · multi_parts 1 · my_steps_confirm 1 |  |
| 10b | 첫 화면 줄을 만드는 함수에서 주문마다 한 번씩 더 조회한다 | `foms/services/production_home_read_model.py:409` | 잡음: home_query_count 7 | 3개: crit_a_fixes 1 · multi_parts 1 · my_steps_confirm 1 |  |
| 11a | 펜 기록을 저장할 때 잠근 뒤 버전을 다시 보는 줄을 뺀다 | `foms/services/production/drawing_note_write.py:387` | 잡음: drawing_notes_save_race 1<br>안 잡은 파일: drawing_notes_api | 없음 |  |
| 11b | 펜 기록의 버전 확인을 통째로 끈다 | `foms/services/production/drawing_note_write.py:322` | 잡음: drawing_notes_save_race 2 · drawing_notes_api 1 | 없음 |  |
| 11c | 펜 그림을 합치기 전에 버전을 먼저 보는 줄을 뺀다 | `foms/services/production/drawing_note_write.py:372` | 잡음: drawing_notes_save_race 1<br>안 잡은 파일: drawing_notes_api | 없음 |  |
| 11d | 펜 기록을 지울 때 버전을 보는 줄을 뺀다 | `foms/services/production/drawing_note_write.py:425` | 잡음: drawing_notes_api 1<br>안 잡은 파일: drawing_notes_save_race | 없음 |  |
| 12 | '조립 없음'을 '조립 안 함'으로 바꾼다 | `foms/services/production/part_constants.py:75` | 잡음: assemble_none_1128 6 · assemble_none_screen_1128 3 · parts_screen 1<br>안 잡은 파일: part_marks_model · wording_1126 | 4개: lead_direct_done_1127 2 · part_start_label_1127 1 · parts_screen 1 |  |
| 13a | 도면 카드의 '재단 완료' 단추를 '재단 완성'으로 바꾼다 | `templates/production/partials/home_parts.html:143` | 정해 둔 시험이 없음 | 3개: multi_holder_board 2 · selfclaim_screens 1 |  |
| 13b | 도면 카드의 '재단 시작' 단추(혼자 있는 것)를 '재단 시각'으로 바꾼다 | `templates/production/partials/home_parts.html:138` | 정해 둔 시험이 없음 | 2개: part_start_label_1127 2 |  |
| 13c | 크게 보기의 '도면 수정 요청' 단추를 '도면 수정 요망'으로 바꾼다 | `templates/production/partials/home_parts_overlays.html:161` | 정해 둔 시험이 없음 | 1개: pen_record_screen 1 |  |
| 14a | 날짜 띠를 내일이 아니라 오늘부터 시작한다 | `foms/services/production_home_days.py:386` | 잡음: home_ship_dates 1<br>안 잡은 파일: home_day_pick · home_ship_dates_r3 · regional_day_1129 · ship_day_rules_1129 | 5개: home_fixes 2 · home_tabs 2 · home_ship_dates 1 |  |
| 14b | 처음 여는 날을 고를 때 오늘이 든 '지난 7일'부터 본다 | `foms/services/production_home_days.py:405` | 잡음: home_ship_dates 1 · regional_day_1129 1<br>안 잡은 파일: home_day_pick · home_ship_dates_r3 · ship_day_rules_1129 | 4개: home_tabs 2 · home_fixes 1 · home_ship_dates 1 |  |
| 15a | 생산 주문 일(시작 · 완료 · 보류 따위)의 감사 기록을 남기지 않는다 | `foms/api/production/orders.py:405` | 잡음: factory_done_fixes 2<br>안 잡은 파일: lead_admin · hold_api | 없음 | complete_release_hold_lead_only_1129 4 · test_audit_action_coverage 2 · defect_board_base 2 · step_expand 1 |
| 15b | 도면 카드를 누른 감사 기록을 남기지 않는다 | `foms/services/production/part_mark_write.py:239` | 잡음: part_marks_api 4 | 7개: lead_direct_done_1127 5 · multi_parts 2 |  |
| 15c | 도면 카드를 누른 사건 줄을 쓰지 않는다 | `foms/services/production/part_mark_write.py:199` | 잡음: part_marks_api 5 | 2개: lead_direct_done_1127 1 · multi_holder_screens 1 |  |
| 15d | 펜 기록의 감사 기록을 남기지 않는다 | `foms/services/production/drawing_note_write.py:345` | 잡음: drawing_notes_api 1 | 없음 |  |
| 15e | 공장 완료 · 완료 취소의 사건 줄을 쓰지 않는다 | `foms/services/production/factory_complete.py:149` | 잡음: factory_undo_lead_only_1128 4 · factory_done 2<br>안 잡은 파일: factory_done_fixes | 없음 |  |
| 15f | 공정 칸을 누른 사건 줄을 쓰지 않는다 | `foms/api/production/orders.py:1197` | 잡음: steps_api 1<br>안 잡은 파일: steps_view_only_1127 | 없음 |  |
| 15g | 보류 걸기 · 풀기의 감사 기록만 남기지 않는다 | `foms/api/production/orders.py:1479` | 잡음: test_audit_action_coverage 1 | 없음 | 없음 |
| 15h | 제작 시작의 감사 기록만 남기지 않는다 | `foms/api/production/orders.py:420` | 잡음: test_audit_action_coverage 1 | 없음 | 없음 |
| 15i | 공정 칸을 누른 감사 기록만 남기지 않는다 | `foms/api/production/orders.py:1226` | 잡음: step_expand 1<br>안 잡은 파일: steps_api | 없음 | 없음 |
| 15j | 제작 완료의 감사 기록만 남기지 않는다 | `foms/services/production/complete_order.py:129` | 잡음: complete_release_hold_lead_only_1129 4 · factory_done_fixes 1 | 없음 | test_audit_action_coverage 1 |
