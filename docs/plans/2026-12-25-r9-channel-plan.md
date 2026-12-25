# 9번 구역 채널톡 — 새 코드 계획 (2026-12-25)

기준: 사장님 말씀 "프로그램 전체를 완전한 클린코드로 복제(모든 기능, 동작 100% 확보) 후 운영 교체" · "운영 서비스가 멈추면 안돼" · 한 구역씩 스위치로 켜고 문제가 나면 그 구역만 되돌린다. 오늘 더하신 것: 이미 깨끗한 코드는 그대로 옮기고 엉킨 곳만 새로 쓴다 · 다른 창의 새 기능은 멈추지 않는다 · 옛 코드가 바뀌면 새 코드도 함께 고쳐야 통과하는 자동 검사를 붙인다.
아래에서 (확인)은 코드나 명령으로 본 것, (짐작)은 보지 못하고 미루어 적은 것이다.

## 0. 한눈에

**진짜로 나가지 않게 막는 자리 다섯 (무엇보다 먼저 지킨다)**
1. 견주기는 준비물 서버에서만 돌린다. 이 서버는 소켓에서 루프백이 아닌 연결을 막고 장부에 적는다(`tools/qa/fixtures/__init__.py` 의 `install_egress_guard`, 확인). 채널톡으로 나가는 자리는 통로 파일 셋의 네 군데뿐이고 모두 여기에 걸린다(확인).
2. 준비물의 `ENV` 에 `CHANNEL_APP_SECRET · CHANNEL_ID · CHANNEL_GROUP_* · CHANNEL_OPENAPI_*` 를 지어낸 값으로 적는다. 준비물 서버가 개발 PC 의 환경값을 물려받기 때문이다(확인). 진짜 열쇠가 서버에 들어가지 않게 하는 둘째 막이다.
3. 막기만 하면 견주기가 빈다. 값이 비면 옛 · 새가 둘 다 503, 지어낸 값이면 토큰을 받다 막혀 둘 다 502 로 같아지고 글은 한 번도 안 나간다. 그래서 준비물 서버 안에 **루프백 가짜 채널톡 응답기**를 띄워 통로의 주소 두 값을 그리로 돌린다(옛 파일은 고치지 않는다). 끝났다는 기준은 늘 "장부가 비어 있다 + 응답기가 받은 요청이 0보다 많다" 둘을 함께 본다.
4. 스테이징의 방은 진짜 방이다. 스테이징 견주기에는 읽는 주소 셋(`push-preview · health · admin/delivery-status`)만 넣는다. `push-manual · push-estimate · webhooks · functions` 는 스테이징에서 부르지 않는다.
5. 단위 시험에는 전역 막이가 없다(`tests/conftest.py`, 확인). 구역 시험을 돌릴 때 `CHANNEL_*` 환경값을 비우고 돌린다.

**나머지 요약**
- 옛 코드 8,570줄(45개 파일) 가운데 이 구역이 새로 옮기는 것은 5,001줄이다. 나머지는 공용 틀(21번) 1,553줄, 주문(20번) 561줄, 사장님 답을 기다리는 1,455줄이다.
- 스위치 둘 = 새 폴더 둘: `channel_push`(직원이 방으로 보내는 주소 다섯) · `channel_inbound`(채널톡이 부르는 주소 넷).
- 옮길 표 일곱 개와 전체 표의 미리 보기가 모두 종료 0, 풀 것 0 이다(확인). 5,001줄 전부를 도구가 옮기고, 그 뒤 규칙에 걸리는 함수 1,992줄(40%)만 사람이 손본다. 그 가운데 50줄이 넘어 나눠야 하는 함수는 16개 1,593줄이다.
- 작업 15개: 준비물 2 · 도구로 옮기기 2 · 손보기 5 · 스위치 1 · 견주기 2 · 워커 1 · 사장님 답 뒤 1 · 지우는 창 1.
- 이 구역이 새로 만드는 화면은 없다. 화면 조각은 모두 다른 구역 화면의 일부다(1절).

## 1. 구역 경계

