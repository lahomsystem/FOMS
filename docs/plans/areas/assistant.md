# 기능 목록: 상담 AI · AI 직원

`tools/qa/feature_list.py` 가 뽑는다. 손으로는 '새 위치'와 '확인' 칸만 채운다.

## 주소 (40)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| GET /admin/cs-agent | foms/web/admin/cs_agent.py:24 | 저장 · 표 cs_agent_turns, notification_push_subscriptions, notifications, security_logs, side_effect_worker_heartbeats, system_setting_receipts, system_settings, users |  |  |
| GET /api/drawing-agent/digest | foms/api/drawing_agent.py:55 | 표 drawing_part_memory, orders, system_settings |  |  |
| POST /api/drawing-agent/notes/<note_id>/answer | foms/api/drawing_agent.py:86 | 저장 · 표 drawing_part_memory, system_settings |  |  |
| GET /api/admin/cs-agent/state | foms/api/admin/cs_agent.py:79 | 표 cs_agent_turns, notification_push_subscriptions, notifications, side_effect_worker_heartbeats, system_setting_receipts, system_settings, users |  |  |
| POST /api/admin/cs-agent/switch/loop | foms/api/admin/cs_agent.py:88 | 저장 · 표 cs_agent_turns, notification_push_subscriptions, notifications, security_logs, side_effect_worker_heartbeats, system_setting_receipts, system_settings, users |  |  |
| POST /api/admin/cs-agent/switch/draft | foms/api/admin/cs_agent.py:107 | 저장 · 표 cs_agent_turns, notification_push_subscriptions, notifications, security_logs, side_effect_worker_heartbeats, system_setting_receipts, system_settings, users |  |  |
| POST /api/admin/cs-agent/settings | foms/api/admin/cs_agent.py:126 | 저장 · 표 cs_agent_turns, notification_push_subscriptions, notifications, security_logs, side_effect_worker_heartbeats, system_setting_receipts, system_settings, users |  |  |
| POST /api/admin/cs-agent/calculator-check | foms/api/admin/cs_agent.py:161 | 저장 · 표 cs_agent_turns, notification_push_subscriptions, notifications, security_logs, side_effect_worker_heartbeats, system_setting_receipts, system_settings, users |  |  |
| GET /api/admin/cs-agent/missing-products | foms/api/admin/cs_agent.py:186 | 표 cs_agent_turns |  |  |
| GET /api/cs-agent/pc-switch | foms/api/cs_agent_pc.py:114 |  |  |  |
| GET /cs-agent/turns/<int:turn_id>/send | foms/web/cs_agent_send.py:48 | 바깥 cs_agent/channel_read.py, storage.py · 표 system_settings |  |  |
| GET /cs-agent/turns/<int:turn_id>/edit | foms/web/cs_agent_send.py:55 | 바깥 cs_agent/channel_read.py, storage.py · 표 system_settings |  |  |
| GET /cs-agent/turns/<int:turn_id>/photos/<int:seq> | foms/web/cs_agent_send.py:62 | 바깥 storage.py |  |  |
| POST /api/cs-agent/turns/<int:turn_id>/send | foms/api/cs_agent_send.py:85 | 바깥 channel_client.py, channel_send.py, cs_agent/channel_read.py, storage.py · 저장 · 표 order_schedule_dates, orders, security_logs, system_settings |  |  |
| POST /api/cs-agent/turns/<int:turn_id>/discard | foms/api/cs_agent_send.py:98 | 저장 · 표 security_logs, system_settings |  |  |
| POST /api/cs-agent/turns/<int:turn_id>/rewrite | foms/api/cs_agent_send.py:109 | 저장 · 표 security_logs, system_settings |  |  |
| POST /api/cs-agent/turns/<int:turn_id>/reconcile | foms/api/cs_agent_send.py:121 | 바깥 cs_agent/channel_read.py · 저장 · 표 system_settings |  |  |
| GET /api/cs-agent/turns/<int:turn_id>/status | foms/api/cs_agent_send.py:132 |  |  |  |
| GET /channel/wam/cs-draft/ | foms/web/cs_draft_wam.py:55 | 표 system_settings |  |  |
| GET /channel/wam/cs-draft | foms/web/cs_draft_wam.py:55 | 표 system_settings |  |  |
| GET /channel/wam/cs-draft/app.css | foms/web/cs_draft_wam.py:71 |  |  |  |
| GET /channel/wam/cs-draft/app-graft.js | foms/web/cs_draft_wam.py:71 |  |  |  |
| GET /channel/wam/cs-draft/app-handoff.js | foms/web/cs_draft_wam.py:71 |  |  |  |
| GET /channel/wam/cs-draft/app.js | foms/web/cs_draft_wam.py:71 |  |  |  |
| POST /api/cs-agent/turns/<int:turn_id>/edit-detail | foms/api/cs_agent_edit_detail.py:76 | 바깥 storage.py · 저장 · 표 security_logs, system_settings |  |  |
| POST /api/cs-agent/turns/<int:turn_id>/edit-photos | foms/api/cs_agent_edit_detail.py:87 | 바깥 storage.py · 저장 · 표 security_logs, system_settings |  |  |
| DELETE /api/cs-agent/turns/<int:turn_id>/edit-photos/<int:seq> | foms/api/cs_agent_edit_detail.py:102 | 바깥 storage.py · 저장 · 표 security_logs |  |  |
| GET /api/admin/cs-agent/fix-proposals | foms/api/cs_agent_fix_proposals.py:59 | 표 system_settings |  |  |
| POST /api/admin/cs-agent/fix-proposals/<proposal_id>/decide | foms/api/cs_agent_fix_proposals.py:71 | 바깥 cs_agent/brain.py · 저장 · 표 notification_events, notification_user_states, notifications, order_freelancer_links, security_logs, system_setting_receipts, system_settings, users |  |  |
| GET /api/ai-staff | foms/api/ai_staff.py:85 | 표 system_settings |  |  |
| GET /api/ai-staff/<string:key> | foms/api/ai_staff.py:99 | 표 cs_agent_turns, system_settings, users |  |  |
| GET /api/ai-staff/<string:key>/instructions | foms/api/ai_staff.py:118 | 표 system_settings |  |  |
| POST /api/ai-staff/levels | foms/api/ai_staff.py:132 | 저장 · 표 security_logs, system_settings |  |  |
| POST /api/ai-staff/evals/run | foms/api/ai_staff.py:174 | 대기열 run · 저장 · 표 security_logs, system_settings |  |  |
| POST /api/ai-staff/evals/settings | foms/api/ai_staff.py:208 | 저장 · 표 security_logs, system_settings |  |  |
| POST /api/ai-staff/evals/fix-set | foms/api/ai_staff.py:229 | 저장 · 표 cs_agent_turns, security_logs, system_settings |  |  |
| GET /api/ai-staff/evals/marks | foms/api/ai_staff.py:250 | 표 cs_agent_turns |  |  |
| POST /api/ai-staff/evals/marks | foms/api/ai_staff.py:266 | 저장 · 표 security_logs |  |  |
| GET /api/ai-staff/evals/grow | foms/api/ai_staff.py:287 | 표 cs_agent_turns, system_settings |  |  |
| POST /api/ai-staff/evals/grow | foms/api/ai_staff.py:303 | 저장 · 표 security_logs, system_settings |  |  |

## 뒤에서 도는 일 (15)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| release_interrupted_evals.main | tools/ops/release_interrupted_evals.py:69 | 닿는 파일 foms/services/ai_staff/evals.py, foms/services/ai_staff/evals_restart.py, foms/services/ai_staff/evals_resume.py |  |  |
| run_domain_side_effect_outbox.main | tools/ops/run_domain_side_effect_outbox.py:360 | 닿는 파일 foms/services/notifications/cs_draft_link.py |  |  |
| drawing_agent_note.main | tools/cron/drawing_agent_note.py:74 | 닿는 파일 foms/services/drawing_agent_account.py, foms/services/drawing_agent_notes.py |  |  |
| purge_cs_edit_photos.main | tools/cron/purge_cs_edit_photos.py:74 | 닿는 파일 foms/services/cs_agent/photo_purge.py |  |  |
| brain_chat_gaps.main | tools/cron/brain_chat_gaps.py:56 | 닿는 파일 foms/services/cs_agent/image_pdf.py, foms/services/cs_agent/latest_models.py, foms/services/cs_agent/report.py, foms/services/cs_agent/settings.py, foms/services/cs_agent/settings_field.py |  |  |
| brain_embed.main | tools/cron/brain_embed.py:54 | 닿는 파일 foms/services/cs_agent/masking.py, foms/services/cs_agent/masking_contacts.py, foms/services/cs_agent/settings.py, foms/services/cs_agent/settings_field.py |  |  |
| erp_actions_expire.main | tools/cron/erp_actions_expire.py:71 | 닿는 파일 foms/services/ai_staff/registry.py |  |  |
| ai_staff_sweep.main | tools/cron/ai_staff_sweep.py:78 | 닿는 파일 foms/services/ai_staff/registry.py, foms/services/ai_staff/runs.py, foms/services/ai_staff/sweeps.py, foms/services/cs_agent/masking.py, foms/services/cs_agent/masking_contacts.py |  |  |
| tasks.send_push_for_notification_task | foms/services/jobs/tasks.py:247 | 닿는 파일 foms/services/notifications/cs_draft_link.py |  |  |
| tasks.run_brain_change_request_task | foms/services/jobs/tasks.py:696 | 닿는 파일 foms/services/ai_staff/levels.py, foms/services/ai_staff/registry.py, foms/services/cs_agent/checks_rules.py, foms/services/cs_agent/image_pdf.py, foms/services/cs_agent/knowledge_doc.py, foms/services/cs_agent/latest_models.py, foms/services/cs_agent/masking.py, foms/services/cs_agent/masking_contacts.py, foms/services/cs_agent/report.py, foms/services/cs_agent/settings.py, foms/services/cs_agent/settings_field.py |  |  |
| push_sender.send_push_for_notification | foms/services/notifications/push_sender.py:770 | 닿는 파일 foms/services/notifications/cs_draft_link.py |  |  |
| evals_run.judge_past | foms/services/ai_staff/evals_run.py:135 | 닿는 파일 foms/services/ai_staff/evals.py, foms/services/ai_staff/evals_run.py, foms/services/cs_agent/case_memory.py, foms/services/cs_agent/checks.py, foms/services/cs_agent/checks_dates.py, foms/services/cs_agent/checks_read.py, foms/services/cs_agent/checks_rules.py, foms/services/cs_agent/checks_same.py, foms/services/cs_agent/knowledge_doc.py, foms/services/cs_agent/masking.py, foms/services/cs_agent/masking_contacts.py |  |  |
| evals_run.judge_risk | foms/services/ai_staff/evals_run.py:157 | 닿는 파일 foms/services/ai_staff/evals.py, foms/services/ai_staff/evals_run.py, foms/services/cs_agent/checks.py, foms/services/cs_agent/checks_dates.py, foms/services/cs_agent/checks_read.py, foms/services/cs_agent/checks_rules.py, foms/services/cs_agent/checks_same.py, foms/services/cs_agent/knowledge_doc.py |  |  |
| evals_run.run_eval | foms/services/ai_staff/evals_run.py:459 | 닿는 파일 foms/services/ai_staff/evals.py, foms/services/ai_staff/evals_added.py, foms/services/ai_staff/evals_context.py, foms/services/ai_staff/evals_handoff.py, foms/services/ai_staff/evals_marks.py, foms/services/ai_staff/evals_meaning.py, foms/services/ai_staff/evals_quote.py, foms/services/ai_staff/evals_repeat.py, foms/services/ai_staff/evals_resume.py, foms/services/ai_staff/evals_run.py, foms/services/ai_staff/evals_settings.py, foms/services/cs_agent/case_material.py, foms/services/cs_agent/case_meaning.py, foms/services/cs_agent/case_memory.py, foms/services/cs_agent/channel_read.py, foms/services/cs_agent/checks.py, foms/services/cs_agent/checks_dates.py, foms/services/cs_agent/checks_read.py, foms/services/cs_agent/checks_rules.py, foms/services/cs_agent/checks_same.py, foms/services/cs_agent/drafting_read.py, foms/services/cs_agent/drafting_summary.py, foms/services/cs_agent/edit_detail_settings.py, foms/services/cs_agent/full_conversation.py, foms/services/cs_agent/handoff_rule_text.py, foms/services/cs_agent/image_files.py, foms/services/cs_agent/image_notes.py, foms/services/cs_agent/image_pdf.py, foms/services/cs_agent/image_read.py, foms/services/cs_agent/image_rules.py, foms/services/cs_agent/image_settings.py, foms/services/cs_agent/image_step.py, foms/services/cs_agent/image_summaries.py, foms/services/cs_agent/knowledge.py, foms/services/cs_agent/knowledge_doc.py, foms/services/cs_agent/latest_models.py, foms/services/cs_agent/masking.py, foms/services/cs_agent/masking_contacts.py, foms/services/cs_agent/onto_block.py, foms/services/cs_agent/onto_common.py, foms/services/cs_agent/onto_find.py, foms/services/cs_agent/onto_follow.py, foms/services/cs_agent/onto_meaning.py, foms/services/cs_agent/onto_settings.py, foms/services/cs_agent/onto_wide.py, foms/services/cs_agent/photo_rule_node.py, foms/services/cs_agent/photo_step.py, foms/services/cs_agent/photo_walls.py, foms/services/cs_agent/quote_calc.py, foms/services/cs_agent/quote_check.py, foms/services/cs_agent/quote_record.py, foms/services/cs_agent/quote_rules.py, foms/services/cs_agent/quote_step.py, foms/services/cs_agent/read_budget.py, foms/services/cs_agent/report.py, foms/services/cs_agent/rule_settings.py, foms/services/cs_agent/settings.py, foms/services/cs_agent/settings_field.py, foms/services/cs_agent/state.py, foms/services/cs_agent/store_products.py |  |  |
| evals_run.run_eval_job | foms/services/ai_staff/evals_run.py:489 | 닿는 파일 foms/services/ai_staff/evals.py, foms/services/ai_staff/evals_added.py, foms/services/ai_staff/evals_context.py, foms/services/ai_staff/evals_handoff.py, foms/services/ai_staff/evals_marks.py, foms/services/ai_staff/evals_meaning.py, foms/services/ai_staff/evals_quote.py, foms/services/ai_staff/evals_repeat.py, foms/services/ai_staff/evals_resume.py, foms/services/ai_staff/evals_run.py, foms/services/ai_staff/evals_settings.py, foms/services/cs_agent/case_material.py, foms/services/cs_agent/case_meaning.py, foms/services/cs_agent/case_memory.py, foms/services/cs_agent/channel_read.py, foms/services/cs_agent/checks.py, foms/services/cs_agent/checks_dates.py, foms/services/cs_agent/checks_read.py, foms/services/cs_agent/checks_rules.py, foms/services/cs_agent/checks_same.py, foms/services/cs_agent/drafting_read.py, foms/services/cs_agent/drafting_summary.py, foms/services/cs_agent/edit_detail_settings.py, foms/services/cs_agent/full_conversation.py, foms/services/cs_agent/handoff_rule_text.py, foms/services/cs_agent/image_files.py, foms/services/cs_agent/image_notes.py, foms/services/cs_agent/image_pdf.py, foms/services/cs_agent/image_read.py, foms/services/cs_agent/image_rules.py, foms/services/cs_agent/image_settings.py, foms/services/cs_agent/image_step.py, foms/services/cs_agent/image_summaries.py, foms/services/cs_agent/knowledge.py, foms/services/cs_agent/knowledge_doc.py, foms/services/cs_agent/latest_models.py, foms/services/cs_agent/masking.py, foms/services/cs_agent/masking_contacts.py, foms/services/cs_agent/onto_block.py, foms/services/cs_agent/onto_common.py, foms/services/cs_agent/onto_find.py, foms/services/cs_agent/onto_follow.py, foms/services/cs_agent/onto_meaning.py, foms/services/cs_agent/onto_settings.py, foms/services/cs_agent/onto_wide.py, foms/services/cs_agent/photo_rule_node.py, foms/services/cs_agent/photo_step.py, foms/services/cs_agent/photo_walls.py, foms/services/cs_agent/quote_calc.py, foms/services/cs_agent/quote_check.py, foms/services/cs_agent/quote_record.py, foms/services/cs_agent/quote_rules.py, foms/services/cs_agent/quote_step.py, foms/services/cs_agent/read_budget.py, foms/services/cs_agent/report.py, foms/services/cs_agent/rule_settings.py, foms/services/cs_agent/settings.py, foms/services/cs_agent/settings_field.py, foms/services/cs_agent/state.py, foms/services/cs_agent/store_products.py |  |  |

