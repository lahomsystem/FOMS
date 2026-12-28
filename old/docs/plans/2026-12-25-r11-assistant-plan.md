# 열한째 구역 계획 — 상담 AI · AI 직원 (2026-12-25)

사실은 "확인", 어림은 "짐작"이라고 적었다. 확인은 모두 저장소를 읽기만 하고 했다.

## 0. 한눈에

- 결론: 이 구역은 세 덩이(`assistant` 상담 AI · `ai_staff` AI 직원 · `drawing_agent` AI 도면팀원)로 나누고, 도구가 표 한 장으로 177개 파일을 1:1 로 옮긴다. 화면 주소 40개는 구역 스위치로 켜고, 워커 · 밤 작업 · 대기열이 부르는 코드는 스위치 대신 **옛 파일이 새 모듈을 통째로 가리키게** 해서 한 벌로 돌린다.
- 크기(확인): 옛 파이썬 180개 파일 36,523줄(이름에 brain · ontology 가 있어 회사 지식으로 세였던 14개 포함), 화면 스크립트 6개 1,403줄, 템플릿 6개 559줄, CSS 1개 204줄. 주소 40개(상담 AI 27 · AI 직원 11 · AI 도면팀원 2). 뒤에서 도는 것은 워커 바퀴 셋, 대기열 일 하나, 정해진 때 도는 작업 셋, 컨테이너가 뜰 때 한 번 도는 정리 하나, 손으로 돌리는 도구 하나다. 남의 작업 넷(회사 지식 셋 · 주문 하나)도 이 구역 코드를 부른다.
- 도구 몫(확인): 옮길 표 `tools/qa/moves/assistant/R11-m0.json` 미리 보기 종료 0, 새 파일 177개 34,349줄. 층을 거꾸로 부르는 곳 0, 모듈끼리 돌고 도는 import 0. 손으로 나눌 함수는 48개 1,573줄(4.6%)이고 나머지 95%는 도구가 글자 그대로 옮긴다. 바탕을 거치게 바꾸는 줄(설정 · 환경 값 · AI 문 · 잠금)까지 더한 손일은 4,600줄쯤으로 본다(짐작).
- 작업 25개: 준비물 2 · 도구로 옮기기 1 · 손보기 16 · 주소와 화면 3 · 가리키기 예행 1 · 견주기 1 · 검토 1. 목록은 `docs/plans/areas/assistant-tasks.json`.
- 가장 조심할 것 셋: 시험이나 견주기에서 진짜 AI · 진짜 상담방으로 나가는 일, 이름 · 전화 가리기가 한 글자라도 달라지는 일, 같은 답이 두 번 나가거나 한 차례를 둘이 잡는 일.

## 1. 구역 경계

경계 표는 `docs/plans/areas/assistant-boundary.tsv`(22줄)에 있다. 줄거리만 적는다.

**넣는 것**
- `foms/services/cs_agent/` 전부(139개 파일). 이름 탓에 회사 지식으로 세였던 `brain*.py` 9개 · `image_brain.py` · `learning_brain.py` · `quote_brain.py` · `ontology*.py` 2개와 `templates/admin/partials/cs_agent_brain.html` 을 가져온다(10번 메모도 같은 판단이다).
- `foms/services/ai_staff/` 전부(27개), `foms/services/drawing_agent_*.py` 셋과 `drawing_agent_changes.json`.
- 주소 파일 열(`foms/api/` 일곱 · `foms/web/` 셋), 관리 판과 보내기 화면의 템플릿 · 스크립트.
- 구역 목록에는 없지만 이 구역의 진입점인 것: `scripts/maintenance/run_cs_loop.py` · `run_cs_realtime.py` · `run_cs_image_read.py`, `tools/cron/ai_staff_sweep.py` · `drawing_agent_note.py` · `purge_cs_edit_photos.py`, `tools/ops/cs_agent_knowledge.py` · `release_interrupted_evals.py`. 파일은 옛 자리에 두고 부르는 이름만 지킨다.

**빼는 것**
- `foms/services/notifications/cs_draft_link.py`(47줄)는 알림(8번)으로 보낸다. 알림 파일 넷이 빌려 쓰고 이 구역 안에서는 아무도 부르지 않는다(확인).
- AI 직원 화면(`templates/brain/ds/agents.html` 과 조각 셋, `ds-agents*.js` 여섯, CSS 셋)은 회사 지식 화면의 탭이라 10번이 옮긴다. 11번은 그 화면이 부르는 `/api/ai-staff/*` 의 답 모양을 지킨다.
- 채널톡으로 쓰는 길(`channel_memo.py` · `channel_send.py`)과 작은 창 문지기(`channel_security.py` 의 `verify_wam_short_link_token`, `channel_memo.py` 의 `WAM_NAMES`, `foms/api/channel/channel_wam.py` · `channel_functions.py`)는 9번 것이다. 옛 자리에서 부른다.

**남겨야 하는 이름(작은 창)**: `foms/web/cs_draft_wam.py`, 주소 `/channel/wam/cs-draft` · `/` · `app.js` · `app-handoff.js` · `app-graft.js` · `app.css`, `static/css/contexts/cs/cs-wam.css`, `static/js/cs-agent/wam-*.js` 셋, `templates/cs/cs_agent_wam.html`, `foms/services/cs_agent/wam_functions.py`(`METHODS` · `FUNCTION_SCHEMAS` · `handle`). 파이썬 둘은 새 자리로 옮기고 옛 파일이 새 모듈을 가리킨다. 스크립트 · CSS · 템플릿은 이번에 옮기지 않는다(9절).

