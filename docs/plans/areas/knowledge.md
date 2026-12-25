# 기능 목록: 회사 지식

`tools/qa/feature_list.py` 가 뽑는다. 손으로는 '새 위치'와 '확인' 칸만 채운다.

## 주소 (57)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| GET /brain | foms/web/brain.py:303 | 표 order_assignments, order_freelancer_links, orders, system_settings |  |  |
| GET /brain/items/<path:key> | foms/web/brain.py:346 | 표 order_assignments, system_settings, users |  |  |
| GET /brain/ask | foms/web/brain.py:386 | 표 order_assignments, system_settings |  |  |
| GET /brain/requests/<int:request_id> | foms/web/brain.py:400 | 표 order_assignments, system_settings |  |  |
| GET /api/brain/search | foms/api/brain.py:103 | 표 users |  |  |
| GET /api/brain/table | foms/api/brain.py:110 | 표 users |  |  |
| GET /api/brain/table/export.csv | foms/api/brain.py:121 | 저장 · 표 security_logs, users |  |  |
| GET /api/brain/items/<path:key> | foms/api/brain.py:165 | 표 system_settings, users |  |  |
| GET /api/brain/items/<path:key>/usage | foms/api/brain.py:180 | 표 cs_agent_turns, order_assignments, orders, system_settings, users |  |  |
| GET /api/brain/type-map | foms/api/brain.py:188 | |  |  |
| GET /api/brain/releases | foms/api/brain.py:194 | |  |  |
| GET /api/brain/releases/<int:number> | foms/api/brain.py:201 | |  |  |
| GET /api/brain/around | foms/api/brain.py:207 | |  |  |
| GET /api/brain/points | foms/api/brain.py:218 | |  |  |
| GET /api/brain/quality | foms/api/brain.py:224 | |  |  |
| GET /api/brain/ontology | foms/api/brain.py:230 | 표 system_settings |  |  |
| GET /api/brain/ontology/erp/<kind> | foms/api/brain.py:237 | |  |  |
| GET /api/brain/ontology/types/<item_type> | foms/api/brain.py:245 | |  |  |
| GET /api/brain/inbox | foms/api/brain_review.py:153 | 표 cs_agent_learn_held, cs_agent_turns, security_logs, system_settings, users |  |  |
| GET /api/brain/inbox/count | foms/api/brain_review.py:159 | |  |  |
| GET /api/brain/recheck | foms/api/brain_review.py:166 | |  |  |
| GET /api/brain/actions | foms/api/brain_review.py:173 | |  |  |
| GET /api/brain/metrics | foms/api/brain_review.py:181 | 표 security_logs, users |  |  |
| GET /api/brain/learned | foms/api/brain_review.py:188 | |  |  |
| POST /api/brain/proposals | foms/api/brain_review.py:195 | 바깥 cs_agent/brain.py · 저장 · 표 cs_agent_learn_held, cs_agent_turns, notification_events, notification_user_states, notifications, order_freelancer_links, security_logs, system_setting_receipts, system_settings, users |  |  |
| POST /api/brain/proposals/<int:change_id>/apply | foms/api/brain_review.py:202 | 바깥 cs_agent/brain.py · 저장 · 표 cs_agent_learn_held, cs_agent_turns, notification_events, notification_user_states, notifications, order_freelancer_links, security_logs, system_setting_receipts, system_settings, users |  |  |
| POST /api/brain/proposals/<int:change_id>/reject | foms/api/brain_review.py:209 | 바깥 cs_agent/brain.py · 저장 · 표 cs_agent_learn_held, cs_agent_turns, notification_events, notification_user_states, notifications, order_freelancer_links, security_logs, system_setting_receipts, system_settings, users |  |  |
| POST /api/brain/proposals/<int:change_id>/unsure | foms/api/brain_review.py:215 | 바깥 cs_agent/brain.py · 저장 · 표 cs_agent_learn_held, cs_agent_turns, notification_events, notification_user_states, notifications, order_freelancer_links, security_logs, system_setting_receipts, system_settings, users |  |  |
| POST /api/brain/proposals/<int:change_id>/reopen | foms/api/brain_review.py:221 | 바깥 cs_agent/brain.py · 저장 · 표 cs_agent_learn_held, cs_agent_turns, notification_events, notification_user_states, notifications, order_freelancer_links, security_logs, system_setting_receipts, system_settings, users |  |  |
| POST /api/brain/proposals/group | foms/api/brain_review.py:227 | 바깥 cs_agent/brain.py · 저장 · 표 cs_agent_learn_held, cs_agent_turns, notification_events, notification_user_states, notifications, order_freelancer_links, security_logs, system_setting_receipts, system_settings, users |  |  |
| POST /api/brain/proposals/group/undo | foms/api/brain_review.py:233 | 바깥 cs_agent/brain.py · 저장 · 표 cs_agent_learn_held, cs_agent_turns, notification_events, notification_user_states, notifications, order_freelancer_links, security_logs, system_setting_receipts, system_settings, users |  |  |
| POST /api/brain/proposals/bulk-apply | foms/api/brain_review.py:239 | 바깥 cs_agent/brain.py · 저장 · 표 cs_agent_learn_held, cs_agent_turns, notification_events, notification_user_states, notifications, order_freelancer_links, security_logs, system_setting_receipts, system_settings, users |  |  |
| POST /api/brain/recheck/confirm | foms/api/brain_review.py:245 | 바깥 cs_agent/brain.py · 저장 · 표 cs_agent_learn_held, cs_agent_turns, notification_events, notification_user_states, notifications, order_freelancer_links, security_logs, system_setting_receipts, system_settings, users |  |  |
| POST /api/brain/recheck/link | foms/api/brain_review.py:251 | 바깥 cs_agent/brain.py · 저장 · 표 cs_agent_learn_held, cs_agent_turns, notification_events, notification_user_states, notifications, order_freelancer_links, security_logs, system_setting_receipts, system_settings, users |  |  |
| POST /api/brain/releases/<int:number>/rollback | foms/api/brain_review.py:257 | 바깥 cs_agent/brain.py · 저장 · 표 cs_agent_learn_held, cs_agent_turns, notification_events, notification_user_states, notifications, order_freelancer_links, security_logs, system_setting_receipts, system_settings, users |  |  |
| POST /api/brain/learned/<int:change_id>/seen | foms/api/brain_review.py:264 | 바깥 cs_agent/brain.py · 저장 · 표 cs_agent_learn_held, cs_agent_turns, notification_events, notification_user_states, notifications, order_freelancer_links, security_logs, system_setting_receipts, system_settings, users |  |  |
| POST /api/brain/learned/<int:change_id>/fix | foms/api/brain_review.py:270 | 바깥 cs_agent/brain.py · 저장 · 표 cs_agent_learn_held, cs_agent_turns, notification_events, notification_user_states, notifications, order_freelancer_links, security_logs, system_setting_receipts, system_settings, users |  |  |
| POST /api/brain/learned/<int:change_id>/undo | foms/api/brain_review.py:277 | 바깥 cs_agent/brain.py · 저장 · 표 cs_agent_learn_held, cs_agent_turns, notification_events, notification_user_states, notifications, order_freelancer_links, security_logs, system_setting_receipts, system_settings, users |  |  |
| POST /api/brain/proposals/<int:change_id>/answer | foms/api/brain_review.py:283 | 바깥 cs_agent/brain.py · 저장 · 표 cs_agent_learn_held, cs_agent_turns, notification_events, notification_user_states, notifications, order_freelancer_links, security_logs, system_setting_receipts, system_settings, users |  |  |
| POST /api/brain/proposals/<int:change_id>/pick | foms/api/brain_review.py:290 | 바깥 cs_agent/brain.py · 저장 · 표 cs_agent_learn_held, cs_agent_turns, notification_events, notification_user_states, notifications, order_freelancer_links, security_logs, system_setting_receipts, system_settings, users |  |  |
| POST /api/brain/proposals/<int:change_id>/merge-undo | foms/api/brain_review.py:296 | 바깥 cs_agent/brain.py · 저장 · 표 cs_agent_learn_held, cs_agent_turns, notification_events, notification_user_states, notifications, order_freelancer_links, security_logs, system_setting_receipts, system_settings, users |  |  |
| POST /api/brain/proposals/<int:change_id>/bundle-undo | foms/api/brain_review.py:302 | 바깥 cs_agent/brain.py · 저장 · 표 cs_agent_learn_held, cs_agent_turns, notification_events, notification_user_states, notifications, order_freelancer_links, security_logs, system_setting_receipts, system_settings, users |  |  |
| GET /api/brain/chat/state | foms/api/brain_chat.py:97 | 표 system_settings |  |  |
| POST /api/brain/chat/ask | foms/api/brain_chat.py:117 | 바깥 brain/embeddings.py, cs_agent/brain.py · 저장 · 표 notification_events, notification_user_states, notifications, order_freelancer_links, orders, security_logs, system_settings, users |  |  |
| POST /api/brain/chat/questions/<int:question_id>/feedback | foms/api/brain_chat.py:141 | 바깥 cs_agent/brain.py · 저장 · 표 notification_events, notification_user_states, notifications, order_freelancer_links, security_logs, system_settings, users |  |  |
| POST /api/brain/chat/settings | foms/api/brain_chat.py:165 | 저장 · 표 security_logs, system_settings |  |  |
| GET /api/brain/chat/history | foms/api/brain_chat.py:187 | 표 system_settings |  |  |
| GET /api/brain/chat/questions/<int:question_id> | foms/api/brain_chat.py:208 | 표 notifications, system_settings |  |  |
| POST /api/brain/chat/questions/<int:question_id>/ask-team | foms/api/brain_chat.py:228 | 대기열 push_for_notification · 저장 · 표 notification_events, notification_user_states, notifications, order_freelancer_links, system_settings, users |  |  |
| GET /api/brain/chat/tools | foms/api/brain_chat.py:254 | |  |  |
| POST /api/brain/change-requests | foms/api/brain_change_requests.py:88 | 대기열 analysis · 저장 · 표 security_logs, system_settings |  |  |
| GET /api/brain/change-requests | foms/api/brain_change_requests.py:95 | 저장 |  |  |
| GET /api/brain/change-requests/<int:request_id> | foms/api/brain_change_requests.py:102 | 저장 |  |  |
| POST /api/brain/change-requests/<int:request_id>/answer | foms/api/brain_change_requests.py:108 | 대기열 analysis · 저장 · 표 security_logs, system_settings |  |  |
| POST /api/brain/change-requests/<int:request_id>/apply | foms/api/brain_change_requests.py:115 | 바깥 cs_agent/brain.py · 저장 · 표 notification_events, notification_user_states, notifications, order_freelancer_links, security_logs, system_setting_receipts, system_settings, users |  |  |
| POST /api/brain/change-requests/<int:request_id>/discard | foms/api/brain_change_requests.py:122 | 저장 · 표 security_logs |  |  |
| POST /api/brain/change-requests/<int:request_id>/revert | foms/api/brain_change_requests.py:128 | 바깥 cs_agent/brain.py · 저장 · 표 notification_events, notification_user_states, notifications, order_freelancer_links, security_logs, system_setting_receipts, system_settings, users |  |  |

## 뒤에서 도는 일 (11)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| run_domain_side_effect_outbox.main | tools/ops/run_domain_side_effect_outbox.py:360 | 닿는 파일 foms/services/notifications/brain_ask_push.py |  |  |
| expire_brain_proposals.main | tools/cron/expire_brain_proposals.py:70 | 닿는 파일 foms/persistence/brain/models.py, foms/services/brain/decide.py, foms/services/brain/inbox.py, foms/services/brain/review_rules.py, foms/services/brain/store.py |  |  |
| purge_brain_questions.main | tools/cron/purge_brain_questions.py:57 | 닿는 파일 foms/persistence/brain/models.py, foms/services/brain/chat_log.py, foms/services/brain/embeddings.py |  |  |
| brain_chat_gaps.main | tools/cron/brain_chat_gaps.py:56 | 닿는 파일 foms/persistence/brain/models.py, foms/services/brain/chat_gaps.py, foms/services/brain/chat_model.py, foms/services/brain/chat_settings.py, foms/services/cs_agent/brain.py, foms/services/cs_agent/brain_media.py, foms/services/cs_agent/brain_models.py, foms/services/cs_agent/brain_price.py, foms/services/cs_agent/brain_prompt.py, foms/services/cs_agent/brain_spend.py |  |  |
| brain_embed.main | tools/cron/brain_embed.py:54 | 닿는 파일 foms/persistence/brain/models.py, foms/services/brain/chat_settings.py, foms/services/brain/embed_sources.py, foms/services/brain/embeddings.py, foms/services/brain/labels.py, foms/services/brain/store.py, foms/services/cs_agent/brain_spend.py |  |  |
| ai_staff_sweep.main | tools/cron/ai_staff_sweep.py:78 | 닿는 파일 foms/services/brain/scope.py, foms/services/brain/usage_events.py, foms/services/erp_ontology/read.py |  |  |
| tasks.send_push_for_notification_task | foms/services/jobs/tasks.py:247 | 닿는 파일 foms/services/notifications/brain_ask_push.py |  |  |
| tasks.run_brain_change_request_task | foms/services/jobs/tasks.py:696 | 닿는 파일 foms/persistence/brain/models.py, foms/persistence/brain/vectors.py, foms/services/brain/access.py, foms/services/brain/actions.py, foms/services/brain/ai_gates.py, foms/services/brain/born_links.py, foms/services/brain/change_request.py, foms/services/brain/change_request_check.py, foms/services/brain/change_request_job.py, foms/services/brain/change_request_model.py, foms/services/brain/change_request_props.py, foms/services/brain/change_request_store.py, foms/services/brain/change_request_words.py, foms/services/brain/chat_model.py, foms/services/brain/chat_settings.py, foms/services/brain/chat_tools.py, foms/services/brain/constants.py, foms/services/brain/display.py, foms/services/brain/doc_bridge.py, foms/services/brain/embeddings.py, foms/services/brain/errors.py, foms/services/brain/eval_set.py, foms/services/brain/external.py, foms/services/brain/gates.py, foms/services/brain/labels.py, foms/services/brain/link_rules.py, foms/services/brain/proposals.py, foms/services/brain/read.py, foms/services/brain/retired_guard.py, foms/services/brain/schemas.py, foms/services/brain/scope.py, foms/services/brain/store.py, foms/services/cs_agent/brain.py, foms/services/cs_agent/brain_media.py, foms/services/cs_agent/brain_models.py, foms/services/cs_agent/brain_price.py, foms/services/cs_agent/brain_prompt.py, foms/services/cs_agent/brain_spend.py |  |  |
| push_sender.send_push_for_notification | foms/services/notifications/push_sender.py:770 | 닿는 파일 foms/services/notifications/brain_ask_push.py |  |  |
| evals_run.run_eval | foms/services/ai_staff/evals_run.py:459 | 닿는 파일 foms/persistence/brain/models.py, foms/persistence/brain/vectors.py, foms/services/brain/chat_model.py, foms/services/brain/chat_settings.py, foms/services/brain/embeddings.py, foms/services/brain/labels.py, foms/services/brain/store.py, foms/services/brain/usage.py, foms/services/cs_agent/brain.py, foms/services/cs_agent/brain_cases.py, foms/services/cs_agent/brain_instructions.py, foms/services/cs_agent/brain_media.py, foms/services/cs_agent/brain_models.py, foms/services/cs_agent/brain_photos.py, foms/services/cs_agent/brain_price.py, foms/services/cs_agent/brain_prompt.py, foms/services/cs_agent/brain_spend.py, foms/services/cs_agent/image_brain.py, foms/services/cs_agent/ontology.py, foms/services/cs_agent/ontology_text.py, foms/services/cs_agent/quote_brain.py |  |  |
| evals_run.run_eval_job | foms/services/ai_staff/evals_run.py:489 | 닿는 파일 foms/persistence/brain/models.py, foms/persistence/brain/vectors.py, foms/services/brain/chat_model.py, foms/services/brain/chat_settings.py, foms/services/brain/embeddings.py, foms/services/brain/labels.py, foms/services/brain/store.py, foms/services/brain/usage.py, foms/services/cs_agent/brain.py, foms/services/cs_agent/brain_cases.py, foms/services/cs_agent/brain_instructions.py, foms/services/cs_agent/brain_media.py, foms/services/cs_agent/brain_models.py, foms/services/cs_agent/brain_photos.py, foms/services/cs_agent/brain_price.py, foms/services/cs_agent/brain_prompt.py, foms/services/cs_agent/brain_spend.py, foms/services/cs_agent/image_brain.py, foms/services/cs_agent/ontology.py, foms/services/cs_agent/ontology_text.py, foms/services/cs_agent/quote_brain.py |  |  |