| 갈 곳 | 줄 | 무엇 |
|---|---|---|
| `channel_push` | 3,541 | `foms/api/channel/channel_integration.py` 1,493 + 글 짓기 · 방 · 첨부 · 기록 서비스 11개 2,048 |
| `channel_inbound` | 1,460 | 주소 파일 넷 303 + `channel_security · channel_inbound · channel_quick_actions · channel_identity` 1,157 |
| 공용 틀(21번) — 보내기 통로 | 918 | `channel_client · channel_token_cache · channel_send · channel_memo` |
| 공용 틀(21번) — 화면 | 635 | 판매 채널 표시 147(이름만 channel 이고 스마트스토어 표시다) · 로그인 없는 오류 화면 488 |
| 주문(20번) | 561 | 주문 상세의 보내기 확인 창: 스크립트 251 · 모달 둘 61 · 모양 249 |
| 사장님 답을 기다림 | 1,455 | `foms/services/security/channel_order/` 9개(직원방 글로 주문 만들기) |

- 뺄 것과 가져오지 않는 것은 `docs/plans/areas/channel-boundary.tsv` 36줄에 있다. 가져올 것은 없다.
- 보내기 통로를 빼는 까닭: 여덟 구역과 워커 둘이 함께 쓰고(확인), redis · 잠금 · 바깥 연결을 다루며, 스위치로 가를 수 없다. 전체 계획의 "모두가 부르는 도구는 21번 차례"와 같다.
- 주문 조각을 빼는 까닭: 주문 탭 템플릿이 싣고 전역 이름 일곱을 다섯 화면이 쓴다(확인). 한 화면은 한 일꾼이 만든다.
- 오류 화면은 짧은 링크(이 구역)와 고객 공유 링크(18번)가 함께 쓴다. 새 주소는 옛 템플릿 `channel/wam_error.html` 을 그대로 그리므로 답 글자가 같다.

## 2. 한 덩이냐 여럿이냐 — 둘로 나눈다

| 스위치 | 옛 endpoint | 켜는 단계 |
|---|---|---|
| `channel_push` | `channel_integration` 의 `api_channel_push_manual · api_channel_push_preview · api_channel_push_estimate · api_channel_health · api_channel_admin_delivery_status` | 끔 → 관리자만 → 모두 |
| `channel_inbound` | `channel_webhooks.handle_webhook` · `channel_functions.handle_function`(주소 둘) · `channel_shortlink.wam_retired · redirect_short_wam_link` | 끔 → 모두 (관리자만 단계가 없다) |

- 둘로 나누는 까닭: 받는 쪽 요청에는 로그인한 사람이 없어 "관리자만"일 때 새 코드가 돌지 않는다(`area_switch._choose`, 확인). 하나로 묶으면 관리자 단계에서 절반만 새 코드이고, 웹훅만 되돌릴 수도 없다. 두 덩이는 서로 부르지 않는다(확인).
- 버린 길: 하나로(위 까닭) · 셋으로(명령 주소는 아주 드물게 불려 따로 가를 값어치가 없다).
- 이름: `channel` 은 못 쓴다. 옛 `templates/channel/` 을 `clean_area.py` 가 새 구역 것으로 센다. 두 이름은 `templates · static/js · static/css · frontend` 에 같은 폴더가 없고(확인) 이미 있는 구역 이름과 겹치지 않는다. `tools/qa/areas.py` 가 경로의 글자로 구역을 가르므로 새 파일 이름에 `estimate · naver · partner · brain · ontology · cs_agent · cs_draft · evals · commission · settle` 을 쓰지 않는다(견적 그림 주소 파일이 `quote_image.py` 인 까닭).

**스위치로 가를 수 없는 것**
| 무엇 | 어떻게 |
|---|---|
| 웹훅 blueprint 의 `before_request` 서명 검사 | 새 view 가 스스로 서명을 본다. 옛 것과 두 번 돌지만 DB 에 쓰는 것이 없어 답이 같다(확인). 지우는 날 처음 도는 코드가 없게 하려는 것이다 |
| 옛 주소 파일 끝에서 도는 켜질 때 검사 둘 | 새 주소 모듈도 읽힐 때 부른다. 두 번 돌아도 해가 없다(확인) |
| 워커의 `process_inbound_job` | `foms/services/jobs/tasks.py` 의 한 줄을 배포로 바꾸고 배포로 되돌린다(R9-w1). 그 사이 새 요청 코드와 옛 워커가 같은 표를 쓴다 |
| 보내기 통로 | 손대지 않는다. 21번 |
| `channel_order` | 웹 요청이 부르지 않는다. 10절 |
| 남이 직접 부르는 이름 | 옛 파일을 지우는 창까지 옛 자리에 둔다(4절) |