**코드가 아니라 자료인 것(그대로 둔다)**
- DB 에 있는 것: `system_settings` 의 `cs_agent_knowledge_<이름>` · `cs_agent_settings` · `cs_agent_handoff_learn*` · `cs_agent_fix_proposals` · `cs_quote_rules` · `ai_staff_levels` · `ai_staff_eval_*` 같은 설정 이름 서른 개쯤과, 상담방 · 글 · 차례 · 사진 읽기 · 평가 채점 표, 회사 지식 표. 이름도 값 모양도 바꾸지 않는다.
- 파일에 든 글과 숫자(2,600줄쯤): `brain_prompt.py` · `brain_instructions.py` · `handoff_learning_prompt.py` · `handoff_learning_link_prompt.py` · `photo_learning_prompt.py` · `handoff_rule_text.py` · `checks_rules.py` · `quote_rules.py` · `image_rules.py` · `masking_words.py` · `brain_price.py` · `brain_models.py` · `ai_staff/registry.py` · `ai_staff/instructions.py` · `drawing_agent_changes.json`. 글자 그대로 옮기고 손대지 않는다. 깨끗 검사에 걸리면 고치지 않고 `# noqa: 규칙 — 자료` 로 둔다. 이름으로 가린 것이라 속에 함수가 얼마나 섞였는지는 다 읽지 못했다(짐작).

**속도와 캐시**: 사람이 기다리는 화면은 관리 판과 보내기 화면뿐이다. 워커는 15분 바퀴 · 5초 차례 · 2초 차례로 돈다. 캐시 이름 `foms:cs:chread:v…` 와 DB 잠금 이름 `foms:cs_agent_loop` · `foms:cs_agent_realtime` · `foms:cs_agent_image_read` 는 글자가 같아야 한다.

## 2. 한 덩이냐 여럿이냐 — 스위치와 워커

**스위치 셋**(새 폴더 이름과 같다). 옛 `templates/` · `static/js/` · `frontend/` 에 같은 이름 폴더가 없고(확인), 이미 있는 이름과도 겹치지 않는다. 새 자리 파일 이름에는 `brain` · `ontology` 를 쓰지 않는다(`tools/qa/areas.py` 가 회사 지식으로 센다): `brain.py → ai/call.py`, `brain_*.py → ai/*.py`, `ontology.py → onto/graph.py`.

| 스위치 | 담는 것 | 주소 | 켜는 차례 |
|---|---|---|---|
| `drawing_agent` | AI 도면팀원 묶음 · 남긴 글(4개 파일 675줄). 다른 둘과 떨어져 있다 | 2 | 첫째 |
| `ai_staff` | 등록부 · 레벨 · 지시 글 · 평가(27개 파일 5,500줄) | 11 | 둘째 |
| `assistant` | 상담 AI 전부(146개 파일 3만 줄) | 27 | 셋째 |

**구역 안은 한 덩어리다(확인)**: `cs_agent` 와 `ai_staff` 의 모듈 가운데 137개(2만 8천 줄)가 화면과 워커 양쪽에서 닿는다. 화면만 쓰는 것은 20개, 워커만 쓰는 것은 6개다. 그래서 "화면은 새 코드, 워커는 옛 코드"로 가를 수 없다. `ai_staff` 는 `assistant` 모듈 35개를 바로 부르므로(평가가 초안 만들기를 그대로 돌린다) 그 35개는 `service` 층에 둔다(다른 구역은 `service` 만 부를 수 있다).

**워커 쪽은 어떻게 하나 — 따져 본 것**

| 길 | 되나 | 까닭 |
|---|---|---|
| 가. 옛 파일이 새 모듈을 통째로 가리킨다(고른 길) | 된다(작은 시험으로 확인) | 코드가 한 벌이라 워커 · 밤 작업 · 대기열 · 다른 구역 · 옛 시험이 옛 이름 그대로 부른다. 모듈에 담아 둔 값(미리 보기에서 404곳)이 두 벌이 되지 않는다. 옛 길로 속을 바꿔 끼우는 시험(253줄)이 그대로 먹는다 |
| 나. 옛 파일이 이름만 다시 내보낸다(`import *`) | 안 된다(작은 시험으로 확인) | 밑줄로 시작하는 이름이 빠지고, 옛 길로 바꿔 끼워도 새 모듈 속은 진짜를 부른다. 시험에서 진짜 AI · 진짜 상담방으로 나갈 수 있다 |
| 다. 러너가 바퀴마다 스위치를 읽어 옛 바퀴와 새 바퀴를 고른다 | 되지만 버린다 | 두 벌이 한 프로세스에 올라가 기억 · 잠금 · 세는 값이 따로 논다. 137개 모듈이 화면과 함께 걸려 있어 워커만 옛 코드로 둘 수 없다. 러너 · 밤 작업 · 대기열 진입점 여덟 곳과 바탕을 고쳐야 한다. 가 길이 막히면 둘째 안으로 쓴다 |
| 라. 배포로 통째 바꾼다 | 버린다 | 한 번에 3만 줄이 바뀐다. 문제가 나면 무엇 때문인지 가리기 어렵다 |