## 빌려 쓰는 곳 (560)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| foms/platform/blueprints.py → brain.brain_api_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → brain_change_requests.brain_change_api_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → brain_chat.brain_chat_api_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → brain_review.brain_review_api_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/platform/blueprints.py → brain.brain_web_bp | foms/platform/blueprints.py | 공용 틀 · 로그인 |  |  |
| foms/services/ai_staff/ask_eval.py → eval_set.PASS_RATE | foms/services/ai_staff/ask_eval.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals.py → scope.Viewer | foms/services/ai_staff/evals.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals.py → scope.viewer_of | foms/services/ai_staff/evals.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals.py → brain_prompt.ENABLED_BRANDS | foms/services/ai_staff/evals.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_cq.py → ontology_cqs.CQS | foms/services/ai_staff/evals_cq.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_cq.py → ontology_cqs.HUMAN_BASIS | foms/services/ai_staff/evals_cq.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_grow.py → brain_spend.API_ERROR | foms/services/ai_staff/evals_grow.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_grow.py → brain_spend.BAD_RESPONSE | foms/services/ai_staff/evals_grow.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_grow.py → brain_spend.BrainError | foms/services/ai_staff/evals_grow.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_grow.py → brain_spend.BrainNotReady | foms/services/ai_staff/evals_grow.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_grow.py → brain_spend.RATE_LIMITED | foms/services/ai_staff/evals_grow.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_grow.py → brain_spend.SpendCapReached | foms/services/ai_staff/evals_grow.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_grow.py → brain_spend.TIMEOUT | foms/services/ai_staff/evals_grow.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_grow.py → brain_spend.kst_now | foms/services/ai_staff/evals_grow.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_grow.py → learning_brain.OFF_DRAFT | foms/services/ai_staff/evals_grow.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_grow.py → learning_brain.OFF_STOP | foms/services/ai_staff/evals_grow.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_grow.py → learning_brain.OFF_SWITCH | foms/services/ai_staff/evals_grow.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_handoff.py → ai_gates.JUDGE_CHARS | foms/services/ai_staff/evals_handoff.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_handoff.py → chat_model.build_params | foms/services/ai_staff/evals_handoff.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_handoff.py → brain_spend.BrainUnavailable | foms/services/ai_staff/evals_handoff.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_handoff.py → brain_spend.EVAL_SPEND_KEY | foms/services/ai_staff/evals_handoff.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_handoff.py → brain_spend.settle_spend | foms/services/ai_staff/evals_handoff.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_meaning.py → ai_gates.JUDGE_CHARS | foms/services/ai_staff/evals_meaning.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_meaning.py → chat_model.build_params | foms/services/ai_staff/evals_meaning.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_meaning.py → brain_photos.photo_block | foms/services/ai_staff/evals_meaning.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_meaning.py → brain_spend.BrainUnavailable | foms/services/ai_staff/evals_meaning.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_meaning.py → brain_spend.EVAL_SPEND_KEY | foms/services/ai_staff/evals_meaning.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_meaning.py → brain_spend.settle_spend | foms/services/ai_staff/evals_meaning.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_quote.py → brain_prompt.DraftRequest | foms/services/ai_staff/evals_quote.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_quote.py → brain_spend.EVAL_SPEND_KEY | foms/services/ai_staff/evals_quote.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_quote.py → quote_brain.extract_quote | foms/services/ai_staff/evals_quote.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_run.py → brain_spend.BrainNotReady | foms/services/ai_staff/evals_run.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_run.py → brain_spend.BrainUnavailable | foms/services/ai_staff/evals_run.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_run.py → brain_spend.DAILY_CAP_REACHED | foms/services/ai_staff/evals_run.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_run.py → brain_spend.EVAL_SPEND_KEY | foms/services/ai_staff/evals_run.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_run.py → brain_spend.SpendCapReached | foms/services/ai_staff/evals_run.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_run.py → brain_spend.kst_now | foms/services/ai_staff/evals_run.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_run.py → brain_spend.settle_spend | foms/services/ai_staff/evals_run.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_run.py → brain_spend.spent_today | foms/services/ai_staff/evals_run.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_run.py → ontology.with_ontology | foms/services/ai_staff/evals_run.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_view.py → ontology_view.ontology_summary | foms/services/ai_staff/evals_view.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_view.py → scope.Viewer | foms/services/ai_staff/evals_view.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/evals_view.py → brain_models.model_name | foms/services/ai_staff/evals_view.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/instructions.py → chat_prompt.ERP_HEAD | foms/services/ai_staff/instructions.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/instructions.py → chat_prompt.ERP_RULES | foms/services/ai_staff/instructions.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/instructions.py → chat_prompt.SYSTEM | foms/services/ai_staff/instructions.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/instructions.py → brain_prompt.ENABLED_BRANDS | foms/services/ai_staff/instructions.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/instructions.py → brain_prompt.instructions | foms/services/ai_staff/instructions.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/levels.py → scope.viewer_of | foms/services/ai_staff/levels.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/runs.py → usage_events.refs_of | foms/services/ai_staff/runs.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/runs.py → brain_models.model_name | foms/services/ai_staff/runs.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/sweeps.py → read.order_key | foms/services/ai_staff/sweeps.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/views.py → access.screen_viewer | foms/services/ai_staff/views.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/views.py → chat_settings.read_chat_settings | foms/services/ai_staff/views.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/views.py → scope.ROLE_MANAGER | foms/services/ai_staff/views.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/views.py → scope.Viewer | foms/services/ai_staff/views.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/views.py → brain_models.model_name | foms/services/ai_staff/views.py | 상담 AI · AI 직원 |  |  |
| foms/services/ai_staff/views.py → brain_prompt.PURPOSE_DRAFT | foms/services/ai_staff/views.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/case_material.py → brain_cases.CONTEXT_CASE_LINES | foms/services/cs_agent/case_material.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/case_material.py → brain_cases.CONTEXT_LIMIT | foms/services/cs_agent/case_material.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/case_material.py → brain_cases.CONTEXT_LINE_LIMIT | foms/services/cs_agent/case_material.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/case_material.py → brain_cases.CaseItem | foms/services/cs_agent/case_material.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/case_material.py → brain_cases.DETAIL_LIMIT | foms/services/cs_agent/case_material.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/case_material.py → brain_cases.EXTRA_LIMIT | foms/services/cs_agent/case_material.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/case_material.py → brain_cases.MAX_CASES | foms/services/cs_agent/case_material.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/case_material.py → brain_cases.MAX_PHOTO_NOTES | foms/services/cs_agent/case_material.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/case_material.py → brain_cases.PHOTO_NOTE_LIMIT | foms/services/cs_agent/case_material.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/case_material.py → brain_cases.REASON_LABELS | foms/services/cs_agent/case_material.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/case_material.py → brain_cases.extra_chars | foms/services/cs_agent/case_material.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/case_meaning.py → vectors.brain_embeddings | foms/services/cs_agent/case_meaning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/case_meaning.py → chat_settings.CASE_FIELD | foms/services/cs_agent/case_meaning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/case_meaning.py → chat_settings.read_chat_settings | foms/services/cs_agent/case_meaning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/case_meaning.py → embeddings.SOURCE_CASE | foms/services/cs_agent/case_meaning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/case_meaning.py → embeddings.nearest_rows | foms/services/cs_agent/case_meaning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/case_meaning.py → embeddings.off_reason | foms/services/cs_agent/case_meaning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/case_meaning.py → embeddings.query_vector | foms/services/cs_agent/case_meaning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/case_meaning.py → embeddings.safe_text | foms/services/cs_agent/case_meaning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/case_memory.py → brain_prompt.SPEAKERS | foms/services/cs_agent/case_memory.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/drafting.py → usage.count_doc_reads | foms/services/cs_agent/drafting.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/drafting.py → brain.API_SPEND_LIMIT | foms/services/cs_agent/drafting.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/drafting.py → brain.BAD_RESPONSE | foms/services/cs_agent/drafting.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/drafting.py → brain.BrainNotReady | foms/services/cs_agent/drafting.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/drafting.py → brain.BrainUnavailable | foms/services/cs_agent/drafting.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/drafting.py → brain.DraftRequest | foms/services/cs_agent/drafting.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/drafting.py → brain.DraftResult | foms/services/cs_agent/drafting.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/drafting.py → brain.SpendCapReached | foms/services/cs_agent/drafting.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/drafting.py → brain.check_ready | foms/services/cs_agent/drafting.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/drafting.py → brain.draft_reply | foms/services/cs_agent/drafting.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/drafting.py → brain_prompt.PURPOSE_DRAFT | foms/services/cs_agent/drafting.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/drafting.py → ontology.with_ontology | foms/services/cs_agent/drafting.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/drafting.py → quote_brain.QUOTE_INTENT | foms/services/cs_agent/drafting.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/drafting_pass.py → brain_spend.BrainError | foms/services/cs_agent/drafting_pass.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/drafting_read.py → brain_prompt.ROLE_STORE | foms/services/cs_agent/drafting_read.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/drafting_read.py → brain_prompt.SPEAKERS | foms/services/cs_agent/drafting_read.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/edit_detail_settings.py → brain_prompt.MODEL_HAIKU | foms/services/cs_agent/edit_detail_settings.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/edit_detail_settings.py → brain_prompt.MODEL_SONNET | foms/services/cs_agent/edit_detail_settings.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/graft_step.py → models.BrainObject | foms/services/cs_agent/graft_step.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/graft_step.py → constants.SCOPE_ALL | foms/services/cs_agent/graft_step.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/graft_step.py → display.type_label | foms/services/cs_agent/graft_step.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/graft_step.py → store.is_current | foms/services/cs_agent/graft_step.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/graft_step.py → usage.doc_keys | foms/services/cs_agent/graft_step.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/graft_step.py → usage_events.READER_CS_DRAFT | foms/services/cs_agent/graft_step.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/graft_step.py → usage_events.record_uses | foms/services/cs_agent/graft_step.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/graft_step.py → usage_events.refs_of | foms/services/cs_agent/graft_step.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/graft_step.py → read.order_key | foms/services/cs_agent/graft_step.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning.py → apply.AutoLearn | foms/services/cs_agent/handoff_learning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning.py → constants.CHANGE_OPEN | foms/services/cs_agent/handoff_learning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning.py → proposals.known_text | foms/services/cs_agent/handoff_learning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning.py → brain_spend.BrainError | foms/services/cs_agent/handoff_learning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning.py → learning_brain.call_learning | foms/services/cs_agent/handoff_learning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning.py → learning_brain.off_reason | foms/services/cs_agent/handoff_learning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_back.py → models.BrainLink | foms/services/cs_agent/handoff_learning_back.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_back.py → models.BrainObject | foms/services/cs_agent/handoff_learning_back.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_back.py → ai_gates.PASS | foms/services/cs_agent/handoff_learning_back.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_back.py → ai_gates.evidence_gate | foms/services/cs_agent/handoff_learning_back.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_back.py → constants.BRAND_COMMON | foms/services/cs_agent/handoff_learning_back.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_back.py → constants.IDENTITY_TYPES | foms/services/cs_agent/handoff_learning_back.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_back.py → constants.SCOPE_ALL | foms/services/cs_agent/handoff_learning_back.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_back.py → constants.STATUS_ACTIVE | foms/services/cs_agent/handoff_learning_back.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_back.py → labels.mention_labels | foms/services/cs_agent/handoff_learning_back.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_back.py → labels.norm | foms/services/cs_agent/handoff_learning_back.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_back.py → store.in_force | foms/services/cs_agent/handoff_learning_back.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_back.py → store.is_current | foms/services/cs_agent/handoff_learning_back.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_back.py → store.object_version | foms/services/cs_agent/handoff_learning_back.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_backfill.py → models.BrainChange | foms/services/cs_agent/handoff_learning_backfill.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_backfill.py → ai_gates.evidence_gate | foms/services/cs_agent/handoff_learning_backfill.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_backfill.py → apply.AUTO_ACTION | foms/services/cs_agent/handoff_learning_backfill.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_backfill.py → bundle_plan.cards_today | foms/services/cs_agent/handoff_learning_backfill.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_backfill.py → card_rank.order_plan | foms/services/cs_agent/handoff_learning_backfill.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_backfill.py → constants.OP_LINK_ADD | foms/services/cs_agent/handoff_learning_backfill.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_backfill.py → constants.STATUS_ACTIVE | foms/services/cs_agent/handoff_learning_backfill.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_backfill.py → errors.BrainError | foms/services/cs_agent/handoff_learning_backfill.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_backfill.py → errors.BrainShapeError | foms/services/cs_agent/handoff_learning_backfill.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_backfill.py → gates.FAIL | foms/services/cs_agent/handoff_learning_backfill.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_backfill.py → inbox_bins.BIN_CONTENT | foms/services/cs_agent/handoff_learning_backfill.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_backfill.py → inbox_bins.BIN_RULES | foms/services/cs_agent/handoff_learning_backfill.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_backfill.py → inbox_bins.rule_link_change | foms/services/cs_agent/handoff_learning_backfill.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_backfill.py → proposals.IMPORT_PROPOSER | foms/services/cs_agent/handoff_learning_backfill.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_backfill.py → proposals.Proposer | foms/services/cs_agent/handoff_learning_backfill.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_backfill.py → proposals.propose_link | foms/services/cs_agent/handoff_learning_backfill.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_backfill.py → store.current_object | foms/services/cs_agent/handoff_learning_backfill.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_backfill.py → store.kst_day | foms/services/cs_agent/handoff_learning_backfill.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_day.py → models.BrainChange | foms/services/cs_agent/handoff_learning_day.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_day.py → models.BrainObject | foms/services/cs_agent/handoff_learning_day.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_day.py → constants.CHANGE_APPLIED | foms/services/cs_agent/handoff_learning_day.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_day.py → constants.OP_CREATE | foms/services/cs_agent/handoff_learning_day.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_day.py → constants.STATUS_ACTIVE | foms/services/cs_agent/handoff_learning_day.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_day.py → store.is_current | foms/services/cs_agent/handoff_learning_day.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_day.py → store.kst_day | foms/services/cs_agent/handoff_learning_day.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_day.py → brain_spend.BrainError | foms/services/cs_agent/handoff_learning_day.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_day.py → learning_brain.off_reason | foms/services/cs_agent/handoff_learning_day.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_gates.py → models.BrainChange | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_gates.py → ai_gates.STUB_TYPES | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_gates.py → apply.AutoLearn | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_gates.py → apply.apply_change | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_gates.py → constants.CHANGE_APPLIED | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_gates.py → constants.CHANGE_EXPIRED | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_gates.py → constants.CHANGE_OPEN | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_gates.py → constants.CHANGE_REJECTED | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_gates.py → constants.OP_CREATE | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_gates.py → constants.OP_UPDATE | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_gates.py → constants.SCOPE_ALL | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_gates.py → constants.STATUS_ACTIVE | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_gates.py → constants.TYPE_GRADES | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_gates.py → errors.BrainError | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_gates.py → errors.BrainGateError | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_gates.py → gates.FAIL | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_gates.py → gates.numbers_known | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_gates.py → gates.text_gates | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_gates.py → photo_cards.ABOUT_PREFIX | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_gates.py → photo_cards.DIFFERS_LINE | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_gates.py → proposals.Proposer | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_gates.py → proposals.after_values | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_gates.py → proposals.propose_create | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_gates.py → proposals.propose_update | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_gates.py → store.current_object | foms/services/cs_agent/handoff_learning_gates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_held.py → vectors.brain_embeddings | foms/services/cs_agent/handoff_learning_held.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_held.py → embeddings.SOURCE_HELD | foms/services/cs_agent/handoff_learning_held.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_held.py → embeddings.drop_vectors | foms/services/cs_agent/handoff_learning_held.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_held.py → embeddings.nearest_rows | foms/services/cs_agent/handoff_learning_held.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_held.py → embeddings.safe_text | foms/services/cs_agent/handoff_learning_held.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_held.py → embeddings.store_vector | foms/services/cs_agent/handoff_learning_held.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_held.py → embeddings.table_ready | foms/services/cs_agent/handoff_learning_held.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_held.py → embeddings.text_hash | foms/services/cs_agent/handoff_learning_held.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_judge.py → ai_gates.JUDGE_CHARS | foms/services/cs_agent/handoff_learning_judge.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_judge.py → ai_gates.JudgeUnavailable | foms/services/cs_agent/handoff_learning_judge.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_judge.py → ai_gates.pushed_judge | foms/services/cs_agent/handoff_learning_judge.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_judge.py → ai_gates.related_entries | foms/services/cs_agent/handoff_learning_judge.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_judge.py → chat_model.build_params | foms/services/cs_agent/handoff_learning_judge.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_judge.py → judge_neighbours.neighbour_lines | foms/services/cs_agent/handoff_learning_judge.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_judge.py → brain_spend.BrainError | foms/services/cs_agent/handoff_learning_judge.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_judge.py → brain_spend.BrainNotReady | foms/services/cs_agent/handoff_learning_judge.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_judge.py → brain_spend.SpendCapReached | foms/services/cs_agent/handoff_learning_judge.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_judge.py → learning_brain.call_learning | foms/services/cs_agent/handoff_learning_judge.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → models.BrainChange | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → models.BrainLink | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → models.BrainObject | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → brain.quality | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → apply.AUTO_LINK_KINDS | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → constants.BRAND_COMMON | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → constants.CHANGE_APPLIED | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → constants.CHANGE_OPEN | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → constants.CHANGE_REJECTED | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → constants.IDENTITY_TYPES | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → constants.LINK_CLOSE_ACTION | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → constants.OP_LINK_ADD | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → constants.OP_LINK_REMOVE | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → constants.RECHECK_ACTION | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → constants.SAME_TYPE_KINDS | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → constants.SCOPE_ALL | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → constants.STATUS_ACTIVE | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → constants.external_type | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → constants.link_allowed | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → errors.BrainError | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → errors.BrainLinkRuleError | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → gates.FAIL | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → gates.text_gates | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → labels.norm | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → link_rules.check_link_rules | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → proposals.Proposer | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → proposals.propose_link | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → reject_notes.note_lines | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → reject_notes.notes_about | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → store.current_link | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → store.current_object | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → store.in_force | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → store.is_current | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → store.kst_day | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → store.not_group | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → brain_spend.BrainError | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link.py → learning_brain.call_learning | foms/services/cs_agent/handoff_learning_link.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_born.py → models.BrainChange | foms/services/cs_agent/handoff_learning_link_born.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_born.py → models.BrainLink | foms/services/cs_agent/handoff_learning_link_born.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_born.py → models.BrainObject | foms/services/cs_agent/handoff_learning_link_born.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_born.py → brain.born_links | foms/services/cs_agent/handoff_learning_link_born.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_born.py → ai_gates.PASS | foms/services/cs_agent/handoff_learning_link_born.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_born.py → ai_gates.evidence_gate | foms/services/cs_agent/handoff_learning_link_born.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_born.py → born_links.OUT | foms/services/cs_agent/handoff_learning_link_born.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_born.py → born_links.parse | foms/services/cs_agent/handoff_learning_link_born.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_born.py → born_links.vet_links | foms/services/cs_agent/handoff_learning_link_born.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_born.py → constants.BORN_REF_HEADS | foms/services/cs_agent/handoff_learning_link_born.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_born.py → constants.BRAND_COMMON | foms/services/cs_agent/handoff_learning_link_born.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_born.py → constants.BUNDLE_ACTIONS | foms/services/cs_agent/handoff_learning_link_born.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_born.py → constants.CHANGE_OPEN | foms/services/cs_agent/handoff_learning_link_born.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_born.py → constants.MAX_EVIDENCE | foms/services/cs_agent/handoff_learning_link_born.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_born.py → constants.MERGE_ACTION | foms/services/cs_agent/handoff_learning_link_born.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_born.py → constants.OP_CREATE | foms/services/cs_agent/handoff_learning_link_born.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_born.py → constants.SCOPE_ALL | foms/services/cs_agent/handoff_learning_link_born.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_born.py → constants.STATUS_ACTIVE | foms/services/cs_agent/handoff_learning_link_born.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_born.py → proposals.IMPORT_PROPOSER | foms/services/cs_agent/handoff_learning_link_born.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_born.py → proposals.Proposer | foms/services/cs_agent/handoff_learning_link_born.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_born.py → store.current_object | foms/services/cs_agent/handoff_learning_link_born.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_born.py → store.is_current | foms/services/cs_agent/handoff_learning_link_born.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_prompt.py → models.BrainObject | foms/services/cs_agent/handoff_learning_link_prompt.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_prompt.py → constants.BRAND_COMMON | foms/services/cs_agent/handoff_learning_link_prompt.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_prompt.py → constants.SCOPE_ALL | foms/services/cs_agent/handoff_learning_link_prompt.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_prompt.py → constants.STATUS_ACTIVE | foms/services/cs_agent/handoff_learning_link_prompt.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_prompt.py → labels.aliases_of | foms/services/cs_agent/handoff_learning_link_prompt.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_prompt.py → labels.pref_of | foms/services/cs_agent/handoff_learning_link_prompt.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_prompt.py → store.in_force | foms/services/cs_agent/handoff_learning_link_prompt.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_link_prompt.py → store.is_current | foms/services/cs_agent/handoff_learning_link_prompt.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_onto.py → apply.AutoLearn | foms/services/cs_agent/handoff_learning_onto.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_onto.py → errors.BrainError | foms/services/cs_agent/handoff_learning_onto.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_onto.py → store.current_object | foms/services/cs_agent/handoff_learning_onto.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_orphans.py → models.BrainLink | foms/services/cs_agent/handoff_learning_orphans.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_orphans.py → models.BrainObject | foms/services/cs_agent/handoff_learning_orphans.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_orphans.py → ai_gates.PASS | foms/services/cs_agent/handoff_learning_orphans.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_orphans.py → ai_gates.evidence_gate | foms/services/cs_agent/handoff_learning_orphans.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_orphans.py → constants.BRAND_COMMON | foms/services/cs_agent/handoff_learning_orphans.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_orphans.py → constants.SCOPE_ALL | foms/services/cs_agent/handoff_learning_orphans.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_orphans.py → constants.STATUS_ACTIVE | foms/services/cs_agent/handoff_learning_orphans.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_orphans.py → store.in_force | foms/services/cs_agent/handoff_learning_orphans.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_orphans.py → store.is_current | foms/services/cs_agent/handoff_learning_orphans.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_owner.py → models.BrainChange | foms/services/cs_agent/handoff_learning_owner.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_owner.py → answers.answered_about | foms/services/cs_agent/handoff_learning_owner.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_owner.py → constants.OP_UPDATE | foms/services/cs_agent/handoff_learning_owner.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_photos.py → brain_media.image_tokens | foms/services/cs_agent/handoff_learning_photos.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_photos.py → brain_media.pdf_tokens | foms/services/cs_agent/handoff_learning_photos.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_place.py → models.BrainChange | foms/services/cs_agent/handoff_learning_place.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_place.py → ai_gates.JudgeUnavailable | foms/services/cs_agent/handoff_learning_place.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_place.py → ai_gates.related_items | foms/services/cs_agent/handoff_learning_place.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_place.py → answers.answered_about | foms/services/cs_agent/handoff_learning_place.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_place.py → answers.card_answer | foms/services/cs_agent/handoff_learning_place.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_place.py → chat_model.build_params | foms/services/cs_agent/handoff_learning_place.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_place.py → chat_settings.read_chat_settings | foms/services/cs_agent/handoff_learning_place.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_place.py → embeddings.account_like | foms/services/cs_agent/handoff_learning_place.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_place.py → embeddings.query_vector | foms/services/cs_agent/handoff_learning_place.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_place.py → judge_neighbours.neighbour_lines | foms/services/cs_agent/handoff_learning_place.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_place.py → photo_cards.DIFFERS_LINE | foms/services/cs_agent/handoff_learning_place.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_place.py → proposals.after_values | foms/services/cs_agent/handoff_learning_place.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_place.py → reject_notes.note_lines | foms/services/cs_agent/handoff_learning_place.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_place.py → reject_notes.notes_about | foms/services/cs_agent/handoff_learning_place.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_place.py → brain_spend.BrainError | foms/services/cs_agent/handoff_learning_place.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_place.py → brain_spend.BrainNotReady | foms/services/cs_agent/handoff_learning_place.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_place.py → brain_spend.SpendCapReached | foms/services/cs_agent/handoff_learning_place.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_place.py → learning_brain.call_learning | foms/services/cs_agent/handoff_learning_place.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_prompt.py → models.BrainObject | foms/services/cs_agent/handoff_learning_prompt.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_prompt.py → constants.BRAND_COMMON | foms/services/cs_agent/handoff_learning_prompt.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_prompt.py → constants.SCOPE_ALL | foms/services/cs_agent/handoff_learning_prompt.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_prompt.py → constants.STATUS_ACTIVE | foms/services/cs_agent/handoff_learning_prompt.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_prompt.py → store.is_current | foms/services/cs_agent/handoff_learning_prompt.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_propose.py → ai_gates.STUB_TYPES | foms/services/cs_agent/handoff_learning_propose.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_propose.py → constants.COMMON_TYPES | foms/services/cs_agent/handoff_learning_propose.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_propose.py → constants.SCOPE_ALL | foms/services/cs_agent/handoff_learning_propose.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_propose.py → constants.STATUS_ACTIVE | foms/services/cs_agent/handoff_learning_propose.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_propose.py → gates.FAIL | foms/services/cs_agent/handoff_learning_propose.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_propose.py → gates.text_gates | foms/services/cs_agent/handoff_learning_propose.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_propose.py → proposals.propose_update | foms/services/cs_agent/handoff_learning_propose.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_resort.py → models.BrainChange | foms/services/cs_agent/handoff_learning_resort.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_resort.py → constants.BORN_REF_HEADS | foms/services/cs_agent/handoff_learning_resort.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_resort.py → constants.CHANGE_OPEN | foms/services/cs_agent/handoff_learning_resort.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_resort.py → constants.STATUS_ACTIVE | foms/services/cs_agent/handoff_learning_resort.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_resort.py → errors.BrainError | foms/services/cs_agent/handoff_learning_resort.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_resort.py → photo_cards.ABOUT_PREFIX | foms/services/cs_agent/handoff_learning_resort.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_resort.py → proposals.Proposer | foms/services/cs_agent/handoff_learning_resort.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_resort.py → proposals.after_values | foms/services/cs_agent/handoff_learning_resort.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_resort.py → proposals.known_text | foms/services/cs_agent/handoff_learning_resort.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_resort.py → store.current_object | foms/services/cs_agent/handoff_learning_resort.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_resort.py → learning_brain.off_reason | foms/services/cs_agent/handoff_learning_resort.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_route.py → apply.AutoLearn | foms/services/cs_agent/handoff_learning_route.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_route.py → chat_settings.read_chat_settings | foms/services/cs_agent/handoff_learning_route.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_route.py → constants.CHANGE_OPEN | foms/services/cs_agent/handoff_learning_route.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_route.py → constants.STATUS_ACTIVE | foms/services/cs_agent/handoff_learning_route.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_route.py → embed_sources.embed_items | foms/services/cs_agent/handoff_learning_route.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_route.py → embeddings.EmbedUnavailable | foms/services/cs_agent/handoff_learning_route.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_route.py → errors.BrainError | foms/services/cs_agent/handoff_learning_route.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_route.py → gates.FAIL | foms/services/cs_agent/handoff_learning_route.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_route.py → gates.text_gates | foms/services/cs_agent/handoff_learning_route.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_route.py → proposals.Proposer | foms/services/cs_agent/handoff_learning_route.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_learning_route.py → store.current_object | foms/services/cs_agent/handoff_learning_route.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/handoff_send.py → ontology.with_ontology | foms/services/cs_agent/handoff_send.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/image_read.py → brain_spend.BrainError | foms/services/cs_agent/image_read.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/image_read.py → image_brain.BrainRead | foms/services/cs_agent/image_read.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/image_read.py → image_brain.read_images | foms/services/cs_agent/image_read.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/image_rules.py → quote_brain.DOORS | foms/services/cs_agent/image_rules.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/image_rules.py → quote_brain.HANDLES | foms/services/cs_agent/image_rules.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/image_rules.py → quote_brain.SPACES | foms/services/cs_agent/image_rules.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/image_settings.py → brain_prompt.MODEL_HAIKU | foms/services/cs_agent/image_settings.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/image_settings.py → brain_prompt.MODEL_SONNET | foms/services/cs_agent/image_settings.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/image_step.py → brain_photos.CONFIDENCE_LABELS | foms/services/cs_agent/image_step.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/image_step.py → brain_photos.KIND_LABELS | foms/services/cs_agent/image_step.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/image_step.py → image_brain.BrainRead | foms/services/cs_agent/image_step.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/image_step.py → quote_brain.QuoteAsk | foms/services/cs_agent/image_step.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/image_step.py → quote_brain.QuoteSpace | foms/services/cs_agent/image_step.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/image_summaries.py → brain_photos.KIND_LABELS | foms/services/cs_agent/image_summaries.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/latest_model_check.py → brain_models.BASE_MODELS | foms/services/cs_agent/latest_model_check.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/latest_model_check.py → brain_models.parse_model | foms/services/cs_agent/latest_model_check.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/latest_model_check.py → brain_spend.BrainNotReady | foms/services/cs_agent/latest_model_check.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/latest_model_check.py → brain_spend.BrainUnavailable | foms/services/cs_agent/latest_model_check.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/latest_model_check.py → brain_spend.SpendCapReached | foms/services/cs_agent/latest_model_check.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/latest_model_check.py → brain_spend.kst_now | foms/services/cs_agent/latest_model_check.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/latest_model_check.py → learning_brain.call_learning | foms/services/cs_agent/latest_model_check.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/latest_model_check.py → learning_brain.off_reason | foms/services/cs_agent/latest_model_check.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/latest_models.py → brain_models.BASE_MODELS | foms/services/cs_agent/latest_models.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/latest_models.py → brain_models.BRAIN_MODELS | foms/services/cs_agent/latest_models.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/latest_models.py → brain_models.model_name | foms/services/cs_agent/latest_models.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/latest_models.py → brain_models.parse_model | foms/services/cs_agent/latest_models.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/latest_models.py → brain_price.PRICES | foms/services/cs_agent/latest_models.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/learning_pass.py → brain.word_search | foms/services/cs_agent/learning_pass.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/learning_pass.py → case_link.run_case_link | foms/services/cs_agent/learning_pass.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/learning_pass.py → brain_spend.BrainError | foms/services/cs_agent/learning_pass.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_block.py → schemas.CHOICE_LABELS | foms/services/cs_agent/onto_block.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_block.py → brain_cases.QUOTE | foms/services/cs_agent/onto_block.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_common.py → models.BrainLink | foms/services/cs_agent/onto_common.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_common.py → models.BrainObject | foms/services/cs_agent/onto_common.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_common.py → constants.BRAND_COMMON | foms/services/cs_agent/onto_common.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_common.py → constants.SCOPE_ALL | foms/services/cs_agent/onto_common.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_common.py → constants.SITUATION_GROUP_HEAD | foms/services/cs_agent/onto_common.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_common.py → constants.STATUS_ACTIVE | foms/services/cs_agent/onto_common.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_common.py → labels.pref_of | foms/services/cs_agent/onto_common.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_common.py → store.in_force | foms/services/cs_agent/onto_common.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_common.py → store.is_current | foms/services/cs_agent/onto_common.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_common.py → brain_cases.QUOTE | foms/services/cs_agent/onto_common.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_find.py → models.BrainLink | foms/services/cs_agent/onto_find.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_find.py → models.BrainObject | foms/services/cs_agent/onto_find.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_find.py → constants.BRAND_COMMON | foms/services/cs_agent/onto_find.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_find.py → constants.SCOPE_ALL | foms/services/cs_agent/onto_find.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_find.py → constants.STATUS_ACTIVE | foms/services/cs_agent/onto_find.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_find.py → labels.MIN_LABEL | foms/services/cs_agent/onto_find.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_find.py → labels.aliases_of | foms/services/cs_agent/onto_find.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_find.py → labels.norm | foms/services/cs_agent/onto_find.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_find.py → labels.pref_of | foms/services/cs_agent/onto_find.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_find.py → store.in_force | foms/services/cs_agent/onto_find.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_find.py → store.is_current | foms/services/cs_agent/onto_find.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_find.py → store.not_group | foms/services/cs_agent/onto_find.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_find.py → usage.usage_total | foms/services/cs_agent/onto_find.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_follow.py → models.BrainLink | foms/services/cs_agent/onto_follow.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_follow.py → models.BrainObject | foms/services/cs_agent/onto_follow.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_follow.py → constants.ALLOWED_LINKS | foms/services/cs_agent/onto_follow.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_follow.py → labels.pref_of | foms/services/cs_agent/onto_follow.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_follow.py → store.is_current | foms/services/cs_agent/onto_follow.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_follow.py → usage.usage_total | foms/services/cs_agent/onto_follow.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_follow.py → brain_prompt.HANDOFF_UNSURE | foms/services/cs_agent/onto_follow.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_meaning.py → models.BrainObject | foms/services/cs_agent/onto_meaning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_meaning.py → chat_settings.read_chat_settings | foms/services/cs_agent/onto_meaning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_meaning.py → embeddings.nearest_where | foms/services/cs_agent/onto_meaning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_meaning.py → embeddings.off_reason | foms/services/cs_agent/onto_meaning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_meaning.py → embeddings.query_vector | foms/services/cs_agent/onto_meaning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_meaning.py → embeddings.safe_text | foms/services/cs_agent/onto_meaning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/onto_wide.py → models.BrainLink | foms/services/cs_agent/onto_wide.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/order_block.py → brain_cases.QUOTE | foms/services/cs_agent/order_block.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/order_step.py → brain_prompt.HANDOFF_NONE | foms/services/cs_agent/order_step.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/panel.py → brain_models.model_name | foms/services/cs_agent/panel.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/panel.py → brain_spend.kst_now | foms/services/cs_agent/panel.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/panel.py → brain_spend.today_spend | foms/services/cs_agent/panel.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/panel.py → brain_spend.worker_daily_cap | foms/services/cs_agent/panel.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_desc.py → brain_spend.BrainError | foms/services/cs_agent/photo_desc.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_desc.py → brain_spend.BrainNotReady | foms/services/cs_agent/photo_desc.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_desc.py → brain_spend.SpendCapReached | foms/services/cs_agent/photo_desc.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_desc.py → learning_brain.call_learning | foms/services/cs_agent/photo_desc.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_desc.py → learning_brain.off_reason | foms/services/cs_agent/photo_desc.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_learning.py → models.BrainChange | foms/services/cs_agent/photo_learning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_learning.py → constants.CHANGE_OPEN | foms/services/cs_agent/photo_learning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_learning.py → constants.OP_CREATE | foms/services/cs_agent/photo_learning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_learning.py → constants.OP_LINK_ADD | foms/services/cs_agent/photo_learning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_learning.py → constants.OP_UPDATE | foms/services/cs_agent/photo_learning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_learning.py → constants.is_group_option | foms/services/cs_agent/photo_learning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_learning.py → errors.BrainError | foms/services/cs_agent/photo_learning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_learning.py → proposals.Proposer | foms/services/cs_agent/photo_learning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_learning.py → proposals.after_values | foms/services/cs_agent/photo_learning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_learning.py → proposals.known_text | foms/services/cs_agent/photo_learning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_learning.py → proposals.propose_create | foms/services/cs_agent/photo_learning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_learning.py → proposals.propose_link | foms/services/cs_agent/photo_learning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_learning.py → proposals.propose_update | foms/services/cs_agent/photo_learning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_learning.py → store.current_object | foms/services/cs_agent/photo_learning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_learning.py → brain_spend.BrainError | foms/services/cs_agent/photo_learning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_learning.py → learning_brain.call_learning | foms/services/cs_agent/photo_learning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_learning.py → learning_brain.off_reason | foms/services/cs_agent/photo_learning.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_learning_prompt.py → models.BrainObject | foms/services/cs_agent/photo_learning_prompt.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_learning_prompt.py → constants.BRAND_COMMON | foms/services/cs_agent/photo_learning_prompt.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_learning_prompt.py → constants.SCOPE_ALL | foms/services/cs_agent/photo_learning_prompt.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_learning_prompt.py → constants.STATUS_ACTIVE | foms/services/cs_agent/photo_learning_prompt.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_learning_prompt.py → store.is_current | foms/services/cs_agent/photo_learning_prompt.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_learning_prompt.py → store.not_group | foms/services/cs_agent/photo_learning_prompt.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_learning_prompt.py → brain_photos.KIND_LABELS | foms/services/cs_agent/photo_learning_prompt.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_rule_node.py → models.BrainChange | foms/services/cs_agent/photo_rule_node.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_rule_node.py → models.BrainObject | foms/services/cs_agent/photo_rule_node.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_rule_node.py → constants.BRAND_COMMON | foms/services/cs_agent/photo_rule_node.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_rule_node.py → constants.CHANGE_OPEN | foms/services/cs_agent/photo_rule_node.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_rule_node.py → constants.EVIDENCE_IMPORT | foms/services/cs_agent/photo_rule_node.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_rule_node.py → constants.LAYER_CS | foms/services/cs_agent/photo_rule_node.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_rule_node.py → constants.OP_LINK_ADD | foms/services/cs_agent/photo_rule_node.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_rule_node.py → constants.SCOPE_ALL | foms/services/cs_agent/photo_rule_node.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_rule_node.py → constants.STATUS_ACTIVE | foms/services/cs_agent/photo_rule_node.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_rule_node.py → errors.BrainGateError | foms/services/cs_agent/photo_rule_node.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_rule_node.py → errors.BrainRejectedError | foms/services/cs_agent/photo_rule_node.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_rule_node.py → errors.BrainShapeError | foms/services/cs_agent/photo_rule_node.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_rule_node.py → errors.BrainTargetError | foms/services/cs_agent/photo_rule_node.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_rule_node.py → proposals.Proposer | foms/services/cs_agent/photo_rule_node.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_rule_node.py → proposals.propose_create | foms/services/cs_agent/photo_rule_node.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_rule_node.py → proposals.propose_link | foms/services/cs_agent/photo_rule_node.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_rule_node.py → store.current_link | foms/services/cs_agent/photo_rule_node.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_rule_node.py → store.current_object | foms/services/cs_agent/photo_rule_node.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_rule_node.py → store.in_force | foms/services/cs_agent/photo_rule_node.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_rule_node.py → store.is_current | foms/services/cs_agent/photo_rule_node.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_rule_node.py → store.kst_day | foms/services/cs_agent/photo_rule_node.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_rule_node.py → store.started | foms/services/cs_agent/photo_rule_node.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_rule_node.py → brain_photos.PHOTO_RULE | foms/services/cs_agent/photo_rule_node.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_rule_node.py → brain_photos.PHOTO_RULE_NUMBER | foms/services/cs_agent/photo_rule_node.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_step.py → brain_photos.CONFIDENCE_LABELS | foms/services/cs_agent/photo_step.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/photo_step.py → brain_photos.PhotoEntry | foms/services/cs_agent/photo_step.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/quote_calc.py → quote_brain.DOORS | foms/services/cs_agent/quote_calc.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/quote_calc.py → quote_brain.HANDLES | foms/services/cs_agent/quote_calc.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/quote_calc.py → quote_brain.QuoteAsk | foms/services/cs_agent/quote_calc.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/quote_calc.py → quote_brain.QuoteSpace | foms/services/cs_agent/quote_calc.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/quote_step.py → brain_prompt.DraftRequest | foms/services/cs_agent/quote_step.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/quote_step.py → brain_prompt.DraftResult | foms/services/cs_agent/quote_step.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/quote_step.py → brain_prompt.ROLE_USER | foms/services/cs_agent/quote_step.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/quote_step.py → image_brain.merged | foms/services/cs_agent/quote_step.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/quote_step.py → quote_brain.QUOTE_INTENT | foms/services/cs_agent/quote_step.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/quote_step.py → quote_brain.QuoteAsk | foms/services/cs_agent/quote_step.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/quote_step.py → quote_brain.extract_quote | foms/services/cs_agent/quote_step.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/realtime.py → brain.check_ready | foms/services/cs_agent/realtime.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/realtime.py → brain.draft_reply | foms/services/cs_agent/realtime.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/realtime.py → quote_brain.worst_seconds | foms/services/cs_agent/realtime.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/rewrite.py → brain.BrainNotReady | foms/services/cs_agent/rewrite.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/rewrite.py → brain.BrainUnavailable | foms/services/cs_agent/rewrite.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/rewrite.py → brain.DraftRequest | foms/services/cs_agent/rewrite.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/rewrite.py → brain.SpendCapReached | foms/services/cs_agent/rewrite.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/rewrite.py → brain_prompt.PURPOSE_DRAFT | foms/services/cs_agent/rewrite.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/rewrite.py → ontology.with_ontology | foms/services/cs_agent/rewrite.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/send_flow.py → ontology.with_ontology | foms/services/cs_agent/send_flow.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/send_view.py → usage_events.refs_of | foms/services/cs_agent/send_view.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/send_view.py → read.order_id_of | foms/services/cs_agent/send_view.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/settings.py → brain_instructions.LENGTH_CHOICES | foms/services/cs_agent/settings.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/settings.py → brain_instructions.LENGTH_DEFAULT | foms/services/cs_agent/settings.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/settings.py → brain_prompt.CACHE_TTL_1H | foms/services/cs_agent/settings.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/settings.py → brain_prompt.CACHE_TTL_5M | foms/services/cs_agent/settings.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/settings.py → brain_prompt.MODEL | foms/services/cs_agent/settings.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/settings.py → brain_prompt.PURPOSE_DRAFT | foms/services/cs_agent/settings.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/settings.py → brain_prompt.PURPOSE_INTENT | foms/services/cs_agent/settings.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/settings.py → brain_prompt.SERVER_FALLBACK_MODELS | foms/services/cs_agent/settings.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/settings.py → brain_spend.worker_daily_cap | foms/services/cs_agent/settings.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/settings_field.py → brain_models.MODEL | foms/services/cs_agent/settings_field.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/settings_field.py → brain_models.MODEL_HAIKU | foms/services/cs_agent/settings_field.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/settings_field.py → brain_models.MODEL_SONNET | foms/services/cs_agent/settings_field.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/settings_field.py → brain_price.PRICES | foms/services/cs_agent/settings_field.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/store_products.py → brain_prompt.ROLE_STORE | foms/services/cs_agent/store_products.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/store_products.py → quote_brain.QuoteAsk | foms/services/cs_agent/store_products.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/store_products.py → quote_brain.QuoteSpace | foms/services/cs_agent/store_products.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/store_products.py → quote_brain.option_ids | foms/services/cs_agent/store_products.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/turn_end.py → brain_prompt.MODEL_HAIKU | foms/services/cs_agent/turn_end.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/turn_end.py → brain_prompt.ROLE_MANAGER | foms/services/cs_agent/turn_end.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/turn_end.py → brain_prompt.ROLE_USER | foms/services/cs_agent/turn_end.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/turn_end.py → brain_prompt.answer_text | foms/services/cs_agent/turn_end.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/turn_end.py → brain_prompt.usage_cost | foms/services/cs_agent/turn_end.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/turn_end.py → brain_prompt.worst_case_cost | foms/services/cs_agent/turn_end.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/turn_end.py → brain_spend.BrainError | foms/services/cs_agent/turn_end.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/turn_end.py → brain_spend.check_budget | foms/services/cs_agent/turn_end.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/turn_end.py → brain_spend.daily_cap_usd | foms/services/cs_agent/turn_end.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/turn_end.py → brain_spend.kst_now | foms/services/cs_agent/turn_end.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/turn_end.py → brain_spend.reserve_spend | foms/services/cs_agent/turn_end.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/turn_end.py → brain_spend.settle_spend | foms/services/cs_agent/turn_end.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/weekly_fix.py → brain_spend.BrainError | foms/services/cs_agent/weekly_fix.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/weekly_fix.py → learning_brain.call_learning | foms/services/cs_agent/weekly_fix.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/weekly_fix.py → learning_brain.off_reason | foms/services/cs_agent/weekly_fix.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/weekly_fix_gates.py → brain_prompt.MODEL_HAIKU | foms/services/cs_agent/weekly_fix_gates.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/weekly_fix_store.py → errors.BrainError | foms/services/cs_agent/weekly_fix_store.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/weekly_fix_store.py → template_fix.TemplateFixCommonError | foms/services/cs_agent/weekly_fix_store.py | 상담 AI · AI 직원 |  |  |
| foms/services/cs_agent/weekly_fix_store.py → template_fix.apply_fix | foms/services/cs_agent/weekly_fix_store.py | 상담 AI · AI 직원 |  |  |
| foms/services/erp_actions/access.py → scope.viewer_of | foms/services/erp_actions/access.py | 주문 |  |  |
| foms/services/erp_actions/lifecycle.py → review_rules.clamp_ms | foms/services/erp_actions/lifecycle.py | 주문 |  |  |
| foms/services/erp_actions/lifecycle.py → usage_events.READER_ERP_ACTION | foms/services/erp_actions/lifecycle.py | 주문 |  |  |
| foms/services/erp_actions/lifecycle.py → usage_events.record_uses | foms/services/erp_actions/lifecycle.py | 주문 |  |  |
| foms/services/erp_actions/notice_retry.py → read.order_key | foms/services/erp_actions/notice_retry.py | 알림 |  |  |
| foms/services/erp_actions/views.py → models.BrainObject | foms/services/erp_actions/views.py | 주문 |  |  |
| foms/services/erp_actions/views.py → access.screen_viewer | foms/services/erp_actions/views.py | 주문 |  |  |
| foms/services/erp_actions/views.py → inbox.inbox_counts | foms/services/erp_actions/views.py | 주문 |  |  |
| foms/services/erp_actions/views.py → scope.scope_clause | foms/services/erp_actions/views.py | 주문 |  |  |
| foms/services/erp_actions/views.py → scope.viewer_of | foms/services/erp_actions/views.py | 주문 |  |  |
| foms/services/erp_actions/views.py → store.is_current | foms/services/erp_actions/views.py | 주문 |  |  |
| foms/services/erp_actions/views.py → read.order_id_of | foms/services/erp_actions/views.py | 주문 |  |  |
| foms/services/jobs/tasks.py → change_request_job.run_change_request_job | foms/services/jobs/tasks.py | 주문 |  |  |
| foms/services/notifications/link_target.py → chat_team_ask.BRAIN_ASK_TEAM_TYPE | foms/services/notifications/link_target.py | 알림 |  |  |
| foms/services/notifications/link_target.py → chat_team_ask.team_ask_link | foms/services/notifications/link_target.py | 알림 |  |  |
| foms/services/notifications/link_target.py → brain_change_notice.BRAIN_CHANGE_REQUEST_TYPE | foms/services/notifications/link_target.py | 알림 |  |  |
| foms/services/notifications/link_target.py → brain_change_notice.request_link | foms/services/notifications/link_target.py | 알림 |  |  |
| foms/services/notifications/push_sender.py → brain_ask_push.brain_ask_push_text | foms/services/notifications/push_sender.py | 알림 |  |  |
| foms/services/notifications/push_sender.py → brain_ask_push.brain_ask_tag | foms/services/notifications/push_sender.py | 알림 |  |  |
| foms/services/notifications/push_sender.py → brain_ask_push.is_brain_ask_notification_type | foms/services/notifications/push_sender.py | 알림 |  |  |
| foms/services/notifications/type_catalog.py → brain_ask_push.BRAIN_ASK_TEAM_TYPE | foms/services/notifications/type_catalog.py | 알림 |  |  |
| models.py → models.BrainChange | models.py | 공용 틀 · 로그인 |  |  |
| models.py → models.BrainLink | models.py | 공용 틀 · 로그인 |  |  |
| models.py → models.BrainObject | models.py | 공용 틀 · 로그인 |  |  |
| models.py → models.BrainQuestion | models.py | 공용 틀 · 로그인 |  |  |
| models.py → models.BrainRelease | models.py | 공용 틀 · 로그인 |  |  |
| tools/cron/brain_chat_gaps.py → chat_gaps.run_weekly_gaps | tools/cron/brain_chat_gaps.py | 회사 지식 |  |  |
| tools/cron/brain_chat_gaps.py → brain_spend.BrainError | tools/cron/brain_chat_gaps.py | 회사 지식 |  |  |
| tools/cron/brain_embed.py → chat_settings.read_chat_settings | tools/cron/brain_embed.py | 회사 지식 |  |  |
| tools/cron/brain_embed.py → embed_sources.NIGHTLY_SOURCES | tools/cron/brain_embed.py | 회사 지식 |  |  |
| tools/cron/brain_embed.py → embed_sources.run_embed | tools/cron/brain_embed.py | 회사 지식 |  |  |
| tools/cron/brain_embed.py → embeddings.EmbedUnavailable | tools/cron/brain_embed.py | 회사 지식 |  |  |
| tools/cron/expire_brain_proposals.py → decide.expire_ai_proposals | tools/cron/expire_brain_proposals.py | 회사 지식 |  |  |
| tools/cron/expire_brain_proposals.py → decide.flag_stale_bases | tools/cron/expire_brain_proposals.py | 회사 지식 |  |  |
| tools/cron/purge_brain_questions.py → chat_log.purge_questions | tools/cron/purge_brain_questions.py | 회사 지식 |  |  |