## 3. 옛 파일 → 새 파일

표: `tools/qa/moves/channel/R9-m1.json`(보내기 21개 파일) · `tools/qa/moves/channel/R9-m2.json`(받기 16개 파일)을 `--write` 로 돌린다. `R9-p1 · p2 · p3 · i1 · i2.json` 은 같은 것을 손보는 작업마다 자른 조각이고 `same_code.py` 로 견줄 때 쓴다. 조각을 따로 `--write` 하면 새 파일끼리 옛 자리에서 부르게 되므로(앞서 옮긴 것을 도구가 알아보는지는 확인하지 못했다) 한 번에 돌린다. 한 번에 돌리면 옛 자리에서 부르는 것은 `logger` 13곳뿐이다(확인).

| 새 파일 | 옛 것 |
|---|---|
| `channel_push/routes/push.py · preview.py · quote_image.py · health.py` | `channel_integration.py` 의 주소 다섯 |
| `channel_push/service/manual_push.py` | `run_manual_push` 와 그 도우미 여섯 |
| `channel_push/service/push_record.py · preview.py · readiness.py` · `schemas/limits.py` · `queries/push_slot.py` | `channel_integration.py` 의 나머지 |
| `channel_push/service/measure_message · as_message · as_push_cycle · as_attachments · drawing_attachments · drawing_room_message · manager_room · policy · dispatch · draft_push` · `queries/delivery.py` | 같은 이름의 `foms/services/channel_*.py` 통째 |
| `channel_inbound/routes/webhooks.py · signature.py · functions.py · short_link.py` | 주소 파일 셋과 `require_channel_signature` |
| `channel_inbound/service/signing · wam_tokens · envelope · startup · accept · function_keys · quick_actions` · `queries/identity.py` | `channel_security.py · channel_functions.py · channel_quick_actions.py · channel_identity.py` |
| `channel_inbound/service/receive · order_text · job` · `queries/event_log.py` | `channel_inbound.py` |

**손볼 함수와 나누는 법 (도구가 옮긴 뒤에)**
- `run_manual_push` 362줄: ① 받은 값 살피기(종류 · 주문 번호 · 글) ② 보낼 방 정하기(설정 없음 · 없앤 방 · 담당자 방) ③ 자리 잡고 다시 보내기인지 가리기 ④ 글 짓기(종류마다) ⑤ 첨부 고르고 주소 만들기 ⑥ 보내고 담당자 개인방에도 보내기 ⑦ 적고 답하기. 단계 함수는 "이 답으로 끝낸다"를 값으로 돌려주고 맨 위 함수가 차례대로 부른다.
- `_record_push_metadata` 146줄: 보낸 글 번호 뽑기 · 열쇠 짓기 · 안쪽 함수(주문 문서 고치기 61줄)를 바깥으로 꺼내 "이력 한 줄 짓기 / 고친 기록 덧붙이기 / 이력 · 장부 남기기" 셋으로.
- `api_channel_push_estimate` 169줄: 올린 그림 살피기 · 자리 잡기와 다시 보내기 · 보낼 자료 짓기 · 보내고 적기 넷으로. 큰 try 하나를 보내는 곳만 감싸게 줄인다.
- `api_channel_push_preview` 99줄: 도면방 갈래와 AS 갈래를 service 의 함수 둘로 보내고 주소에는 값 읽기와 답만 남긴다.
- `_evaluate_channel_readiness` 113줄: 켜고 끄는 값 · 환경 · 열쇠 · 대기열 살피기를 하나씩 함수로. `CHANNEL_WAM_ENABLED` 라는 이름은 그대로 읽는다.
- `accept_webhook` 123줄: 같은 글 찾기 · 봉투에 넣기 · 접수 줄 셋 남기기(queries) · 넘기기 넷으로. "줄 셋을 남긴 뒤에만 200" 차례는 그대로.
- `receive_webhook` 81줄 · `process_inbound_job` 84줄: 허락된 방 살피기 · 접수 줄 남기기 · 대기열에 넣기 / 상담 글 넘기기 · 주문 글 읽기 · 상태 적기로.
- `require_channel_signature` 54줄 · `handle_function` 58줄: 스위치 · 서명 · 시각을 하나씩 보는 함수로. 답 글자는 그대로.
- `_current_round_block` 52 · `build_as_push_text` 64 · `push_measure_room_for_draft` 73 · `get_delivery_metrics` 65 · `_normalize_wam_payload` 50: 줄 묶음마다 함수로.
- 작은 것: 환경값을 읽는 함수 14개는 바탕의 회사 설정 읽기로(서명 열쇠 셋의 이름에 회사 이름이 들어 있어 이 길이 아니면 규칙에 걸린다) · 함수 안 import 여섯 · 이력 주석 다섯 · DB 를 읽는 것은 queries 로.