**가 길의 조건 넷**
1. 이름만 내보내지 않고 모듈째 가리킨다. 옛 파일에는 두 줄만 남는다(새 모듈을 불러 `sys.modules` 의 옛 이름에 넣는다).
2. 파일을 1:1 로 옮긴 것만 가리킬 수 있다. 그래서 쓰는 표는 1:1 판(`R11-m0.json`)이다. DB 를 만지는 함수 47개를 `queries` 로 떼는 판(`docs/plans/areas/assistant-split.json`, 미리 보기 종료 0)은 가리키기가 끝난 뒤의 일로 미룬다. 깨끗 검사는 `text()` 를 쓰는 두 곳만 `queries` 를 요구한다.
3. 아래에서 위로 가리킨다. 물결 여섯: 0 AI 도면팀원(3개) → 1(40개 5,726줄) → 2(29개 5,305줄) → 3(38개 8,875줄) → 4(39개 8,424줄) → 5(18개 6,258줄). 한 물결의 파일이 부르는 것은 모두 앞 물결에 있다. 주소 파일 열은 가리키지 않고 스위치로 간다.
4. 손본 함수는 "같다"는 증명이 없다. 옛 함수와 같은 자료로 답을 견주는 시험이 대신한다. 손보기는 물결을 가리키기 전에 끝낸다. 바탕이 '옮겨 놓고 손보는 중'을 받아 주면(4-3) 옮긴 날 바로 가리키고 손보기를 새 자리에서 작은 배포로 할 수 있다. 그쪽이 두 벌로 지내는 날이 짧다.

**사장님 말씀과 맞춰 본 것**: "이미 깨끗한 코드는 그대로 옮기고 엉킨 곳만 새로 쓴다" → 177개 파일을 도구가 글자 그대로 옮기고 48개 함수만 나눈다. "옛 코드가 바뀌면 새 코드도 함께 고쳐야 통과하는 자동 검사" → 두 벌인 동안 `same_code.py` 를 가벼운 확인에 건다(옛 함수가 바뀌면 빨개진다). 손본 함수는 옛 본문의 지문을 표에 적어 같은 검사에 태운다(4-3). 가리킨 뒤에는 한 벌이라 어긋날 수가 없고, 가리키는 파일에 코드를 더하면 빨개지는 검사를 둔다.

## 3. 옛 파일 → 새 파일

옮기는 법: `python -X utf8 tools/qa/move_code.py tools/qa/moves/assistant/R11-m0.json --write` 한 번. 표를 작업마다 나누지 않는다(나누면 서로의 새 자리를 몰라 옛 자리를 부른다 — 도구 설명 확인). 파일마다의 자리는 `tools/qa/moves/assistant/R11-m0.json` 에, 작업마다의 새 파일은 `work/groups.json` 에 있다. 표의 설명글(about)은 옛 파일 첫 줄에서 뽑은 초안이라 작업 일꾼이 다듬는다.

| 작업 | 옛 파일(가족) | 새 자리 | 줄 | 손볼 함수 |
|---|---|---|---|---|
| a1 | `brain*.py` · `learning_brain.py` · `latest_model*.py` · `turn_end*.py` | `assistant/service/ai/` 외 | 2,513 | `judge_pending` |
| a2 | `drafting*.py` · `checks*.py` · `rewrite.py` · `full_conversation.py` · `ask_human.py` | `service/drafting/` · `checks/` | 3,080 | `run_drafting`(104줄) · `_draft_turn`(73) · `check_draft`(64) · `_notify_staff` |
| a3 | `handoff_learning.py` 와 앞쪽 열 | `service/handoff_learning/` | 2,148 | `run_handoff_learning`(54) · `_talks` |
| a4 | `handoff_learning_link*.py` · `_onto` · `_photos` · `_resort` · `_route` 외 | 같은 폴더 | 2,362 | `file_proposals`(81) · `_one`(67) · `run_link`(51) · `file_ontology` · `_number` · `photos_on` |
| a5 | `image_*.py` | `service/image/` | 2,005 | `run_preread_tick`(46) |
| a6 | `photo_*.py` · `onto_*.py` · `ontology*.py` | `service/photo/` · `onto/` | 2,287 | `_filer`(55) · `widen` · `file_proposals` · `matches` · `with_photo_rule` |
| a7 | `quote_*.py` · `order_*.py` · `graft_*.py` · `schedule_block.py` 외 | `service/quote/` 외 | 2,627 | `prepare`(52) · `order_block` · `missing_products` |
| a8 | `send*.py` · `handoff_memo*.py` · `handoff_send.py` · `memo.py` · `edit_*.py` · `wam_functions.py` · `staff_alert.py` | `service/send/` · `handoff/` · `edit/` 외 | 3,153 | `post_private_memo`(51) · `_send_started`(52) · `memo_buttons` · `_wam_buttons` · `is_production` · `env_test_chat_ids` · `_foms_url` |
| a9 | `loop.py` · `realtime*.py` · `report.py` · `learning_pass.py` · `read_budget.py` · `runner_support.py` | `service/` | 1,835 | `run_tick`(60) · `_metric_lines` · `drop_frame_locals` |
| a10 | `state*.py` · `turns*.py` · `channel_read.py` | `service/` | 1,866 | `claim_turn`(56) · `iter_user_chats` |
| a11 | `settings*.py` · `rule_settings.py` · `knowledge*.py` · `masking*.py` | `service/` · `service/masking/` | 1,921 | 없음(바탕으로 잇는 줄이 많다) |
| a12 | `case_*.py` · `weekly_fix*.py` · `panel.py` · `metrics.py` · `heldout.py` | `service/case/` · `weekly_fix/` 외 | 2,053 | `_metrics` · `_images` |
| a13 | 주소 파일 여덟 | `assistant/routes/` | 741 | `cs_agent_pc_switch` · `cs_draft_wam` |
| s1~s3 | `ai_staff/*.py` · `foms/api/ai_staff.py` | `ai_staff/service/evals/` 외 · `routes/api.py` | 5,134 | `_step`(76) · `_draft`(56) · `enqueue_run` · `_propose_one` |
| d1 | `drawing_agent_*.py` · `foms/api/drawing_agent.py` | `drawing_agent/` | 624 | `find_questions`(40) · `bom_lines` · `sheets_page` · `review_stats` · `token_ok` · `token_configured` |
| a14 | 관리 판 템플릿 넷 · `cs-agent-panel.js` | `templates/assistant/` · `frontend/assistant/panel.ts` | 562 | 없음 |
| a15 | `cs_agent_send.html` · `send-screen.js` · `edit-detail.js` | `templates/assistant/send.html` · `frontend/assistant/send/` | 696 | `handleSend` · `saveAll` · 통짜 함수 둘(280줄 · 265줄) |