## 빌려 쓰는 곳 (186)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/api/admin/__init__.py → cs_agent.cs_agent_admin_api_bp | foms/api/admin/__init__.py | 관리자 · 기록 |  |  |
| foms/api/brain.py → evals_cq.cq_exam | foms/api/brain.py | 회사 지식 |  |  |
| foms/api/brain_chat.py → latest_models.model_choices | foms/api/brain_chat.py | 회사 지식 |  |  |
| foms/api/channel/channel_functions.py → cs_agent.wam_functions | foms/api/channel/channel_functions.py | 채널톡 |  |  |
| foms/platform/blueprints.py → ai_staff.ai_staff_api_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → cs_agent_edit_detail.cs_agent_edit_api_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → cs_agent_fix_proposals.cs_agent_fix_api_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → cs_agent_pc.cs_agent_pc_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → cs_agent_send.cs_agent_send_api_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → drawing_agent.drawing_agent_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → cs_agent_send.cs_agent_send_page_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → cs_draft_wam.cs_draft_wam_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/services/brain/ai_gates.py → masking.leak_counts | foms/services/brain/ai_gates.py | 회사 지식 |  |  |
| foms/services/brain/card.py → knowledge_doc.INTERNAL_MARK | foms/services/brain/card.py | 회사 지식 |  |  |
| foms/services/brain/case_link.py → case_material.case_pair | foms/services/brain/case_link.py | 회사 지식 |  |  |
| foms/services/brain/case_link.py → case_memory.LEARNING_OUTCOMES | foms/services/brain/case_link.py | 회사 지식 |  |  |
| foms/services/brain/case_link.py → handoff_learn_settings.CASE_LINK_FIELD | foms/services/brain/case_link.py | 회사 지식 |  |  |
| foms/services/brain/case_link.py → state.KST | foms/services/brain/case_link.py | 회사 지식 |  |  |
| foms/services/brain/case_link_judge.py → cs_agent.brain_prompt | foms/services/brain/case_link_judge.py | 회사 지식 |  |  |
| foms/services/brain/change_request.py → masking.MaskLeak | foms/services/brain/change_request.py | 회사 지식 |  |  |
| foms/services/brain/change_request.py → masking.mask | foms/services/brain/change_request.py | 회사 지식 |  |  |
| foms/services/brain/change_request.py → masking.require_masked | foms/services/brain/change_request.py | 회사 지식 |  |  |
| foms/services/brain/change_request.py → state.KST | foms/services/brain/change_request.py | 회사 지식 |  |  |
| foms/services/brain/change_request_apply.py → levels.LevelError | foms/services/brain/change_request_apply.py | 회사 지식 |  |  |
| foms/services/brain/change_request_apply.py → levels.save_levels | foms/services/brain/change_request_apply.py | 회사 지식 |  |  |
| foms/services/brain/change_request_apply.py → registry.level_table | foms/services/brain/change_request_apply.py | 회사 지식 |  |  |
| foms/services/brain/change_request_check.py → levels.LEVEL_LABELS | foms/services/brain/change_request_check.py | 회사 지식 |  |  |
| foms/services/brain/change_request_check.py → masking.leak_counts | foms/services/brain/change_request_check.py | 회사 지식 |  |  |
| foms/services/brain/change_request_model.py → levels.levels_view | foms/services/brain/change_request_model.py | 회사 지식 |  |  |
| foms/services/brain/change_request_model.py → registry.AGENTS | foms/services/brain/change_request_model.py | 회사 지식 |  |  |
| foms/services/brain/change_request_model.py → cs_agent.brain | foms/services/brain/change_request_model.py | 회사 지식 |  |  |
| foms/services/brain/change_request_model.py → cs_agent.brain_prompt | foms/services/brain/change_request_model.py | 회사 지식 |  |  |
| foms/services/brain/change_request_model.py → settings.PanelSettings | foms/services/brain/change_request_model.py | 회사 지식 |  |  |
| foms/services/brain/chat_answer.py → masking.MASK_TOKENS | foms/services/brain/chat_answer.py | 회사 지식 |  |  |
| foms/services/brain/chat_answer.py → masking.leak_counts | foms/services/brain/chat_answer.py | 회사 지식 |  |  |
| foms/services/brain/chat_answer.py → masking.mask | foms/services/brain/chat_answer.py | 회사 지식 |  |  |
| foms/services/brain/chat_log.py → masking.leak_counts | foms/services/brain/chat_log.py | 회사 지식 |  |  |
| foms/services/brain/chat_log.py → masking.mask | foms/services/brain/chat_log.py | 회사 지식 |  |  |
| foms/services/brain/chat_model.py → cs_agent.brain | foms/services/brain/chat_model.py | 회사 지식 |  |  |
| foms/services/brain/chat_model.py → cs_agent.brain_prompt | foms/services/brain/chat_model.py | 회사 지식 |  |  |
| foms/services/brain/chat_model.py → settings.PanelSettings | foms/services/brain/chat_model.py | 회사 지식 |  |  |
| foms/services/brain/chat_settings.py → settings.MONEY_MAX | foms/services/brain/chat_settings.py | 회사 지식 |  |  |
| foms/services/brain/chat_settings.py → settings.check_value | foms/services/brain/chat_settings.py | 회사 지식 |  |  |
| foms/services/brain/chat_settings.py → settings_field.EFFORT_CHOICES | foms/services/brain/chat_settings.py | 회사 지식 |  |  |
| foms/services/brain/chat_settings.py → settings_field.Field | foms/services/brain/chat_settings.py | 회사 지식 |  |  |
| foms/services/brain/chat_settings.py → settings_field.KIND_BOOL | foms/services/brain/chat_settings.py | 회사 지식 |  |  |
| foms/services/brain/chat_settings.py → settings_field.KIND_CHOICE | foms/services/brain/chat_settings.py | 회사 지식 |  |  |
| foms/services/brain/chat_settings.py → settings_field.KIND_INT | foms/services/brain/chat_settings.py | 회사 지식 |  |  |
| foms/services/brain/chat_settings.py → settings_field.KIND_MONEY | foms/services/brain/chat_settings.py | 회사 지식 |  |  |
| foms/services/brain/chat_settings.py → settings_field.MODEL_CHOICES | foms/services/brain/chat_settings.py | 회사 지식 |  |  |
| foms/services/brain/constants.py → knowledge_doc.KIND_BUILD_RULE | foms/services/brain/constants.py | 회사 지식 |  |  |
| foms/services/brain/constants.py → knowledge_doc.KIND_FACT | foms/services/brain/constants.py | 회사 지식 |  |  |
| foms/services/brain/constants.py → knowledge_doc.KIND_OWNER_DECISION | foms/services/brain/constants.py | 회사 지식 |  |  |
| foms/services/brain/constants.py → knowledge_doc.KIND_POLICY | foms/services/brain/constants.py | 회사 지식 |  |  |
| foms/services/brain/constants.py → knowledge_doc.KIND_PRICE_RULE | foms/services/brain/constants.py | 회사 지식 |  |  |
| foms/services/brain/constants.py → knowledge_doc.KIND_TEMPLATE | foms/services/brain/constants.py | 회사 지식 |  |  |
| foms/services/brain/constants.py → knowledge_doc.KNOWN_BRANDS | foms/services/brain/constants.py | 회사 지식 |  |  |
| foms/services/brain/doc_bridge.py → knowledge.knowledge_key | foms/services/brain/doc_bridge.py | 회사 지식 |  |  |
| foms/services/brain/doc_bridge.py → knowledge.read_stored | foms/services/brain/doc_bridge.py | 회사 지식 |  |  |
| foms/services/brain/doc_bridge.py → knowledge_doc.ITEM_FIELDS | foms/services/brain/doc_bridge.py | 회사 지식 |  |  |
| foms/services/brain/doc_bridge.py → knowledge_doc.KnowledgeSchemaError | foms/services/brain/doc_bridge.py | 회사 지식 |  |  |
| foms/services/brain/doc_bridge.py → knowledge_doc.SCHEMA_VERSION | foms/services/brain/doc_bridge.py | 회사 지식 |  |  |
| foms/services/brain/doc_bridge.py → knowledge_doc.STATUS_APPROVED | foms/services/brain/doc_bridge.py | 회사 지식 |  |  |
| foms/services/brain/doc_bridge.py → knowledge_doc.STATUS_DRAFT | foms/services/brain/doc_bridge.py | 회사 지식 |  |  |
| foms/services/brain/doc_bridge.py → knowledge_doc.STATUS_RETIRED | foms/services/brain/doc_bridge.py | 회사 지식 |  |  |
| foms/services/brain/doc_bridge.py → knowledge_doc.diff_documents | foms/services/brain/doc_bridge.py | 회사 지식 |  |  |
| foms/services/brain/doc_bridge.py → knowledge_doc.validate_document | foms/services/brain/doc_bridge.py | 회사 지식 |  |  |
| foms/services/brain/doc_import.py → knowledge.KNOWN_BRANDS | foms/services/brain/doc_import.py | 회사 지식 |  |  |
| foms/services/brain/doc_import.py → knowledge.KnowledgeSchemaError | foms/services/brain/doc_import.py | 회사 지식 |  |  |
| foms/services/brain/doc_import.py → knowledge.knowledge_key | foms/services/brain/doc_import.py | 회사 지식 |  |  |
| foms/services/brain/doc_import.py → knowledge.read_stored | foms/services/brain/doc_import.py | 회사 지식 |  |  |
| foms/services/brain/doc_import.py → knowledge_doc.STATUS_APPROVED | foms/services/brain/doc_import.py | 회사 지식 |  |  |
| foms/services/brain/doc_sync.py → knowledge.KNOWN_BRANDS | foms/services/brain/doc_sync.py | 회사 지식 |  |  |
| foms/services/brain/doc_sync.py → knowledge.KnowledgeError | foms/services/brain/doc_sync.py | 회사 지식 |  |  |
| foms/services/brain/doc_sync.py → knowledge.KnowledgeNoChangeError | foms/services/brain/doc_sync.py | 회사 지식 |  |  |
| foms/services/brain/doc_sync.py → knowledge.KnowledgeSchemaError | foms/services/brain/doc_sync.py | 회사 지식 |  |  |
| foms/services/brain/doc_sync.py → knowledge.read_stored | foms/services/brain/doc_sync.py | 회사 지식 |  |  |
| foms/services/brain/doc_sync.py → knowledge.save_document | foms/services/brain/doc_sync.py | 회사 지식 |  |  |
| foms/services/brain/doc_sync.py → knowledge_doc.diff_documents | foms/services/brain/doc_sync.py | 회사 지식 |  |  |
| foms/services/brain/embed_sources.py → case_material.case_pair | foms/services/brain/embed_sources.py | 회사 지식 |  |  |
| foms/services/brain/embed_sources.py → case_memory.LEARNING_OUTCOMES | foms/services/brain/embed_sources.py | 회사 지식 |  |  |
| foms/services/brain/embeddings.py → masking.leak_counts | foms/services/brain/embeddings.py | 회사 지식 |  |  |
| foms/services/brain/external.py → rule_settings.KNOWN_FIELDS | foms/services/brain/external.py | 회사 지식 |  |  |
| foms/services/brain/gates.py → checks_rules.mask_marker_count | foms/services/brain/gates.py | 회사 지식 |  |  |
| foms/services/brain/gates.py → knowledge_doc.KNOWN_BRANDS | foms/services/brain/gates.py | 회사 지식 |  |  |
| foms/services/brain/gates.py → knowledge_doc.KnowledgeSchemaError | foms/services/brain/gates.py | 회사 지식 |  |  |
| foms/services/brain/gates.py → knowledge_doc.validate_document | foms/services/brain/gates.py | 회사 지식 |  |  |
| foms/services/brain/gates.py → masking.leak_counts | foms/services/brain/gates.py | 회사 지식 |  |  |
| foms/services/brain/plan_labels.py → masking.leak_counts | foms/services/brain/plan_labels.py | 회사 지식 |  |  |
| foms/services/brain/plan_proposals.py → masking.leak_counts | foms/services/brain/plan_proposals.py | 회사 지식 |  |  |
| foms/services/brain/reject_notes.py → masking.leak_counts | foms/services/brain/reject_notes.py | 회사 지식 |  |  |
| foms/services/brain/template_fix.py → knowledge.read_stored | foms/services/brain/template_fix.py | 회사 지식 |  |  |
| foms/services/brain/usage_view.py → registry.AGENTS | foms/services/brain/usage_view.py | 회사 지식 |  |  |
| foms/services/brain/usage_view.py → registry.agent_of | foms/services/brain/usage_view.py | 회사 지식 |  |  |
| foms/services/brain/usage_view.py → masking.leak_counts | foms/services/brain/usage_view.py | 회사 지식 |  |  |
| foms/services/cs_agent/brain.py → cs_agent.brain_prompt | foms/services/cs_agent/brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/brain.py → cs_agent.latest_models | foms/services/cs_agent/brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/brain.py → image_settings.MODE_DRAFT | foms/services/cs_agent/brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/brain.py → image_settings.image_mode | foms/services/cs_agent/brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/brain.py → knowledge_doc.ApprovedKnowledge | foms/services/cs_agent/brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/brain.py → masking.call_with_masked | foms/services/cs_agent/brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/brain.py → masking.require_masked | foms/services/cs_agent/brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/brain.py → settings.PanelSettings | foms/services/cs_agent/brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/brain.py → settings.read_settings | foms/services/cs_agent/brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/brain_cases.py → masking.require_masked | foms/services/cs_agent/brain_cases.py | 회사 지식 |  |  |
| foms/services/cs_agent/brain_media.py → image_pdf.page_count | foms/services/cs_agent/brain_media.py | 회사 지식 |  |  |
| foms/services/cs_agent/brain_media.py → image_pdf.scan_pdf | foms/services/cs_agent/brain_media.py | 회사 지식 |  |  |
| foms/services/cs_agent/brain_photos.py → masking.require_masked | foms/services/cs_agent/brain_photos.py | 회사 지식 |  |  |
| foms/services/cs_agent/brain_prompt.py → checks_rules.is_naver_talk | foms/services/cs_agent/brain_prompt.py | 회사 지식 |  |  |
| foms/services/cs_agent/brain_prompt.py → handoff_rule_text.apply | foms/services/cs_agent/brain_prompt.py | 회사 지식 |  |  |
| foms/services/cs_agent/brain_prompt.py → knowledge_doc.ApprovedKnowledge | foms/services/cs_agent/brain_prompt.py | 회사 지식 |  |  |
| foms/services/cs_agent/brain_prompt.py → knowledge_doc.KIND_TEMPLATE | foms/services/cs_agent/brain_prompt.py | 회사 지식 |  |  |
| foms/services/cs_agent/brain_prompt.py → knowledge_doc.KNOWN_BRANDS | foms/services/cs_agent/brain_prompt.py | 회사 지식 |  |  |
| foms/services/cs_agent/brain_spend.py → state.KST | foms/services/cs_agent/brain_spend.py | 회사 지식 |  |  |
| foms/services/cs_agent/image_brain.py → cs_agent.brain | foms/services/cs_agent/image_brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/image_brain.py → cs_agent.brain_prompt | foms/services/cs_agent/image_brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/image_brain.py → image_prep.Prepared | foms/services/cs_agent/image_brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/image_brain.py → image_rules.ImageRead | foms/services/cs_agent/image_brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/image_brain.py → image_rules.image_schema | foms/services/cs_agent/image_brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/image_brain.py → image_rules.read_result | foms/services/cs_agent/image_brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/image_brain.py → masking.call_with_masked | foms/services/cs_agent/image_brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/image_brain.py → masking.require_masked | foms/services/cs_agent/image_brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/image_brain.py → settings.PanelSettings | foms/services/cs_agent/image_brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/learning_brain.py → cs_agent.brain | foms/services/cs_agent/learning_brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/learning_brain.py → cs_agent.brain_prompt | foms/services/cs_agent/learning_brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/learning_brain.py → cs_agent.latest_models | foms/services/cs_agent/learning_brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/learning_brain.py → edit_detail_settings.switch_value | foms/services/cs_agent/learning_brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/learning_brain.py → settings.PanelSettings | foms/services/cs_agent/learning_brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/learning_brain.py → settings.read_settings | foms/services/cs_agent/learning_brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/learning_brain.py → turns.DRAFT_OFF | foms/services/cs_agent/learning_brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/learning_brain.py → turns.draft_mode | foms/services/cs_agent/learning_brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/learning_brain.py → turns.read_switch | foms/services/cs_agent/learning_brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/ontology.py → knowledge_doc.ApprovedKnowledge | foms/services/cs_agent/ontology.py | 회사 지식 |  |  |
| foms/services/cs_agent/ontology.py → knowledge_doc.HUMAN_ONLY_MARK | foms/services/cs_agent/ontology.py | 회사 지식 |  |  |
| foms/services/cs_agent/ontology.py → knowledge_doc.INTERNAL_MARK | foms/services/cs_agent/ontology.py | 회사 지식 |  |  |
| foms/services/cs_agent/ontology.py → masking.leak_counts | foms/services/cs_agent/ontology.py | 회사 지식 |  |  |
| foms/services/cs_agent/ontology.py → onto_settings.ONTO_OFF | foms/services/cs_agent/ontology.py | 회사 지식 |  |  |
| foms/services/cs_agent/ontology.py → onto_settings.OntoFlags | foms/services/cs_agent/ontology.py | 회사 지식 |  |  |
| foms/services/cs_agent/ontology.py → onto_settings.onto_flags | foms/services/cs_agent/ontology.py | 회사 지식 |  |  |
| foms/services/cs_agent/ontology.py → photo_rule_node.with_photo_rule | foms/services/cs_agent/ontology.py | 회사 지식 |  |  |
| foms/services/cs_agent/ontology.py → settings.read_settings | foms/services/cs_agent/ontology.py | 회사 지식 |  |  |
| foms/services/cs_agent/ontology.py → state.KST | foms/services/cs_agent/ontology.py | 회사 지식 |  |  |
| foms/services/cs_agent/quote_brain.py → cs_agent.brain | foms/services/cs_agent/quote_brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/quote_brain.py → cs_agent.brain_prompt | foms/services/cs_agent/quote_brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/quote_brain.py → masking.call_with_masked | foms/services/cs_agent/quote_brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/quote_brain.py → masking.require_masked | foms/services/cs_agent/quote_brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/quote_brain.py → settings.PanelSettings | foms/services/cs_agent/quote_brain.py | 회사 지식 |  |  |
| foms/services/cs_agent/quote_brain.py → settings.read_settings | foms/services/cs_agent/quote_brain.py | 회사 지식 |  |  |
| foms/services/erp_actions/lifecycle.py → registry.PROPOSER_PREFIX | foms/services/erp_actions/lifecycle.py | 주문 |  |  |
| foms/services/erp_actions/lifecycle.py → registry.agent_of | foms/services/erp_actions/lifecycle.py | 주문 |  |  |
| foms/services/erp_actions/lifecycle.py → registry.level_of | foms/services/erp_actions/lifecycle.py | 주문 |  |  |
| foms/services/erp_actions/lifecycle.py → masking.MaskLeak | foms/services/erp_actions/lifecycle.py | 주문 |  |  |
| foms/services/erp_actions/lifecycle.py → masking.require_masked | foms/services/erp_actions/lifecycle.py | 주문 |  |  |
| foms/services/erp_actions/notify.py → registry.agent_of | foms/services/erp_actions/notify.py | 알림 |  |  |
| foms/services/erp_actions/preview.py → masking.MaskLeak | foms/services/erp_actions/preview.py | 주문 |  |  |
| foms/services/erp_actions/preview.py → masking.require_masked | foms/services/erp_actions/preview.py | 주문 |  |  |
| foms/services/erp_actions/preview.py → order_block.AS_LABELS | foms/services/erp_actions/preview.py | 주문 |  |  |
| foms/services/erp_actions/registry.py → masking.MaskLeak | foms/services/erp_actions/registry.py | 주문 |  |  |
| foms/services/erp_actions/registry.py → masking.require_masked | foms/services/erp_actions/registry.py | 주문 |  |  |
| foms/services/erp_actions/views.py → registry.agent_of | foms/services/erp_actions/views.py | 주문 |  |  |
| foms/services/erp_ontology/ask.py → registry.TOOLS | foms/services/erp_ontology/ask.py | 회사 지식 |  |  |
| foms/services/erp_ontology/ask.py → masking.MASK_TOKENS | foms/services/erp_ontology/ask.py | 회사 지식 |  |  |
| foms/services/erp_ontology/ask.py → masking_contacts.normalize | foms/services/erp_ontology/ask.py | 회사 지식 |  |  |
| foms/services/erp_ontology/read.py → order_block.AS_LABELS | foms/services/erp_ontology/read.py | 회사 지식 |  |  |
| foms/services/erp_ontology/read.py → order_block.MAX_PRODUCTS | foms/services/erp_ontology/read.py | 회사 지식 |  |  |
| foms/services/erp_ontology/read.py → order_block.PRODUCT_LIMIT | foms/services/erp_ontology/read.py | 회사 지식 |  |  |
| foms/services/erp_ontology/read.py → order_block.TIME_LIMIT | foms/services/erp_ontology/read.py | 회사 지식 |  |  |
| foms/services/erp_ontology/read.py → order_block.quoted_text | foms/services/erp_ontology/read.py | 회사 지식 |  |  |
| foms/services/notifications/drawing_file_removed.py → memo.is_production | foms/services/notifications/drawing_file_removed.py | 도면 |  |  |
| foms/services/notifications/haud_consult_alert.py → report.DESK_CHAT_URL | foms/services/notifications/haud_consult_alert.py | 알림 |  |  |
| foms/services/notifications/link_target.py → cs_draft_link.NOTIFY_DRAFT_READY | foms/services/notifications/link_target.py | 알림 |  |  |
| foms/services/notifications/link_target.py → cs_draft_link.cs_send_link | foms/services/notifications/link_target.py | 알림 |  |  |
| foms/services/notifications/push_sender.py → cs_draft_link.NOTIFY_DRAFT_READY | foms/services/notifications/push_sender.py | 알림 |  |  |
| foms/services/notifications/push_sender.py → cs_draft_link.cs_draft_chat | foms/services/notifications/push_sender.py | 알림 |  |  |
| foms/services/notifications/push_text.py → cs_draft_link.NOTIFY_DRAFT_READY | foms/services/notifications/push_text.py | 알림 |  |  |
| foms/services/notifications/type_catalog.py → cs_draft_link.NOTIFY_DRAFT_READY | foms/services/notifications/type_catalog.py | 알림 |  |  |
| foms/services/orders/construction_note.py → masking.MaskLeak | foms/services/orders/construction_note.py | 시공 |  |  |
| foms/services/orders/construction_note.py → masking.require_masked | foms/services/orders/construction_note.py | 시공 |  |  |
| tools/cron/ai_staff_sweep.py → sweeps.run_sweep | tools/cron/ai_staff_sweep.py | 상담 AI · AI 직원 |  |  |
| tools/cron/purge_cs_edit_photos.py → photo_purge.purge_old_photos | tools/cron/purge_cs_edit_photos.py | AS |  |  |
| tools/ops/cs_agent_knowledge.py → cs_agent.knowledge | tools/ops/cs_agent_knowledge.py | 상담 AI · AI 직원 |  |  |
| tools/ops/release_interrupted_evals.py → ai_staff.evals | tools/ops/release_interrupted_evals.py | 상담 AI · AI 직원 |  |  |
| tools/ops/release_interrupted_evals.py → ai_staff.evals_restart | tools/ops/release_interrupted_evals.py | 상담 AI · AI 직원 |  |  |
| tools/qa/fixtures/eval_grow.py → ai_staff.evals | tools/qa/fixtures/eval_grow.py | 공용 틀 · 로그인 |  |  |
| tools/qa/fixtures/eval_grow.py → ai_staff.evals_grow | tools/qa/fixtures/eval_grow.py | 공용 틀 · 로그인 |  |  |
| tools/qa/fixtures/eval_grow.py → cs_agent.settings | tools/qa/fixtures/eval_grow.py | 공용 틀 · 로그인 |  |  |