## 4. 빌려 쓰는 이름 · 부르는 옛 코드 · `foms/core/`

**보내기 창구를 하나로 모을 수 있는가 — 있다.** `foms/core/channeltalk.py` 에 얇은 문 하나를 두고(`foms/core/jobs.py` 처럼 옛 코드를 감싼다) 보내기 이름 열두 개를 낸다. 문이 옛 코드를 감싸므로 여덟 구역이 지금 바로 문만 부를 수 있고, 21번이 통로 안쪽을 옮길 때 부르는 쪽을 다시 손대지 않는다. 문은 부를 때마다 옛 모듈에서 찾아 불러야 한다(시험이 옛 이름을 바꿔 끼우는 곳이 많다). 방 번호 · 글 꼴 · 업무 이름은 문이 아니라 이 구역의 service 로 낸다.

| 남이 부르는 이름 | 부르는 구역 | 새 자리 |
|---|---|---|
| `is_configured · send_group_message · send_user_chat_message · send_user_chat_buttons · label_user_chat · build_channel_bot_name · send_public_bot_message · CHAT_ID · send_private_memo · PrivateOptionMissing · WAM_NAMES` · 읽기용 머리말 | 알림 · 주문 · 공유 링크 · 협력사 · 상담 AI | `foms.core.channeltalk` |
| `run_manual_push · dispatch_order_event · judge_as_push · PUSH_HISTORY_KEY · last_pushed_max_attachment_id` | 시공 · 협력사 · 도면 | `foms.areas.channel_push.service` |
| `build_measure_push_text · format_schedule_date_korean · slice_for_channel_push · collect_draft_measure_files · push_measure_room_for_draft` | 협력사 · 주문 | 같음 |
| `get_routing_group_id · build_message_blocks · ChannelGroupBlockedError · resolve_manager_room · normalize_channel_group_id` | 알림 · 협력사 · 로그인 | 같음 |
| `get_user_by_manager_id · process_inbound_job · verify_wam_short_link_token` | 상담 AI · 워커 | `foms.areas.channel_inbound.service` |

- 이 구역이 부르는 남의 옛 코드(그대로 옛 자리에서 부른다): 주문 고치기 `execute_order_mutation` · 바깥일 장부 `enqueue_side_effect` · 저장소 `get_storage` · 대기열 · 주문 쪽 AS 기록과 도면 보기 · 상담 AI 의 `wam_functions.METHODS` · 공유 링크의 `handle_user_chat_message` · 알림의 `alert_after_user_chat`.
- 바탕에 있어야 하는 것은 `docs/plans/areas/channel-needs.tsv` 11줄. 가장 급한 것은 보내기 문 · 회사 설정 읽기 · `role_required`(지금 `foms.core.auth` 에 없다, 확인) · 가짜 응답기다. 로그인 안 한 요청의 답은 옛 `login_required` 와 새 것이 같다(둘 다 로그인 화면으로 보낸다, 확인).
- 남겨야 하는 이름 여섯: `verify_wam_short_link_token` 은 새 자리에도 같은 이름으로 · `WAM_NAMES` 는 통로에 그대로 · `CHANNEL_WAM_ENABLED` 는 읽는 이름 그대로 · `CHANNEL_FRAME_PATH_PREFIX · wam_inline · WamEntryNonce` 는 구역 밖이라 손대지 않는다. 작업마다 여섯 이름을 세는 명령을 끝났다는 기준에 넣었다.