미리 보기가 "눈으로 볼 것"이라고 알린 541줄: 모듈에 담아 둔 값 404(가리키면 한 벌이 되어 풀린다) · 파일 자리에 따라 달라지는 값 81(로거 이름과 `drawing_agent_changes.json` 자리) · 뗀 주소 39 · 표에 적지 않은 이름 9(주소 묶음 이름) · 옛 자리를 글자로 적은 곳 7(8절) · 함께 쓰는 관리자 묶음에 단 주소 1(`/admin/cs-agent`).

## 4. 빌려 쓰는 이름 · 부르는 옛 코드 · `foms/core/`

**4-1. 남이 빌려 쓰는 이름(100줄)**: 회사 지식이 46줄로 가장 많이 부른다(`masking` 12 · `knowledge_doc` 6 · `knowledge` 4 · `ai_staff.registry` 4 · `levels` 3 · `settings` 3. 이름 탓에 회사 지식으로 세인 내 파일 28줄은 뺐다). 주문(`erp_actions`)이 `registry` · `masking` · `order_block.AS_LABELS` 를, 시공이 `masking` 을, 도면 화면이 `drawing_agent_notes` 를, 채널톡이 `wam_functions` 를, 알림이 `report.DESK_CHAT_URL` · `memo.is_production` 을 부른다. 옛 파일이 새 모듈을 가리키므로 이 이름들은 모두 옛 길 그대로 산다. 다른 구역의 새 코드는 `foms.areas.<구역>.service...` 로 부른다.

**4-2. 이 구역이 부르는 옛 코드(473줄)**: 회사 지식 `foms/services/brain/*` 과 그 표(164줄. 내 파일로 세인 111줄은 뺐다), 공용 128줄(`models.py` 51 · `datetime_kst` 30 · `db` 11), 주문 `erp_actions/registry`, 현황판 `business_calendar`, 견적 `wdcalculator`, 채널톡 `channel_client` · `channel_send` · `channel_memo`, 알림 `recipients` · `push_sender`, 저장소. 모두 옛 자리에서 부른다. 다른 구역의 새 코드를 기다리지 않는다.

**4-3. 바탕과 도구에 더할 것(`docs/plans/areas/assistant-needs.tsv` 19줄)**
- 바탕: AI 문(클라이언트를 만드는 하나뿐인 자리) · 바깥으로 나가는 것을 한 군데서 막는 스위치 · 설정 쓰기와 잠그고 읽기(설정 표를 바로 쓰는 곳이 31개 파일 196줄) · 환경 값 읽기(9개 파일 12줄) · 대기열에 일 넣기 · 대표 잠금과 프로세스 안 잠금 · 캐시 이름 짓기 · `role_required` 와 토큰으로 들어오는 길 · 저장소 · 앱 안 알림 · 채널톡 읽기와 쓰기 문.
- 도구: 옛 파일을 가리키는 두 줄로 바꾸는 기능과 그 검사 · 깨끗 검사가 '옮겨 놓고 손보는 중'을 받아 주는 기준 숫자 · 로거 이름 지키기 · 손본 함수의 옛 본문 지문 · 표 여러 장이 서로의 새 자리를 알게 하기 · 기능 목록 도구가 `scripts/maintenance/` 의 바퀴 셋과 상수 이름으로 읽는 환경 값을 못 보는 것.

## 5. 준비물과 장면

**시험에서 진짜로 나가지 않게 막을 자리(확인)**