## JS 듣는 움직임 (19)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| cs-agent-panel.js click | static/js/admin/cs-agent-panel.js:177 |  |  |  |
| cs-agent-panel.js submit | static/js/admin/cs-agent-panel.js:190 |  |  |  |
| cs-agent-panel.js shown.bs.tab | static/js/admin/cs-agent-panel.js:197 |  |  |  |
| edit-detail.js change | static/js/cs-agent/edit-detail.js:104, static/js/cs-agent/edit-detail.js:273 |  |  |  |
| edit-detail.js click | static/js/cs-agent/edit-detail.js:115, static/js/cs-agent/edit-detail.js:287 |  |  |  |
| edit-detail.js dragover | static/js/cs-agent/edit-detail.js:263 |  |  |  |
| edit-detail.js dragleave | static/js/cs-agent/edit-detail.js:264 |  |  |  |
| edit-detail.js drop | static/js/cs-agent/edit-detail.js:265 |  |  |  |
| edit-detail.js paste | static/js/cs-agent/edit-detail.js:278 |  |  |  |
| edit-detail.js toggle | static/js/cs-agent/edit-detail.js:279 |  |  |  |
| edit-detail.js input | static/js/cs-agent/edit-detail.js:283 |  |  |  |
| edit-detail.js cs-send:sent | static/js/cs-agent/edit-detail.js:288 |  |  |  |
| send-screen.js click | static/js/cs-agent/send-screen.js:233 |  |  |  |
| send-screen.js input | static/js/cs-agent/send-screen.js:262, static/js/cs-agent/send-screen.js:273 |  |  |  |
| send-screen.js paste | static/js/cs-agent/send-screen.js:263 |  |  |  |
| send-screen.js resize | static/js/cs-agent/send-screen.js:265 |  |  |  |
| wam-draft.js click | static/js/cs-agent/wam-draft.js:164, static/js/cs-agent/wam-draft.js:210, static/js/cs-agent/wam-draft.js:227, static/js/cs-agent/wam-draft.js:228, static/js/cs-agent/wam-draft.js:229, static/js/cs-agent/wam-draft.js:230, static/js/cs-agent/wam-draft.js:231 |  |  |  |
| wam-graft.js click | static/js/cs-agent/wam-graft.js:161, static/js/cs-agent/wam-graft.js:162 |  |  |  |
| wam-handoff.js click | static/js/cs-agent/wam-handoff.js:220, static/js/cs-agent/wam-handoff.js:221, static/js/cs-agent/wam-handoff.js:222, static/js/cs-agent/wam-handoff.js:223 |  |  |  |