## 5. 준비물과 장면 (가장 먼저 만든다)

- R9-f1 보내기: 가짜 응답기 + 장면(종류마다 처음 · 다시 보내기, 고친 까닭 있음 · 없음 · 너무 짧음, 첨부 0장 · 21장, 400 · 404 · 409 · 410 · 502 · 503, 로그인 안 함, 역할 모자람). 견주는 것은 답 · 응답기가 받은 요청의 차례와 본문 · DB 에 남은 것.
- R9-f2 받기: 지어낸 열쇠로 서명한 웹훅(직원방 글 · 고객 상담 글 · 글 없음 · 허락 안 된 방 · 같은 글 두 번 · 서명 틀림 · 시각이 창 밖 · 스위치 꺼짐 · 대기열에 못 넣음), 명령 주소, 짧은 링크, 워커가 남기는 상태 글자 전부.
- 먼저 해 볼 작은 시험 둘: ① 가짜 응답기 포트가 달라도 견주기가 같다고 하는지 ② 주소 목록이 요청 머리말과 고치지 않은 본문을 보낼 수 있는지. `before_after.py` 에 그런 낱말이 없어 못 하는 것으로 보인다(짐작). 못 하면 도구에 더한다.
- 닿는 옛 시험은 66개 파일(`tests/domains` 51 등, 확인). 준비물 작업이 구역 시험 목록에 넣을 것을 고른다. 옛 자리를 글자로 적어 바꿔 끼우는 시험은 새 코드를 보지 못하므로(미리 보기가 21곳을 셌다) 견주기 장면이 같은 것을 보는지 맞춰 보고, 겹치는 것은 지우는 창에서 지운다.

## 6. 작업 목록 (모두 15개)

자세한 것은 `docs/plans/areas/channel-tasks.json`. 손보는 작업 다섯은 새 파일이 겹치지 않아 함께 돌릴 수 있다.

| 작업 | 무엇 | 옛 줄 | 손볼 줄 | 누구 | 앞선 것 |
|---|---|---|---|---|---|
| R9-f1 | 보내기 준비물 · 가짜 응답기 | – | – | general-purpose opus high | – |
| R9-f2 | 받기 준비물 | – | – | general-purpose opus high | f1 |
| R9-m1 | 보내기 도구로 옮기기 | 3,541 | 0 | fixer sonnet medium | – |
| R9-m2 | 받기 도구로 옮기기 | 1,460 | 0 | fixer sonnet medium | – |
| R9-p1 | 글 짓기 · 방 · 첨부 11개 파일 | 2,048 | 358 | fixer sonnet medium | m1 |
| R9-p2 | 기록 · 미리 보기 · 견적 그림 · 상태 | 1,131 | 603 | fixer opus high | m1 |
| R9-p3 | `run_manual_push` 나누기 | 362 | 362 | fixer opus high(모자라면 올린다) | m1 |
| R9-i1 | 서명 · 토큰 · 봉투 · 명령 · 짧은 링크 | 1,029 | 427 | fixer opus high | m2 |
| R9-i2 | 웹훅 주소 · 접수 · 워커 처리 | 431 | 242 | fixer sonnet high | m2 |
| R9-s1 | 스위치 둘 달기 | – | – | fixer sonnet medium | p1~i2 |
| R9-c1 | 보내기 견주기 · 틀리게 만들어 보기 | – | – | reviewer opus high | s1 · f1 |
| R9-c2 | 받기 견주기 · 틀리게 만들어 보기 | – | – | reviewer opus high | s1 · f2 |
| R9-w1 | 워커 길 한 줄 | – | 1 | fixer sonnet low | c2, 받기 스위치를 다 켠 뒤 |
| R9-o1 | `channel_order` 옮기거나 닫기 | 1,455 | 53 | general-purpose opus high | 사장님 답 |
| R9-x1 | 지우는 창 | 5,001 | – | fixer sonnet medium | 운영에서 한 주 |