## 빌려 쓰는 화면 파일 (1)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| templates/admin/cs_agent.html → templates/admin/partials/cs_agent_brain.html | templates/admin/cs_agent.html | 상담 AI · AI 직원 |  |  |

## 화면 요소 (254)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| brain-ask-admin.js <input> class= | static/js/brain/brain-ask-admin.js:30, static/js/brain/brain-ask-admin.js:41 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-ask-admin.js <select> class= | static/js/brain/brain-ask-admin.js:34 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-ask.js <button> class= | static/js/brain/brain-ask.js:67, static/js/brain/brain-ask.js:73 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-ask.js <textarea> class= | static/js/brain/brain-ask.js:72 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-ask.js <a> class= | static/js/brain/brain-ask.js:76 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-dom.js <a> class= | static/js/brain/brain-dom.js:50 |  |  |  |
| brain-inbox-bins.js <button> class= | static/js/brain/brain-inbox-bins.js:63 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-inbox-card.js <button> class= | static/js/brain/brain-inbox-card.js:20 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-inbox-card.js <input> class= | static/js/brain/brain-inbox-card.js:149 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-inbox-card.js <select> class= | static/js/brain/brain-inbox-card.js:161 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-inbox-card.js <div> data-reject-code | static/js/brain/brain-inbox-card.js:191 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-inbox-card.js <summary> class= | static/js/brain/brain-inbox-card.js:256, static/js/brain/brain-inbox-card.js:276 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-inbox-question.js <button> class= | static/js/brain/brain-inbox-question.js:21, static/js/brain/brain-inbox-question.js:63 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-inbox-table.js <input> class= | static/js/brain/brain-inbox-table.js:37, static/js/brain/brain-inbox-table.js:46, static/js/brain/brain-inbox-table.js:82 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-inbox-table.js <button> class= | static/js/brain/brain-inbox-table.js:145 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-item-actions.js <a> class= | static/js/brain/brain-item-actions.js:112 |  |  |  |
| brain-neighbours.js <button> class= | static/js/brain/brain-neighbours.js:46, static/js/brain/brain-neighbours.js:61 |  |  |  |
| brain-neighbours.js <a> class= | static/js/brain/brain-neighbours.js:66 |  |  |  |
| brain-onto-view.js <button> class= | static/js/brain/brain-onto-view.js:33 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-onto-view.js <input> class= | static/js/brain/brain-onto-view.js:51 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-onto-view.js <a> class= | static/js/brain/brain-onto-view.js:128 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-onto.js <button> class= | static/js/brain/brain-onto.js:43, static/js/brain/brain-onto.js:75 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-onto.js <input> class= | static/js/brain/brain-onto.js:149 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-page.js <a> class= | static/js/brain/brain-page.js:95 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-recheck.js <a> class= | static/js/brain/brain-recheck.js:39, static/js/brain/brain-recheck.js:47, static/js/brain/brain-recheck.js:54 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-recheck.js <button> class= | static/js/brain/brain-recheck.js:50 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-releases.js <li> data-loaded=1 불러오는 중… | static/js/brain/brain-releases.js:59 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-releases.js <button> class= | static/js/brain/brain-releases.js:88, static/js/brain/brain-releases.js:115, static/js/brain/brain-releases.js:122, static/js/brain/brain-releases.js:124 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-table.js <a> class= | static/js/brain/brain-table.js:66 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain3d-tab.js <a> class= | static/js/brain/brain3d-tab.js:102, static/js/brain/brain3d-tab.js:122 |  |  |  |
| brain3d-tab.js <button> class= | static/js/brain/brain3d-tab.js:108, static/js/brain/brain3d-tab.js:117 |  |  |  |
| ds-agents-evals.js <form> class= | static/js/brain/ds/ds-agents-evals.js:130, static/js/brain/ds/ds-agents-evals.js:234, static/js/brain/ds/ds-agents-evals.js:250 |  |  |  |
| ds-agents-evals.js <button> class= | static/js/brain/ds/ds-agents-evals.js:172 |  |  |  |
| ds-agents-grow.js <button> class= | static/js/brain/ds/ds-agents-grow.js:74 |  |  |  |
| ds-agents-kit.js <select> class= . * 점검 2차(11-15): 수준 꼬리표 색 갈래(read · dra | static/js/brain/ds/ds-agents-kit.js:5 |  |  |  |
| ds-agents-kit.js <a> class= | static/js/brain/ds/ds-agents-kit.js:45 |  |  |  |
| ds-agents-kit.js <select> class= | static/js/brain/ds/ds-agents-kit.js:98 |  |  |  |
| ds-agents-marks.js <button> class= | static/js/brain/ds/ds-agents-marks.js:52 |  |  |  |
| ds-agents-short.js <a> class= | static/js/brain/ds/ds-agents-short.js:23 |  |  |  |
| ds-agents.js <dialog> class= ). * - 다 그리면 document 에 'ds:agents-detai | static/js/brain/ds/ds-agents.js:9 |  |  |  |
| ds-agents.js <button> class= | static/js/brain/ds/ds-agents.js:82 |  |  |  |
| ds-ask-admin.js <input> class= | static/js/brain/ds/ds-ask-admin.js:36, static/js/brain/ds/ds-ask-admin.js:46 |  |  |  |
| ds-ask-admin.js <select> class= | static/js/brain/ds/ds-ask-admin.js:39 |  |  |  |
| ds-ask-turn.js <textarea> class= | static/js/brain/ds/ds-ask-turn.js:71 |  |  |  |
| ds-ask-turn.js <button> class= | static/js/brain/ds/ds-ask-turn.js:73, static/js/brain/ds/ds-ask-turn.js:81, static/js/brain/ds/ds-ask-turn.js:109 |  |  |  |
| ds-ask-turn.js <a> class= | static/js/brain/ds/ds-ask-turn.js:74 |  |  |  |
| ds-ask.js <button> class= | static/js/brain/ds/ds-ask.js:60 |  |  |  |
| ds-inbox-ask.js <div> data-reject-code | static/js/brain/ds/ds-inbox-ask.js:64 |  |  |  |
| ds-inbox-ask.js <input> class= | static/js/brain/ds/ds-inbox-ask.js:75, static/js/brain/ds/ds-inbox-ask.js:77, static/js/brain/ds/ds-inbox-ask.js:181, static/js/brain/ds/ds-inbox-ask.js:185 |  |  |  |
| ds-inbox-ask.js <a> class= | static/js/brain/ds/ds-inbox-ask.js:202 |  |  |  |
| ds-inbox-ask.js <textarea> data-ds-orig | static/js/brain/ds/ds-inbox-ask.js:206 |  |  |  |
| ds-inbox-card.js <select> class= | static/js/brain/ds/ds-inbox-card.js:26 |  |  |  |
| ds-inbox-card.js <tr> data-ds-extra=1 | static/js/brain/ds/ds-inbox-card.js:100 |  |  |  |
| ds-inbox-card.js <summary> class= | static/js/brain/ds/ds-inbox-card.js:190, static/js/brain/ds/ds-inbox-card.js:216 |  |  |  |
| ds-inbox-card.js <input> class= | static/js/brain/ds/ds-inbox-card.js:201 |  |  |  |
| ds-inbox-erp-aside.js <input> class= | static/js/brain/ds/ds-inbox-erp-aside.js:113, static/js/brain/ds/ds-inbox-erp-aside.js:121, static/js/brain/ds/ds-inbox-erp-aside.js:134, static/js/brain/ds/ds-inbox-erp-aside.js:158 |  |  |  |
| ds-inbox-erp-aside.js <select> class= | static/js/brain/ds/ds-inbox-erp-aside.js:126, static/js/brain/ds/ds-inbox-erp-aside.js:155 |  |  |  |
| ds-inbox-erp-card.js <button> class= | static/js/brain/ds/ds-inbox-erp-card.js:30, static/js/brain/ds/ds-inbox-erp-card.js:143 |  |  |  |
| ds-inbox-erp-card.js <div> data-erp-code | static/js/brain/ds/ds-inbox-erp-card.js:78 |  |  |  |
| ds-inbox-erp-card.js <span> data-erp-reject-box=1 | static/js/brain/ds/ds-inbox-erp-card.js:127 |  |  |  |
| ds-inbox-erp.js <input> class= | static/js/brain/ds/ds-inbox-erp.js:270 |  |  |  |
| ds-inbox-group.js <div> data-ds-group-wrong | static/js/brain/ds/ds-inbox-group.js:52 |  |  |  |
| ds-inbox-group.js <li> data-ds-group-act=yes | static/js/brain/ds/ds-inbox-group.js:67 |  |  |  |
| ds-inbox-group.js <li> data-ds-group-act=pc | static/js/brain/ds/ds-inbox-group.js:113 |  |  |  |
| ds-inbox-kit.js <button> class= | static/js/brain/ds/ds-inbox-kit.js:45 |  |  |  |
| ds-inbox-kit.js <input> class= | static/js/brain/ds/ds-inbox-kit.js:229 |  |  |  |
| ds-inbox-learned.js <a> class= | static/js/brain/ds/ds-inbox-learned.js:50 |  |  |  |
| ds-inbox-learned.js <textarea> class= | static/js/brain/ds/ds-inbox-learned.js:83 |  |  |  |
| ds-inbox-linkpick.js <input> class= | static/js/brain/ds/ds-inbox-linkpick.js:68 |  |  |  |
| ds-inbox-phone.js <button> class= | static/js/brain/ds/ds-inbox-phone.js:105 |  |  |  |
| ds-inbox-phone.js <div> data-ds-ask-yes=1 | static/js/brain/ds/ds-inbox-phone.js:116 |  |  |  |
| ds-inbox-plain.js <summary> class= | static/js/brain/ds/ds-inbox-plain.js:65 |  |  |  |
| ds-inbox-question.js <input> class= | static/js/brain/ds/ds-inbox-question.js:87 |  |  |  |
| ds-inbox-recheck.js <a> class= | static/js/brain/ds/ds-inbox-recheck.js:36, static/js/brain/ds/ds-inbox-recheck.js:48, static/js/brain/ds/ds-inbox-recheck.js:63, static/js/brain/ds/ds-inbox-recheck.js:72 |  |  |  |
| ds-inbox-recheck.js <a> data-recheck-ok=1 | static/js/brain/ds/ds-inbox-recheck.js:42 |  |  |  |
| ds-inbox-recheck.js <button> class= | static/js/brain/ds/ds-inbox-recheck.js:74, static/js/brain/ds/ds-inbox-recheck.js:76 |  |  |  |
| ds-inbox-releases.js <li> data-loaded=1 불러오는 중… | static/js/brain/ds/ds-inbox-releases.js:54 |  |  |  |
| ds-inbox-table.js <input> class= | static/js/brain/ds/ds-inbox-table.js:40, static/js/brain/ds/ds-inbox-table.js:47, static/js/brain/ds/ds-inbox-table.js:83 |  |  |  |
| ds-inbox-table.js <div> data-ds-table-apply | static/js/brain/ds/ds-inbox-table.js:138 |  |  |  |
| ds-inbox.js <span> data-ds-bin-open | static/js/brain/ds/ds-inbox.js:140 |  |  |  |
| ds-onto-detail.js <a> class= | static/js/brain/ds/ds-onto-detail.js:60, static/js/brain/ds/ds-onto-detail.js:104, static/js/brain/ds/ds-onto-detail.js:111 |  |  |  |
| ds-onto-detail.js <button> class= | static/js/brain/ds/ds-onto-detail.js:166, static/js/brain/ds/ds-onto-detail.js:183, static/js/brain/ds/ds-onto-detail.js:190 |  |  |  |
| ds-onto-kit.js <tr> data-label | static/js/brain/ds/ds-onto-kit.js:71 |  |  |  |
| ds-onto-kit.js <button> class= | static/js/brain/ds/ds-onto-kit.js:100, static/js/brain/ds/ds-onto-kit.js:123, static/js/brain/ds/ds-onto-kit.js:138, static/js/brain/ds/ds-onto-kit.js:151, static/js/brain/ds/ds-onto-kit.js:228, static/js/brain/ds/ds-onto-kit.js:242 |  |  |  |
| ds-onto.js <input> class= | static/js/brain/ds/ds-onto.js:158 |  |  |  |
| ds-request-list.js <a> class= | static/js/brain/ds/ds-request-list.js:55 |  |  |  |
| ds-request-start.js <input> class= | static/js/brain/ds/ds-request-start.js:89 |  |  |  |
| ds-search-preview.js <a> class= | static/js/brain/ds/ds-search-preview.js:119, static/js/brain/ds/ds-search-preview.js:122 |  |  |  |
| ds-search-rows.js <a> class= | static/js/brain/ds/ds-search-rows.js:50, static/js/brain/ds/ds-search-rows.js:82 |  |  |  |
| ds-words.js <summary> class= | static/js/brain/ds/ds-words.js:50 |  |  |  |
| cs_agent_brain.html <form> data-cs-settings | templates/admin/partials/cs_agent_brain.html:31 |  |  |  |
| cs_agent_brain.html <select> id=cs-set-{{ f.name }} | templates/admin/partials/cs_agent_brain.html:43, templates/admin/partials/cs_agent_brain.html:50 |  |  |  |
| cs_agent_brain.html <input> id=cs-set-{{ f.name }} | templates/admin/partials/cs_agent_brain.html:57, templates/admin/partials/cs_agent_brain.html:64 | type=number |  |  |
| cs_agent_brain.html <button> data-cs-save 저장 | templates/admin/partials/cs_agent_brain.html:78 | type=submit |  |  |
| _macros.html <a> href={{ href }} | templates/brain/ds/_macros.html:12 |  |  |  |
| _macros.html <a> data-ds-nav={{ key }} {{ icon(icon_name) }}{{ label }}{{ count | templates/brain/ds/_macros.html:30 |  |  |  |
| agents.html <button> data-ds-agents-prompt-open {{- ds.icon('document') }}지시문 보기 | templates/brain/ds/agents.html:27 | type=button |  |  |
| agents.html <dialog> id=dsAgentsPrompt | templates/brain/ds/agents.html:60 |  |  |  |
| agents.html <button> data-ds-agents-prompt-close {{ ds.icon('cross') }} | templates/brain/ds/agents.html:62 | type=button |  |  |
| ask.html <form> data-ds-ask-form 질문하기 | templates/brain/ds/ask.html:53 |  |  |  |
| ask.html <textarea> id=ds-ask-input | templates/brain/ds/ask.html:55 |  |  |  |
| ask.html <button> data-ds-ask-change {{ ds.icon('edit') }}지식 수정 요청 | templates/brain/ds/ask.html:60 | type=button |  |  |
| ask.html <button> data-ds-ask-submit {{ ds.icon('send-message') }}물어보기 | templates/brain/ds/ask.html:64 | type=submit |  |  |
| item.html <button> id=brain-card-main-btn 기본 정보 | templates/brain/ds/item.html:31 | type=button |  |  |
| item.html <button> id=brain-card-history-btn 변경 이력{{ ds.count(card.history¦length) }} | templates/brain/ds/item.html:33 | type=button |  |  |
| item.html <button> id=brain-card-neighbours-btn 연결된 지식{{ ds.count(around.total) }} | templates/brain/ds/item.html:35 | type=button |  |  |
| item.html <button> id=brain-card-brain3d-btn 뇌 보기 | templates/brain/ds/item.html:39, templates/brain/item.html:58 | type=button |  |  |
| layout.html <a> href={{ url_for('erp_dashboard.erp_dashboard') }} {{ ds.icon('arrow-left') }}FOMS | templates/brain/ds/layout.html:47 |  |  |  |
| layout.html <a> data-ds-tab={{ key }} {{ ds.icon(icon_name) }}{{ label }} {{ d | templates/brain/ds/layout.html:56 |  |  |  |
| layout.html <form> data-ds-search | templates/brain/ds/layout.html:62 |  |  |  |
| layout.html <input> name=tab {{ ds.icon('search') }} | templates/brain/ds/layout.html:63 | type=hidden |  |  |
| layout.html <input> name=q aria-label=회사 지식 검색 회사 지식 검색 | templates/brain/ds/layout.html:64 | type=search |  |  |
| layout.html <a> data-ds-tab={{ key }} {{ ds.icon(icon_name) }} | templates/brain/ds/layout.html:82 |  |  |  |
| layout.html <button> data-ds-me-toggle {{- ds.icon('user') }} | templates/brain/ds/layout.html:85 | type=button |  |  |
| layout.html <a> data-ds-me-link=recheck {{ ds.icon('refresh') }}다시 확인 | templates/brain/ds/layout.html:92 |  |  |  |
| layout.html <a> data-ds-me-link=releases {{ ds.icon('history') }}변경 이력 | templates/brain/ds/layout.html:93 |  |  |  |
| layout.html <a> data-ds-me-link=learned {{ ds.icon('lightbulb') }}AI 학습 내용 {{ co | templates/brain/ds/layout.html:95 |  |  |  |
| layout.html <a> href={{ url_for('erp_dashboard.erp_dashboard') }} {{ ds.icon('arrow-left') }}FOMS로 돌아가기 | templates/brain/ds/layout.html:98 |  |  |  |
| agents_evals.html <summary> data-ds-evals-grow-added-title | templates/brain/ds/partials/agents_evals.html:33 |  |  |  |
| agents_evals.html <form> data-ds-evals-form 시험 설정 | templates/brain/ds/partials/agents_evals.html:37 |  |  |  |
| agents_evals.html <input> name=cap_usd | templates/brain/ds/partials/agents_evals.html:38 |  |  |  |
| agents_evals.html <input> name=past_size | templates/brain/ds/partials/agents_evals.html:39 | type=number |  |  |
| agents_evals.html <input> name=risk_size | templates/brain/ds/partials/agents_evals.html:40 | type=number |  |  |
| agents_evals.html <input> name=past_target_pct | templates/brain/ds/partials/agents_evals.html:41 | type=number |  |  |
| agents_evals.html <input> name=repeats | templates/brain/ds/partials/agents_evals.html:42 | type=number |  |  |
| agents_evals.html <button> class=f-btn {{ ds.icon('tick') }}저장 | templates/brain/ds/partials/agents_evals.html:43 | type=submit |  |  |
| agents_evals.html <button> data-ds-evals-fix-btn | templates/brain/ds/partials/agents_evals.html:46 | type=button |  |  |
| ask_admin.html <summary> class=f-row {{ ds.icon('cog', 'f-i-muted') }} | templates/brain/ds/partials/ask_admin.html:10 |  |  |  |
| ask_admin.html <form> data-ds-ask-settings | templates/brain/ds/partials/ask_admin.html:12 |  |  |  |
| ask_admin.html <button> class=f-btn f-btn-primary 설정 저장 | templates/brain/ds/partials/ask_admin.html:15 | type=submit |  |  |
| ask_side.html <button> data-ds-ask-new {{ ds.icon('add') }}새 질문 | templates/brain/ds/partials/ask_side.html:5 | type=button |  |  |
| ask_side.html <a> data-ds-ask-admin-link=settings {{ ds.icon('cog') }}물어보기 설정 | templates/brain/ds/partials/ask_side.html:13 |  |  |  |
| ask_side.html <a> data-ds-ask-admin-link=gaps {{ ds.icon('issue') }}부족한 지식(주 1회) | templates/brain/ds/partials/ask_side.html:14 |  |  |  |
| ask_side.html <a> data-ds-ask-admin-link=wrong {{ ds.icon('warning-sign') }}틀린 답 신고 | templates/brain/ds/partials/ask_side.html:15 |  |  |  |
| inbox_erp_nav.html <a> data-erp-agent-nav={{ key }} {{- dsx.icon(icon_name) }}{{ label }} | templates/brain/ds/partials/inbox_erp_nav.html:10 |  |  |  |
| inbox_erp_section.html <button> data-erp-act=more | templates/brain/ds/partials/inbox_erp_section.html:24 | type=button |  |  |
| inbox_main.html <button> data-ds-inbox-undo-do 되돌리기 | templates/brain/ds/partials/inbox_main.html:12 | type=button |  |  |
| inbox_main.html <button> data-ds-inbox-back {{ ds.icon('arrow-left') }}승인 대기 | templates/brain/ds/partials/inbox_main.html:29 | type=button |  |  |
| inbox_main.html <button> data-ds-inbox-bulk {{ ds.icon('endorsed') }} | templates/brain/ds/partials/inbox_main.html:34 | type=button |  |  |
| inbox_main.html <summary> data-ds-inbox-later-title 보류한 항목 | templates/brain/ds/partials/inbox_main.html:40 |  |  |  |
| inbox_main.html <button> data-ds-phone-more | templates/brain/ds/partials/inbox_main.html:55 | type=button |  |  |
| inbox_main.html <button> data-ds-phone-pc-toggle {{ ds.icon('applications', 'f-i-muted') | templates/brain/ds/partials/inbox_main.html:57 | type=button |  |  |
| inbox_releases.html <button> data-ds-releases-prev {{ ds.icon('chevron-left') }}이전 | templates/brain/ds/partials/inbox_releases.html:11 | type=button |  |  |
| inbox_releases.html <button> data-ds-releases-next 다음{{ ds.icon('chevron-right') }} | templates/brain/ds/partials/inbox_releases.html:13 | type=button |  |  |
| inbox_side.html <a> data-ds-inbox-bin-nav={{ key }} {{ label }} | templates/brain/ds/partials/inbox_side.html:13 |  |  |  |
| inbox_side.html <a> data-ds-inbox-bin-nav=later {{ ds.icon('time') }}보류한 항목 | templates/brain/ds/partials/inbox_side.html:22 |  |  |  |
| item_aside.html <a> href={{ url_for('brain_web.index', tab='releases') }} 전체 변경 이력 | templates/brain/ds/partials/item_aside.html:21 |  |  |  |
| item_aside.html <a> href={{ url_for('brain_web.index', tab='inbox') }} 승인 대기에서 보기 | templates/brain/ds/partials/item_aside.html:35 |  |  |  |
| item_aside.html <button> data-brain-propose-open={{ action.name }} {{- ds.icon(icons.get(action.name, 'edit | templates/brain/ds/partials/item_aside.html:66, templates/brain/ds/partials/item_aside.html:82 | type=button |  |  |
| item_aside.html <button> data-ds-item-rollback-toggle {{- ds.icon('undo') }}이전 버전으로 되돌리기 제안 | templates/brain/ds/partials/item_aside.html:70 | type=button |  |  |
| item_aside.html <button> data-brain-rollback-to={{ row.version }} {{ rollback_label }}: 버전 {{ row.version | templates/brain/ds/partials/item_aside.html:74 | type=button |  |  |
| item_form.html <form> data-brain-propose-form | templates/brain/ds/partials/item_form.html:4 |  |  |  |
| item_form.html <input> data-brain-field=name | templates/brain/ds/partials/item_form.html:8 |  |  |  |
| item_form.html <textarea> data-brain-field=text | templates/brain/ds/partials/item_form.html:10 |  |  |  |
| item_form.html <input> data-brain-field=valid_from | templates/brain/ds/partials/item_form.html:13 | type=date |  |  |
| item_form.html <input> data-brain-field=valid_to | templates/brain/ds/partials/item_form.html:15 | type=date |  |  |
| item_form.html <select> data-brain-field={{ prop.path }} | templates/brain/ds/partials/item_form.html:21 |  |  |  |
| item_form.html <input> data-brain-field={{ prop.path }} | templates/brain/ds/partials/item_form.html:26, templates/brain/ds/partials/item_form.html:30 |  |  |  |
| item_form.html <textarea> name=reason | templates/brain/ds/partials/item_form.html:37 |  |  |  |
| item_form.html <button> data-brain-propose-submit {{ '저장' if is_admin else '승인 요청' }} | templates/brain/ds/partials/item_form.html:39 | type=submit |  |  |
| item_form.html <button> data-brain-propose-cancel 취소 | templates/brain/ds/partials/item_form.html:41 | type=button |  |  |
| item_glance.html <summary> class= 자세히 보기 | templates/brain/ds/partials/item_glance.html:39 |  |  |  |
| item_glance.html <button> data-ds-item-open=neighbours {{ ds.icon('graph') }}연결 지도 | templates/brain/ds/partials/item_glance.html:67 | type=button |  |  |
| item_glance.html <a> href={{ url_for('brain_web.item', key=other.key) }} {{ other.name }} | templates/brain/ds/partials/item_glance.html:79 |  |  |  |
| item_glance.html <a> href={{ url_for('brain_web.index', tab='inbox', fill='item:' ~ it.key) }} 아직 연결된 지식이 없습니다. 문장으로 연결하기 | templates/brain/ds/partials/item_glance.html:95 |  |  |  |
| item_head.html <a> href={{ url_for('brain_web.index', tab='search') }} 회사 지식 | templates/brain/ds/partials/item_head.html:8 |  |  |  |
| item_head.html <a> href={{ url_for('brain_web.index', tab='table', type=it.type) }} {{ type_label }} | templates/brain/ds/partials/item_head.html:9 |  |  |  |
| item_head.html <a> href={{ url_for('brain_web.index', tab='table', type=it.type) }} {{ ds.icon(type_icons.get(it.type, 'circ | templates/brain/ds/partials/item_head.html:15 |  |  |  |
| item_head.html <a> data-ds-item-open-changes {{- ds.icon('time') }}승인 대기 중인 수정 {{ it. | templates/brain/ds/partials/item_head.html:25 |  |  |  |
| onto_map.html <a> href={{ url_for('brain_web.index', tab='onto') }} 온톨로지 | templates/brain/ds/partials/onto_map.html:4 |  |  |  |
| onto_side.html <button> data-ds-onto-side-toggle {{ ds.icon('list') }}목록 보기 | templates/brain/ds/partials/onto_side.html:6 | type=button |  |  |
| onto_side.html <input> data-ds-onto-find 종류와 연결 검색 | templates/brain/ds/partials/onto_side.html:9 | type=search |  |  |
| request_input.html <form> data-ds-req-form 문장으로 고치기 | templates/brain/ds/partials/request_input.html:8 |  |  |  |
| request_input.html <input> id=ds-req-text 바뀐 내용을 적어 주세요 | templates/brain/ds/partials/request_input.html:11 | type=text |  |  |
| request_input.html <button> data-ds-req-submit {{ ds.icon('predictive-analysis') }}분석 | templates/brain/ds/partials/request_input.html:14 | type=submit |  |  |
| request_input.html <a> data-ds-req-list-link {{ ds.icon('history') }}문장으로 고친 것 | templates/brain/ds/partials/request_input.html:16 |  |  |  |
| request_list.html <button> data-ds-reqs-prev {{ ds.icon('chevron-left') }}이전 | templates/brain/ds/partials/request_list.html:13 | type=button |  |  |
| request_list.html <button> data-ds-reqs-next 다음{{ ds.icon('chevron-right') }} | templates/brain/ds/partials/request_list.html:15 | type=button |  |  |
| search_aside.html <button> data-ds-preview-step=-1 {{ ds.icon('chevron-left') }} | templates/brain/ds/partials/search_aside.html:9 | type=button |  |  |
| search_aside.html <button> data-ds-preview-step=1 {{ ds.icon('chevron-right') }} | templates/brain/ds/partials/search_aside.html:10 | type=button |  |  |
| search_main.html <a> href={{ url_for('brain_web.index', tab='recheck') }} {{ ds.icon('refresh') }}다시 확인{{ ds.count | templates/brain/ds/partials/search_main.html:26 |  |  |  |
| search_main.html <a> data-ds-export {{ ds.icon('export') }}내보내기 | templates/brain/ds/partials/search_main.html:28 |  |  |  |
| search_main.html <form> data-ds-search-form | templates/brain/ds/partials/search_main.html:32 |  |  |  |
| search_main.html <input> name=tab | templates/brain/ds/partials/search_main.html:33 | type=hidden |  |  |
| search_main.html <input> data-ds-search-input 회사 지식 검색 | templates/brain/ds/partials/search_main.html:36 | type=search |  |  |
| search_main.html <button> class=f-btn f-btn-primary f-btn-large {{ ds.icon('search') }}검색 | templates/brain/ds/partials/search_main.html:39 | type=submit |  |  |
| search_main.html <a> data-ds-search-all {{ ds.icon('small-tick') }}전체 | templates/brain/ds/partials/search_main.html:44 |  |  |  |
| search_main.html <a> data-ds-type={{ t }} {{- ds.icon(type_icons.get(t, 'circle')) | templates/brain/ds/partials/search_main.html:48 |  |  |  |
| search_main.html <button> data-ds-chip-toggle 다른 유형 {{ chip_rows¦length - 10 }}개{{ ds. | templates/brain/ds/partials/search_main.html:53 | type=button |  |  |
| search_main.html <form> data-ds-search-filters 검색 조건 | templates/brain/ds/partials/search_main.html:57 |  |  |  |
| search_main.html <select> id=ds-filter-{{ name }} | templates/brain/ds/partials/search_main.html:62 |  |  |  |
| search_main.html <button> data-ds-page-prev 이전 | templates/brain/ds/partials/search_main.html:92 | type=button |  |  |
| search_main.html <button> data-ds-page-next 다음 | templates/brain/ds/partials/search_main.html:93 | type=button |  |  |
| search_side.html <a> data-ds-search-all {{ ds.icon('lightbulb') }}전체 유형{{ ds.cou | templates/brain/ds/partials/search_side.html:8 |  |  |  |
| search_side.html <summary> class=f-nav-item fb-tree__head {{ ds.icon('chevron-right', 'f-i-muted f | templates/brain/ds/partials/search_side.html:16 |  |  |  |
| search_side.html <a> data-ds-type={{ t.type }} {{ ds.icon(type_icons.get(t.type, 'circl | templates/brain/ds/partials/search_side.html:23 |  |  |  |
| request.html <a> href={{ url_for('brain_web.item', key=l.key) }} {{ l.label }} | templates/brain/ds/request.html:49 |  |  |  |
| request.html <button> data-ds-req-skip={{ l.no }} {{ ds.icon('cross') }} | templates/brain/ds/request.html:57 | type=button |  |  |
| request.html <button> data-ds-req-ask {{ ds.icon(icon_name) }}{{ label }} | templates/brain/ds/request.html:98 | type=button |  |  |
| request.html <button> data-ds-req-do={{ act }} {{ yes }} | templates/brain/ds/request.html:101 | type=button |  |  |
| request.html <button> data-ds-req-no 취소 | templates/brain/ds/request.html:102 | type=button |  |  |
| request.html <a> href={{ url_for('brain_web.index', tab='inbox') }} 승인 대기 | templates/brain/ds/request.html:114 |  |  |  |
| request.html <a> href={{ url_for('brain_web.index', tab='requests') }} 문장으로 고친 것 | templates/brain/ds/request.html:115 |  |  |  |
| request.html <form> data-ds-req-answer-form 답하기 | templates/brain/ds/request.html:152 |  |  |  |
| request.html <input> data-ds-req-answer 질문에 대한 답을 적어 주세요 | templates/brain/ds/request.html:153 | type=text |  |  |
| request.html <button> data-ds-req-answer-send {{ ds.icon('send-message') }}답하기 | templates/brain/ds/request.html:155 | type=submit |  |  |
| request.html <a> href={{ url_for('brain_web.item', key=a.key) }} {{ a.label }} | templates/brain/ds/request.html:177 |  |  |  |
| request.html <button> data-ds-req-apply {{ ds.icon('tick') }}이대로 반영 | templates/brain/ds/request.html:187 | type=button |  |  |
| index.html <button> id=brain-tab-{{ key }}-btn | templates/brain/index.html:55, templates/brain/index.html:67 | type=button | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| index.html <button> data-bs-toggle=dropdown 더 보기 | templates/brain/index.html:63 | type=button | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| item.html <a> href={{ url_for('brain_web.index') }} | templates/brain/item.html:23 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| item.html <a> href={{ url_for('brain_web.index', tab='table', type=it.type) }} {{ td[0] }} 지식 표로 | templates/brain/item.html:27 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| item.html <button> id=brain-card-main-btn 한눈에 | templates/brain/item.html:44 | type=button | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| item.html <button> id=brain-card-history-btn 수정 기록({{ card.history¦length }}) | templates/brain/item.html:48 | type=button | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| item.html <button> id=brain-card-neighbours-btn 연결된 지식({{ around.total }}) | templates/brain/item.html:52 | type=button | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| ask_panel.html <form> data-brain-ask-form | templates/brain/partials/ask_panel.html:15 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| ask_panel.html <textarea> id=brain-ask-input | templates/brain/partials/ask_panel.html:17 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| ask_panel.html <button> data-brain-ask-submit | templates/brain/partials/ask_panel.html:21 | type=submit | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| ask_panel.html <form> data-brain-ask-settings | templates/brain/partials/ask_panel.html:30 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| ask_panel.html <button> class=brain-btn brain-btn--primary 설정 저장 | templates/brain/partials/ask_panel.html:33 | type=submit | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| card_brain3d.html <summary> class= 그림 읽는 법 | templates/brain/partials/card_brain3d.html:25 |  |  |  |
| card_history.html <button> data-brain-rollback-to={{ row.version }} {{ rollback_label }} — 버전 {{ row.version | templates/brain/partials/card_history.html:21 | type=button | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| card_main.html <a> href={{ url_for('brain_web.index', tab='inbox') }} 승인 대기에서 보기 | templates/brain/partials/card_main.html:10 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| card_main.html <summary> class= 자세히 보기 | templates/brain/partials/card_main.html:26 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| card_main.html <a> href={{ url_for('brain_web.item', key=other.key) }} {{ other.name }} | templates/brain/partials/card_main.html:78 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| card_neighbours.html <button> data-brain-nb-depth={{ step }} {{ step }}단계 | templates/brain/partials/card_neighbours.html:11 | type=button |  |  |
| card_neighbours.html <button> data-brain-nb-kind={{ kind }} | templates/brain/partials/card_neighbours.html:17 | type=button |  |  |
| card_neighbours.html <button> data-brain-nb-select={{ other.key }} {{ other.name }} | templates/brain/partials/card_neighbours.html:34 | type=button |  |  |
| card_neighbours.html <a> href={{ url_for('brain_web.item', key=other.key) }} 열기 | templates/brain/partials/card_neighbours.html:37 |  |  |  |
| card_propose.html <button> data-brain-propose-open={{ action.name }} {{ action.summary }} | templates/brain/partials/card_propose.html:12 | type=button | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| card_propose.html <form> data-brain-propose-form | templates/brain/partials/card_propose.html:17 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| card_propose.html <input> data-brain-field=name | templates/brain/partials/card_propose.html:21 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| card_propose.html <textarea> data-brain-field=text | templates/brain/partials/card_propose.html:24 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| card_propose.html <input> data-brain-field=valid_from | templates/brain/partials/card_propose.html:27 | type=date | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| card_propose.html <input> data-brain-field=valid_to | templates/brain/partials/card_propose.html:30 | type=date | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| card_propose.html <select> data-brain-field={{ prop.path }} | templates/brain/partials/card_propose.html:37 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| card_propose.html <input> data-brain-field={{ prop.path }} | templates/brain/partials/card_propose.html:43, templates/brain/partials/card_propose.html:47 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| card_propose.html <textarea> name=reason | templates/brain/partials/card_propose.html:55 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| card_propose.html <button> data-brain-propose-submit 보내기 | templates/brain/partials/card_propose.html:57 | type=submit | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| card_propose.html <button> data-brain-propose-cancel 취소 | templates/brain/partials/card_propose.html:58 | type=button | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| tab_inbox.html <button> data-brain-bulk 등급 A 모두 승인 | templates/brain/partials/tab_inbox.html:10 | type=button | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| tab_inbox.html <button> data-brain-bin-back ← 승인 대기 | templates/brain/partials/tab_inbox.html:15 | type=button | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| tab_inbox.html <summary> data-brain-later-title PC 에서 볼 것 | templates/brain/partials/tab_inbox.html:23 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| tab_map.html <a> data-brain-open-table={{ t.type }} | templates/brain/partials/tab_map.html:50 |  |  |  |
| tab_releases.html <button> data-brain-releases-prev 이전 | templates/brain/partials/tab_releases.html:10 | type=button | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| tab_releases.html <button> data-brain-releases-next 다음 | templates/brain/partials/tab_releases.html:12 | type=button | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| tab_search.html <form> data-brain-search-form | templates/brain/partials/tab_search.html:4 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| tab_search.html <input> name=tab | templates/brain/partials/tab_search.html:5 | type=hidden | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| tab_search.html <input> id=brain-search-q | templates/brain/partials/tab_search.html:7 | type=search | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| tab_search.html <button> class=brain-btn brain-btn--primary | templates/brain/partials/tab_search.html:10 | type=submit | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| tab_table.html <form> data-brain-table-form | templates/brain/partials/tab_table.html:5 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| tab_table.html <select> data-brain-filter={{ name }} | templates/brain/partials/tab_table.html:9 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| tab_table.html <button> data-brain-page-prev 이전 | templates/brain/partials/tab_table.html:34 | type=button | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| tab_table.html <button> data-brain-page-next 다음 | templates/brain/partials/tab_table.html:36 | type=button | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |

## JS 듣는 움직임 (113)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| brain-ask-admin.js brain:ask-state | static/js/brain/brain-ask-admin.js:83 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-ask-admin.js submit | static/js/brain/brain-ask-admin.js:89 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-ask.js submit | static/js/brain/brain-ask.js:154 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-ask.js click | static/js/brain/brain-ask.js:166 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-ask.js brain:tab | static/js/brain/brain-ask.js:191 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-ask.js DOMContentLoaded | static/js/brain/brain-ask.js:195 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-inbox-table.js change | static/js/brain/brain-inbox-table.js:138 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-inbox.js click | static/js/brain/brain-inbox.js:246, static/js/brain/brain-inbox.js:270 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-inbox.js change | static/js/brain/brain-inbox.js:287 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-inbox.js brain:tab | static/js/brain/brain-inbox.js:288 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-item-actions.js click | static/js/brain/brain-item-actions.js:163 |  |  |  |
| brain-item-actions.js submit | static/js/brain/brain-item-actions.js:176 |  |  |  |
| brain-map.js mouseenter | static/js/brain/brain-map.js:81 |  |  |  |
| brain-map.js mouseleave | static/js/brain/brain-map.js:82 |  |  |  |
| brain-map.js focusin | static/js/brain/brain-map.js:83 |  |  |  |
| brain-map.js focusout | static/js/brain/brain-map.js:84 |  |  |  |
| brain-map.js brain:tab | static/js/brain/brain-map.js:121 |  |  |  |
| brain-neighbours.js click | static/js/brain/brain-neighbours.js:174 |  |  |  |
| brain-neighbours.js shown.bs.tab | static/js/brain/brain-neighbours.js:194 |  |  |  |
| brain-onto.js click | static/js/brain/brain-onto.js:51, static/js/brain/brain-onto.js:145, static/js/brain/brain-onto.js:152 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-onto.js input | static/js/brain/brain-onto.js:149 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-onto.js brain:tab | static/js/brain/brain-onto.js:157 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-page.js shown.bs.tab | static/js/brain/brain-page.js:65 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-page.js brain:open-table | static/js/brain/brain-page.js:74 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-page.js click | static/js/brain/brain-page.js:75 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-page.js submit | static/js/brain/brain-page.js:129 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-page.js DOMContentLoaded | static/js/brain/brain-page.js:135 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-recheck.js click | static/js/brain/brain-recheck.js:99 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-recheck.js brain:tab | static/js/brain/brain-recheck.js:104 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-releases.js click | static/js/brain/brain-releases.js:108, static/js/brain/brain-releases.js:132, static/js/brain/brain-releases.js:133, static/js/brain/brain-releases.js:134, static/js/brain/brain-releases.js:169, static/js/brain/brain-releases.js:170 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-releases.js brain:tab | static/js/brain/brain-releases.js:171 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-table.js change | static/js/brain/brain-table.js:120 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-table.js click | static/js/brain/brain-table.js:125, static/js/brain/brain-table.js:126 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-table.js brain:tab | static/js/brain/brain-table.js:128 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-table.js brain:open-table | static/js/brain/brain-table.js:133 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain3d-scene.js change | static/js/brain/brain3d-scene.js:46 |  |  |  |
| brain3d-scene.js start | static/js/brain/brain3d-scene.js:47 |  |  |  |
| brain3d-scene.js pointerdown | static/js/brain/brain3d-scene.js:96 |  |  |  |
| brain3d-scene.js pointerup | static/js/brain/brain3d-scene.js:97 |  |  |  |
| brain3d-tab.js click | static/js/brain/brain3d-tab.js:211 |  |  |  |
| brain3d-tab.js keydown | static/js/brain/brain3d-tab.js:215 |  |  |  |
| brain3d-tab.js shown.bs.tab | static/js/brain/brain3d-tab.js:219 |  |  |  |
| brain3d-tab.js hidden.bs.tab | static/js/brain/brain3d-tab.js:220 |  |  |  |
| brain3d-tab.js pagehide | static/js/brain/brain3d-tab.js:222 |  |  |  |
| ds-agents-evals.js click | static/js/brain/ds/ds-agents-evals.js:175, static/js/brain/ds/ds-agents-evals.js:253 |  |  |  |
| ds-agents-evals.js submit | static/js/brain/ds/ds-agents-evals.js:251 |  |  |  |
| ds-agents-evals.js ds:agents-detail | static/js/brain/ds/ds-agents-evals.js:254 |  |  |  |
| ds-agents-evals.js visibilitychange | static/js/brain/ds/ds-agents-evals.js:263 |  |  |  |
| ds-agents-evals.js pagehide | static/js/brain/ds/ds-agents-evals.js:267 |  |  |  |
| ds-agents-grow.js click | static/js/brain/ds/ds-agents-grow.js:75 |  |  |  |
| ds-agents-grow.js ds:agents-detail | static/js/brain/ds/ds-agents-grow.js:157 |  |  |  |
| ds-agents-marks.js click | static/js/brain/ds/ds-agents-marks.js:53 |  |  |  |
| ds-agents-marks.js ds:agents-detail | static/js/brain/ds/ds-agents-marks.js:160 |  |  |  |
| ds-agents-short.js click | static/js/brain/ds/ds-agents-short.js:51 |  |  |  |
| ds-agents.js click | static/js/brain/ds/ds-agents.js:166, static/js/brain/ds/ds-agents.js:179, static/js/brain/ds/ds-agents.js:187, static/js/brain/ds/ds-agents.js:189 |  |  |  |
| ds-agents.js change | static/js/brain/ds/ds-agents.js:175 |  |  |  |
| ds-ask-admin.js ds:ask-state | static/js/brain/ds/ds-ask-admin.js:109 |  |  |  |
| ds-ask-admin.js click | static/js/brain/ds/ds-ask-admin.js:115 |  |  |  |
| ds-ask-admin.js submit | static/js/brain/ds/ds-ask-admin.js:123 |  |  |  |
| ds-ask.js submit | static/js/brain/ds/ds-ask.js:241 |  |  |  |
| ds-ask.js click | static/js/brain/ds/ds-ask.js:251, static/js/brain/ds/ds-ask.js:252 |  |  |  |
| ds-ask.js DOMContentLoaded | static/js/brain/ds/ds-ask.js:261 |  |  |  |
| ds-inbox-ask.js input | static/js/brain/ds/ds-inbox-ask.js:77, static/js/brain/ds/ds-inbox-ask.js:185 |  |  |  |
| ds-inbox-card.js change | static/js/brain/ds/ds-inbox-card.js:200 |  |  |  |
| ds-inbox-card.js input | static/js/brain/ds/ds-inbox-card.js:201 |  |  |  |
| ds-inbox-clock.js visibilitychange | static/js/brain/ds/ds-inbox-clock.js:98 |  |  |  |
| ds-inbox-clock.js pointerover | static/js/brain/ds/ds-inbox-clock.js:99 |  |  |  |
| ds-inbox-clock.js focusin | static/js/brain/ds/ds-inbox-clock.js:100 |  |  |  |
| ds-inbox-erp-nav.js ds:inbox-ready | static/js/brain/ds/ds-inbox-erp-nav.js:42 |  |  |  |
| ds-inbox-erp-nav.js DOMContentLoaded | static/js/brain/ds/ds-inbox-erp-nav.js:43 |  |  |  |
| ds-inbox-erp.js click | static/js/brain/ds/ds-inbox-erp.js:257 |  |  |  |
| ds-inbox-erp.js input | static/js/brain/ds/ds-inbox-erp.js:270 |  |  |  |
| ds-inbox-erp.js change | static/js/brain/ds/ds-inbox-erp.js:271, static/js/brain/ds/ds-inbox-erp.js:275 |  |  |  |
| ds-inbox-erp.js keydown | static/js/brain/ds/ds-inbox-erp.js:272 |  |  |  |
| ds-inbox-erp.js ds:inbox-bin | static/js/brain/ds/ds-inbox-erp.js:276 |  |  |  |
| ds-inbox-erp.js ds:inbox-ready | static/js/brain/ds/ds-inbox-erp.js:289 |  |  |  |
| ds-inbox-erp.js DOMContentLoaded | static/js/brain/ds/ds-inbox-erp.js:290 |  |  |  |
| ds-inbox-group.js click | static/js/brain/ds/ds-inbox-group.js:202 |  |  |  |
| ds-inbox-learned.js click | static/js/brain/ds/ds-inbox-learned.js:106 |  |  |  |
| ds-inbox-question.js input | static/js/brain/ds/ds-inbox-question.js:87 |  |  |  |
| ds-inbox-recheck.js click | static/js/brain/ds/ds-inbox-recheck.js:158 |  |  |  |
| ds-inbox-releases.js click | static/js/brain/ds/ds-inbox-releases.js:87, static/js/brain/ds/ds-inbox-releases.js:88, static/js/brain/ds/ds-inbox-releases.js:89, static/js/brain/ds/ds-inbox-releases.js:130, static/js/brain/ds/ds-inbox-releases.js:152, static/js/brain/ds/ds-inbox-releases.js:153 |  |  |  |
| ds-inbox-table.js change | static/js/brain/ds/ds-inbox-table.js:134 |  |  |  |
| ds-inbox-undo.js click | static/js/brain/ds/ds-inbox-undo.js:97 |  |  |  |
| ds-inbox.js click | static/js/brain/ds/ds-inbox.js:270 |  |  |  |
| ds-inbox.js change | static/js/brain/ds/ds-inbox.js:287 |  |  |  |
| ds-inbox.js keydown | static/js/brain/ds/ds-inbox.js:288 |  |  |  |
| ds-item.js click | static/js/brain/ds/ds-item.js:55, static/js/brain/ds/ds-item.js:76 |  |  |  |
| ds-item.js keydown | static/js/brain/ds/ds-item.js:62 |  |  |  |
| ds-item.js DOMContentLoaded | static/js/brain/ds/ds-item.js:165 |  |  |  |
| ds-onto-kit.js resize | static/js/brain/ds/ds-onto-kit.js:66 |  |  |  |
| ds-onto-kit.js click | static/js/brain/ds/ds-onto-kit.js:105 |  |  |  |
| ds-onto-map.js brain:open-table | static/js/brain/ds/ds-onto-map.js:35 |  |  |  |
| ds-onto-map.js DOMContentLoaded | static/js/brain/ds/ds-onto-map.js:40 |  |  |  |
| ds-onto.js click | static/js/brain/ds/ds-onto.js:155, static/js/brain/ds/ds-onto.js:156, static/js/brain/ds/ds-onto.js:157, static/js/brain/ds/ds-onto.js:159 |  |  |  |
| ds-onto.js input | static/js/brain/ds/ds-onto.js:158 |  |  |  |
| ds-onto.js DOMContentLoaded | static/js/brain/ds/ds-onto.js:160 |  |  |  |
| ds-request-list.js click | static/js/brain/ds/ds-request-list.js:82, static/js/brain/ds/ds-request-list.js:83 |  |  |  |
| ds-request-start.js submit | static/js/brain/ds/ds-request-start.js:59 |  |  |  |
| ds-request-start.js input | static/js/brain/ds/ds-request-start.js:89 |  |  |  |
| ds-request-start.js click | static/js/brain/ds/ds-request-start.js:90 |  |  |  |
| ds-request-start.js DOMContentLoaded | static/js/brain/ds/ds-request-start.js:105 |  |  |  |
| ds-request.js click | static/js/brain/ds/ds-request.js:107 |  |  |  |
| ds-request.js submit | static/js/brain/ds/ds-request.js:121 |  |  |  |
| ds-search-preview.js click | static/js/brain/ds/ds-search-preview.js:179 |  |  |  |
| ds-search.js submit | static/js/brain/ds/ds-search.js:198 |  |  |  |
| ds-search.js click | static/js/brain/ds/ds-search.js:204, static/js/brain/ds/ds-search.js:234, static/js/brain/ds/ds-search.js:235, static/js/brain/ds/ds-search.js:237 |  |  |  |
| ds-search.js change | static/js/brain/ds/ds-search.js:223 |  |  |  |
| ds-search.js keydown | static/js/brain/ds/ds-search.js:242 |  |  |  |
| ds-shell.js submit | static/js/brain/ds/ds-shell.js:73 |  |  |  |
| ds-shell.js click | static/js/brain/ds/ds-shell.js:94, static/js/brain/ds/ds-shell.js:97 |  |  |  |
| ds-shell.js keydown | static/js/brain/ds/ds-shell.js:101 |  |  |  |
| ds-shell.js DOMContentLoaded | static/js/brain/ds/ds-shell.js:122 |  |  |  |

## JS 누르는 자리 (98)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| brain-ask.js [data-question] | static/js/brain/brain-ask.js:167 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-ask.js [data-feedback] | static/js/brain/brain-ask.js:169 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-ask.js [data-fix-send] | static/js/brain/brain-ask.js:183 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-ask.js #brain-tab-ask | static/js/brain/brain-ask.js:190 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-inbox-question.js [data-change-id] | static/js/brain/brain-inbox-question.js:97 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-inbox.js [data-change-id] | static/js/brain/brain-inbox.js:223 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-inbox.js [data-card-id] | static/js/brain/brain-inbox.js:240 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-inbox.js [data-brain-answer] | static/js/brain/brain-inbox.js:247 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-inbox.js [data-brain-table-apply] | static/js/brain/brain-inbox.js:253 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-inbox.js [data-brain-bin-open], [data-brain-bin-back] | static/js/brain/brain-inbox.js:258 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-inbox.js [data-brain-act] | static/js/brain/brain-inbox.js:264 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-inbox.js #brain-tab-inbox | static/js/brain/brain-inbox.js:265 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-item-actions.js [data-brain-propose-open] | static/js/brain/brain-item-actions.js:164 |  |  |  |
| brain-item-actions.js [data-brain-propose-cancel] | static/js/brain/brain-item-actions.js:169 |  |  |  |
| brain-item-actions.js [data-brain-rollback-to] | static/js/brain/brain-item-actions.js:173 |  |  |  |
| brain-neighbours.js [data-brain-nb-depth] | static/js/brain/brain-neighbours.js:175 |  |  |  |
| brain-neighbours.js [data-brain-nb-kind] | static/js/brain/brain-neighbours.js:184 |  |  |  |
| brain-neighbours.js [data-brain-nb-select] | static/js/brain/brain-neighbours.js:191 |  |  |  |
| brain-onto.js [data-onto-pane] | static/js/brain/brain-onto.js:52 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-onto.js [data-onto-kind] | static/js/brain/brain-onto.js:146 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-onto.js [data-onto-open-table] | static/js/brain/brain-onto.js:153 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-page.js [data-brain-open-table] | static/js/brain/brain-page.js:76 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-recheck.js [data-recheck-ok] | static/js/brain/brain-recheck.js:100 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-recheck.js [data-recheck-key] | static/js/brain/brain-recheck.js:102 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-table.js [data-brain-filter] | static/js/brain/brain-table.js:121 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain3d-tab.js [data-brain3d-pick] | static/js/brain/brain3d-tab.js:212 |  |  |  |
| ds-agents-kit.js .fb-agents-reads | static/js/brain/ds/ds-agents-kit.js:88 |  |  |  |
| ds-agents.js [data-ds-agent] | static/js/brain/ds/ds-agents.js:167 |  |  |  |
| ds-agents.js [data-ds-agents-level] | static/js/brain/ds/ds-agents.js:176 |  |  |  |
| ds-agents.js [data-ds-agents-undo] | static/js/brain/ds/ds-agents.js:180 |  |  |  |
| ds-ask-admin.js [data-ds-ask-admin-link] | static/js/brain/ds/ds-ask-admin.js:116 |  |  |  |
| ds-ask.js [data-question] | static/js/brain/ds/ds-ask.js:193 |  |  |  |
| ds-ask.js [data-feedback] | static/js/brain/ds/ds-ask.js:196 |  |  |  |
| ds-ask.js [data-ds-ask-team-send] | static/js/brain/ds/ds-ask.js:208 |  |  |  |
| ds-ask.js [data-fix-send] | static/js/brain/ds/ds-ask.js:213 |  |  |  |
| ds-ask.js a, button, textarea | static/js/brain/ds/ds-ask.js:217 |  |  |  |
| ds-ask.js [data-ds-ask-pick] | static/js/brain/ds/ds-ask.js:224 |  |  |  |
| ds-ask.js [data-ds-ask-new] | static/js/brain/ds/ds-ask.js:229 |  |  |  |
| ds-inbox-act.js [data-card-id] | static/js/brain/ds/ds-inbox-act.js:67, static/js/brain/ds/ds-inbox-act.js:122, static/js/brain/ds/ds-inbox-act.js:168 |  |  |  |
| ds-inbox-act.js [data-ds-reject-box] | static/js/brain/ds/ds-inbox-act.js:73 |  |  |  |
| ds-inbox-act.js details | static/js/brain/ds/ds-inbox-act.js:132 |  |  |  |
| ds-inbox-act.js [data-change-id] | static/js/brain/ds/ds-inbox-act.js:148 |  |  |  |
| ds-inbox-act.js [data-ds-inbox-cards] | static/js/brain/ds/ds-inbox-act.js:175 |  |  |  |
| ds-inbox-ask.js [data-ds-reject-box] | static/js/brain/ds/ds-inbox-ask.js:46, static/js/brain/ds/ds-inbox-ask.js:276 |  |  |  |
| ds-inbox-ask.js [data-card-id] | static/js/brain/ds/ds-inbox-ask.js:247, static/js/brain/ds/ds-inbox-ask.js:280 |  |  |  |
| ds-inbox-clock.js [data-ds-clock] | static/js/brain/ds/ds-inbox-clock.js:94 |  |  |  |
| ds-inbox-erp.js [data-erp-aside] | static/js/brain/ds/ds-inbox-erp.js:216, static/js/brain/ds/ds-inbox-erp.js:267 |  |  |  |
| ds-inbox-erp.js [data-erp-card] | static/js/brain/ds/ds-inbox-erp.js:217, static/js/brain/ds/ds-inbox-erp.js:229 |  |  |  |
| ds-inbox-erp.js [data-erp-agent-nav] | static/js/brain/ds/ds-inbox-erp.js:260 |  |  |  |
| ds-inbox-erp.js [data-ds-nav="inbox"] | static/js/brain/ds/ds-inbox-erp.js:262 |  |  |  |
| ds-inbox-erp.js [data-erp-act] | static/js/brain/ds/ds-inbox-erp.js:263 |  |  |  |
| ds-inbox-erp.js [data-erp-section], [data-erp-aside], [data-ds-inbox-erp-card] | static/js/brain/ds/ds-inbox-erp.js:264 |  |  |  |
| ds-inbox-group.js [data-ds-group-act], [data-ds-group-wrong] | static/js/brain/ds/ds-inbox-group.js:204 |  |  |  |
| ds-inbox-group.js [data-ds-group], [data-ds-group-phone] | static/js/brain/ds/ds-inbox-group.js:205 |  |  |  |
| ds-inbox-learned.js [data-learned-act] | static/js/brain/ds/ds-inbox-learned.js:107 |  |  |  |
| ds-inbox-learned.js [data-learned-id] | static/js/brain/ds/ds-inbox-learned.js:108 |  |  |  |
| ds-inbox-phone.js .fb-phone-card | static/js/brain/ds/ds-inbox-phone.js:134 |  |  |  |
| ds-inbox-phone.js a, input, select, textarea, label | static/js/brain/ds/ds-inbox-phone.js:137 |  |  |  |
| ds-inbox-phone.js button | static/js/brain/ds/ds-inbox-phone.js:137 |  |  |  |
| ds-inbox-phone.js [data-ds-phone-more] | static/js/brain/ds/ds-inbox-phone.js:211 |  |  |  |
| ds-inbox-phone.js [data-ds-phone-pc-toggle] | static/js/brain/ds/ds-inbox-phone.js:212 |  |  |  |
| ds-inbox-question.js [data-change-id] | static/js/brain/ds/ds-inbox-question.js:182 |  |  |  |
| ds-inbox-recheck.js [data-link-answer] | static/js/brain/ds/ds-inbox-recheck.js:159 |  |  |  |
| ds-inbox-recheck.js [data-recheck-link] | static/js/brain/ds/ds-inbox-recheck.js:161 |  |  |  |
| ds-inbox-recheck.js [data-recheck-ok] | static/js/brain/ds/ds-inbox-recheck.js:164 |  |  |  |
| ds-inbox-recheck.js [data-recheck-key] | static/js/brain/ds/ds-inbox-recheck.js:166 |  |  |  |
| ds-inbox-undo.js [data-ds-shell] | static/js/brain/ds/ds-inbox-undo.js:27 |  |  |  |
| ds-inbox.js [data-ds-shell] | static/js/brain/ds/ds-inbox.js:28 |  |  |  |
| ds-inbox.js [data-ds-inbox-bin-nav], [data-ds-nav="inbox"], [data-ds-bin-open], [data-ds-inbox-back] | static/js/brain/ds/ds-inbox.js:258 |  |  |  |
| ds-inbox.js [data-ds-inbox-know], [data-ds-inbox-own], [data-ds-phone-pc-list] | static/js/brain/ds/ds-inbox.js:267 |  |  |  |
| ds-inbox.js [data-ds-answer] | static/js/brain/ds/ds-inbox.js:273 |  |  |  |
| ds-inbox.js [data-ds-table-apply] | static/js/brain/ds/ds-inbox.js:278 |  |  |  |
| ds-inbox.js [data-ds-inbox-bulk] | static/js/brain/ds/ds-inbox.js:280 |  |  |  |
| ds-inbox.js [data-ds-act] | static/js/brain/ds/ds-inbox.js:282 |  |  |  |
| ds-item.js [data-ds-item-tab] | static/js/brain/ds/ds-item.js:56 |  |  |  |
| ds-item.js [data-ds-item-open] | static/js/brain/ds/ds-item.js:57 |  |  |  |
| ds-onto-kit.js [data-onto-pane] | static/js/brain/ds/ds-onto-kit.js:106 |  |  |  |
| ds-onto-kit.js [data-onto-group-body] | static/js/brain/ds/ds-onto-kit.js:180 |  |  |  |
| ds-onto.js [data-onto-group] | static/js/brain/ds/ds-onto.js:130 |  |  |  |
| ds-onto.js [data-onto-kind] | static/js/brain/ds/ds-onto.js:135 |  |  |  |
| ds-request-list.js [data-ds-inbox] | static/js/brain/ds/ds-request-list.js:44 |  |  |  |
| ds-request-start.js [data-ds-ask-form] | static/js/brain/ds/ds-request-start.js:67 |  |  |  |
| ds-request.js [data-ds-req-line] | static/js/brain/ds/ds-request.js:87 |  |  |  |
| ds-request.js [data-ds-req-skip] | static/js/brain/ds/ds-request.js:110 |  |  |  |
| ds-request.js [data-ds-req-apply] | static/js/brain/ds/ds-request.js:112 |  |  |  |
| ds-request.js [data-ds-req-confirm] | static/js/brain/ds/ds-request.js:113 |  |  |  |
| ds-request.js [data-ds-req-ask] | static/js/brain/ds/ds-request.js:114 |  |  |  |
| ds-request.js [data-ds-req-no] | static/js/brain/ds/ds-request.js:115 |  |  |  |
| ds-request.js [data-ds-req-do] | static/js/brain/ds/ds-request.js:116 |  |  |  |
| ds-search-preview.js [data-ds-preview-step] | static/js/brain/ds/ds-search-preview.js:180 |  |  |  |
| ds-search.js details | static/js/brain/ds/ds-search.js:68 |  |  |  |
| ds-search.js [data-ds-type] | static/js/brain/ds/ds-search.js:205 |  |  |  |
| ds-search.js [data-ds-search-all] | static/js/brain/ds/ds-search.js:206 |  |  |  |
| ds-search.js [data-ds-chip-toggle] | static/js/brain/ds/ds-search.js:207 |  |  |  |
| ds-search.js [data-ds-filter] | static/js/brain/ds/ds-search.js:224 |  |  |  |
| ds-search.js a | static/js/brain/ds/ds-search.js:238 |  |  |  |
| ds-search.js [data-ds-row-key] | static/js/brain/ds/ds-search.js:239, static/js/brain/ds/ds-search.js:243 |  |  |  |
| ds-shell.js [data-ds-tabs], .fb-nav-phone-count | static/js/brain/ds/ds-shell.js:58 |  |  |  |

## JS 내보내는 신호 (6)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| brain-ask.js brain:ask-state | static/js/brain/brain-ask.js:49 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-onto.js brain:open-table | static/js/brain/brain-onto.js:155 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| ds-agents.js ds:agents-detail | static/js/brain/ds/ds-agents.js:99 |  |  |  |
| ds-ask.js ds:ask-state | static/js/brain/ds/ds-ask.js:53 |  |  |  |
| ds-inbox.js ds:inbox-bin | static/js/brain/ds/ds-inbox.js:189 |  |  |  |
| ds-inbox.js ds:inbox-ready | static/js/brain/ds/ds-inbox.js:297 |  |  |  |

## JS 붙이는 표지 (40)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| brain-inbox-card.js data-reject-code | static/js/brain/brain-inbox-card.js:199 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-inbox-question.js data-brain-money-ok | static/js/brain/brain-inbox-question.js:129 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-inbox.js data-brain-label | static/js/brain/brain-inbox.js:211 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain-releases.js data-loaded | static/js/brain/brain-releases.js:79 |  | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| brain3d-tab.js data-brain3d-verdict | static/js/brain/brain3d-tab.js:63, static/js/brain/brain3d-tab.js:69 |  |  |  |
| brain3d-tab.js data-brain3d-selected | static/js/brain/brain3d-tab.js:151 |  |  |  |
| brain3d-tab.js data-brain3d-fps | static/js/brain/brain3d-tab.js:188 |  |  |  |
| ds-ask-past.js data-question-of | static/js/brain/ds/ds-ask-past.js:39 |  |  |  |
| ds-ask.js data-ds-ask-current | static/js/brain/ds/ds-ask.js:99, static/js/brain/ds/ds-ask.js:167 |  |  |  |
| ds-ask.js data-question-of | static/js/brain/ds/ds-ask.js:159 |  |  |  |
| ds-inbox-act.js data-ds-label | static/js/brain/ds/ds-inbox-act.js:131 |  |  |  |
| ds-inbox-act.js data-ds-editing | static/js/brain/ds/ds-inbox-act.js:142 |  |  |  |
| ds-inbox-ask.js data-reject-code | static/js/brain/ds/ds-inbox-ask.js:69 |  |  |  |
| ds-inbox-ask.js data-ds-orig | static/js/brain/ds/ds-inbox-ask.js:208 |  |  |  |
| ds-inbox-ask.js data-ds-label | static/js/brain/ds/ds-inbox-ask.js:261 |  |  |  |
| ds-inbox-card.js data-ds-extra | static/js/brain/ds/ds-inbox-card.js:101 |  |  |  |
| ds-inbox-card.js data-ds-label | static/js/brain/ds/ds-inbox-card.js:128 |  |  |  |
| ds-inbox-clock.js data-ds-clock | static/js/brain/ds/ds-inbox-clock.js:106 |  |  |  |
| ds-inbox-erp-card.js data-erp-code | static/js/brain/ds/ds-inbox-erp-card.js:81 |  |  |  |
| ds-inbox-erp-card.js data-erp-reject-box | static/js/brain/ds/ds-inbox-erp-card.js:129 |  |  |  |
| ds-inbox-group.js data-ds-group-wrong | static/js/brain/ds/ds-inbox-group.js:57 |  |  |  |
| ds-inbox-group.js data-ds-group-act | static/js/brain/ds/ds-inbox-group.js:72, static/js/brain/ds/ds-inbox-group.js:74, static/js/brain/ds/ds-inbox-group.js:76, static/js/brain/ds/ds-inbox-group.js:78, static/js/brain/ds/ds-inbox-group.js:80, static/js/brain/ds/ds-inbox-group.js:117, static/js/brain/ds/ds-inbox-group.js:119 |  |  |  |
| ds-inbox-learned.js data-learned-act | static/js/brain/ds/ds-inbox-learned.js:27, static/js/brain/ds/ds-inbox-learned.js:122 |  |  |  |
| ds-inbox-linkpick.js data-pick | static/js/brain/ds/ds-inbox-linkpick.js:57 |  |  |  |
| ds-inbox-linkpick.js data-pick-to | static/js/brain/ds/ds-inbox-linkpick.js:58 |  |  |  |
| ds-inbox-phone.js data-ds-ask-yes | static/js/brain/ds/ds-inbox-phone.js:121 |  |  |  |
| ds-inbox-phone.js data-ds-inbox-own | static/js/brain/ds/ds-inbox-phone.js:172 |  |  |  |
| ds-inbox-question.js data-ds-answer | static/js/brain/ds/ds-inbox-question.js:32 |  |  |  |
| ds-inbox-question.js data-ds-money-ok | static/js/brain/ds/ds-inbox-question.js:201 |  |  |  |
| ds-inbox-recheck.js data-recheck-ok | static/js/brain/ds/ds-inbox-recheck.js:45 |  |  |  |
| ds-inbox-releases.js data-loaded | static/js/brain/ds/ds-inbox-releases.js:69 |  |  |  |
| ds-inbox-table.js data-ds-table-apply | static/js/brain/ds/ds-inbox-table.js:141 |  |  |  |
| ds-inbox.js data-ds-bin-open | static/js/brain/ds/ds-inbox.js:142 |  |  |  |
| ds-inbox.js data-ds-inbox-bin | static/js/brain/ds/ds-inbox.js:189 |  |  |  |
| ds-inbox.js data-ds-inbox-ready | static/js/brain/ds/ds-inbox.js:296 |  |  |  |
| ds-onto-kit.js data-label | static/js/brain/ds/ds-onto-kit.js:74 |  |  |  |
| ds-request.js data-ds-req-was | static/js/brain/ds/ds-request.js:51 |  |  |  |
| ds-shell.js data-foms-ui-zoom-key | static/js/brain/ds/ds-shell.js:31 |  |  |  |
| ds-shell.js data-foms-ui-zoom | static/js/brain/ds/ds-shell.js:39 |  |  |  |
| ds-shell.js data-ds-shell-ready | static/js/brain/ds/ds-shell.js:112 |  |  |  |

## JS 부르는 주소 (7)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| brain-review-view.js /photos/ | static/js/brain/brain-review-view.js:144 |  |  |  |
| ds-agents.js /api/ai-staff | static/js/brain/ds/ds-agents.js:22 |  |  |  |
| ds-inbox-act.js /pick | static/js/brain/ds/ds-inbox-act.js:78, static/js/brain/ds/ds-inbox-act.js:95 |  |  |  |
| ds-inbox-erp.js /api/erp-actions | static/js/brain/ds/ds-inbox-erp.js:30 |  |  |  |
| ds-inbox-erp.js /proposals/ | static/js/brain/ds/ds-inbox-erp.js:146, static/js/brain/ds/ds-inbox-erp.js:188, static/js/brain/ds/ds-inbox-erp.js:194, static/js/brain/ds/ds-inbox-erp.js:208 |  |  |  |
| ds-onto.js /erp/ | static/js/brain/ds/ds-onto.js:50 |  |  |  |
| ds-search.js /api/brain/items/ | static/js/brain/ds/ds-search.js:31 |  |  |  |

## 화면이 넘기는 주소 (77)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| agents.html data-list-url | templates/brain/ds/agents.html | {{ url_for('ai_staff_api.ai_staff_list') }} |  |  |
| agents.html data-page-url | templates/brain/ds/agents.html | {{ url_for('brain_web.index') }} |  |  |
| agents.html data-levels-url | templates/brain/ds/agents.html | {{ url_for('ai_staff_api.ai_staff_levels') }} |  |  |
| agents.html data-prompt-url | templates/brain/ds/agents.html | {{ url_for('ai_staff_api.ai_staff_instructions', key='__KEY__') }} |  |  |
| ask.html data-state-url | templates/brain/ds/ask.html | {{ url_for('brain_chat_api.brain_chat_state') }} |  |  |
| ask.html data-ask-url | templates/brain/ds/ask.html | {{ url_for('brain_chat_api.brain_chat_ask') }} |  |  |
| ask.html data-history-url | templates/brain/ds/ask.html | {{ url_for('brain_chat_api.brain_chat_history') }} |  |  |
| ask.html data-feedback-url | templates/brain/ds/ask.html | {{ url_for('brain_chat_api.brain_chat_feedback', question_id=0) }} |  |  |
| ask.html data-question-url | templates/brain/ds/ask.html | {{ url_for('brain_chat_api.brain_chat_question', question_id=0) }} |  |  |
| ask.html data-team-url | templates/brain/ds/ask.html | {{ url_for('brain_chat_api.brain_chat_ask_team', question_id=0) }} |  |  |
| ask.html data-settings-url | templates/brain/ds/ask.html | {{ url_for('brain_chat_api.brain_chat_settings_save') }} |  |  |
| ask.html data-start-url | templates/brain/ds/ask.html | {{ url_for('brain_change_api.brain_change_start') }} |  |  |
| inbox.html data-page-url | templates/brain/ds/inbox.html | {{ url_for('brain_web.index') }} |  |  |
| inbox.html data-inbox-url | templates/brain/ds/inbox.html | {{ url_for('brain_review_api.brain_inbox') }} |  |  |
| inbox.html data-proposals-url | templates/brain/ds/inbox.html | {{ url_for('brain_review_api.brain_propose') }} |  |  |
| inbox.html data-bulk-url | templates/brain/ds/inbox.html | {{ url_for('brain_review_api.brain_bulk_apply') }} |  |  |
| inbox.html data-recheck-url | templates/brain/ds/inbox.html | {{ url_for('brain_review_api.brain_recheck') }} |  |  |
| inbox.html data-recheck-confirm-url | templates/brain/ds/inbox.html | {{ url_for('brain_review_api.brain_recheck_confirm') }} |  |  |
| inbox.html data-recheck-link-url | templates/brain/ds/inbox.html | {{ url_for('brain_review_api.brain_recheck_link') }} |  |  |
| inbox.html data-releases-url | templates/brain/ds/inbox.html | {{ url_for('brain_api.brain_releases') }} |  |  |
| inbox.html data-learned-url | templates/brain/ds/inbox.html | {{ url_for('brain_review_api.brain_learned') }} |  |  |
| item.html data-usage-url | templates/brain/ds/item.html | {{ url_for('brain_api.brain_item_usage', key=it.key) }} |  |  |
| item.html data-onto-url | templates/brain/ds/item.html | {{ url_for('brain_web.index', tab='onto') }} |  |  |
| layout.html data-badge-url | templates/brain/ds/layout.html | /api/erp-actions/badge |  |  |
| onto.html data-onto-url | templates/brain/ds/onto.html | {{ url_for('brain_api.brain_ontology') }} |  |  |
| onto.html data-page-url | templates/brain/ds/onto.html | {{ url_for('brain_web.index') }} |  |  |
| onto.html data-quality-url | templates/brain/ds/onto.html | {{ url_for('brain_api.brain_quality') }} |  |  |
| onto.html data-fill-url | templates/brain/ds/onto.html | {{ url_for('brain_web.index', tab='inbox') }} |  |  |
| agents_evals.html data-detail-url | templates/brain/ds/partials/agents_evals.html | {{ url_for('ai_staff_api.ai_staff_detail', key='cs') }} |  |  |
| agents_evals.html data-fill-url | templates/brain/ds/partials/agents_evals.html | {{ url_for('brain_web.index', tab='inbox') }} |  |  |
| agents_evals.html data-run-url | templates/brain/ds/partials/agents_evals.html | {{ url_for('ai_staff_api.ai_staff_evals_run') }} |  |  |
| agents_evals.html data-settings-url | templates/brain/ds/partials/agents_evals.html | {{ url_for('ai_staff_api.ai_staff_evals_settings') }} |  |  |
| agents_evals.html data-fix-url | templates/brain/ds/partials/agents_evals.html | {{ url_for('ai_staff_api.ai_staff_evals_fix_set') }} |  |  |
| agents_evals.html data-marks-url | templates/brain/ds/partials/agents_evals.html | {{ url_for('ai_staff_api.ai_staff_evals_marks') }} |  |  |
| agents_evals.html data-grow-url | templates/brain/ds/partials/agents_evals.html | {{ url_for('ai_staff_api.ai_staff_evals_grow') }} |  |  |
| inbox_erp_nav.html data-erp-nav-api | templates/brain/ds/partials/inbox_erp_nav.html | /api/erp-actions |  |  |
| inbox_erp_section.html data-erp-api | templates/brain/ds/partials/inbox_erp_section.html | /api/erp-actions |  |  |
| item_aside.html data-proposals-url | templates/brain/ds/partials/item_aside.html | {{ url_for('brain_review_api.brain_propose') }} |  |  |
| onto_map.html data-type-map-url | templates/brain/ds/partials/onto_map.html | {{ url_for('brain_api.brain_type_map') }} |  |  |
| onto_map.html data-cytoscape-url | templates/brain/ds/partials/onto_map.html | {{ asset_url('vendor/cytoscape-3.34.4.esm.min.js') }} |  |  |
| onto_map.html data-dagre-url | templates/brain/ds/partials/onto_map.html | {{ asset_url('vendor/cytoscape-dagre-4.0.1.esm.min.js') }} |  |  |
| request_input.html data-start-url | templates/brain/ds/partials/request_input.html | {{ url_for('brain_change_api.brain_change_start') }} |  |  |
| request_list.html data-list-url | templates/brain/ds/partials/request_list.html | {{ url_for('brain_change_api.brain_change_list') }} |  |  |
| search_main.html data-search-url | templates/brain/ds/partials/search_main.html | {{ url_for('brain_api.brain_search') }} |  |  |
| search_main.html data-table-url | templates/brain/ds/partials/search_main.html | {{ url_for('brain_api.brain_table') }} |  |  |
| search_main.html data-export-url | templates/brain/ds/partials/search_main.html | {{ url_for('brain_api.brain_table_export') }} |  |  |
| search_main.html data-page-url | templates/brain/ds/partials/search_main.html | {{ url_for('brain_web.index') }} |  |  |
| search_main.html data-item-api | templates/brain/ds/partials/search_main.html | /api/brain/items/ |  |  |
| request.html data-apply-url | templates/brain/ds/request.html | {{ url_for('brain_change_api.brain_change_apply', request_id=req.id) }} |  |  |
| request.html data-discard-url | templates/brain/ds/request.html | {{ url_for('brain_change_api.brain_change_discard', request_id=req.id) }} |  |  |
| request.html data-revert-url | templates/brain/ds/request.html | {{ url_for('brain_change_api.brain_change_revert', request_id=req.id) }} |  |  |
| request.html data-answer-url | templates/brain/ds/request.html | {{ url_for('brain_change_api.brain_change_answer', request_id=req.id) }} |  |  |
| index.html data-search-url | templates/brain/index.html | {{ url_for('brain_api.brain_search') }} | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| index.html data-table-url | templates/brain/index.html | {{ url_for('brain_api.brain_table') }} | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| index.html data-releases-url | templates/brain/index.html | {{ url_for('brain_api.brain_releases') }} | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| index.html data-type-map-url | templates/brain/index.html | {{ url_for('brain_api.brain_type_map') }} | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| index.html data-onto-url | templates/brain/index.html | {{ url_for('brain_api.brain_ontology') }} | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| index.html data-page-url | templates/brain/index.html | {{ url_for('brain_web.index') }} | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| index.html data-cytoscape-url | templates/brain/index.html | {{ asset_url('vendor/cytoscape-3.34.4.esm.min.js') }} | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| index.html data-dagre-url | templates/brain/index.html | {{ asset_url('vendor/cytoscape-dagre-4.0.1.esm.min.js') }} | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| index.html data-inbox-url | templates/brain/index.html | {{ url_for('brain_review_api.brain_inbox') }} | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| index.html data-proposals-url | templates/brain/index.html | {{ url_for('brain_review_api.brain_propose') }} | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| index.html data-bulk-url | templates/brain/index.html | {{ url_for('brain_review_api.brain_bulk_apply') }} | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| index.html data-recheck-url | templates/brain/index.html | {{ url_for('brain_review_api.brain_recheck') }} | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| index.html data-recheck-confirm-url | templates/brain/index.html | {{ url_for('brain_review_api.brain_recheck_confirm') }} | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| item.html data-proposals-url | templates/brain/item.html | {{ url_for('brain_review_api.brain_propose') }} | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| ask_panel.html data-state-url | templates/brain/partials/ask_panel.html | {{ url_for('brain_chat_api.brain_chat_state') }} | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| ask_panel.html data-ask-url | templates/brain/partials/ask_panel.html | {{ url_for('brain_chat_api.brain_chat_ask') }} | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| ask_panel.html data-feedback-url | templates/brain/partials/ask_panel.html | {{ url_for('brain_chat_api.brain_chat_feedback', question_id=0) }} | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| ask_panel.html data-question-url | templates/brain/partials/ask_panel.html | {{ url_for('brain_chat_api.brain_chat_question', question_id=0) }} | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| ask_panel.html data-settings-url | templates/brain/partials/ask_panel.html | {{ url_for('brain_chat_api.brain_chat_settings_save') }} | 뺌: 새 화면으로 모으기로 하심(2026-12-25) | 옮기지 않음 |
| card_brain3d.html data-three-url | templates/brain/partials/card_brain3d.html | {{ url_for('static', filename='vendor/three-0.187.0/three.module.js') }} |  |  |
| card_brain3d.html data-orbit-url | templates/brain/partials/card_brain3d.html | {{ url_for('static', filename='vendor/three-0.187.0/OrbitControls.js') }} |  |  |
| card_brain3d.html data-points-url | templates/brain/partials/card_brain3d.html | {{ url_for('brain_api.brain_points_api') }} |  |  |
| card_brain3d.html data-around-url | templates/brain/partials/card_brain3d.html | {{ url_for('brain_api.brain_around') }} |  |  |
| card_neighbours.html data-around-url | templates/brain/partials/card_neighbours.html | {{ url_for('brain_api.brain_around') }} |  |  |
| card_neighbours.html data-cytoscape-url | templates/brain/partials/card_neighbours.html | {{ asset_url('vendor/cytoscape-3.34.4.esm.min.js') }} |  |  |

## DB 칸 (183)

| 이름 | 옛 위치 | 자세히 | 새 위치 | 확인 |
|---|---|---|---|---|
| security_logs.id | foms/api/brain.py, foms/services/brain/apply.py, foms/services/brain/auto_recheck.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/change_request_store.py, foms/services/brain/decide.py, foms/services/brain/group_undo.py, foms/services/brain/learned.py, foms/services/brain/link_pick.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/metrics.py, foms/services/brain/plan_proposals.py, foms/services/brain/rollback.py, foms/services/brain/unsure.py |  |  |  |
| security_logs.user_id | foms/api/brain.py, foms/services/brain/apply.py, foms/services/brain/auto_recheck.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/change_request_store.py, foms/services/brain/chat_settings.py, foms/services/brain/decide.py, foms/services/brain/group_undo.py, foms/services/brain/learned.py, foms/services/brain/link_pick.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/metrics.py, foms/services/brain/plan_proposals.py, foms/services/brain/rollback.py, foms/services/brain/unsure.py |  |  |  |
| security_logs.message | foms/api/brain.py, foms/services/brain/apply.py, foms/services/brain/auto_recheck.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/change_request_store.py, foms/services/brain/chat_settings.py, foms/services/brain/decide.py, foms/services/brain/group_undo.py, foms/services/brain/learned.py, foms/services/brain/link_pick.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/plan_proposals.py, foms/services/brain/rollback.py, foms/services/brain/unsure.py |  |  |  |
| security_logs.action | foms/api/brain.py, foms/services/brain/apply.py, foms/services/brain/auto_recheck.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/change_request_store.py, foms/services/brain/chat_settings.py, foms/services/brain/decide.py, foms/services/brain/group_undo.py, foms/services/brain/learned.py, foms/services/brain/link_pick.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/metrics.py, foms/services/brain/plan_proposals.py, foms/services/brain/rollback.py, foms/services/brain/unsure.py |  |  |  |
| security_logs.target_type | foms/api/brain.py, foms/services/brain/apply.py, foms/services/brain/auto_recheck.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/change_request_store.py, foms/services/brain/chat_settings.py, foms/services/brain/decide.py, foms/services/brain/group_undo.py, foms/services/brain/learned.py, foms/services/brain/link_pick.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/plan_proposals.py, foms/services/brain/rollback.py, foms/services/brain/unsure.py |  |  |  |
| security_logs.detail | foms/api/brain.py, foms/services/brain/apply.py, foms/services/brain/auto_recheck.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/change_request_store.py, foms/services/brain/chat_settings.py, foms/services/brain/decide.py, foms/services/brain/group_undo.py, foms/services/brain/learned.py, foms/services/brain/link_pick.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/metrics.py, foms/services/brain/plan_proposals.py, foms/services/brain/rollback.py, foms/services/brain/unsure.py |  |  |  |
| brain_objects.name | foms/persistence/brain/models.py, foms/services/brain/about_items.py, foms/services/brain/ai_gates.py, foms/services/brain/apply.py, foms/services/brain/browse.py, foms/services/brain/bundle_view.py, foms/services/brain/card.py, foms/services/brain/card_evidence.py, foms/services/brain/case_link.py, foms/services/brain/change_request_check.py, foms/services/brain/change_request_hints.py, foms/services/brain/change_request_model.py, foms/services/brain/chat_log.py, foms/services/brain/chat_retrieve.py, foms/services/brain/chat_tools.py, foms/services/brain/decide.py, foms/services/brain/doc_import.py, foms/services/brain/embeddings.py, foms/services/brain/inbox.py, foms/services/brain/interfaces.py, foms/services/brain/judge_neighbours.py, foms/services/brain/labels.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_view.py, foms/services/brain/ontology_view.py, foms/services/brain/orphan_candidates.py, foms/services/brain/plan_proposals.py, foms/services/brain/proposals.py, foms/services/brain/quality.py, foms/services/brain/read.py, foms/services/brain/recheck.py, foms/services/brain/release_view.py, foms/services/brain/retired_guard.py, foms/services/brain/usage_view.py, foms/services/cs_agent/ontology.py |  |  |  |
| brain_changes.id | foms/services/brain/about_items.py, foms/services/brain/apply.py, foms/services/brain/auto_recheck.py, foms/services/brain/born_apply.py, foms/services/brain/born_links.py, foms/services/brain/browse.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/card.py, foms/services/brain/card_evidence.py, foms/services/brain/card_pending.py, foms/services/brain/case_backrefs.py, foms/services/brain/change_request_apply.py, foms/services/brain/chat_reports.py, foms/services/brain/decide.py, foms/services/brain/direct_save.py, foms/services/brain/doc_sync.py, foms/services/brain/group_decide.py, foms/services/brain/inbox.py, foms/services/brain/lane_facts.py, foms/services/brain/learned.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/merge_plan.py, foms/services/brain/metrics.py, foms/services/brain/photo_cards.py, foms/services/brain/plan_links.py, foms/services/brain/plan_proposals.py, foms/services/brain/proposals.py, foms/services/brain/quality.py, foms/services/brain/quality_day_effect.py, foms/services/brain/question_answer.py, foms/services/brain/recheck.py, foms/services/brain/reject_notes.py, foms/services/brain/release_view.py, foms/services/brain/retired_guard.py, foms/services/brain/rollback.py |  |  |  |
| brain_changes.op | foms/services/brain/about_items.py, foms/services/brain/answers.py, foms/services/brain/apply.py, foms/services/brain/auto_recheck.py, foms/services/brain/born_apply.py, foms/services/brain/born_links.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/card_evidence.py, foms/services/brain/card_pending.py, foms/services/brain/change_request_apply.py, foms/services/brain/change_request_check.py, foms/services/brain/chat_reports.py, foms/services/brain/decide.py, foms/services/brain/direct_save.py, foms/services/brain/doc_sync.py, foms/services/brain/group_decide.py, foms/services/brain/inbox.py, foms/services/brain/lane_facts.py, foms/services/brain/learned.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/merge_plan.py, foms/services/brain/plan_links.py, foms/services/brain/proposals.py, foms/services/brain/question_answer.py, foms/services/brain/reject_notes.py, foms/services/brain/release_view.py, foms/services/brain/retired_guard.py, foms/services/brain/rollback.py |  |  |  |
| brain_changes.item_key | foms/services/brain/about_items.py, foms/services/brain/apply.py, foms/services/brain/born_apply.py, foms/services/brain/born_links.py, foms/services/brain/browse.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/card.py, foms/services/brain/card_evidence.py, foms/services/brain/card_pending.py, foms/services/brain/card_rank.py, foms/services/brain/case_backrefs.py, foms/services/brain/change_request_apply.py, foms/services/brain/change_request_check.py, foms/services/brain/chat_reports.py, foms/services/brain/chat_retrieve.py, foms/services/brain/decide.py, foms/services/brain/direct_save.py, foms/services/brain/doc_sync.py, foms/services/brain/inbox.py, foms/services/brain/lane_facts.py, foms/services/brain/learned.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/merge_plan.py, foms/services/brain/photo_cards.py, foms/services/brain/plan_links.py, foms/services/brain/plan_proposals.py, foms/services/brain/proposals.py, foms/services/brain/quality.py, foms/services/brain/quality_day_effect.py, foms/services/brain/question_answer.py, foms/services/brain/recheck.py, foms/services/brain/reject_notes.py, foms/services/brain/release_view.py, foms/services/brain/retired_guard.py, foms/services/brain/rollback.py |  |  |  |
| brain_changes.item_type | foms/services/brain/about_items.py, foms/services/brain/answers.py, foms/services/brain/apply.py, foms/services/brain/born_apply.py, foms/services/brain/born_links.py, foms/services/brain/browse.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/card.py, foms/services/brain/card_evidence.py, foms/services/brain/card_pending.py, foms/services/brain/card_rank.py, foms/services/brain/change_request_check.py, foms/services/brain/chat_reports.py, foms/services/brain/chat_retrieve.py, foms/services/brain/decide.py, foms/services/brain/direct_save.py, foms/services/brain/doc_sync.py, foms/services/brain/group_decide.py, foms/services/brain/inbox.py, foms/services/brain/lane_facts.py, foms/services/brain/learned.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/merge_plan.py, foms/services/brain/photo_cards.py, foms/services/brain/plan_links.py, foms/services/brain/plan_proposals.py, foms/services/brain/proposals.py, foms/services/brain/quality.py, foms/services/brain/quality_day_effect.py, foms/services/brain/question_answer.py, foms/services/brain/recheck.py, foms/services/brain/release_view.py |  |  |  |
| brain_changes.fields | foms/services/brain/about_items.py, foms/services/brain/answers.py, foms/services/brain/apply.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/card_evidence.py, foms/services/brain/card_pending.py, foms/services/brain/change_request_check.py, foms/services/brain/chat_retrieve.py, foms/services/brain/decide.py, foms/services/brain/direct_save.py, foms/services/brain/group_decide.py, foms/services/brain/inbox.py, foms/services/brain/learned.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/merge_plan.py, foms/services/brain/plan_proposals.py, foms/services/brain/proposals.py, foms/services/brain/question_answer.py |  |  |  |
| brain_changes.evidence | foms/services/brain/about_items.py, foms/services/brain/apply.py, foms/services/brain/auto_recheck.py, foms/services/brain/born_apply.py, foms/services/brain/born_links.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/card_evidence.py, foms/services/brain/case_backrefs.py, foms/services/brain/change_request_check.py, foms/services/brain/chat_reports.py, foms/services/brain/inbox.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/merge_plan.py, foms/services/brain/photo_cards.py, foms/services/brain/plan_links.py, foms/services/brain/plan_proposals.py, foms/services/brain/proposals.py, foms/services/brain/question_answer.py, foms/services/brain/retired_guard.py |  |  |  |
| brain_objects.id | foms/services/brain/about_items.py, foms/services/brain/apply.py, foms/services/brain/browse.py, foms/services/brain/bundle_plan.py, foms/services/brain/bundle_view.py, foms/services/brain/card.py, foms/services/brain/card_evidence.py, foms/services/brain/card_pending.py, foms/services/brain/case_link.py, foms/services/brain/chat_log.py, foms/services/brain/conflicts.py, foms/services/brain/decide.py, foms/services/brain/doc_import.py, foms/services/brain/doc_sync.py, foms/services/brain/embed_sources.py, foms/services/brain/inbox.py, foms/services/brain/lane_facts.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_view.py, foms/services/brain/plan_links.py, foms/services/brain/plan_proposals.py, foms/services/brain/proposals.py, foms/services/brain/quality.py, foms/services/brain/quality_day_effect.py, foms/services/brain/question_answer.py, foms/services/brain/read.py, foms/services/brain/recheck.py, foms/services/brain/release_view.py, foms/services/brain/retired_guard.py, foms/services/brain/template_fix.py, foms/services/brain/usage_view.py |  |  |  |
| brain_objects.item_key | foms/services/brain/about_items.py, foms/services/brain/ai_gates.py, foms/services/brain/apply.py, foms/services/brain/around.py, foms/services/brain/browse.py, foms/services/brain/bundle_plan.py, foms/services/brain/bundle_view.py, foms/services/brain/card.py, foms/services/brain/card_evidence.py, foms/services/brain/card_pending.py, foms/services/brain/card_rank.py, foms/services/brain/case_link.py, foms/services/brain/change_request_check.py, foms/services/brain/change_request_hints.py, foms/services/brain/change_request_model.py, foms/services/brain/chat_log.py, foms/services/brain/chat_retrieve.py, foms/services/brain/chat_tools.py, foms/services/brain/conflicts.py, foms/services/brain/decide.py, foms/services/brain/doc_bridge.py, foms/services/brain/doc_import.py, foms/services/brain/doc_sync.py, foms/services/brain/embed_sources.py, foms/services/brain/embeddings.py, foms/services/brain/inbox.py, foms/services/brain/interfaces.py, foms/services/brain/judge_neighbours.py, foms/services/brain/labels.py, foms/services/brain/lane_facts.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_view.py, foms/services/brain/ontology_view.py, foms/services/brain/orphan_candidates.py, foms/services/brain/plan_links.py, foms/services/brain/plan_proposals.py, foms/services/brain/proposals.py, foms/services/brain/quality.py, foms/services/brain/quality_day_effect.py, foms/services/brain/question_answer.py, foms/services/brain/read.py, foms/services/brain/recheck.py, foms/services/brain/release_view.py, foms/services/brain/retired_guard.py, foms/services/brain/store.py, foms/services/brain/template_fix.py, foms/services/brain/usage.py, foms/services/brain/usage_view.py, foms/services/cs_agent/ontology.py |  |  |  |
| brain_objects.version | foms/services/brain/about_items.py, foms/services/brain/ai_gates.py, foms/services/brain/apply.py, foms/services/brain/browse.py, foms/services/brain/case_link.py, foms/services/brain/change_request_check.py, foms/services/brain/decide.py, foms/services/brain/doc_bridge.py, foms/services/brain/doc_import.py, foms/services/brain/doc_sync.py, foms/services/brain/embed_sources.py, foms/services/brain/embeddings.py, foms/services/brain/inbox.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/plan_links.py, foms/services/brain/plan_proposals.py, foms/services/brain/proposals.py, foms/services/brain/quality.py, foms/services/brain/quality_day_effect.py, foms/services/brain/question_answer.py, foms/services/brain/read.py, foms/services/brain/recheck.py, foms/services/brain/release_view.py, foms/services/brain/store.py, foms/services/brain/template_fix.py |  |  |  |
| brain_objects.item_type | foms/services/brain/about_items.py, foms/services/brain/ai_gates.py, foms/services/brain/apply.py, foms/services/brain/around.py, foms/services/brain/browse.py, foms/services/brain/bundle_plan.py, foms/services/brain/card.py, foms/services/brain/card_evidence.py, foms/services/brain/card_pending.py, foms/services/brain/card_rank.py, foms/services/brain/case_link.py, foms/services/brain/change_request_check.py, foms/services/brain/change_request_hints.py, foms/services/brain/change_request_model.py, foms/services/brain/chat_log.py, foms/services/brain/chat_retrieve.py, foms/services/brain/chat_tools.py, foms/services/brain/conflicts.py, foms/services/brain/decide.py, foms/services/brain/doc_bridge.py, foms/services/brain/doc_import.py, foms/services/brain/doc_sync.py, foms/services/brain/embed_sources.py, foms/services/brain/embeddings.py, foms/services/brain/inbox.py, foms/services/brain/interfaces.py, foms/services/brain/judge_neighbours.py, foms/services/brain/labels.py, foms/services/brain/lane_facts.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/ontology_view.py, foms/services/brain/orphan_candidates.py, foms/services/brain/plan_links.py, foms/services/brain/plan_proposals.py, foms/services/brain/proposals.py, foms/services/brain/quality.py, foms/services/brain/quality_day_effect.py, foms/services/brain/question_answer.py, foms/services/brain/read.py, foms/services/brain/recheck.py, foms/services/brain/release_view.py, foms/services/brain/template_fix.py, foms/services/brain/usage.py, foms/services/brain/usage_view.py, foms/services/cs_agent/ontology.py |  |  |  |
| brain_objects.text | foms/services/brain/about_items.py, foms/services/brain/ai_gates.py, foms/services/brain/browse.py, foms/services/brain/card_evidence.py, foms/services/brain/case_link.py, foms/services/brain/change_request_model.py, foms/services/brain/chat_retrieve.py, foms/services/brain/chat_tools.py, foms/services/brain/embeddings.py, foms/services/brain/inbox.py, foms/services/brain/judge_neighbours.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_view.py, foms/services/brain/orphan_candidates.py, foms/services/brain/proposals.py, foms/services/brain/quality.py, foms/services/brain/question_answer.py, foms/services/brain/read.py, foms/services/brain/recheck.py, foms/services/cs_agent/ontology.py |  |  |  |
| brain_objects.visibility | foms/services/brain/about_items.py, foms/services/brain/ai_gates.py, foms/services/brain/apply.py, foms/services/brain/card.py, foms/services/brain/change_request_check.py, foms/services/brain/chat_tools.py, foms/services/brain/doc_bridge.py, foms/services/brain/embeddings.py, foms/services/brain/inbox.py, foms/services/brain/judge_neighbours.py, foms/services/brain/link_life.py, foms/services/brain/ontology_view.py, foms/services/brain/orphan_candidates.py, foms/services/brain/plan_proposals.py, foms/services/brain/quality.py, foms/services/brain/read.py, foms/services/brain/release_view.py, foms/services/cs_agent/ontology.py |  |  |  |
| brain_objects.payload | foms/services/brain/about_items.py, foms/services/brain/ai_gates.py, foms/services/brain/apply.py, foms/services/brain/browse.py, foms/services/brain/bundle_plan.py, foms/services/brain/bundle_view.py, foms/services/brain/card.py, foms/services/brain/card_evidence.py, foms/services/brain/change_request_check.py, foms/services/brain/change_request_hints.py, foms/services/brain/change_request_model.py, foms/services/brain/chat_log.py, foms/services/brain/chat_retrieve.py, foms/services/brain/chat_tools.py, foms/services/brain/conflicts.py, foms/services/brain/doc_bridge.py, foms/services/brain/doc_import.py, foms/services/brain/doc_sync.py, foms/services/brain/embeddings.py, foms/services/brain/inbox.py, foms/services/brain/interfaces.py, foms/services/brain/judge_neighbours.py, foms/services/brain/labels.py, foms/services/brain/link_life.py, foms/services/brain/merge_view.py, foms/services/brain/ontology_view.py, foms/services/brain/orphan_candidates.py, foms/services/brain/plan_links.py, foms/services/brain/plan_proposals.py, foms/services/brain/proposals.py, foms/services/brain/quality.py, foms/services/brain/question_answer.py, foms/services/brain/recheck.py, foms/services/brain/release_view.py, foms/services/brain/template_fix.py, foms/services/brain/usage.py, foms/services/brain/usage_view.py, foms/services/cs_agent/ontology.py |  |  |  |
| brain_objects.recorded_at | foms/services/brain/about_items.py, foms/services/brain/apply.py, foms/services/brain/inbox.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/quality.py, foms/services/brain/quality_day_effect.py, foms/services/brain/read.py |  |  |  |
| brain_objects.brand | foms/services/brain/ai_gates.py, foms/services/brain/apply.py, foms/services/brain/browse.py, foms/services/brain/bundle_plan.py, foms/services/brain/card_evidence.py, foms/services/brain/change_request_check.py, foms/services/brain/change_request_model.py, foms/services/brain/chat_tools.py, foms/services/brain/doc_bridge.py, foms/services/brain/doc_import.py, foms/services/brain/doc_sync.py, foms/services/brain/inbox.py, foms/services/brain/judge_neighbours.py, foms/services/brain/lane_facts.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/ontology_view.py, foms/services/brain/orphan_candidates.py, foms/services/brain/plan_links.py, foms/services/brain/plan_proposals.py, foms/services/brain/proposals.py, foms/services/brain/quality.py, foms/services/brain/read.py, foms/services/brain/recheck.py, foms/services/brain/template_fix.py, foms/services/brain/usage.py, foms/services/cs_agent/ontology.py |  |  |  |
| brain_objects.status | foms/services/brain/ai_gates.py, foms/services/brain/apply.py, foms/services/brain/around.py, foms/services/brain/browse.py, foms/services/brain/bundle_plan.py, foms/services/brain/card.py, foms/services/brain/card_evidence.py, foms/services/brain/card_pending.py, foms/services/brain/case_link.py, foms/services/brain/change_request_check.py, foms/services/brain/chat_retrieve.py, foms/services/brain/conflicts.py, foms/services/brain/decide.py, foms/services/brain/doc_bridge.py, foms/services/brain/doc_import.py, foms/services/brain/embed_sources.py, foms/services/brain/embeddings.py, foms/services/brain/inbox.py, foms/services/brain/interfaces.py, foms/services/brain/lane_facts.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/ontology_view.py, foms/services/brain/orphan_candidates.py, foms/services/brain/plan_links.py, foms/services/brain/plan_proposals.py, foms/services/brain/proposals.py, foms/services/brain/quality.py, foms/services/brain/read.py, foms/services/brain/recheck.py, foms/services/brain/release_view.py, foms/services/brain/retired_guard.py, foms/services/brain/usage_view.py, foms/services/cs_agent/ontology.py |  |  |  |
| brain_objects.confidence | foms/services/brain/ai_gates.py, foms/services/brain/apply.py, foms/services/brain/browse.py, foms/services/brain/card.py, foms/services/brain/chat_log.py, foms/services/brain/chat_retrieve.py, foms/services/brain/chat_tools.py, foms/services/brain/proposals.py |  |  |  |
| brain_changes.status | foms/services/brain/answers.py, foms/services/brain/apply.py, foms/services/brain/auto_recheck.py, foms/services/brain/born_links.py, foms/services/brain/browse.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/card.py, foms/services/brain/card_evidence.py, foms/services/brain/card_pending.py, foms/services/brain/case_backrefs.py, foms/services/brain/change_request_apply.py, foms/services/brain/change_request_check.py, foms/services/brain/chat_reports.py, foms/services/brain/chat_retrieve.py, foms/services/brain/decide.py, foms/services/brain/inbox.py, foms/services/brain/lane_facts.py, foms/services/brain/learned.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/merge_plan.py, foms/services/brain/metrics.py, foms/services/brain/photo_cards.py, foms/services/brain/plan_links.py, foms/services/brain/plan_proposals.py, foms/services/brain/proposals.py, foms/services/brain/quality.py, foms/services/brain/recheck.py, foms/services/brain/release_view.py, foms/services/brain/retired_guard.py, foms/services/brain/rollback.py |  |  |  |
| brain_changes.reject_code | foms/services/brain/answers.py, foms/services/brain/apply.py, foms/services/brain/decide.py, foms/services/brain/metrics.py, foms/services/brain/proposals.py |  |  |  |
| brain_changes.link_kind | foms/services/brain/apply.py, foms/services/brain/auto_recheck.py, foms/services/brain/born_links.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/card_evidence.py, foms/services/brain/card_rank.py, foms/services/brain/change_request_apply.py, foms/services/brain/decide.py, foms/services/brain/inbox.py, foms/services/brain/lane_facts.py, foms/services/brain/learned.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/plan_links.py, foms/services/brain/proposals.py, foms/services/brain/reject_notes.py, foms/services/brain/release_view.py, foms/services/brain/rollback.py |  |  |  |
| brain_changes.link_from | foms/services/brain/apply.py, foms/services/brain/auto_recheck.py, foms/services/brain/born_links.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/card_evidence.py, foms/services/brain/change_request_apply.py, foms/services/brain/decide.py, foms/services/brain/inbox.py, foms/services/brain/lane_facts.py, foms/services/brain/learned.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/merge_plan.py, foms/services/brain/plan_links.py, foms/services/brain/proposals.py, foms/services/brain/reject_notes.py, foms/services/brain/release_view.py, foms/services/brain/rollback.py |  |  |  |
| brain_changes.link_to | foms/services/brain/apply.py, foms/services/brain/auto_recheck.py, foms/services/brain/born_links.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/card_evidence.py, foms/services/brain/change_request_apply.py, foms/services/brain/decide.py, foms/services/brain/inbox.py, foms/services/brain/lane_facts.py, foms/services/brain/learned.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/merge_plan.py, foms/services/brain/plan_links.py, foms/services/brain/proposals.py, foms/services/brain/reject_notes.py, foms/services/brain/release_view.py, foms/services/brain/rollback.py |  |  |  |
| brain_changes.brand | foms/services/brain/apply.py, foms/services/brain/browse.py, foms/services/brain/bundle_plan.py, foms/services/brain/card_evidence.py, foms/services/brain/change_request_check.py, foms/services/brain/chat_reports.py, foms/services/brain/doc_sync.py, foms/services/brain/inbox.py, foms/services/brain/lane_facts.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_plan.py, foms/services/brain/photo_cards.py, foms/services/brain/plan_links.py, foms/services/brain/plan_proposals.py, foms/services/brain/proposals.py, foms/services/brain/quality.py, foms/services/brain/recheck.py |  |  |  |
| brain_changes.layer | foms/services/brain/apply.py, foms/services/brain/browse.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/card.py, foms/services/brain/change_request_check.py, foms/services/brain/chat_reports.py, foms/services/brain/chat_retrieve.py, foms/services/brain/decide.py, foms/services/brain/inbox.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/merge_plan.py, foms/services/brain/photo_cards.py, foms/services/brain/plan_links.py, foms/services/brain/plan_proposals.py, foms/services/brain/proposals.py, foms/services/brain/recheck.py, foms/services/brain/release_view.py, foms/services/brain/rollback.py |  |  |  |
| brain_changes.base_version | foms/services/brain/apply.py, foms/services/brain/bundle_apply.py, foms/services/brain/change_request_apply.py, foms/services/brain/change_request_check.py, foms/services/brain/decide.py, foms/services/brain/direct_save.py, foms/services/brain/doc_sync.py, foms/services/brain/group_decide.py, foms/services/brain/inbox.py, foms/services/brain/learned.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/merge_plan.py, foms/services/brain/plan_links.py, foms/services/brain/plan_proposals.py, foms/services/brain/proposals.py, foms/services/brain/question_answer.py, foms/services/brain/recheck.py, foms/services/brain/release_view.py, foms/services/brain/rollback.py |  |  |  |
| brain_changes.proposed_by | foms/services/brain/apply.py, foms/services/brain/born_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/card_pending.py, foms/services/brain/decide.py, foms/services/brain/inbox.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_plan.py, foms/services/brain/plan_proposals.py, foms/services/brain/proposals.py |  |  |  |
| brain_changes.decided_by | foms/services/brain/apply.py, foms/services/brain/bundle_apply.py, foms/services/brain/decide.py, foms/services/brain/learned.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/quality.py, foms/services/brain/quality_day_effect.py |  |  |  |
| brain_changes.result_version | foms/services/brain/apply.py, foms/services/brain/change_request_apply.py, foms/services/brain/release_view.py |  |  |  |
| brain_changes.release_no | foms/services/brain/apply.py, foms/services/brain/decide.py, foms/services/brain/direct_save.py, foms/services/brain/group_decide.py, foms/services/brain/release_view.py, foms/services/brain/rollback.py |  |  |  |
| brain_changes.decided_at | foms/services/brain/apply.py, foms/services/brain/auto_recheck.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/card_evidence.py, foms/services/brain/change_request_apply.py, foms/services/brain/decide.py, foms/services/brain/inbox.py, foms/services/brain/learned.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/metrics.py, foms/services/brain/plan_proposals.py, foms/services/brain/quality_day_effect.py, foms/services/brain/reject_notes.py, foms/services/brain/rollback.py |  |  |  |
| brain_changes.action | foms/services/brain/apply.py, foms/services/brain/auto_recheck.py, foms/services/brain/born_apply.py, foms/services/brain/born_links.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/card_evidence.py, foms/services/brain/card_pending.py, foms/services/brain/change_request_apply.py, foms/services/brain/chat_reports.py, foms/services/brain/decide.py, foms/services/brain/inbox.py, foms/services/brain/learned.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/merge_plan.py, foms/services/brain/metrics.py, foms/services/brain/photo_cards.py, foms/services/brain/plan_proposals.py, foms/services/brain/proposals.py, foms/services/brain/question_answer.py, foms/services/brain/recheck.py, foms/services/brain/rollback.py |  |  |  |
| brain_changes.decided_action | foms/services/brain/apply.py, foms/services/brain/born_links.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/change_request_apply.py, foms/services/brain/decide.py, foms/services/brain/learned.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/plan_proposals.py |  |  |  |
| brain_changes.base_changed_at | foms/services/brain/apply.py, foms/services/brain/decide.py, foms/services/brain/inbox.py |  |  |  |
| brain_links.id | foms/services/brain/apply.py, foms/services/brain/born_links.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/card.py, foms/services/brain/card_evidence.py, foms/services/brain/change_request_apply.py, foms/services/brain/conflicts.py, foms/services/brain/doc_import.py, foms/services/brain/inbox.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/merge_plan.py, foms/services/brain/quality.py, foms/services/brain/quality_day_effect.py, foms/services/brain/question_answer.py, foms/services/brain/read.py, foms/services/brain/rollback.py, foms/services/brain/usage_view.py |  |  |  |
| brain_links.kind | foms/services/brain/apply.py, foms/services/brain/born_links.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/card.py, foms/services/brain/card_evidence.py, foms/services/brain/change_request_apply.py, foms/services/brain/change_request_model.py, foms/services/brain/chat_retrieve.py, foms/services/brain/conflicts.py, foms/services/brain/inbox.py, foms/services/brain/interfaces.py, foms/services/brain/judge_neighbours.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/link_rules.py, foms/services/brain/merge_apply.py, foms/services/brain/merge_plan.py, foms/services/brain/ontology_view.py, foms/services/brain/quality.py, foms/services/brain/question_answer.py, foms/services/brain/read.py, foms/services/brain/rollback.py, foms/services/brain/store.py, foms/services/brain/usage_view.py, foms/services/cs_agent/ontology.py |  |  |  |
| brain_links.from_key | foms/services/brain/apply.py, foms/services/brain/born_links.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/card.py, foms/services/brain/card_evidence.py, foms/services/brain/change_request_apply.py, foms/services/brain/change_request_model.py, foms/services/brain/chat_retrieve.py, foms/services/brain/conflicts.py, foms/services/brain/doc_import.py, foms/services/brain/inbox.py, foms/services/brain/interfaces.py, foms/services/brain/judge_neighbours.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/link_rules.py, foms/services/brain/merge_apply.py, foms/services/brain/merge_plan.py, foms/services/brain/ontology_view.py, foms/services/brain/orphan_candidates.py, foms/services/brain/quality.py, foms/services/brain/quality_day_effect.py, foms/services/brain/question_answer.py, foms/services/brain/read.py, foms/services/brain/rollback.py, foms/services/brain/store.py, foms/services/brain/usage_view.py, foms/services/cs_agent/ontology.py |  |  |  |
| brain_links.to_key | foms/services/brain/apply.py, foms/services/brain/born_links.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/card.py, foms/services/brain/card_evidence.py, foms/services/brain/change_request_apply.py, foms/services/brain/change_request_model.py, foms/services/brain/chat_retrieve.py, foms/services/brain/conflicts.py, foms/services/brain/doc_import.py, foms/services/brain/inbox.py, foms/services/brain/interfaces.py, foms/services/brain/judge_neighbours.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/link_rules.py, foms/services/brain/merge_apply.py, foms/services/brain/merge_plan.py, foms/services/brain/ontology_view.py, foms/services/brain/orphan_candidates.py, foms/services/brain/quality.py, foms/services/brain/quality_day_effect.py, foms/services/brain/question_answer.py, foms/services/brain/read.py, foms/services/brain/rollback.py, foms/services/brain/store.py, foms/services/brain/usage_view.py, foms/services/cs_agent/ontology.py |  |  |  |
| brain_links.version | foms/services/brain/apply.py, foms/services/brain/bundle_apply.py, foms/services/brain/change_request_apply.py, foms/services/brain/doc_import.py, foms/services/brain/inbox.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/merge_plan.py, foms/services/brain/quality.py, foms/services/brain/quality_day_effect.py, foms/services/brain/question_answer.py, foms/services/brain/read.py, foms/services/brain/rollback.py, foms/services/brain/store.py |  |  |  |
| brain_links.payload | foms/services/brain/apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/card.py, foms/services/brain/card_evidence.py, foms/services/brain/change_request_model.py, foms/services/brain/chat_retrieve.py, foms/services/brain/conflicts.py, foms/services/brain/doc_import.py, foms/services/brain/inbox.py, foms/services/brain/interfaces.py, foms/services/brain/judge_neighbours.py, foms/services/brain/link_life.py, foms/services/brain/link_rules.py, foms/services/brain/merge_plan.py, foms/services/brain/ontology_view.py, foms/services/brain/orphan_candidates.py, foms/services/brain/quality.py, foms/services/brain/question_answer.py, foms/services/brain/usage_view.py, foms/services/cs_agent/ontology.py |  |  |  |
| brain_links.confidence | foms/services/brain/apply.py, foms/services/brain/card.py, foms/services/brain/chat_retrieve.py |  |  |  |
| brain_links.valid_from | foms/services/brain/apply.py, foms/services/brain/change_request_model.py, foms/services/brain/store.py |  |  |  |
| brain_links.valid_to | foms/services/brain/apply.py, foms/services/brain/change_request_model.py, foms/services/brain/link_life.py, foms/services/brain/merge_plan.py, foms/services/brain/read.py, foms/services/brain/store.py |  |  |  |
| brain_links.recorded_at | foms/services/brain/apply.py, foms/services/brain/inbox.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/quality.py, foms/services/brain/quality_day_effect.py, foms/services/brain/read.py |  |  |  |
| brain_links.superseded_at | foms/services/brain/apply.py, foms/services/brain/born_links.py, foms/services/brain/link_life.py, foms/services/brain/read.py, foms/services/brain/rollback.py, foms/services/brain/store.py |  |  |  |
| brain_links.created_by | foms/services/brain/apply.py, foms/services/brain/change_request_apply.py, foms/services/brain/doc_import.py, foms/services/brain/quality.py, foms/services/brain/quality_day_effect.py, foms/services/brain/read.py |  |  |  |
| brain_links.human_approver_id | foms/services/brain/apply.py, foms/services/brain/doc_import.py, foms/services/brain/link_life.py, foms/services/brain/read.py |  |  |  |
| brain_links.change_id | foms/services/brain/apply.py, foms/services/brain/bundle_apply.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/quality.py, foms/services/brain/quality_day_effect.py |  |  |  |
| brain_links.release_no | foms/services/brain/apply.py, foms/services/brain/doc_import.py, foms/services/brain/read.py, foms/services/brain/rollback.py |  |  |  |
| brain_objects.layer | foms/services/brain/apply.py, foms/services/brain/browse.py, foms/services/brain/bundle_plan.py, foms/services/brain/card.py, foms/services/brain/change_request_check.py, foms/services/brain/change_request_model.py, foms/services/brain/chat_log.py, foms/services/brain/chat_retrieve.py, foms/services/brain/chat_tools.py, foms/services/brain/decide.py, foms/services/brain/doc_import.py, foms/services/brain/inbox.py, foms/services/brain/link_recheck.py, foms/services/brain/plan_links.py, foms/services/brain/plan_proposals.py, foms/services/brain/proposals.py, foms/services/brain/read.py, foms/services/brain/recheck.py, foms/services/brain/release_view.py, foms/services/brain/template_fix.py |  |  |  |
| brain_objects.stale_after | foms/services/brain/apply.py, foms/services/brain/around.py, foms/services/brain/browse.py, foms/services/brain/card.py, foms/services/brain/chat_retrieve.py, foms/services/brain/chat_tools.py, foms/services/brain/read.py, foms/services/brain/recheck.py |  |  |  |
| brain_objects.evidence_count | foms/services/brain/apply.py, foms/services/brain/read.py |  |  |  |
| brain_objects.usage_count | foms/services/brain/apply.py, foms/services/brain/browse.py, foms/services/brain/card_rank.py, foms/services/brain/inbox.py, foms/services/brain/link_recheck.py, foms/services/brain/read.py, foms/services/brain/recheck.py, foms/services/brain/usage.py |  |  |  |
| brain_objects.valid_from | foms/services/brain/apply.py, foms/services/brain/change_request_model.py, foms/services/brain/store.py |  |  |  |
| brain_objects.valid_to | foms/services/brain/apply.py, foms/services/brain/change_request_model.py, foms/services/brain/link_life.py, foms/services/brain/read.py, foms/services/brain/store.py |  |  |  |
| brain_objects.superseded_at | foms/services/brain/apply.py, foms/services/brain/link_life.py, foms/services/brain/read.py, foms/services/brain/retired_guard.py, foms/services/brain/store.py |  |  |  |
| brain_objects.created_by | foms/services/brain/apply.py, foms/services/brain/browse.py, foms/services/brain/doc_import.py, foms/services/brain/quality.py, foms/services/brain/quality_day_effect.py, foms/services/brain/read.py |  |  |  |
| brain_objects.human_approver_id | foms/services/brain/apply.py, foms/services/brain/browse.py, foms/services/brain/doc_import.py, foms/services/brain/link_life.py, foms/services/brain/read.py |  |  |  |
| brain_objects.change_id | foms/services/brain/apply.py, foms/services/brain/decide.py, foms/services/brain/link_life.py, foms/services/brain/link_recheck.py, foms/services/brain/quality.py, foms/services/brain/quality_day_effect.py, foms/services/brain/release_view.py |  |  |  |
| brain_objects.release_no | foms/services/brain/apply.py, foms/services/brain/decide.py, foms/services/brain/doc_import.py, foms/services/brain/read.py, foms/services/brain/release_view.py |  |  |  |
| security_logs.timestamp | foms/services/brain/apply.py, foms/services/brain/auto_recheck.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/change_request_store.py, foms/services/brain/chat_settings.py, foms/services/brain/decide.py, foms/services/brain/group_undo.py, foms/services/brain/learned.py, foms/services/brain/link_pick.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/metrics.py, foms/services/brain/plan_proposals.py, foms/services/brain/rollback.py, foms/services/brain/unsure.py |  |  |  |
| security_logs.target_id | foms/services/brain/apply.py, foms/services/brain/auto_recheck.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/change_request_store.py, foms/services/brain/chat_settings.py, foms/services/brain/decide.py, foms/services/brain/group_undo.py, foms/services/brain/learned.py, foms/services/brain/link_pick.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/plan_proposals.py, foms/services/brain/rollback.py, foms/services/brain/unsure.py |  |  |  |
| users.id | foms/services/brain/auto_lane.py, foms/services/brain/browse.py, foms/services/brain/card.py, foms/services/brain/change_request_job.py, foms/services/brain/chat_team_ask.py, foms/services/brain/metrics.py |  |  |  |
| users.role | foms/services/brain/auto_lane.py |  |  |  |
| users.team | foms/services/brain/auto_lane.py |  |  |  |
| users.is_active | foms/services/brain/auto_lane.py |  |  |  |
| brain_changes.reason | foms/services/brain/auto_recheck.py, foms/services/brain/born_apply.py, foms/services/brain/bundle_apply.py, foms/services/brain/bundle_plan.py, foms/services/brain/card_pending.py, foms/services/brain/change_request_apply.py, foms/services/brain/change_request_check.py, foms/services/brain/chat_reports.py, foms/services/brain/decide.py, foms/services/brain/inbox.py, foms/services/brain/learned.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_apply.py, foms/services/brain/merge_plan.py, foms/services/brain/photo_cards.py, foms/services/brain/plan_links.py, foms/services/brain/plan_proposals.py, foms/services/brain/proposals.py, foms/services/brain/question_answer.py, foms/services/brain/recheck.py, foms/services/brain/retired_guard.py, foms/services/brain/rollback.py |  |  |  |
| brain_changes.gates | foms/services/brain/auto_recheck.py, foms/services/brain/bundle_plan.py, foms/services/brain/decide.py, foms/services/brain/direct_save.py, foms/services/brain/inbox.py, foms/services/brain/learned.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_plan.py, foms/services/brain/proposals.py, foms/services/brain/reject_notes.py |  |  |  |
| system_settings.setting_key | foms/services/brain/auto_switch.py, foms/services/brain/case_link.py, foms/services/brain/chat_gaps.py, foms/services/brain/chat_settings.py, foms/services/brain/eval_set.py, foms/services/brain/external.py, foms/services/cs_agent/brain_spend.py |  |  |  |
| system_settings.setting_value | foms/services/brain/auto_switch.py, foms/services/brain/case_link.py, foms/services/brain/chat_gaps.py, foms/services/brain/chat_settings.py, foms/services/brain/eval_set.py, foms/services/brain/external.py, foms/services/cs_agent/brain_spend.py |  |  |  |
| system_settings.description | foms/services/brain/auto_switch.py, foms/services/brain/case_link.py, foms/services/brain/chat_gaps.py, foms/services/brain/chat_settings.py, foms/services/brain/eval_set.py, foms/services/cs_agent/brain_spend.py |  |  |  |
| system_settings.version | foms/services/brain/auto_switch.py, foms/services/brain/case_link.py, foms/services/brain/chat_gaps.py, foms/services/brain/chat_settings.py, foms/services/brain/eval_set.py, foms/services/cs_agent/brain_spend.py |  |  |  |
| brain_changes.rollback_of_version | foms/services/brain/born_apply.py, foms/services/brain/decide.py, foms/services/brain/inbox.py, foms/services/brain/metrics.py, foms/services/brain/proposals.py |  |  |  |
| brain_changes.created_at | foms/services/brain/born_links.py, foms/services/brain/bundle_plan.py, foms/services/brain/card_pending.py, foms/services/brain/case_backrefs.py, foms/services/brain/chat_reports.py, foms/services/brain/decide.py, foms/services/brain/inbox.py, foms/services/brain/link_recheck.py, foms/services/brain/proposals.py |  |  |  |
| brain_objects.risk_grade | foms/services/brain/browse.py |  |  |  |
| brain_objects.checked_at | foms/services/brain/browse.py, foms/services/brain/chat_log.py, foms/services/brain/chat_retrieve.py, foms/services/brain/chat_tools.py, foms/services/brain/recheck.py |  |  |  |
| users.name | foms/services/brain/browse.py, foms/services/brain/card.py |  |  |  |
| brain_changes.grade | foms/services/brain/bundle_plan.py, foms/services/brain/decide.py, foms/services/brain/direct_save.py, foms/services/brain/inbox.py, foms/services/brain/link_recheck.py, foms/services/brain/merge_plan.py, foms/services/brain/proposals.py |  |  |  |
| cs_agent_turns.id | foms/services/brain/card_evidence.py, foms/services/brain/case_backrefs.py, foms/services/brain/case_link.py, foms/services/brain/embed_sources.py, foms/services/brain/usage_view.py |  |  |  |
| cs_agent_turns.brand | foms/services/brain/card_evidence.py |  |  |  |
| cs_agent_turns.staff_reply_masked | foms/services/brain/card_evidence.py, foms/services/brain/case_link.py, foms/services/brain/embed_sources.py |  |  |  |
| cs_agent_turns.masked_question | foms/services/brain/card_evidence.py, foms/services/brain/case_link.py, foms/services/brain/embed_sources.py, foms/services/brain/usage_view.py |  |  |  |
| cs_agent_learn_held.id | foms/services/brain/case_backrefs.py |  |  |  |
| cs_agent_learn_held.evidence | foms/services/brain/case_backrefs.py |  |  |  |
| cs_agent_learn_held.state | foms/services/brain/case_backrefs.py |  |  |  |
| cs_agent_turns.state | foms/services/brain/case_backrefs.py |  |  |  |
| cs_agent_turns.knowledge_link | foms/services/brain/case_backrefs.py, foms/services/brain/case_link.py |  |  |  |
| cs_agent_turns.created_at | foms/services/brain/case_backrefs.py, foms/services/brain/case_link.py |  |  |  |
| cs_agent_turns.model | foms/services/brain/case_link.py |  |  |  |
| cs_agent_turns.outcome | foms/services/brain/case_link.py, foms/services/brain/embed_sources.py, foms/services/brain/usage_view.py |  |  |  |
| cs_agent_turns.held_out | foms/services/brain/case_link.py, foms/services/brain/embed_sources.py |  |  |  |
| brain_change_requests.id | foms/services/brain/change_request.py, foms/services/brain/change_request_apply.py, foms/services/brain/change_request_job.py, foms/services/brain/change_request_store.py |  |  |  |
| brain_change_requests.created_by | foms/services/brain/change_request.py, foms/services/brain/change_request_apply.py, foms/services/brain/change_request_job.py, foms/services/brain/change_request_store.py |  |  |  |
| brain_change_requests.layer_scope | foms/services/brain/change_request.py, foms/services/brain/change_request_store.py |  |  |  |
| brain_change_requests.masked_text | foms/services/brain/change_request.py, foms/services/brain/change_request_store.py |  |  |  |
| brain_change_requests.bundle | foms/services/brain/change_request.py, foms/services/brain/change_request_apply.py, foms/services/brain/change_request_job.py, foms/services/brain/change_request_store.py |  |  |  |
| brain_change_requests.status | foms/services/brain/change_request.py, foms/services/brain/change_request_apply.py, foms/services/brain/change_request_job.py, foms/services/brain/change_request_store.py |  |  |  |
| brain_change_requests.error_code | foms/services/brain/change_request.py, foms/services/brain/change_request_job.py, foms/services/brain/change_request_store.py |  |  |  |
| brain_change_requests.cost_usd | foms/services/brain/change_request.py, foms/services/brain/change_request_store.py |  |  |  |
| brain_change_requests.latency_ms | foms/services/brain/change_request.py, foms/services/brain/change_request_store.py |  |  |  |
| brain_change_requests.created_at | foms/services/brain/change_request.py, foms/services/brain/change_request_store.py |  |  |  |
| brain_change_requests.decided_at | foms/services/brain/change_request.py, foms/services/brain/change_request_apply.py, foms/services/brain/change_request_store.py |  |  |  |
| brain_changes.request_id | foms/services/brain/change_request_apply.py, foms/services/brain/change_request_check.py |  |  |  |
| notifications.id | foms/services/brain/change_request_apply.py, foms/services/brain/chat_team_ask.py |  |  |  |
| notifications.order_id | foms/services/brain/change_request_apply.py, foms/services/brain/chat_team_ask.py |  |  |  |
| notifications.notification_type | foms/services/brain/change_request_apply.py, foms/services/brain/chat_team_ask.py |  |  |  |
| notifications.target_type | foms/services/brain/change_request_apply.py, foms/services/brain/chat_team_ask.py |  |  |  |
| notifications.target_user_id | foms/services/brain/change_request_apply.py, foms/services/brain/chat_team_ask.py |  |  |  |
| notifications.is_urgent | foms/services/brain/change_request_apply.py, foms/services/brain/chat_team_ask.py |  |  |  |
| notifications.title | foms/services/brain/change_request_apply.py, foms/services/brain/chat_team_ask.py |  |  |  |
| notifications.message | foms/services/brain/change_request_apply.py, foms/services/brain/chat_team_ask.py |  |  |  |
| notifications.created_by_user_id | foms/services/brain/change_request_apply.py, foms/services/brain/chat_team_ask.py |  |  |  |
| notifications.created_by_name | foms/services/brain/change_request_apply.py, foms/services/brain/chat_team_ask.py |  |  |  |
| notifications.is_read | foms/services/brain/change_request_apply.py, foms/services/brain/chat_team_ask.py |  |  |  |
| brain_questions.id | foms/services/brain/chat_gaps.py, foms/services/brain/chat_log.py, foms/services/brain/chat_team_ask.py, foms/services/brain/embed_sources.py, foms/services/brain/usage_view.py |  |  |  |
| brain_questions.asked_at | foms/services/brain/chat_gaps.py, foms/services/brain/chat_log.py |  |  |  |
| brain_questions.masked_question | foms/services/brain/chat_gaps.py, foms/services/brain/chat_log.py, foms/services/brain/chat_team_ask.py, foms/services/brain/embed_sources.py, foms/services/brain/usage_view.py |  |  |  |
| brain_questions.unknown | foms/services/brain/chat_gaps.py, foms/services/brain/chat_log.py, foms/services/brain/usage_view.py |  |  |  |
| brain_questions.ask_team | foms/services/brain/chat_gaps.py, foms/services/brain/chat_log.py |  |  |  |
| brain_questions.layer | foms/services/brain/chat_gaps.py, foms/services/brain/chat_log.py |  |  |  |
| brain_questions.feedback | foms/services/brain/chat_gaps.py, foms/services/brain/chat_log.py |  |  |  |
| brain_questions.model | foms/services/brain/chat_gaps.py, foms/services/brain/chat_log.py |  |  |  |
| brain_questions.asker_id | foms/services/brain/chat_log.py, foms/services/brain/chat_team_ask.py |  |  |  |
| brain_questions.answer | foms/services/brain/chat_log.py |  |  |  |
| brain_questions.evidence_keys | foms/services/brain/chat_log.py |  |  |  |
| brain_questions.confidence | foms/services/brain/chat_log.py |  |  |  |
| brain_questions.feedback_note | foms/services/brain/chat_log.py |  |  |  |
| brain_usage_events.id | foms/services/brain/chat_log.py, foms/services/brain/usage_events.py, foms/services/brain/usage_view.py |  |  |  |
| brain_usage_events.item_key | foms/services/brain/chat_log.py, foms/services/brain/usage_events.py, foms/services/brain/usage_view.py |  |  |  |
| brain_usage_events.reader | foms/services/brain/chat_log.py, foms/services/brain/usage_events.py, foms/services/brain/usage_view.py |  |  |  |
| brain_usage_events.ref_kind | foms/services/brain/chat_log.py, foms/services/brain/usage_events.py, foms/services/brain/usage_view.py |  |  |  |
| brain_usage_events.ref_id | foms/services/brain/chat_log.py, foms/services/brain/usage_events.py, foms/services/brain/usage_view.py |  |  |  |
| brain_wrong_reports.id | foms/services/brain/chat_log.py, foms/services/brain/chat_reports.py |  |  |  |
| brain_wrong_reports.item_key | foms/services/brain/chat_log.py, foms/services/brain/chat_reports.py |  |  |  |
| brain_wrong_reports.question_id | foms/services/brain/chat_log.py, foms/services/brain/chat_reports.py |  |  |  |
| brain_wrong_reports.reporter_id | foms/services/brain/chat_log.py, foms/services/brain/chat_reports.py |  |  |  |
| brain_wrong_reports.note | foms/services/brain/chat_log.py, foms/services/brain/chat_reports.py |  |  |  |
| brain_wrong_reports.created_at | foms/services/brain/chat_log.py, foms/services/brain/chat_reports.py |  |  |  |
| brain_wrong_reports.change_id | foms/services/brain/chat_reports.py |  |  |  |
| brain_objects.copies | foms/services/brain/chat_retrieve.py, foms/services/brain/inbox.py |  |  |  |
| brain_links.evidence_kind | foms/services/brain/doc_import.py, foms/services/brain/interfaces.py |  |  |  |
| brain_links.evidence_ref | foms/services/brain/doc_import.py, foms/services/brain/question_answer.py |  |  |  |
| brain_objects.evidence_kind | foms/services/brain/doc_import.py, foms/services/brain/interfaces.py |  |  |  |
| brain_objects.evidence_ref | foms/services/brain/doc_import.py, foms/services/brain/question_answer.py |  |  |  |
| users.username | foms/services/brain/metrics.py |  |  |  |
| brain_releases.id | foms/services/brain/release_view.py, foms/services/brain/rollback.py |  |  |  |
| brain_releases.number | foms/services/brain/release_view.py, foms/services/brain/releases.py, foms/services/brain/rollback.py |  |  |  |
| brain_releases.layer | foms/services/brain/release_view.py, foms/services/brain/releases.py, foms/services/brain/rollback.py |  |  |  |
| brain_releases.day | foms/services/brain/release_view.py, foms/services/brain/releases.py, foms/services/brain/rollback.py |  |  |  |
| brain_releases.diff | foms/services/brain/release_view.py, foms/services/brain/releases.py, foms/services/brain/rollback.py |  |  |  |
| brain_releases.counts | foms/services/brain/releases.py |  |  |  |
| brain_releases.created_by | foms/services/brain/releases.py |  |  |  |
| brain_releases.created_at | foms/services/brain/releases.py |  |  |  |
| brain_releases.updated_at | foms/services/brain/releases.py |  |  |  |
| brain_usage.item_key | foms/services/brain/usage.py |  |  |  |
| brain_usage.reader | foms/services/brain/usage.py |  |  |  |
| brain_usage.count | foms/services/brain/usage.py |  |  |  |
| brain_usage.last_used_at | foms/services/brain/usage.py |  |  |  |
| brain_usage_events.used_at | foms/services/brain/usage_events.py, foms/services/brain/usage_view.py |  |  |  |
| erp_action_proposals.id | foms/services/brain/usage_view.py |  |  |  |
| erp_action_proposals.action | foms/services/brain/usage_view.py |  |  |  |
| erp_action_proposals.proposed_by | foms/services/brain/usage_view.py |  |  |  |
| erp_action_proposals.order_id | foms/services/brain/usage_view.py |  |  |  |
| erp_action_proposals.status | foms/services/brain/usage_view.py |  |  |  |
| orders.id | foms/services/brain/usage_view.py, foms/services/erp_ontology/ask.py |  |  |  |
| orders.status | foms/services/brain/usage_view.py |  |  |  |
| side_effect_worker_heartbeats.last_heartbeat_at | foms/services/cs_agent/brain_spend.py |  |  |  |
| side_effect_worker_heartbeats.metadata_json | foms/services/cs_agent/brain_spend.py |  |  |  |
| ai_agent_runs.id | foms/services/erp_ontology/ask.py |  |  |  |
| ai_agent_runs.agent | foms/services/erp_ontology/ask.py |  |  |  |
| ai_agent_runs.started_at | foms/services/erp_ontology/ask.py |  |  |  |
| ai_agent_runs.total_ms | foms/services/erp_ontology/ask.py |  |  |  |
| ai_agent_runs.source_kind | foms/services/erp_ontology/ask.py |  |  |  |
| ai_agent_runs.source_ref | foms/services/erp_ontology/ask.py |  |  |  |
| ai_agent_runs.steps | foms/services/erp_ontology/ask.py |  |  |  |
| ai_agent_runs.outcome | foms/services/erp_ontology/ask.py |  |  |  |
| ai_agent_runs.proposals | foms/services/erp_ontology/ask.py |  |  |  |