| 나가는 곳 | 옛 코드에서 나가는 자리 | 막는 법 |
|---|---|---|
| 진짜 AI | `brain._default_client()` 가 클라이언트를 만든다. `latest_model_check.py` · `turn_end.py` 도 바로 부른다. 열쇠는 WORKER 에만 있다 | 바탕의 AI 문 하나로 모으고 시험대가 그 문에 가짜를 끼운다. 열쇠가 없으면 '준비 안 됨'으로 멈추는 옛 동작을 지킨다 |
| 채널톡에 쓰기 | `memo.post_private_memo` · `send.send_reply`. 둘 다 `memo_allowed` 문을 지난다(운영이 아니면 정해 둔 시험 방만) | 문을 글자 그대로 둔다. 쓰는 길은 9번의 `channel_memo` · `channel_send` 뿐이고 견주기에서는 가짜가 받는다 |
| 채널톡 읽기 · 사진 받기 | `channel_read.OpenApiReader` · `image_fetch.py` | 가짜 읽기 |
| 직원 알림 | `staff_alert.py` · `drafting_post._notify_staff` → 앱 안 알림과 폰 알림 | 가짜가 받아 수만 센다 |
| 저장소 | `get_storage`(2개 파일 8줄) | 임시 폴더 |
| 대기열 | `evals.enqueue_run` | 그 자리에서 바로 돌리는 가짜 줄 |

- 지금은 시험마다 옛 모듈 길로 속을 바꿔 끼워 막는다(253줄). 바깥 요청을 통째로 막는 장치는 시험 틀에서 찾지 못했다. 그래서 준비물 작업 c1 이 "가짜를 끼우지 않으면 아무 데도 못 나가는" 시험대를 먼저 만든다. 가짜는 모듈 길이 아니라 바탕의 문에 끼워서 옛 코드와 새 코드에 똑같이 먹게 한다. 이미 있는 가짜(`tests/support/cs_agent_fakes.py`)를 쓴다.
- 견주기는 로컬 PG 시험 서버에서만 한다. 스테이징의 상담방은 운영의 진짜 방이므로 스테이징에서는 보내기 단추를 누르지 않고 워커 바퀴도 견주지 않는다.

**장면**
- 주소 40개: 30일 동안 불린 것은 여덟 개뿐이다(도면팀원 묶음 · 평가 돌리기는 가끔, AI 직원 한 명 보기 · 설정 저장(실패도 드물게 있었다) · 상태 보기 따위는 드물게). 나머지 서른 개쯤은 한 번도 안 불렸다. 견줄 요청을 손으로 지어 넣는다(작은 창 여섯 주소 · 보내기 · 고친 것 보기 · PC 스위치).
- 바퀴: 15분 바퀴 한 번 · 5초 차례 한 번 · 사진 읽기 한 번 · 평가 일 한 번 · 정해진 때 도는 작업 셋. 같은 씨앗에 옛 코드와 새 코드를 돌려 DB 에 남은 행(차례 · 글 · 설정 · 쓴 돈)과 가짜가 받은 것(AI 에 보낸 글 · 상담방에 쓴 글 · 알림 수)을 견준다. 날과 시각은 고정한다.
- 씨앗: 지어낸 상담방 · 글 · 차례 · 사진 읽기, 설정 서른 개쯤, 회사 지식 줄 몇 개, 평가 결과. 실제 상담 글은 쓰지 않는다.
- 가리기: 구역 시험이 쓰는 글 전부를 옛 `mask` 와 새 `mask` 에 넣어 결과가 같은지 본다(a11).

## 6. 작업 목록

줄임말은 넷째 구역 계획서와 같다: [앱] · [깨끗] · [옮김] · [시험] · [틀림] · [빌드] · [비교] · [화면] · [속도]. 자세한 기준 · 조심할 것 · 파일 목록은 `docs/plans/areas/assistant-tasks.json` 에 있다. 작업끼리 같은 새 파일을 고치지 않는다(확인: 겹침 0 · 빠진 파일 0).