- R9-m1 은 2,500줄을 넘지만 도구 한 번이라 일꾼이 읽을 것은 미리 보기의 "눈으로 볼 것"뿐이다. 줄 수로 자르면 새 파일끼리 옛 자리에서 부르게 된다.
- R9-p1 과 R9-i1 은 맡은 새 파일이 열두 개씩이지만 실제로 손대는 파일은 여섯 · 아홉 개다. R9-i1 이 버거우면 웹훅 쪽(서명 · 봉투 · 받기)과 명령 쪽(명령 주소 · 열쇠 · 토큰 · 요약)으로 가른다.
- 옛 코드가 바뀌면 빨개지는 검사: 도구로 옮긴 함수는 `same_code.py` 가 본다. 사람이 나눈 함수 16개는 옛 함수 몸의 지문을 붙들어야 하는데 그런 도구가 아직 없다(`docs/plans/areas/channel-needs.tsv`). 요즘 이 구역 옛 파일을 고친 커밋이 보름에 10개라(7절) 이 검사가 없으면 새 코드가 조용히 뒤처진다.

## 7. 위험한 곳과 막는 방법

| 위험 | 막는 방법 |
|---|---|
| 견주다가 진짜 방으로 글이 나간다 | 0절의 다섯 자리. 작업마다 "장부가 비어 있다"를 끝났다는 기준에 넣었다 |
| 같다고 나왔는데 한 번도 안 보낸 빈 견주기 | 가짜 응답기가 받은 요청 수를 함께 본다. 틀리게 만든 것을 견주기가 잡는지 R9-c1 · c2 에서 본다 |
| 받기 스위치는 관리자만 단계가 없다. 켜는 순간 모든 웹훅이 새 코드로 간다 | 장면을 가장 촘촘히 둔다 · 같은 글은 30일 동안 걸러져 채널톡이 다시 보내도 두 번 처리되지 않는다(확인) · 켠 뒤 접수 표의 상태 글자 몫과 밀린 일 수를 옛 것과 견줘 본다 · 이상하면 스위치를 끈다(배포 없이). 스테이징에서 웹훅을 일부러 부르지 않으므로 운영에서 처음 진짜 요청을 받는다는 점은 남는 위험이다 |
| `run_manual_push` 를 나누다 차례가 바뀌어 같은 글이 두 번 나간다 | 자리 잡기는 DB 의 거래 잠금이라 옛 · 새가 같은 자리를 다툰다(확인). 응답기가 받은 요청의 차례를 견준다. 나가는 길(400 · 404 · 409 · 410 · 502 · 503 · 500 · 200, 열 갈래가 넘는다)마다 장면 |
| 요청은 새 코드, 워커는 옛 코드가 같은 표를 쓴다 | 상태 글자 열셋을 바꾸지 않는다. 엇갈려 처리하는 시험을 R9-i2 에 넣었다 |
| 채널톡이 아는 주소와 답의 모양이 바뀐다 | 주소는 옛 blueprint 에 그대로 달린다. 답의 글자를 장면으로 견준다 |
| 넓은 except 를 좁히다 옛 코드가 삼키던 실패가 500 으로 터진다 | 실패마다 어떤 답이 나가는지 장면으로 먼저 붙든다. 가짜 응답기가 실패도 답하게 한다 |
| 다른 창이 옛 코드를 고친다(보름에 커밋 10개, `channel_integration.py · channel_draft_push.py` 가 세 번씩) | 6절의 검사. 손보는 작업은 짧게 끝내고, 시작할 때 옛 파일의 마지막 커밋을 적어 둔다 |
| `foms/platform/new_areas.py · foms/services/jobs/tasks.py` 를 여러 구역이 고친다 | 한 줄씩만 넣고 부딪히면 총괄이 모은다 |

**되돌렸을 때 옛 코드도 읽을 수 있어야 하는 것** (새 코드가 꼴을 바꾸면 안 된다)
- 주문 문서의 보낸 이력 칸(종류마다의 이력 열쇠, 고친 기록은 20개까지) · `OrderEvent` 의 종류 글자 · 영수 기록의 정책 이름 · 바깥일 장부의 종류 글자.
- 접수 표의 상태 글자 열셋과 `receipt_state` · 웹훅 일감의 상태 둘.
- 봉투(버전 1 · 암호 방식 · 덧붙이는 글) · 토큰의 salt 넷 · 같은 글 거르는 30일 · Redis 의 토큰 열쇠 이름(통로가 쓴다).
- 답의 모양: 웹훅 `status · receipt_id`, 명령 주소 `result` 또는 `error`.