## JS 누르는 자리 (6)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| cs-agent-panel.js [data-cs-loop] | static/js/admin/cs-agent-panel.js:178 |  |  |  |
| cs-agent-panel.js [data-cs-draft] | static/js/admin/cs-agent-panel.js:180 |  |  |  |
| cs-agent-panel.js [data-cs-calc-check] | static/js/admin/cs-agent-panel.js:182 |  |  |  |
| cs-agent-panel.js [data-cs-reload] | static/js/admin/cs-agent-panel.js:187 |  |  |  |
| cs-agent-panel.js [data-cs-settings] | static/js/admin/cs-agent-panel.js:191 |  |  |  |
| send-screen.js [data-cs-detail] | static/js/cs-agent/send-screen.js:99 |  |  |  |

## JS 붙이는 표지 (2)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| cs-agent-panel.js data-cs-was-disabled | static/js/admin/cs-agent-panel.js:58 |  |  |  |
| send-screen.js data-cs-was-disabled | static/js/cs-agent/send-screen.js:88 |  |  |  |

## 화면 요소 (41)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| edit-detail.js <input> class=form-check-input me-1 | static/js/cs-agent/edit-detail.js:99 |  |  |  |
| edit-detail.js <button> class=btn btn-outline-danger btn-sm 빼기 | static/js/cs-agent/edit-detail.js:110 |  |  |  |
| edit-detail.js <input> class= | static/js/cs-agent/edit-detail.js:280, static/js/cs-agent/edit-detail.js:283 |  |  |  |
| send-screen.js <li> data-cs-was-disabled | static/js/cs-agent/send-screen.js:77 |  |  |  |
| send-screen.js <input> class= | static/js/cs-agent/send-screen.js:262, static/js/cs-agent/send-screen.js:273 |  |  |  |
| wam-draft.js <button> class=cs-wam__chip | static/js/cs-agent/wam-draft.js:159 |  |  |  |
| cs_agent.html <button> data-cs-loop=off 비상 정지 | templates/admin/cs_agent.html:22 | type=button |  |  |
| cs_agent.html <button> data-cs-loop=on 다시 켜기 | templates/admin/cs_agent.html:25 | type=button |  |  |
| cs_agent.html <button> id=cs-tab-switch-btn 스위치 | templates/admin/cs_agent.html:35 | type=button |  |  |
| cs_agent.html <button> id=cs-tab-brain-btn 두뇌 · 돈 · 고르기 | templates/admin/cs_agent.html:39 | type=button |  |  |
| cs_agent.html <button> id=cs-tab-records-btn 기록 | templates/admin/cs_agent.html:43 | type=button |  |  |
| cs_agent_records.html <button> data-cs-reload 새로고침 | templates/admin/partials/cs_agent_records.html:8 | type=button |  |  |
| cs_agent_switch.html <button> data-cs-loop=off 비상 정지 | templates/admin/partials/cs_agent_switch.html:31 | type=button |  |  |
| cs_agent_switch.html <button> data-cs-loop=on 다시 켜기 | templates/admin/partials/cs_agent_switch.html:33 | type=button |  |  |
| cs_agent_switch.html <button> data-cs-draft={{ mode }} {{ draft_labels[mode] }} | templates/admin/partials/cs_agent_switch.html:47 | type=button |  |  |
| cs_agent_switch.html <button> data-cs-calc-check 계산기 값 확인했어요 | templates/admin/partials/cs_agent_switch.html:76 | type=button |  |  |
| cs_agent_send.html <a> href={{ view.desk_url }} 데스크에서 상담 보기 | templates/cs/cs_agent_send.html:39 |  |  |  |
| cs_agent_send.html <textarea> id=cs-send-text {{ view.draft or '' }} | templates/cs/cs_agent_send.html:49 |  |  |  |
| cs_agent_send.html <select> id=cs-send-reason | templates/cs/cs_agent_send.html:52 |  |  |  |
| cs_agent_send.html <summary> class=cs-detail__summary 왜 고쳤나요(자세히){{ ' · 사진' if view.detail.pho | templates/cs/cs_agent_send.html:64 |  |  |  |
| cs_agent_send.html <textarea> id=cs-detail-text | templates/cs/cs_agent_send.html:67 |  |  |  |
| cs_agent_send.html <input> id=cs-detail-file | templates/cs/cs_agent_send.html:73 | type=file |  |  |
| cs_agent_send.html <button> data-cs-detail-save 이유 · 사진 다시 저장 | templates/cs/cs_agent_send.html:78 | type=button |  |  |
| cs_agent_send.html <textarea> id=cs-send-note | templates/cs/cs_agent_send.html:84 |  |  |  |
| cs_agent_send.html <button> data-cs-rewrite-go AI 다시 쓰기 | templates/cs/cs_agent_send.html:87 | type=button |  |  |
| cs_agent_send.html <button> data-cs-send-go 보내기 | templates/cs/cs_agent_send.html:113 | type=button |  |  |
| cs_agent_send.html <a> href={{ url_for('cs_agent_send_page.cs_agent_edit_screen', turn_id=turn, c=chat_hint) }} 수정하기 | templates/cs/cs_agent_send.html:116 |  |  |  |
| cs_agent_send.html <a> href={{ url_for('cs_agent_send_page.cs_agent_send_screen', turn_id=turn, c=chat_hint) }} 그대로 보내기 화면 | templates/cs/cs_agent_send.html:118 |  |  |  |
| cs_agent_send.html <button> data-cs-discard 버리기 | templates/cs/cs_agent_send.html:120 | type=button |  |  |
| cs_agent_wam.html <button> id=cs-wam-close 닫기 | templates/cs/cs_agent_wam.html:26 | type=button |  |  |
| cs_agent_wam.html <textarea> id=cs-wam-text 손님께 보낼 답 | templates/cs/cs_agent_wam.html:35 |  |  |  |
| cs_agent_wam.html <textarea> id=cs-wam-detail | templates/cs/cs_agent_wam.html:42 |  |  |  |
| cs_agent_wam.html <button> id=cs-wam-action-add 같이 넣기 | templates/cs/cs_agent_wam.html:59 | type=button |  |  |
| cs_agent_wam.html <button> id=cs-wam-action-drop 빼기 | templates/cs/cs_agent_wam.html:60 | type=button |  |  |
| cs_agent_wam.html <button> id=cs-wam-send 보내기 | templates/cs/cs_agent_wam.html:67 | type=button |  |  |
| cs_agent_wam.html <button> id=cs-wam-confirm 그래도 보내기 | templates/cs/cs_agent_wam.html:68 | type=button |  |  |
| cs_agent_wam.html <button> id=cs-wam-retry 다시 보내기 | templates/cs/cs_agent_wam.html:69 | type=button |  |  |
| cs_agent_wam.html <button> id=cs-wam-to-edit 고치기 | templates/cs/cs_agent_wam.html:70 | type=button |  |  |
| cs_agent_wam.html <button> id=cs-wam-discard 버리기 | templates/cs/cs_agent_wam.html:71 | type=button |  |  |
| cs_agent_wam.html <button> id=cs-wam-skip 흘리기 | templates/cs/cs_agent_wam.html:72 | type=button |  |  |
| cs_agent_wam.html <button> id=cs-wam-unskip 배우기로 바꾸기 | templates/cs/cs_agent_wam.html:73 | type=button |  |  |

## JS 내보내는 신호 (1)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| send-screen.js cs-send:sent | static/js/cs-agent/send-screen.js:104 |  |  |  |

## 화면이 넘기는 주소 (11)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| cs_agent.html data-loop-url | templates/admin/cs_agent.html | {{ url_for('cs_agent_admin_api.cs_agent_switch_loop') }} |  |  |
| cs_agent.html data-draft-url | templates/admin/cs_agent.html | {{ url_for('cs_agent_admin_api.cs_agent_switch_draft') }} |  |  |
| cs_agent.html data-settings-url | templates/admin/cs_agent.html | {{ url_for('cs_agent_admin_api.cs_agent_save_settings') }} |  |  |
| cs_agent.html data-calc-check-url | templates/admin/cs_agent.html | {{ url_for('cs_agent_admin_api.cs_agent_calculator_check') }} |  |  |
| cs_agent_send.html data-send-url | templates/cs/cs_agent_send.html | {{ url_for('cs_agent_send_api.cs_agent_send', turn_id=turn) }} |  |  |
| cs_agent_send.html data-discard-url | templates/cs/cs_agent_send.html | {{ url_for('cs_agent_send_api.cs_agent_discard', turn_id=turn) }} |  |  |
| cs_agent_send.html data-rewrite-url | templates/cs/cs_agent_send.html | {{ url_for('cs_agent_send_api.cs_agent_rewrite', turn_id=turn) }} |  |  |
| cs_agent_send.html data-reconcile-url | templates/cs/cs_agent_send.html | {{ url_for('cs_agent_send_api.cs_agent_reconcile', turn_id=turn) }} |  |  |
| cs_agent_send.html data-status-url | templates/cs/cs_agent_send.html | {{ url_for('cs_agent_send_api.cs_agent_status', turn_id=turn) }} |  |  |
| cs_agent_send.html data-detail-url | templates/cs/cs_agent_send.html | {{ url_for('cs_agent_edit_api.cs_agent_edit_detail', turn_id=turn) }} |  |  |
| cs_agent_send.html data-photo-url | templates/cs/cs_agent_send.html | {{ url_for('cs_agent_edit_api.cs_agent_edit_photo_add', turn_id=turn) }} |  |  |

## 설정 (1)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| RAILWAY_PROJECT_NAME | foms/services/cs_agent/memo.py |  |  |  |

## DB 칸 (318)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| cs_agent_turns.id | foms/api/cs_agent_send.py, foms/services/ai_staff/evals.py, foms/services/ai_staff/evals_added.py, foms/services/ai_staff/evals_grow.py, foms/services/ai_staff/evals_marks.py, foms/services/ai_staff/metrics.py, foms/services/ai_staff/runs.py, foms/services/cs_agent/case_material.py, foms/services/cs_agent/case_meaning.py, foms/services/cs_agent/case_memory.py, foms/services/cs_agent/drafting.py, foms/services/cs_agent/drafting_pass.py, foms/services/cs_agent/edit_detail.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/handoff_learning_gates.py, foms/services/cs_agent/handoff_learning_resort.py, foms/services/cs_agent/handoff_send.py, foms/services/cs_agent/heldout.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/photo_desc.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/photo_step.py, foms/services/cs_agent/realtime.py, foms/services/cs_agent/rewrite.py, foms/services/cs_agent/send_flow.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/send_view.py, foms/services/cs_agent/turns.py, foms/services/cs_agent/weekly_fix.py |  |  |  |
| cs_agent_turns.edit_reason | foms/api/cs_agent_send.py, foms/services/ai_staff/evals_grow.py, foms/services/cs_agent/case_material.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/handoff_send.py, foms/services/cs_agent/send_flow.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/weekly_fix.py |  |  |  |
| system_settings.setting_key | foms/services/ai_staff/ask_eval.py, foms/services/ai_staff/evals.py, foms/services/ai_staff/evals_grow.py, foms/services/ai_staff/levels.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/handoff_learning_cache.py, foms/services/cs_agent/handoff_learning_day.py, foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_orphans.py, foms/services/cs_agent/handoff_learning_resort.py, foms/services/cs_agent/knowledge.py, foms/services/cs_agent/latest_models.py, foms/services/cs_agent/loop.py, foms/services/cs_agent/order_step.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/quote_check.py, foms/services/cs_agent/report.py, foms/services/cs_agent/settings.py, foms/services/cs_agent/turn_end.py, foms/services/cs_agent/turns.py, foms/services/cs_agent/weekly_fix_store.py, foms/services/drawing_agent_notes.py |  |  |  |
| system_settings.setting_value | foms/services/ai_staff/ask_eval.py, foms/services/ai_staff/evals.py, foms/services/ai_staff/evals_cq.py, foms/services/ai_staff/evals_grow.py, foms/services/ai_staff/evals_settings.py, foms/services/ai_staff/levels.py, foms/services/ai_staff/registry.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/handoff_learning_cache.py, foms/services/cs_agent/handoff_learning_day.py, foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_orphans.py, foms/services/cs_agent/handoff_learning_resort.py, foms/services/cs_agent/knowledge.py, foms/services/cs_agent/latest_models.py, foms/services/cs_agent/loop.py, foms/services/cs_agent/order_step.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/quote_check.py, foms/services/cs_agent/report.py, foms/services/cs_agent/rule_settings.py, foms/services/cs_agent/settings.py, foms/services/cs_agent/turn_end.py, foms/services/cs_agent/turns.py, foms/services/cs_agent/weekly_fix_store.py, foms/services/drawing_agent_notes.py |  |  |  |
| system_settings.description | foms/services/ai_staff/ask_eval.py, foms/services/ai_staff/evals.py, foms/services/ai_staff/evals_grow.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/handoff_learning_cache.py, foms/services/cs_agent/handoff_learning_day.py, foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_orphans.py, foms/services/cs_agent/handoff_learning_resort.py, foms/services/cs_agent/knowledge.py, foms/services/cs_agent/latest_models.py, foms/services/cs_agent/loop.py, foms/services/cs_agent/order_step.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/quote_check.py, foms/services/cs_agent/report.py, foms/services/cs_agent/settings.py, foms/services/cs_agent/turn_end.py, foms/services/cs_agent/turns.py, foms/services/cs_agent/weekly_fix_store.py, foms/services/drawing_agent_notes.py |  |  |  |
| cs_agent_turns.brand | foms/services/ai_staff/evals.py, foms/services/ai_staff/evals_grow.py, foms/services/ai_staff/evals_marks.py, foms/services/cs_agent/case_material.py, foms/services/cs_agent/case_memory.py, foms/services/cs_agent/drafting.py, foms/services/cs_agent/drafting_pass.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/handoff_learning_gates.py, foms/services/cs_agent/handoff_learning_resort.py, foms/services/cs_agent/handoff_send.py, foms/services/cs_agent/heldout.py, foms/services/cs_agent/metrics.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/photo_step.py, foms/services/cs_agent/realtime.py, foms/services/cs_agent/rewrite.py, foms/services/cs_agent/send_flow.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/send_view.py, foms/services/cs_agent/turns.py, foms/services/cs_agent/weekly_fix.py |  |  |  |
| cs_agent_turns.chat_id | foms/services/ai_staff/evals.py, foms/services/ai_staff/evals_grow.py, foms/services/cs_agent/case_material.py, foms/services/cs_agent/case_memory.py, foms/services/cs_agent/drafting.py, foms/services/cs_agent/drafting_pass.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/handoff_learning_gates.py, foms/services/cs_agent/handoff_learning_resort.py, foms/services/cs_agent/handoff_send.py, foms/services/cs_agent/heldout.py, foms/services/cs_agent/metrics.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/photo_step.py, foms/services/cs_agent/realtime.py, foms/services/cs_agent/rewrite.py, foms/services/cs_agent/send_flow.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/send_view.py, foms/services/cs_agent/turns.py, foms/services/cs_agent/weekly_fix.py |  |  |  |
| cs_agent_turns.last_user_message_id | foms/services/ai_staff/evals.py, foms/services/cs_agent/case_memory.py, foms/services/cs_agent/drafting.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/handoff_send.py, foms/services/cs_agent/metrics.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/realtime.py, foms/services/cs_agent/rewrite.py, foms/services/cs_agent/send_flow.py, foms/services/cs_agent/send_view.py, foms/services/cs_agent/turns.py |  |  |  |
| cs_agent_turns.check_codes | foms/services/ai_staff/evals.py, foms/services/ai_staff/runs.py, foms/services/cs_agent/drafting_pass.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/handoff_send.py, foms/services/cs_agent/realtime.py |  |  |  |
| cs_agent_turns.staff_reply_masked | foms/services/ai_staff/evals.py, foms/services/ai_staff/evals_added.py, foms/services/ai_staff/evals_grow.py, foms/services/ai_staff/evals_marks.py, foms/services/cs_agent/case_material.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/handoff_learning_resort.py, foms/services/cs_agent/handoff_send.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/photo_step.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/weekly_fix.py |  |  |  |
| cs_agent_turns.masked_question | foms/services/ai_staff/evals.py, foms/services/ai_staff/evals_grow.py, foms/services/ai_staff/evals_marks.py, foms/services/cs_agent/case_material.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/weekly_fix.py |  |  |  |
| cs_agent_turns.outcome | foms/services/ai_staff/evals.py, foms/services/ai_staff/evals_grow.py, foms/services/ai_staff/runs.py, foms/services/cs_agent/case_material.py, foms/services/cs_agent/case_memory.py, foms/services/cs_agent/edit_detail.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/handoff_send.py, foms/services/cs_agent/metrics.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/photo_step.py, foms/services/cs_agent/realtime.py, foms/services/cs_agent/send_flow.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/send_view.py, foms/services/cs_agent/weekly_fix.py |  |  |  |
| cs_agent_turns.held_out | foms/services/ai_staff/evals.py, foms/services/cs_agent/case_material.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/heldout.py, foms/services/cs_agent/photo_desc.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/turns.py, foms/services/cs_agent/weekly_fix.py |  |  |  |
| cs_agent_turns.masked_context | foms/services/ai_staff/evals.py, foms/services/ai_staff/evals_grow.py, foms/services/cs_agent/case_material.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/weekly_fix.py |  |  |  |
| cs_agent_turns.created_at | foms/services/ai_staff/evals.py, foms/services/ai_staff/evals_grow.py, foms/services/ai_staff/evals_marks.py, foms/services/ai_staff/metrics.py, foms/services/ai_staff/runs.py, foms/services/cs_agent/case_material.py, foms/services/cs_agent/case_memory.py, foms/services/cs_agent/edit_detail.py, foms/services/cs_agent/metrics.py, foms/services/cs_agent/missing_products.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/photo_desc.py, foms/services/cs_agent/photo_step.py, foms/services/cs_agent/realtime.py, foms/services/cs_agent/send_flow.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/turns.py |  |  |  |
| security_logs.id | foms/services/ai_staff/evals.py, foms/services/ai_staff/evals_marks.py, foms/services/cs_agent/edit_detail.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/handoff_learning_gates.py, foms/services/cs_agent/knowledge.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/send_flow.py, foms/services/cs_agent/weekly_fix_store.py |  |  |  |
| security_logs.user_id | foms/services/ai_staff/evals.py, foms/services/ai_staff/evals_marks.py, foms/services/ai_staff/levels.py, foms/services/cs_agent/edit_detail.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/handoff_learning_gates.py, foms/services/cs_agent/knowledge.py, foms/services/cs_agent/latest_models.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/quote_check.py, foms/services/cs_agent/send_flow.py, foms/services/cs_agent/settings.py, foms/services/cs_agent/weekly_fix_store.py |  |  |  |
| security_logs.message | foms/services/ai_staff/evals.py, foms/services/ai_staff/evals_marks.py, foms/services/ai_staff/levels.py, foms/services/cs_agent/edit_detail.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/handoff_learning_gates.py, foms/services/cs_agent/knowledge.py, foms/services/cs_agent/latest_models.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/quote_check.py, foms/services/cs_agent/send_flow.py, foms/services/cs_agent/settings.py, foms/services/cs_agent/weekly_fix_store.py |  |  |  |
| security_logs.action | foms/services/ai_staff/evals.py, foms/services/ai_staff/evals_marks.py, foms/services/ai_staff/levels.py, foms/services/cs_agent/edit_detail.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/handoff_learning_gates.py, foms/services/cs_agent/latest_models.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/quote_check.py, foms/services/cs_agent/send_flow.py, foms/services/cs_agent/settings.py, foms/services/cs_agent/weekly_fix_store.py |  |  |  |
| security_logs.target_type | foms/services/ai_staff/evals.py, foms/services/ai_staff/evals_marks.py, foms/services/ai_staff/levels.py, foms/services/cs_agent/edit_detail.py, foms/services/cs_agent/handoff_learning_gates.py, foms/services/cs_agent/latest_models.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/quote_check.py, foms/services/cs_agent/send_flow.py, foms/services/cs_agent/settings.py, foms/services/cs_agent/weekly_fix_store.py |  |  |  |
| security_logs.target_id | foms/services/ai_staff/evals.py, foms/services/ai_staff/evals_marks.py, foms/services/ai_staff/levels.py, foms/services/cs_agent/edit_detail.py, foms/services/cs_agent/handoff_learning_gates.py, foms/services/cs_agent/send_flow.py |  |  |  |
| security_logs.detail | foms/services/ai_staff/evals.py, foms/services/ai_staff/evals_marks.py, foms/services/ai_staff/levels.py, foms/services/cs_agent/edit_detail.py, foms/services/cs_agent/handoff_learning_gates.py, foms/services/cs_agent/latest_models.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/quote_check.py, foms/services/cs_agent/send_flow.py, foms/services/cs_agent/settings.py, foms/services/cs_agent/weekly_fix_store.py |  |  |  |
| system_settings.version | foms/services/ai_staff/evals.py, foms/services/ai_staff/levels.py, foms/services/cs_agent/handoff_learning_day.py, foms/services/cs_agent/knowledge.py, foms/services/cs_agent/latest_models.py, foms/services/cs_agent/loop.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/quote_check.py, foms/services/cs_agent/report.py, foms/services/cs_agent/settings.py, foms/services/cs_agent/turns.py, foms/services/cs_agent/weekly_fix_store.py, foms/services/drawing_agent_notes.py |  |  |  |
| ai_staff_eval_marks.run_id | foms/services/ai_staff/evals_cq.py, foms/services/ai_staff/evals_marks.py, foms/services/ai_staff/evals_resume.py |  |  |  |
| ai_staff_eval_marks.turn_id | foms/services/ai_staff/evals_cq.py, foms/services/ai_staff/evals_marks.py, foms/services/ai_staff/evals_resume.py |  |  |  |
| ai_staff_eval_marks.judge_code | foms/services/ai_staff/evals_cq.py, foms/services/ai_staff/evals_marks.py |  |  |  |
| ai_staff_eval_marks.owner_answer | foms/services/ai_staff/evals_cq.py, foms/services/ai_staff/evals_marks.py, foms/services/ai_staff/evals_resume.py |  |  |  |
| cs_agent_turns.state | foms/services/ai_staff/evals_grow.py, foms/services/ai_staff/metrics.py, foms/services/ai_staff/runs.py, foms/services/cs_agent/case_memory.py, foms/services/cs_agent/drafting.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/handoff_send.py, foms/services/cs_agent/metrics.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/photo_step.py, foms/services/cs_agent/realtime.py, foms/services/cs_agent/send_flow.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/send_view.py, foms/services/cs_agent/turns.py |  |  |  |
| cs_agent_turns.masked_draft | foms/services/ai_staff/evals_grow.py, foms/services/cs_agent/case_memory.py, foms/services/cs_agent/drafting.py, foms/services/cs_agent/drafting_pass.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/realtime.py |  |  |  |
| cs_agent_turns.knowledge_link | foms/services/ai_staff/evals_grow.py |  |  |  |
| ai_staff_eval_marks.id | foms/services/ai_staff/evals_marks.py |  |  |  |
| ai_staff_eval_marks.brand | foms/services/ai_staff/evals_marks.py |  |  |  |
| ai_staff_eval_marks.draft | foms/services/ai_staff/evals_marks.py |  |  |  |
| ai_staff_eval_marks.handoff_reason | foms/services/ai_staff/evals_marks.py |  |  |  |
| ai_staff_eval_marks.judge_why | foms/services/ai_staff/evals_marks.py |  |  |  |
| ai_staff_eval_marks.judge_votes | foms/services/ai_staff/evals_marks.py |  |  |  |
| ai_staff_eval_marks.tries | foms/services/ai_staff/evals_marks.py |  |  |  |
| ai_staff_eval_marks.fail_kind | foms/services/ai_staff/evals_marks.py |  |  |  |
| ai_staff_eval_marks.graded_by | foms/services/ai_staff/evals_marks.py |  |  |  |
| ai_staff_eval_marks.graded_at | foms/services/ai_staff/evals_marks.py |  |  |  |
| ai_staff_eval_marks.created_at | foms/services/ai_staff/evals_marks.py |  |  |  |
| cs_agent_turns.handoff | foms/services/ai_staff/evals_marks.py, foms/services/ai_staff/runs.py, foms/services/cs_agent/drafting.py, foms/services/cs_agent/handoff_send.py, foms/services/cs_agent/rewrite.py |  |  |  |
| cs_agent_turns.handoff_reason | foms/services/ai_staff/evals_marks.py, foms/services/cs_agent/drafting.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/handoff_learning_resort.py, foms/services/cs_agent/handoff_send.py, foms/services/cs_agent/send_record.py |  |  |  |
| ai_agent_runs.id | foms/services/ai_staff/metrics.py, foms/services/ai_staff/runs.py |  |  |  |
| ai_agent_runs.agent | foms/services/ai_staff/metrics.py, foms/services/ai_staff/runs.py |  |  |  |
| ai_agent_runs.started_at | foms/services/ai_staff/metrics.py, foms/services/ai_staff/runs.py |  |  |  |
| ai_agent_runs.total_ms | foms/services/ai_staff/metrics.py, foms/services/ai_staff/runs.py |  |  |  |
| ai_agent_runs.proposals | foms/services/ai_staff/metrics.py, foms/services/ai_staff/runs.py |  |  |  |
| cs_agent_turns.cost_usd | foms/services/ai_staff/metrics.py, foms/services/cs_agent/drafting.py, foms/services/cs_agent/photo_step.py |  |  |  |
| cs_agent_turns.latency_ms | foms/services/ai_staff/metrics.py, foms/services/ai_staff/runs.py, foms/services/cs_agent/drafting.py, foms/services/cs_agent/metrics.py, foms/services/cs_agent/photo_desc.py, foms/services/cs_agent/photo_step.py |  |  |  |
| cs_agent_turns.updated_at | foms/services/ai_staff/metrics.py, foms/services/ai_staff/runs.py, foms/services/cs_agent/case_memory.py, foms/services/cs_agent/drafting.py, foms/services/cs_agent/edit_detail.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/handoff_send.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/realtime.py, foms/services/cs_agent/rewrite.py, foms/services/cs_agent/send_flow.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/turns.py |  |  |  |
| erp_action_proposals.id | foms/services/ai_staff/metrics.py, foms/services/ai_staff/runs.py, foms/services/ai_staff/sweeps.py, foms/services/cs_agent/send_view.py, foms/services/cs_agent/wam_functions.py |  |  |  |
| erp_action_proposals.action | foms/services/ai_staff/metrics.py, foms/services/ai_staff/runs.py, foms/services/ai_staff/sweeps.py, foms/services/cs_agent/send_view.py |  |  |  |
| erp_action_proposals.proposed_by | foms/services/ai_staff/metrics.py, foms/services/ai_staff/runs.py, foms/services/ai_staff/sweeps.py, foms/services/cs_agent/send_view.py |  |  |  |
| erp_action_proposals.created_at | foms/services/ai_staff/metrics.py, foms/services/ai_staff/runs.py |  |  |  |
| ai_agent_runs.source_kind | foms/services/ai_staff/runs.py |  |  |  |
| ai_agent_runs.source_ref | foms/services/ai_staff/runs.py |  |  |  |
| ai_agent_runs.steps | foms/services/ai_staff/runs.py |  |  |  |
| ai_agent_runs.outcome | foms/services/ai_staff/runs.py |  |  |  |
| cs_agent_turns.model | foms/services/ai_staff/runs.py, foms/services/cs_agent/drafting.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/photo_learning.py |  |  |  |
| cs_agent_turns.error_code | foms/services/ai_staff/runs.py, foms/services/cs_agent/drafting.py, foms/services/cs_agent/drafting_pass.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/handoff_send.py, foms/services/cs_agent/metrics.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/realtime.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/turns.py |  |  |  |
| cs_agent_turns.sent_by_user_id | foms/services/ai_staff/runs.py, foms/services/cs_agent/edit_detail.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/weekly_fix.py |  |  |  |
| erp_action_proposals.order_id | foms/services/ai_staff/runs.py, foms/services/ai_staff/sweeps.py, foms/services/cs_agent/send_view.py |  |  |  |
| erp_action_proposals.level | foms/services/ai_staff/runs.py, foms/services/ai_staff/sweeps.py |  |  |  |
| erp_action_proposals.status | foms/services/ai_staff/runs.py, foms/services/ai_staff/sweeps.py, foms/services/cs_agent/send_view.py |  |  |  |
| erp_action_proposals.source_kind | foms/services/ai_staff/runs.py, foms/services/ai_staff/sweeps.py, foms/services/cs_agent/send_view.py |  |  |  |
| erp_action_proposals.source_ref | foms/services/ai_staff/runs.py, foms/services/ai_staff/sweeps.py, foms/services/cs_agent/send_view.py |  |  |  |
| erp_action_proposals.decided_at | foms/services/ai_staff/runs.py |  |  |  |
| erp_action_proposals.error_code | foms/services/ai_staff/runs.py |  |  |  |
| users.id | foms/services/ai_staff/runs.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/staff_alert.py, foms/services/cs_agent/wam_functions.py |  |  |  |
| users.name | foms/services/ai_staff/runs.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/quote_check.py, foms/services/drawing_agent_account.py |  |  |  |
| users.created_at | foms/services/ai_staff/runs.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/staff_alert.py |  |  |  |
| erp_action_proposals.params | foms/services/ai_staff/sweeps.py, foms/services/cs_agent/send_view.py |  |  |  |
| erp_action_proposals.reason | foms/services/ai_staff/sweeps.py, foms/services/cs_agent/wam_functions.py |  |  |  |
| erp_action_proposals.evidence | foms/services/ai_staff/sweeps.py |  |  |  |
| erp_action_proposals.expires_at | foms/services/ai_staff/sweeps.py, foms/services/cs_agent/send_view.py |  |  |  |
| orders.id | foms/services/ai_staff/sweeps.py, foms/services/cs_agent/graft_step.py, foms/services/cs_agent/order_find.py, foms/services/cs_agent/send_view.py, foms/services/drawing_agent_digest.py, foms/services/drawing_agent_notes.py |  |  |  |
| orders.status | foms/services/ai_staff/sweeps.py, foms/services/cs_agent/order_find.py, foms/services/cs_agent/send_view.py, foms/services/drawing_agent_notes.py |  |  |  |
| orders.is_self_measurement | foms/services/ai_staff/sweeps.py |  |  |  |
| orders.partner_org_id | foms/services/ai_staff/sweeps.py |  |  |  |
| orders.is_erp_order | foms/services/ai_staff/sweeps.py, foms/services/cs_agent/order_find.py |  |  |  |
| orders.erp_measurement_date | foms/services/ai_staff/sweeps.py |  |  |  |
| orders.erp_construction_date | foms/services/ai_staff/sweeps.py |  |  |  |
| orders.erp_stage_code | foms/services/ai_staff/sweeps.py, foms/services/cs_agent/order_find.py |  |  |  |
| orders.erp_stage_updated_at | foms/services/ai_staff/sweeps.py |  |  |  |
| order_schedule_dates.id | foms/services/ai_staff/sweeps.py |  |  |  |
| order_schedule_dates.order_id | foms/services/ai_staff/sweeps.py |  |  |  |
| order_schedule_dates.kind | foms/services/ai_staff/sweeps.py |  |  |  |
| order_schedule_dates.date | foms/services/ai_staff/sweeps.py |  |  |  |
| cs_agent_turns.edit_detail_masked | foms/services/cs_agent/case_material.py, foms/services/cs_agent/edit_detail.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/send_flow.py, foms/services/cs_agent/weekly_fix.py |  |  |  |
| cs_agent_turn_photos.id | foms/services/cs_agent/case_material.py, foms/services/cs_agent/edit_detail.py, foms/services/cs_agent/photo_desc.py, foms/services/cs_agent/photo_purge.py, foms/services/cs_agent/weekly_fix.py |  |  |  |
| cs_agent_turn_photos.turn_id | foms/services/cs_agent/case_material.py, foms/services/cs_agent/edit_detail.py, foms/services/cs_agent/photo_desc.py, foms/services/cs_agent/weekly_fix.py |  |  |  |
| cs_agent_turn_photos.seq | foms/services/cs_agent/case_material.py, foms/services/cs_agent/edit_detail.py, foms/services/cs_agent/weekly_fix.py |  |  |  |
| cs_agent_turn_photos.desc_state | foms/services/cs_agent/case_material.py, foms/services/cs_agent/edit_detail.py, foms/services/cs_agent/photo_desc.py, foms/services/cs_agent/weekly_fix.py |  |  |  |
| cs_agent_turn_photos.desc_masked | foms/services/cs_agent/case_material.py, foms/services/cs_agent/photo_desc.py, foms/services/cs_agent/weekly_fix.py |  |  |  |
| cs_agent_turn_photos.created_at | foms/services/cs_agent/case_material.py, foms/services/cs_agent/edit_detail.py, foms/services/cs_agent/photo_desc.py, foms/services/cs_agent/photo_purge.py |  |  |  |
| cs_agent_chats.id | foms/services/cs_agent/case_memory.py, foms/services/cs_agent/drafting.py, foms/services/cs_agent/image_preread.py, foms/services/cs_agent/realtime.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_chats.chat_id | foms/services/cs_agent/case_memory.py, foms/services/cs_agent/drafting.py, foms/services/cs_agent/image_preread.py, foms/services/cs_agent/loop.py, foms/services/cs_agent/realtime.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_chats.brand | foms/services/cs_agent/case_memory.py, foms/services/cs_agent/drafting.py, foms/services/cs_agent/image_preread.py, foms/services/cs_agent/loop.py, foms/services/cs_agent/realtime.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_chats.last_user_message_id | foms/services/cs_agent/case_memory.py, foms/services/cs_agent/drafting.py, foms/services/cs_agent/realtime.py, foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_chats.last_answer_at | foms/services/cs_agent/case_memory.py, foms/services/cs_agent/drafting.py, foms/services/cs_agent/image_preread.py, foms/services/cs_agent/realtime.py, foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_chats.created_at | foms/services/cs_agent/case_memory.py, foms/services/cs_agent/image_preread.py, foms/services/cs_agent/loop.py, foms/services/cs_agent/realtime.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_chats.updated_at | foms/services/cs_agent/case_memory.py, foms/services/cs_agent/drafting.py, foms/services/cs_agent/loop.py, foms/services/cs_agent/realtime.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_messages.id | foms/services/cs_agent/case_memory.py, foms/services/cs_agent/image_preread.py, foms/services/cs_agent/realtime.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_messages.chat_id | foms/services/cs_agent/case_memory.py, foms/services/cs_agent/image_preread.py, foms/services/cs_agent/metrics.py, foms/services/cs_agent/realtime.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_messages.message_id | foms/services/cs_agent/case_memory.py, foms/services/cs_agent/image_preread.py, foms/services/cs_agent/metrics.py, foms/services/cs_agent/realtime.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_messages.brand | foms/services/cs_agent/case_memory.py, foms/services/cs_agent/image_preread.py, foms/services/cs_agent/metrics.py, foms/services/cs_agent/realtime.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_messages.person_type | foms/services/cs_agent/case_memory.py, foms/services/cs_agent/image_preread.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_messages.created_at | foms/services/cs_agent/case_memory.py, foms/services/cs_agent/image_preread.py, foms/services/cs_agent/metrics.py, foms/services/cs_agent/realtime.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_messages.is_private | foms/services/cs_agent/case_memory.py, foms/services/cs_agent/image_preread.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_messages.is_log | foms/services/cs_agent/case_memory.py, foms/services/cs_agent/image_preread.py, foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_messages.has_file | foms/services/cs_agent/case_memory.py, foms/services/cs_agent/image_preread.py, foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_messages.is_code_message | foms/services/cs_agent/case_memory.py, foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_turns.judgment | foms/services/cs_agent/case_memory.py |  |  |  |
| cs_agent_turns.sent_message_id | foms/services/cs_agent/case_memory.py |  |  |  |
| cs_agent_chats.last_user_at | foms/services/cs_agent/drafting.py, foms/services/cs_agent/image_preread.py, foms/services/cs_agent/realtime.py, foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_turns.attempts | foms/services/cs_agent/drafting.py, foms/services/cs_agent/realtime.py, foms/services/cs_agent/turns.py |  |  |  |
| cs_agent_turns.intent | foms/services/cs_agent/drafting.py, foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/weekly_fix.py |  |  |  |
| cs_agent_turns.effort | foms/services/cs_agent/drafting.py, foms/services/cs_agent/handoff_learning.py |  |  |  |
| cs_agent_turns.input_tokens | foms/services/cs_agent/drafting.py, foms/services/cs_agent/photo_step.py |  |  |  |
| cs_agent_turns.output_tokens | foms/services/cs_agent/drafting.py, foms/services/cs_agent/photo_step.py |  |  |  |
| cs_agent_turns.cache_read_tokens | foms/services/cs_agent/drafting.py, foms/services/cs_agent/photo_step.py |  |  |  |
| cs_agent_turns.cache_write_tokens | foms/services/cs_agent/drafting.py, foms/services/cs_agent/photo_step.py |  |  |  |
| cs_agent_turns.fallback_used | foms/services/cs_agent/drafting.py |  |  |  |
| cs_agent_turns.quote_lines | foms/services/cs_agent/drafting.py, foms/services/cs_agent/drafting_pass.py, foms/services/cs_agent/handoff_send.py, foms/services/cs_agent/missing_products.py, foms/services/cs_agent/rewrite.py, foms/services/cs_agent/send_flow.py |  |  |  |
| cs_agent_turns.send_started_at | foms/services/cs_agent/edit_detail.py, foms/services/cs_agent/send_record.py |  |  |  |
| cs_agent_turns.sent_at | foms/services/cs_agent/edit_detail.py, foms/services/cs_agent/metrics.py, foms/services/cs_agent/send_flow.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/weekly_fix.py |  |  |  |
| cs_agent_turns.edit_detail_by | foms/services/cs_agent/edit_detail.py, foms/services/cs_agent/send_flow.py |  |  |  |
| cs_agent_turns.edit_detail_at | foms/services/cs_agent/edit_detail.py, foms/services/cs_agent/send_flow.py |  |  |  |
| cs_agent_turn_photos.storage_key | foms/services/cs_agent/edit_detail.py, foms/services/cs_agent/photo_desc.py, foms/services/cs_agent/photo_purge.py |  |  |  |
| cs_agent_turn_photos.content_type | foms/services/cs_agent/edit_detail.py |  |  |  |
| cs_agent_turn_photos.bytes | foms/services/cs_agent/edit_detail.py |  |  |  |
| cs_agent_turn_photos.width | foms/services/cs_agent/edit_detail.py |  |  |  |
| cs_agent_turn_photos.height | foms/services/cs_agent/edit_detail.py |  |  |  |
| cs_agent_turn_photos.sha256 | foms/services/cs_agent/edit_detail.py |  |  |  |
| cs_agent_turn_photos.no_personal | foms/services/cs_agent/edit_detail.py, foms/services/cs_agent/photo_desc.py |  |  |  |
| cs_agent_turn_photos.uploaded_by | foms/services/cs_agent/edit_detail.py |  |  |  |
| cs_agent_turn_photos.purged_at | foms/services/cs_agent/edit_detail.py, foms/services/cs_agent/photo_desc.py, foms/services/cs_agent/photo_purge.py |  |  |  |
| brain_objects.id | foms/services/cs_agent/graft_step.py, foms/services/cs_agent/handoff_learning_day.py, foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/photo_rule_node.py |  |  |  |
| brain_objects.item_key | foms/services/cs_agent/graft_step.py, foms/services/cs_agent/handoff_learning_back.py, foms/services/cs_agent/handoff_learning_day.py, foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/handoff_learning_link_prompt.py, foms/services/cs_agent/handoff_learning_orphans.py, foms/services/cs_agent/handoff_learning_prompt.py, foms/services/cs_agent/onto_common.py, foms/services/cs_agent/onto_find.py, foms/services/cs_agent/onto_follow.py, foms/services/cs_agent/photo_learning_prompt.py, foms/services/cs_agent/photo_rule_node.py |  |  |  |
| brain_objects.brand | foms/services/cs_agent/graft_step.py, foms/services/cs_agent/handoff_learning_back.py, foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/handoff_learning_link_prompt.py, foms/services/cs_agent/handoff_learning_orphans.py, foms/services/cs_agent/handoff_learning_prompt.py, foms/services/cs_agent/onto_common.py, foms/services/cs_agent/onto_find.py, foms/services/cs_agent/onto_meaning.py, foms/services/cs_agent/photo_learning_prompt.py, foms/services/cs_agent/photo_rule_node.py |  |  |  |
| brain_objects.item_type | foms/services/cs_agent/graft_step.py, foms/services/cs_agent/handoff_learning_back.py, foms/services/cs_agent/handoff_learning_day.py, foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/handoff_learning_link_prompt.py, foms/services/cs_agent/handoff_learning_orphans.py, foms/services/cs_agent/handoff_learning_prompt.py, foms/services/cs_agent/onto_common.py, foms/services/cs_agent/onto_find.py, foms/services/cs_agent/onto_follow.py, foms/services/cs_agent/onto_meaning.py, foms/services/cs_agent/photo_learning_prompt.py, foms/services/cs_agent/photo_rule_node.py |  |  |  |
| brain_objects.name | foms/services/cs_agent/graft_step.py, foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/handoff_learning_link_prompt.py, foms/services/cs_agent/handoff_learning_prompt.py, foms/services/cs_agent/onto_common.py, foms/services/cs_agent/onto_find.py, foms/services/cs_agent/onto_follow.py, foms/services/cs_agent/photo_learning_prompt.py |  |  |  |
| brain_objects.text | foms/services/cs_agent/graft_step.py, foms/services/cs_agent/handoff_learning_back.py, foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/handoff_learning_link_prompt.py, foms/services/cs_agent/handoff_learning_prompt.py, foms/services/cs_agent/onto_common.py, foms/services/cs_agent/photo_learning_prompt.py, foms/services/cs_agent/photo_rule_node.py |  |  |  |
| brain_objects.visibility | foms/services/cs_agent/graft_step.py, foms/services/cs_agent/handoff_learning_back.py, foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/handoff_learning_link_prompt.py, foms/services/cs_agent/handoff_learning_orphans.py, foms/services/cs_agent/handoff_learning_prompt.py, foms/services/cs_agent/onto_common.py, foms/services/cs_agent/onto_find.py, foms/services/cs_agent/photo_learning_prompt.py, foms/services/cs_agent/photo_rule_node.py |  |  |  |
| cs_agent_turns.desk_manager_id | foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/weekly_fix.py |  |  |  |
| cs_agent_turns.send_state | foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/handoff_send.py, foms/services/cs_agent/metrics.py, foms/services/cs_agent/send_flow.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/send_view.py |  |  |  |
| system_settings.updated_at | foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/loop.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/turns.py, foms/services/drawing_agent_notes.py |  |  |  |
| users.role | foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/staff_alert.py, foms/services/drawing_agent_account.py |  |  |  |
| users.is_active | foms/services/cs_agent/handoff_learning.py, foms/services/cs_agent/staff_alert.py, foms/services/drawing_agent_account.py |  |  |  |
| brain_links.from_key | foms/services/cs_agent/handoff_learning_back.py, foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/handoff_learning_orphans.py, foms/services/cs_agent/onto_common.py, foms/services/cs_agent/onto_find.py, foms/services/cs_agent/onto_follow.py, foms/services/cs_agent/onto_wide.py |  |  |  |
| brain_links.to_key | foms/services/cs_agent/handoff_learning_back.py, foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_orphans.py, foms/services/cs_agent/onto_common.py, foms/services/cs_agent/onto_find.py, foms/services/cs_agent/onto_follow.py, foms/services/cs_agent/onto_wide.py |  |  |  |
| brain_links.version | foms/services/cs_agent/handoff_learning_back.py, foms/services/cs_agent/handoff_learning_link_born.py |  |  |  |
| brain_links.recorded_at | foms/services/cs_agent/handoff_learning_back.py, foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/handoff_learning_orphans.py |  |  |  |
| brain_objects.version | foms/services/cs_agent/handoff_learning_back.py, foms/services/cs_agent/handoff_learning_day.py, foms/services/cs_agent/handoff_learning_link_born.py |  |  |  |
| brain_objects.status | foms/services/cs_agent/handoff_learning_back.py, foms/services/cs_agent/handoff_learning_day.py, foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/handoff_learning_link_prompt.py, foms/services/cs_agent/handoff_learning_orphans.py, foms/services/cs_agent/handoff_learning_prompt.py, foms/services/cs_agent/onto_common.py, foms/services/cs_agent/onto_find.py, foms/services/cs_agent/photo_learning_prompt.py, foms/services/cs_agent/photo_rule_node.py |  |  |  |
| brain_objects.recorded_at | foms/services/cs_agent/handoff_learning_back.py, foms/services/cs_agent/handoff_learning_day.py, foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/handoff_learning_orphans.py |  |  |  |
| brain_changes.id | foms/services/cs_agent/handoff_learning_backfill.py, foms/services/cs_agent/handoff_learning_day.py, foms/services/cs_agent/handoff_learning_gates.py, foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/handoff_learning_owner.py, foms/services/cs_agent/handoff_learning_place.py, foms/services/cs_agent/handoff_learning_resort.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/photo_rule_node.py |  |  |  |
| brain_changes.op | foms/services/cs_agent/handoff_learning_backfill.py, foms/services/cs_agent/handoff_learning_day.py, foms/services/cs_agent/handoff_learning_gates.py, foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/photo_rule_node.py |  |  |  |
| brain_changes.item_key | foms/services/cs_agent/handoff_learning_backfill.py, foms/services/cs_agent/handoff_learning_day.py, foms/services/cs_agent/handoff_learning_gates.py, foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/photo_rule_node.py |  |  |  |
| brain_changes.link_to | foms/services/cs_agent/handoff_learning_backfill.py, foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/photo_rule_node.py |  |  |  |
| brain_changes.item_type | foms/services/cs_agent/handoff_learning_backfill.py, foms/services/cs_agent/handoff_learning_day.py, foms/services/cs_agent/handoff_learning_gates.py, foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/photo_rule_node.py |  |  |  |
| brain_changes.reason | foms/services/cs_agent/handoff_learning_backfill.py, foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_resort.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/photo_rule_node.py |  |  |  |
| brain_changes.evidence | foms/services/cs_agent/handoff_learning_backfill.py, foms/services/cs_agent/handoff_learning_gates.py, foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/handoff_learning_resort.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/photo_rule_node.py |  |  |  |
| brain_changes.status | foms/services/cs_agent/handoff_learning_backfill.py, foms/services/cs_agent/handoff_learning_day.py, foms/services/cs_agent/handoff_learning_gates.py, foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/handoff_learning_resort.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/photo_rule_node.py |  |  |  |
| brain_changes.proposed_by | foms/services/cs_agent/handoff_learning_backfill.py, foms/services/cs_agent/handoff_learning_gates.py, foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/photo_learning.py |  |  |  |
| brain_changes.created_at | foms/services/cs_agent/handoff_learning_backfill.py, foms/services/cs_agent/handoff_learning_day.py, foms/services/cs_agent/handoff_learning_link_born.py |  |  |  |
| brain_changes.decided_action | foms/services/cs_agent/handoff_learning_backfill.py, foms/services/cs_agent/handoff_learning_gates.py, foms/services/cs_agent/handoff_learning_link.py |  |  |  |
| brain_changes.fields | foms/services/cs_agent/handoff_learning_day.py, foms/services/cs_agent/handoff_learning_gates.py, foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/handoff_learning_place.py, foms/services/cs_agent/handoff_learning_resort.py, foms/services/cs_agent/photo_learning.py |  |  |  |
| brain_changes.decided_by | foms/services/cs_agent/handoff_learning_day.py |  |  |  |
| brain_changes.decided_at | foms/services/cs_agent/handoff_learning_day.py, foms/services/cs_agent/handoff_learning_gates.py, foms/services/cs_agent/handoff_learning_place.py |  |  |  |
| brain_objects.created_by | foms/services/cs_agent/handoff_learning_day.py, foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_link_born.py |  |  |  |
| brain_objects.change_id | foms/services/cs_agent/handoff_learning_day.py, foms/services/cs_agent/handoff_learning_link_born.py |  |  |  |
| brain_changes.brand | foms/services/cs_agent/handoff_learning_gates.py, foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/handoff_learning_place.py, foms/services/cs_agent/handoff_learning_resort.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/photo_rule_node.py |  |  |  |
| brain_changes.layer | foms/services/cs_agent/handoff_learning_gates.py, foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/photo_learning.py, foms/services/cs_agent/photo_rule_node.py |  |  |  |
| brain_changes.base_version | foms/services/cs_agent/handoff_learning_gates.py, foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/photo_learning.py |  |  |  |
| brain_changes.action | foms/services/cs_agent/handoff_learning_gates.py, foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_link_born.py |  |  |  |
| security_logs.timestamp | foms/services/cs_agent/handoff_learning_gates.py |  |  |  |
| cs_agent_learn_held.id | foms/services/cs_agent/handoff_learning_held.py |  |  |  |
| cs_agent_learn_held.brand | foms/services/cs_agent/handoff_learning_held.py |  |  |  |
| cs_agent_learn_held.title | foms/services/cs_agent/handoff_learning_held.py |  |  |  |
| cs_agent_learn_held.text | foms/services/cs_agent/handoff_learning_held.py |  |  |  |
| cs_agent_learn_held.chat_ids | foms/services/cs_agent/handoff_learning_held.py |  |  |  |
| cs_agent_learn_held.turn_ids | foms/services/cs_agent/handoff_learning_held.py |  |  |  |
| cs_agent_learn_held.evidence | foms/services/cs_agent/handoff_learning_held.py |  |  |  |
| cs_agent_learn_held.state | foms/services/cs_agent/handoff_learning_held.py |  |  |  |
| cs_agent_learn_held.first_seen | foms/services/cs_agent/handoff_learning_held.py |  |  |  |
| cs_agent_learn_held.last_seen | foms/services/cs_agent/handoff_learning_held.py |  |  |  |
| brain_changes.link_kind | foms/services/cs_agent/handoff_learning_link.py |  |  |  |
| brain_changes.link_from | foms/services/cs_agent/handoff_learning_link.py |  |  |  |
| brain_links.kind | foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/onto_common.py, foms/services/cs_agent/onto_find.py, foms/services/cs_agent/onto_follow.py |  |  |  |
| brain_links.payload | foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/onto_common.py, foms/services/cs_agent/onto_find.py, foms/services/cs_agent/onto_follow.py |  |  |  |
| brain_links.valid_to | foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_link_born.py |  |  |  |
| brain_links.created_by | foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_link_born.py |  |  |  |
| brain_objects.payload | foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/handoff_learning_link_prompt.py, foms/services/cs_agent/handoff_learning_prompt.py, foms/services/cs_agent/onto_common.py, foms/services/cs_agent/onto_find.py, foms/services/cs_agent/onto_follow.py, foms/services/cs_agent/photo_learning_prompt.py |  |  |  |
| brain_objects.valid_to | foms/services/cs_agent/handoff_learning_link.py, foms/services/cs_agent/handoff_learning_link_born.py |  |  |  |
| brain_changes.rollback_of_version | foms/services/cs_agent/handoff_learning_link_born.py |  |  |  |
| brain_links.id | foms/services/cs_agent/handoff_learning_link_born.py |  |  |  |
| brain_links.change_id | foms/services/cs_agent/handoff_learning_link_born.py |  |  |  |
| brain_objects.layer | foms/services/cs_agent/handoff_learning_link_born.py, foms/services/cs_agent/photo_rule_node.py |  |  |  |
| cs_agent_image_reads.id | foms/services/cs_agent/handoff_learning_photos.py, foms/services/cs_agent/image_preread.py, foms/services/cs_agent/image_store.py, foms/services/cs_agent/image_summaries.py, foms/services/cs_agent/photo_step.py |  |  |  |
| cs_agent_image_reads.brand | foms/services/cs_agent/handoff_learning_photos.py, foms/services/cs_agent/image_preread.py, foms/services/cs_agent/photo_step.py |  |  |  |
| cs_agent_image_reads.chat_id | foms/services/cs_agent/handoff_learning_photos.py, foms/services/cs_agent/image_preread.py, foms/services/cs_agent/image_store.py, foms/services/cs_agent/photo_step.py |  |  |  |
| cs_agent_image_reads.message_id | foms/services/cs_agent/handoff_learning_photos.py, foms/services/cs_agent/image_preread.py, foms/services/cs_agent/image_store.py, foms/services/cs_agent/image_summaries.py, foms/services/cs_agent/photo_step.py |  |  |  |
| cs_agent_image_reads.file_index | foms/services/cs_agent/handoff_learning_photos.py, foms/services/cs_agent/image_store.py, foms/services/cs_agent/photo_step.py |  |  |  |
| cs_agent_image_reads.sha256 | foms/services/cs_agent/handoff_learning_photos.py, foms/services/cs_agent/image_store.py, foms/services/cs_agent/image_summaries.py |  |  |  |
| cs_agent_image_reads.state | foms/services/cs_agent/handoff_learning_photos.py, foms/services/cs_agent/image_store.py, foms/services/cs_agent/image_summaries.py, foms/services/cs_agent/photo_step.py |  |  |  |
| cs_agent_image_reads.skip_code | foms/services/cs_agent/handoff_learning_photos.py, foms/services/cs_agent/image_store.py, foms/services/cs_agent/photo_step.py |  |  |  |
| cs_agent_image_reads.result | foms/services/cs_agent/handoff_learning_photos.py, foms/services/cs_agent/image_preread.py, foms/services/cs_agent/image_store.py, foms/services/cs_agent/image_summaries.py, foms/services/cs_agent/photo_step.py |  |  |  |
| brain_changes.reject_code | foms/services/cs_agent/handoff_learning_place.py |  |  |  |
| cs_agent_turns.memo_message_id | foms/services/cs_agent/handoff_send.py, foms/services/cs_agent/realtime.py, foms/services/cs_agent/rewrite.py, foms/services/cs_agent/send_flow.py, foms/services/cs_agent/send_record.py, foms/services/cs_agent/send_view.py |  |  |  |
| cs_agent_turns.click_ms | foms/services/cs_agent/handoff_send.py, foms/services/cs_agent/metrics.py, foms/services/cs_agent/send_flow.py, foms/services/cs_agent/send_record.py |  |  |  |
| cs_agent_image_reads.created_at | foms/services/cs_agent/image_preread.py, foms/services/cs_agent/image_store.py, foms/services/cs_agent/photo_step.py |  |  |  |
| cs_agent_image_reads.confidence | foms/services/cs_agent/image_store.py, foms/services/cs_agent/photo_step.py |  |  |  |
| cs_agent_image_reads.personal_codes | foms/services/cs_agent/image_store.py |  |  |  |
| cs_agent_image_reads.model | foms/services/cs_agent/image_store.py |  |  |  |
| cs_agent_image_reads.effort | foms/services/cs_agent/image_store.py |  |  |  |
| cs_agent_image_reads.input_tokens | foms/services/cs_agent/image_store.py, foms/services/cs_agent/photo_step.py |  |  |  |
| cs_agent_image_reads.output_tokens | foms/services/cs_agent/image_store.py, foms/services/cs_agent/photo_step.py |  |  |  |
| cs_agent_image_reads.cost_usd | foms/services/cs_agent/image_store.py, foms/services/cs_agent/photo_step.py |  |  |  |
| cs_agent_image_reads.latency_ms | foms/services/cs_agent/image_store.py, foms/services/cs_agent/photo_step.py |  |  |  |
| cs_agent_image_reads.attempts | foms/services/cs_agent/image_store.py |  |  |  |
| cs_agent_image_reads.claim_owner | foms/services/cs_agent/image_store.py |  |  |  |
| cs_agent_image_reads.claim_expires_at | foms/services/cs_agent/image_store.py |  |  |  |
| cs_agent_image_reads.turn_id | foms/services/cs_agent/image_store.py, foms/services/cs_agent/image_summaries.py, foms/services/cs_agent/photo_step.py |  |  |  |
| cs_agent_image_reads.read_at | foms/services/cs_agent/image_store.py |  |  |  |
| system_setting_receipts.id | foms/services/cs_agent/knowledge.py, foms/services/cs_agent/panel.py |  |  |  |
| system_setting_receipts.read_receipt_id | foms/services/cs_agent/knowledge.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/settings.py |  |  |  |
| system_setting_receipts.actor_user_id | foms/services/cs_agent/knowledge.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/settings.py |  |  |  |
| system_setting_receipts.setting_key | foms/services/cs_agent/knowledge.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/settings.py |  |  |  |
| system_setting_receipts.policy_id | foms/services/cs_agent/knowledge.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/settings.py |  |  |  |
| system_setting_receipts.idempotency_key | foms/services/cs_agent/knowledge.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/settings.py |  |  |  |
| system_setting_receipts.request_hash | foms/services/cs_agent/knowledge.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/settings.py |  |  |  |
| system_setting_receipts.response_status | foms/services/cs_agent/knowledge.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/settings.py |  |  |  |
| system_setting_receipts.response_body | foms/services/cs_agent/knowledge.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/settings.py |  |  |  |
| system_setting_receipts.resulting_version | foms/services/cs_agent/knowledge.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/settings.py |  |  |  |
| system_setting_receipts.expires_at | foms/services/cs_agent/knowledge.py, foms/services/cs_agent/panel.py, foms/services/cs_agent/settings.py |  |  |  |
| system_setting_receipts.created_at | foms/services/cs_agent/knowledge.py, foms/services/cs_agent/panel.py |  |  |  |
| cs_agent_chats.chat_state | foms/services/cs_agent/loop.py, foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_chats.state_at | foms/services/cs_agent/loop.py, foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_turns.placed_at | foms/services/cs_agent/metrics.py |  |  |  |
| orders.customer_name | foms/services/cs_agent/order_find.py |  |  |  |
| orders.address | foms/services/cs_agent/order_find.py |  |  |  |
| orders.product | foms/services/cs_agent/order_find.py, foms/services/drawing_agent_digest.py |  |  |  |
| orders.erp_phone_digits | foms/services/cs_agent/order_find.py |  |  |  |
| orders.as_axis_status | foms/services/cs_agent/order_find.py |  |  |  |
| notifications.id | foms/services/cs_agent/panel.py, foms/services/cs_agent/report.py, foms/services/cs_agent/staff_alert.py, foms/services/drawing_agent_notes.py |  |  |  |
| notifications.notification_type | foms/services/cs_agent/panel.py, foms/services/cs_agent/report.py, foms/services/cs_agent/staff_alert.py, foms/services/drawing_agent_notes.py |  |  |  |
| notifications.target_type | foms/services/cs_agent/panel.py, foms/services/cs_agent/report.py, foms/services/cs_agent/staff_alert.py |  |  |  |
| notifications.title | foms/services/cs_agent/panel.py, foms/services/cs_agent/report.py, foms/services/cs_agent/staff_alert.py, foms/services/drawing_agent_notes.py |  |  |  |
| notifications.message | foms/services/cs_agent/panel.py, foms/services/cs_agent/report.py, foms/services/cs_agent/staff_alert.py, foms/services/drawing_agent_notes.py |  |  |  |
| notifications.created_at | foms/services/cs_agent/panel.py, foms/services/cs_agent/report.py, foms/services/cs_agent/staff_alert.py, foms/services/drawing_agent_notes.py |  |  |  |
| side_effect_worker_heartbeats.last_heartbeat_at | foms/services/cs_agent/panel.py |  |  |  |
| side_effect_worker_heartbeats.metadata_json | foms/services/cs_agent/panel.py, foms/services/cs_agent/report.py |  |  |  |
| side_effect_worker_heartbeats.updated_at | foms/services/cs_agent/panel.py |  |  |  |
| cs_agent_turn_photos.desc_at | foms/services/cs_agent/photo_desc.py |  |  |  |
| cs_agent_messages.inbound_log_id | foms/services/cs_agent/realtime.py, foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_turns.waiting_since | foms/services/cs_agent/realtime.py, foms/services/cs_agent/send_record.py |  |  |  |
| channel_webhook_jobs.id | foms/services/cs_agent/report.py |  |  |  |
| channel_webhook_jobs.status | foms/services/cs_agent/report.py |  |  |  |
| channel_webhook_jobs.created_at | foms/services/cs_agent/report.py |  |  |  |
| notifications.order_id | foms/services/cs_agent/report.py, foms/services/cs_agent/staff_alert.py, foms/services/drawing_agent_notes.py |  |  |  |
| notifications.target_role | foms/services/cs_agent/report.py |  |  |  |
| notifications.is_urgent | foms/services/cs_agent/report.py, foms/services/cs_agent/staff_alert.py |  |  |  |
| notifications.is_read | foms/services/cs_agent/report.py, foms/services/cs_agent/staff_alert.py |  |  |  |
| cs_agent_turns.send_error | foms/services/cs_agent/rewrite.py, foms/services/cs_agent/send_flow.py, foms/services/cs_agent/send_record.py |  |  |  |
| cs_agent_turns.rewrite_state | foms/services/cs_agent/rewrite.py, foms/services/cs_agent/send_flow.py, foms/services/cs_agent/send_record.py |  |  |  |
| cs_agent_turns.rewrite_note_masked | foms/services/cs_agent/rewrite.py, foms/services/cs_agent/send_flow.py |  |  |  |
| cs_agent_turns.rewrite_requested_at | foms/services/cs_agent/rewrite.py, foms/services/cs_agent/send_flow.py |  |  |  |
| cs_agent_turns.rewrite_count | foms/services/cs_agent/rewrite.py, foms/services/cs_agent/send_flow.py |  |  |  |
| cs_agent_chats.channel_id | foms/services/cs_agent/send_record.py, foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_messages.promise_kind | foms/services/cs_agent/send_record.py, foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_messages.promise_due_at | foms/services/cs_agent/send_record.py, foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_messages.promise_rule | foms/services/cs_agent/send_record.py, foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_messages.source | foms/services/cs_agent/send_record.py, foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_turns.edit_ratio | foms/services/cs_agent/send_record.py |  |  |  |
| notifications.target_user_id | foms/services/cs_agent/staff_alert.py |  |  |  |
| notifications.read_at | foms/services/cs_agent/staff_alert.py |  |  |  |
| notification_push_subscriptions.id | foms/services/cs_agent/staff_alert.py |  |  |  |
| notification_push_subscriptions.user_id | foms/services/cs_agent/staff_alert.py |  |  |  |
| notification_push_subscriptions.revoked_at | foms/services/cs_agent/staff_alert.py |  |  |  |
| notification_push_subscriptions.created_at | foms/services/cs_agent/staff_alert.py |  |  |  |
| notification_user_states.id | foms/services/cs_agent/staff_alert.py |  |  |  |
| notification_user_states.notification_id | foms/services/cs_agent/staff_alert.py |  |  |  |
| notification_user_states.user_id | foms/services/cs_agent/staff_alert.py |  |  |  |
| notification_user_states.read_at | foms/services/cs_agent/staff_alert.py |  |  |  |
| notification_user_states.created_at | foms/services/cs_agent/staff_alert.py |  |  |  |
| users.team | foms/services/cs_agent/staff_alert.py, foms/services/drawing_agent_account.py |  |  |  |
| users.partner_org_id | foms/services/cs_agent/staff_alert.py |  |  |  |
| channel_inbound_event_logs.id | foms/services/cs_agent/state_store.py |  |  |  |
| channel_inbound_event_logs.raw_payload | foms/services/cs_agent/state_store.py |  |  |  |
| channel_inbound_event_logs.source_chat_id | foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_chats.last_answer_message_id | foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_messages.is_closing | foms/services/cs_agent/state_store.py |  |  |  |
| cs_agent_turns.claim_expires_at | foms/services/cs_agent/turns.py |  |  |  |
| erp_action_proposals.base_version | foms/services/cs_agent/wam_functions.py |  |  |  |
| users.username | foms/services/drawing_agent_account.py |  |  |  |
| users.password | foms/services/drawing_agent_account.py |  |  |  |
| drawing_part_memory.id | foms/services/drawing_agent_digest.py, foms/services/drawing_agent_notes.py |  |  |  |
| drawing_part_memory.order_id | foms/services/drawing_agent_digest.py, foms/services/drawing_agent_notes.py |  |  |  |
| drawing_part_memory.asset_key | foms/services/drawing_agent_digest.py, foms/services/drawing_agent_notes.py |  |  |  |
| drawing_part_memory.feat | foms/services/drawing_agent_digest.py, foms/services/drawing_agent_notes.py |  |  |  |
| drawing_part_memory.feat_v | foms/services/drawing_agent_digest.py, foms/services/drawing_agent_notes.py |  |  |  |
| drawing_part_memory.ai | foms/services/drawing_agent_digest.py, foms/services/drawing_agent_notes.py |  |  |  |
| drawing_part_memory.conf | foms/services/drawing_agent_digest.py |  |  |  |
| drawing_part_memory.head | foms/services/drawing_agent_digest.py |  |  |  |
| drawing_part_memory.label | foms/services/drawing_agent_digest.py, foms/services/drawing_agent_notes.py |  |  |  |
| drawing_part_memory.src | foms/services/drawing_agent_digest.py, foms/services/drawing_agent_notes.py |  |  |  |
| drawing_part_memory.active | foms/services/drawing_agent_digest.py, foms/services/drawing_agent_notes.py |  |  |  |
| drawing_part_memory.created_by | foms/services/drawing_agent_digest.py |  |  |  |
| drawing_part_memory.updated_by | foms/services/drawing_agent_digest.py, foms/services/drawing_agent_notes.py |  |  |  |
| drawing_part_memory.updated_at | foms/services/drawing_agent_digest.py, foms/services/drawing_agent_notes.py |  |  |  |
| orders.structured_data | foms/services/drawing_agent_digest.py, foms/services/drawing_agent_notes.py |  |  |  |
| drawing_part_memory.created_at | foms/services/drawing_agent_notes.py |  |  |  |
| notifications.target_team | foms/services/drawing_agent_notes.py |  |  |  |
| notifications.created_by_user_id | foms/services/drawing_agent_notes.py |  |  |  |
| notifications.created_by_name | foms/services/drawing_agent_notes.py |  |  |  |
| orders.created_at | foms/services/drawing_agent_notes.py |  |  |  |