| 번호 | 할 일 | 만드는 · 고치는 파일 | 끝났다는 기준 | 앞선 작업 | 누구 |
|---|---|---|---|---|---|
| c0 | 빈 틀 셋 · 등록 · 견주기 표 셋 · 어긋남 검사 걸기 | `foms/areas/{assistant,ai_staff,drawing_agent}/`, `tools/qa/profiles/` 셋, `new_areas.py` 내 줄 | [앱] [깨끗] · 옛 파일 한 줄을 고치면 검사가 빨개진다 | 바탕(4-3) | general-purpose opus high |
| c1 | 바깥으로 안 나가는 시험대와 바퀴 장면 씨앗 | `tests/areas/assistant/` 의 시험대 셋 | 가짜를 끼운 옛 바퀴 셋에서 바깥 요청 0 · 막는 자리를 하나 풀면 빨개진다 | 바탕의 AI 문 | general-purpose opus high |
| m0 | 도구로 177개 파일 옮기기 | `tools/qa/moves/assistant/R11-m0.json` 과 새 파일 전부 | 옮기기 종료 0 · [옮김] 다름 0 · 새 모듈 177개 import 실패 0 | c0 | fixer sonnet medium |
| a1 | AI 부르는 자리를 바탕의 문으로 | `service/ai/` 외 15개 | [깨끗] [옮김] [시험] [틀림] | m0 c1 | fixer opus high |
| a2 | 초안 만들기와 검사 | `service/drafting/` · `checks/` 13개 | 같음 | m0 c1 | fixer opus high |
| a3 | 상담 넘김 배우기 앞쪽 | `service/handoff_learning/` 11개 | 같음 | m0 c1 | fixer sonnet medium |
| a4 | 상담 넘김 배우기 뒤쪽 | 같은 폴더 10개 | 같음 | m0 c1 | fixer opus high |
| a5 | 사진 읽기 | `service/image/` 14개 | 같음 | m0 c1 | fixer sonnet medium |
| a6 | 사진으로 배우기 · 지식 줄 고르기 | `service/photo/` · `onto/` 16개 | 같음 | m0 c1 | fixer sonnet medium |
| a7 | 견적 · 주문 찾기 · 접목 | `service/quote/` 외 14개 | 같음 | m0 c1 | fixer opus high |
| a8 | 채널톡으로 나가는 길 · 보내기의 일 | `service/send/` · `handoff/` · `edit/` 외 16개 | 같음 + 바깥으로 안 나가는 시험 초록 | m0 c1 | fixer opus xhigh |
| a9 | 워커 바퀴 | `service/` 의 바퀴 7개 | 같음 + 옛 바퀴와 새 바퀴가 남긴 행 · 가짜가 받은 것이 같다 | m0 c1 | fixer opus xhigh |
| a10 | 상태와 차례 | `service/` 5개 | 같음 | m0 c1 | fixer opus high |
| a11 | 설정 · 지식 글 · 가리기 | `service/` · `service/masking/` 8개 | 같음 + 옛 가리기와 새 가리기 결과가 같다 | m0 c1 | fixer opus xhigh |
| a12 | 사례 · 주마다 고칠 것 · 관리 판 숫자 | `service/case/` · `weekly_fix/` 외 9개 | 같음 | m0 c1 | fixer sonnet medium |
| a13 | 주소 스물일곱 개를 스위치 `assistant` 에 | `assistant/routes/` 8개 · `__init__.py` | [깨끗] · 기능 맞춤 종료 0 · [비교] · 작은 창 여섯 주소가 옛것과 같은 바이트 | a8 a11 a12 | fixer opus high |
| a14 | 관리 판 화면 | `templates/assistant/` · `frontend/assistant/panel.ts` | [옮김] [빌드] [화면] [깨끗] | a13 | fixer sonnet medium |
| a15 | 보내기 화면 | `templates/assistant/send.html` · `frontend/assistant/send/` | [옮김] [빌드] [화면] · 가짜가 받은 보내기가 한 번뿐 | a13 | fixer opus high |
| s1 | AI 직원 평가 돌리기 | `ai_staff/service/evals/` 10개 | [깨끗] [옮김] [시험] [틀림] | m0 c1 | fixer opus high |
| s2 | AI 직원 평가 보기와 채점 | 같은 폴더 8개 | 같음 | m0 c1 | fixer sonnet medium |
| s3 | 등록부 · 레벨 · 밤 훑기 · 주소 열한 개를 스위치 `ai_staff` 에 | `ai_staff/service/` 9개 · `routes/api.py` | [깨끗] [옮김] · 기능 맞춤 종료 0 · [비교] | s1 s2 | fixer opus high |
| d1 | AI 도면팀원과 주소 둘을 스위치 `drawing_agent` 에 | `drawing_agent/` 6개 | [깨끗] [옮김] · 기능 맞춤 종료 0 · [비교] | m0 | fixer sonnet high |
| w1 | 가리키기 예행(사본에서 물결 0~5) | 가리키는 두 줄 파일 167개 · 검사 하나 | 물결마다 [앱] 과 `start_check.py` · 구역 시험이 바꾸기 전과 같은 결과 · 가리키는 파일에 코드를 더하면 빨개진다 | a1~a12 s1~s3 d1 | general-purpose opus high |
| t1 | 견주기 · 일부러 틀린 사본 | 견주기 표 셋의 장면 | [비교] · 바퀴 견주기 같음 · 틀린 사본에서 못 잡은 것 0 | a9 a13 s3 d1 | general-purpose opus high |
| r1 | 검토 | 없음 | 막는 자리를 하나씩 풀어 전부 빨개진다 · 손본 함수 48개와 a8 a9 a11 을 옛 코드와 나란히 읽는다 | t1 w1 | reviewer opus xhigh |

**차례**: 바탕 → c0 · c1 → m0 → (a1~a12 · s1 · s2 · d1 열다섯이 함께) → s3 · a13 → a14 · a15 → w1 · t1 → r1. m0 은 혼자 돈다(새 파일 177개를 한 번에 쓴다). 무거운 것(w1 의 구역 시험 209개 · t1)은 총괄이 줄을 세워 한 번씩만 돌린다.

**켜는 차례**
1. 물결 0(AI 도면팀원 3개)을 가리키는 배포 → 남긴 글 작업이 다음에 돌 때와 묶음 주소가 평소와 같은지 본다 → 스위치 `drawing_agent` 를 관리자만 → 모두.
2. 물결 1 → 2 → 3 → 4 → 5. 한 물결이 한 배포다. 배포마다 볼 것: 워커 바퀴 셋의 하트비트, 바퀴 기록(`cs_agent_loop_state`), 쓴 돈, 새 상담에 초안이 올라오는지, 오류 기록. 01:30~02:30 · 05:31 · 07:30 과 상담이 몰리는 낮은 피한다.
3. 스위치 `ai_staff` 를 관리자만 → 모두, 이어서 `assistant` 를 관리자만 → 모두.
4. 지우기: 옛 주소 파일 열은 스위치가 '모두'로 두 주를 넘긴 뒤. 가리키는 두 줄 파일은 남의 구역이 새 길로 부르게 될 때까지 둔다. 작은 창 이름들은 그 뒤에도 남긴다.