**켜는 차례와 되돌리는 법**
1. `channel_push`: 스테이징 관리자만(읽는 주소로 견주기) → 운영 관리자만 → 운영 모두. 되돌릴 때는 스위치를 끈다.
2. `channel_inbound`: 운영에서 조용한 시간에 모두 → 접수 표를 지켜본다. 되돌릴 때는 스위치를 끈다.
3. 워커 길(R9-w1): 2번이 한 주 탈 없으면 배포. 되돌릴 때는 그 커밋 하나를 되돌려 배포한다.
4. 지우는 창(R9-x1): 3번 뒤 한 주.

## 8. 옛 동작대로 옮기고 따로 보고할 것

- 보낸 기록 주소(`admin/delivery-status`)가 읽는 표에 줄을 만드는 코드가 `foms/` 에 없다(확인). 늘 빈 답이다. 한 번도 안 쓰임.
- `push-manual` 은 자주 쓰이는데, 실패로 끝나는 일도 자주 있다. 어느 갈래인지는 확인하지 못했다(다시 보내기 때 고친 까닭을 안 적은 400 일 수 있다, 짐작).
- 명령 주소 `PUT` 은 드물게 실패했다.
- `channel_integration.py` 72줄의 글자 묶음이 잘못된 escape 경고를 낸다. 동작은 같다.
- 접수 상태 `ignored_duplicate` 를 "글 없음"에도 쓴다.
- 통로 파일의 설명글과 서명 열쇠 이름에 회사 이름이 들어 있다. 여러 회사가 쓰려면 바꿔야 한다.
- 오류 화면의 모양 다섯 파일은 없어진 작은 창 화면의 나머지라 안 쓰는 규칙이 많을 것이다(짐작).

## 9. 정한 것 (까닭과 함께. 총괄이 뒤집을 수 있다)

1. 스위치 둘, 이름 `channel_push · channel_inbound` (2절).
2. 보내기 통로는 옮기지 않고 `foms.core.channeltalk` 문으로 감싼다. 통로 안쪽은 21번 (4절).
3. 주문 상세의 보내기 확인 창 561줄은 주문(20번)이, 판매 채널 표시와 오류 화면은 21번이 옮긴다 (1절).
4. 도구는 덩이마다 한 번에 돌리고, 손보는 작업을 새 파일로 가른다 (3절).
5. 웹훅의 서명 검사와 켜질 때 검사는 새 쪽에서도 한 번 더 한다 (2절).
6. 견주기에는 가짜 응답기를 쓴다. 막기만 하는 견주기는 인정하지 않는다 (0절).
7. `docs/plans/areas/channel-tasks.json` 의 `area` 칸에는 `channel_push` 를 적었다. 폴더가 둘이라 `switches` 에 둘 다 있다.

## 10. 사장님께 여쭐 것

**정해진 것(2026-12-25).** 직원방 글로 주문을 만드는 기능(`channel_order`)은 새 코드로 옮기지 않는다. 옛 코드와 운영 도구 아홉 개는 옛 코드를 지우는 날 함께 지운다. 직원방 알림과 상담은 그대로 옮긴다.

하나뿐이다. 전체 계획 9절 14번에 이미 남아 있는 물음이다.

- 직원방에 올린 글로 주문을 저절로 만드는 기능(`channel_order`, 1,455줄과 운영 도구 9개)을 새 코드로 옮길까요, 닫을까요?
  - 지금 이 기능을 돌리는 코드나 설정이 저장소에 없어 주문을 만들지 못한다(확인). 운영 환경값이 켜져 있는지는 확인하지 못했다.
  - 옮기면: 도구로 그대로 옮기고 53줄짜리 함수 하나만 나눈다. 닫으면: 1,455줄과 도구 9개가 사라지고, 접수된 글은 지금처럼 기록만 남는다.
  - 어느 쪽이든 나머지 작업은 기다리지 않고 한다.