**되돌리는 법**
- 화면 주소: 스위치를 옛것으로(3초).
- 워커 · 대기열 · 정해진 때 도는 작업: 가리킨 물결의 커밋을 되돌려 배포하거나 Railway 에서 앞 배포로 되돌린다(WORKER 97초). 그 사이에는 이미 있는 '바로 끄기' 설정(`cs_agent_switch`, 바퀴마다 읽는다)으로 초안을 멈춘다. 초안이 멈춰도 상담은 사람이 그대로 한다.
- 되돌려도 자료 이름과 모양이 같아서 옛 코드가 그대로 읽는다(8-2).

## 7. 위험한 곳과 막는 방법

| 갈래 | 무엇이 위험한가 | 막는 방법 |
|---|---|---|
| 바깥 발송 | 시험 · 견주기가 진짜 AI 나 진짜 상담방으로 나간다. 같은 답이 두 번 나간다(`_send_started`) | 5절의 시험대(c1) · 문을 글자 그대로 · 스테이징에서 보내기를 누르지 않는다 · 가짜가 받은 보내기 수로 두 번 나감을 센다 · r1 이 막는 자리를 하나씩 풀어 본다 |
| 고객 정보 | 가리기(`masking`)가 한 글자라도 달라지면 이름 · 전화가 AI 로 나간다 | 가리기 파일은 도구로만 옮기고 `masking_words.py` 는 자료로 둔다 · 옛 가리기와 새 가리기 결과 견주기 · 가리기를 일부러 한 줄 틀리게 고친 사본을 견주기가 잡는지 본다 |
| 돈 | AI 에 쓰는 하루 상한(`brain_spend` · 배우기 · 평가)을 두 벌이 따로 세면 넘는다(짐작). 초안에 들어가는 견적 금액 | 가리켜서 한 벌로 돌린다 · 돈 셈 파일(`ai/spend` · `ai/price` · `quote/rules`)은 손대지 않는다 · 견적은 옛 견적 계산기를 그대로 부른다 · 바퀴 견주기에 쓴 돈과 견적 장면을 넣는다 |
| 저장 | 한 차례를 둘이 잡는다(`claim_turn`). 설정을 통째로 덮어써 남의 값이 지워진다(설정 표를 바로 쓰는 곳 196줄) | DB 잠금 이름 셋을 같은 글자로 · 바탕의 '잠그고 읽기' · `claim_turn` 은 둘이 함께 잡는 시험을 붙인다 · 표와 설정 이름을 바꾸지 않는다(이 구역에 이사 파일은 없다) |
| 고객 화면 | 고객에게 바로 보이는 화면은 없다. 상담원이 보는 작은 창 여섯 주소가 깨지면 초안을 못 붙인다 | 주소 · 파일 이름 · 앱 id 설정을 그대로 · 옛것과 같은 바이트인지 견준다 · 작은 창 스크립트는 이번에 옮기지 않는다 |
| 속도 | 워커와 web 이 뜨는 시간(모듈 177개에 가리키는 파일 167개가 더해진다). 보내기 화면 | w1 에서 [앱] 시간을 바꾸기 앞뒤로 잰다 · 보내기 화면은 [속도] |
| 뜨지 못함 | 함수 안 import 열 곳을 위로 올린 탓에, 또는 가리키는 차례가 틀려 import 가 돌고 돈다. 배포해야 드러난다 | m0 에서 새 모듈 177개를 하나씩 새 파이썬에서 불러 본다(옛 이름 먼저 · 새 이름 먼저 두 번) · 물결마다 [앱] 과 `start_check.py` |

**다른 창과 부딪힐 파일(확인, 12-10 뒤 서른 번)**: `ai_staff/evals_run.py` 7번 · `evals_view` · `evals_repeat` · `evals_grow` · `evals.py` 6번씩 · `templates/cs/cs_agent_send.html` 5번 · `handoff_learn_settings.py` 5번 · `learning_pass.py` 4번. 12-15 하루에만 열한 번이다. 막는 법: m0 을 돌리기 바로 전에 다시 받는다 → 두 벌인 동안은 어긋남 검사가 "새 자리도 함께 고치라"고 알린다 → 가리키기를 서둘러 두 벌인 날을 줄인다 → 가리킨 뒤에는 옛 파일에 코드를 더하면 빨개지고 새 자리를 알려 준다. `new_areas.py` 와 `tools/qa/moves/` 는 여러 구역이 함께 쓴다. 내 줄만 더한다.

**먼저 해 볼 작은 시험 셋**
1. 사본에서 가리기 파일 셋(물결 1 의 `masking_contacts.py` · `masking_words.py` 와 물결 2 의 `masking.py`)을 옮기고 옛 파일을 가리키는 두 줄로 바꾼 뒤 그 파일을 쓰는 옛 시험을 돌린다. 장난감 꾸러미로는 확인했다. 진짜 파일과 진짜 시험으로는 아직 해 보지 않았다.
2. 표를 사본에 써 보고 새 모듈 177개를 하나씩 새 파이썬에서 불러 본다. 미리 보기는 종료 0 이지만 실제로 쓰고 불러 보지는 않았다.
3. 가짜를 끼운 15분 바퀴를 옛 코드로 두 번 돌려 두 결과가 같은지 본다. 다르면 시각 · 차례 · 난수 가운데 무엇을 고정해야 하는지 먼저 안다.

## 8. 옛 동작대로 옮기고 따로 보고할 것

**8-1. 이번에 고치지 않는 것**
- 작은 창 스크립트 셋(`wam-*.js` 627줄, 규칙에 걸리는 함수 다섯) · `cs_agent_wam.html` · `cs-wam.css` 는 옮기지 않는다. 채널톡이 주소와 파일 이름으로 불러 가는 것이라 이름을 남겨야 하고, 옮겨서 얻는 것이 없다.
- 30일 동안 한 번도 안 불린 주소 서른 개쯤도 그대로 옮긴다. 쓰는지 안 쓰는지는 가리지 않는다.
- DB 를 만지는 함수 313개 가운데 266개가 `service` 에 남는다(규칙은 막지 않는다). `queries` 로 떼는 일은 가리키기가 끝난 뒤 `docs/plans/areas/assistant-split.json` 으로 한다.
- 넓은 except 22곳 가운데 규칙에 걸려 손보는 곳은 옛 동작(삼키고 기록)을 지킨다.
- 기능 목록 도구가 못 본 것: 워커 바퀴 셋(`scripts/maintenance/`)과 환경 값 여럿(AI 열쇠 · 바퀴 켜기 · 작은 창 앱 id · 시험 방 번호). `docs/plans/areas/assistant.md` 의 '뒤에서 도는 일' · '설정' 에 손으로 더해야 한다.
- 표의 설명글은 초안이다. 옛 파일 첫 줄에서 뽑았고 날짜와 사람을 가리키는 말이 섞였을 수 있다.

**8-2. 되돌렸을 때 옛 코드도 읽을 수 있어야 하는 것(모두 그대로 둔다)**
- `system_settings` 의 설정 이름과 값 모양: `cs_agent_settings` · `cs_agent_switch` · `cs_agent_loop_state` · `cs_agent_knowledge_<이름>` · 쓴 돈 셋 · `cs_agent_handoff_learn*` · `cs_agent_fix_proposals` · `cs_quote_rules` · `ai_staff_levels` · `ai_staff_eval_*`.
- 상담방 · 글 · 차례 · 사진 읽기 표와 회사 지식 표. 칸을 더하지도 빼지도 않는다.
- DB 잠금 이름 셋, 캐시 이름 `foms:cs:chread:v…`, 하트비트 이름.
- 글자로 박힌 길: 대기열 일 `foms.services.ai_staff.evals_run.run_eval_job` 과 일 번호 `ai_staff_eval_<번호>`, `tools/ops/start_check.py` 의 글자 목록, 주문 구역 `order_mutation_policy.py` 의 문 글자 `foms.services.cs_agent.send_auth:can_use_send_screen`. 옛 모듈 이름이 살아 있으니 그대로 풀린다.
- 로거 이름 `foms.services.cs_agent.drafting` · `foms.services.cs_agent.turns`. 옮기면 새 길로 바뀌므로(작은 시험으로 확인) 글자로 박아 지킨다. 시험 하나가 이 이름을 본다.
- 작은 창 주소 여섯 · 파일 이름 · `CS_WAM_APP_ID` · `wam_functions` 의 함수 이름.

## 9. 정한 것

1. 구역을 셋으로 나눈다: `assistant` · `ai_staff` · `drawing_agent`. 옮기는 표는 한 장이다.
2. 스위치는 화면 주소 40개에만 쓴다. 워커 · 대기열 · 정해진 때 도는 작업은 옛 파일이 새 모듈을 통째로 가리키게 하고 물결 여섯으로 배포한다. 이름만 다시 내보내기는 쓰지 않는다.
3. 러너가 바퀴마다 스위치를 읽는 길은 둘째 안으로만 둔다.
4. 파일은 1:1 로 옮긴다. `queries` 로 떼는 일은 뒤로 미룬다.
5. 글과 규칙이 든 파일 열다섯과 DB 의 설정 · 지식은 자료다. 글자를 고치지 않는다.
6. 견주기는 로컬에서 가짜를 끼우고만 한다. 스테이징에서는 보내지 않는다.
7. 이름이 `brain` · `ontology` 인 14개 파일은 이 구역이 가져오고, AI 직원 화면은 회사 지식(10번)이, `cs_draft_link.py` 는 알림(8번)이 맡는다. 새 파일 이름에 `brain` · `ontology` 를 쓰지 않는다.
8. 작은 창 스크립트 · 템플릿 · CSS 는 이번에 옮기지 않는다.

## 10. 사장님께 여쭐 것

없다. 고를 것은 모두 기술 결정이라 9절에 적었다. 총괄이 정해 줄 것은 셋이다.
- 깨끗 검사가 '옮겨 놓고 손보는 중'인 구역을 받아 줄지(줄기만 하는 기준 숫자). 받아 주면 옮긴 날 바로 가리킬 수 있어 두 벌인 날이 거의 없다. 안 받아 주면 손보기 열여섯 작업이 끝날 때까지 두 벌로 지낸다.
- 구역 이름 셋과 7번 결정(회사 지식 · 알림 · 채널톡과 나눈 것)을 9번 · 10번 · 8번 계획과 맞추는 일.
- 가리키는 물결 여섯을 다른 구역의 배포와 어떻게 줄 세울지.
