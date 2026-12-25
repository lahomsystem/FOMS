# 셋째 구역 '관리자 · 기록'을 새로 쓰는 계획

바탕 문서: `docs/plans/2026-12-22-clean-code-plan.md`(큰 계획) · `docs/guides/AREA_MOVE_GUIDE.md`(구역을 옮기는 지침서. 아래에서는 '지침서') · `docs/specs/2026-12-23-multi-company_SPEC.md`(여러 회사) · `docs/plans/2026-12-24-p1-settlement-completion-plan.md`(시범). 기능 목록은 `docs/plans/areas/admin-records.md` 에 있다.
'확인'은 코드를 읽거나 명령을 돌려 본 것이고 '짐작'은 그렇지 않은 것이다.

## 0. 한눈에

1. 큰 계획은 이 구역을 "작고 따로 떨어져 있다"고 봤는데 절반만 맞다. 화면은 작고 따로 떨어져 있다. 그러나 기록을 남기는 도구는 다른 구역 열일곱 곳이 182군데에서 빌려 쓰고, 워커와 밤 작업도 부른다(확인). 이 길은 스위치로 가를 수 없다.
2. 그래서 이번에는 **화면과 주소만** 새로 짓는다. 기록을 남기는 도구(2,096줄)와 운영 명령 승인 도구(1,079줄)는 옮기지 않고 공용 틀(21번) 차례로 넘긴다.
3. 구역 파일은 56개 10,778줄이다(`areas.py --list` 로 셈). 경계를 다시 정하면 새로 짓는 것은 옛 코드 6,400줄쯤이다.
4. 스위치는 셋으로 나눈다: `records`(기록 보기) · `operations`(운영 점검) · `company_admin`(회사 관리). 앞의 둘은 저장이 거의 없고, 셋째는 계정과 권한을 저장한다.
5. 작업은 모두 19개다: 경계 1 · 준비물과 시험 2 · 바탕 1 · 새 코드 7 · 비교 4 · 켜기 3 · 정리 1 (6절).
6. 운영은 기록 보기 → 운영 점검 → 회사 관리 차례로 켠다. 스위치 화면(`/admin/area-switches`)은 어느 스위치 뒤에도 두지 않는다.

## 1. 구역 경계

### 넣는 것 (주소 24개: 지금 구역의 15개 + 들여오는 9개)

| 덩이 | 주소 | 누구 것 |
|---|---|---|
| 기록 보기 `records` | `GET /security_logs` · `GET /admin/file-access-logs` · `GET /change-logs` · `GET /admin/change-reasons` | 회사마다 |
| 운영 점검 `operations` | `GET /admin/backup-status` · `POST /api/ops/backup-heartbeat` · `GET/POST /admin/ops/approvals/<번호>` · `POST /api/foms/rum` · `GET /api/foms/rum/report` · `GET /api/foms/ops/drift-audit` · `GET /api/foms/ops/worker-heartbeats` | 프로그램 전체 |
| 회사 관리 `company_admin` | `GET /admin` · `POST /admin/update_menu` · `GET /admin/sent-unregistered-drafts` · `POST …/<번호>/discard` · `GET /admin/team-menus` · `POST /admin/team-menus/save` · 사용자 관리 일곱(`/admin/users` · `add` · `edit/<번호>` · `delete/<번호>` · `approve/<번호>` · `reject/<번호>` · `/admin/password-reset/<번호>/handle`) | 회사마다 |

사용자 관리 일곱과 팀 메뉴 둘은 지금 공용 틀 구역(`foms/web/auth/`)에 있는데 들여온다. 템플릿(`user_list.html`)과 화면 파일은 이미 이 구역에 있고 서버 코드만 저쪽에 있어서, 그대로 두면 한 화면을 두 구역이 나눠 갖게 된다. 로그인 · 로그아웃 · 가입 · 비밀번호 재설정 요청 · 내 정보 · 대리 로그인과 `login_required` · `role_required` 는 공용 틀에 그대로 둔다.

### 빼는 것

| 무엇 | 줄 | 어디로 | 까닭 |
|---|---|---|---|
| 프리랜서 설정(주소 넷, 파일 다섯) | 556 | 수당 · 시공비(6번) | 하는 일이 통째로 영업 수수료 설정이다 |
| `/admin/notifications` · `/admin/api/users` | 40 | 알림(8번) | 알림 받을 사람을 고르는 화면과 그 목록이다. 템플릿도 알림 것이다 |
| 관리자 강제 진행(`admin_override.py` · `stage_override_admin.py` · `foms-admin-override.js`) | 816 | 주문(20번) | 주문 단계 규칙이다. 다른 구역 화면 열 개가 이 JS 를 싣는다 |
| `erp_flat_audit.py` | 342 | 주문(20번) | 주문 칸 점검이다. 운영 점검 주소가 읽기만 한다 |
| `audit_wdc_link_cleanup.py` | 738 | 지울 것 목록 | 시험만 부른다(확인). `2026-12-22-clean-code-legacy.md` 4절이 이미 지울 후보로 적었다 |
| 기록을 남기는 도구 일곱(`audit_writer` · `security_log_writer` · `order_action_audit` · `audit_order_context` · `audit_message_display` · `error_logging` · `user_activity`) | 2,096 | 공용 틀(21번) | 4-1 에 적었다 |
| 운영 명령 승인 도구(`ops_approval*` 셋 · `ops_control_root`) | 1,079 | 공용 틀(21번) | `tools/ops` 의 명령들과 `services/security` 가 쓰는 도구다. 화면은 이 가운데 함수 하나만 부른다 |
| `rum-baseline.js` | 187 | 공용 틀(21번) | 공용 틀이 모든 화면에 싣는다. 스위치로 가를 수 없다 |
| 스위치 화면(`area_switches.py` · `.html`) · 옛 틀(`admin/layout.html`) · blueprint 모음 둘 | 126 | 어느 구역에도 넣지 않는다 | 스위치 화면까지 탈이 나면 스위치로 되돌리지 못한다(7절). 옛 틀은 다른 구역 템플릿 열세 개와 스위치 화면이 기댄다(확인) |

### 한 파일에 섞인 곳

경계를 정하는 도구(`areas.py`)와 기능 목록을 뽑는 도구(`feature_list.py`)는 파일을 통째로 한 구역에 넣는다. 그래서 아래 세 파일은 도구가 나누지 못하고, 첫 파일에 있는 사용자 관리 주소 일곱은 기능 목록에도 나오지 않는다(확인). 이 셋은 함수로 나누고, 이 구역 것은 이 표로 센다.

| 파일 | 이 구역 것 | 옛 자리에 그대로 두는 것 |
|---|---|---|
| `foms/web/auth/routes.py` | `user_list` · `add_user` · `edit_user` · `delete_user` · `approve_user` · `reject_user` · `handle_reset_request`. 이 파일에서 이 일곱만 쓰는 도우미 열다섯(`_user_audit_snapshot` 부터 `_user_change_detail` 까지 넷, `_production_lead_from_form` 부터 `_notification_off_from_form` 까지 열하나) | 로그인 · 로그아웃 · 가입 · 비밀번호 재설정 요청 · 내 정보 · 대리 로그인 둘 · `login_required` · `role_required` · `log_access` · 양쪽이 함께 쓰는 도우미(공용 틀) |
| `foms/web/admin/routes.py` | `admin` · `update_menu` | `admin_notifications` · `admin_api_users`(알림) |
| `foms/services/menu_config.py` | `invalidate_menu_config_cache` | `load_menu_config` · `_default_menu_config`(공용 틀. 모든 화면의 메뉴가 읽는다) |

### 보안에 걸린 것 — 새 코드가 지켜야 할 것

- **운영 명령 승인 화면**: 승인하는 사람은 로그인한 사람으로만 정한다(보낸 값으로 정하지 못한다) · 지금 비밀번호를 다시 묻고, 틀리면 기록을 남기고 거절한다 · 화면에는 가린 값만 보인다 · 번호 모양이 아니면 없는 것으로 답한다 · 승인은 한 번만 쓰이고 이미 쓴 것은 409 로 거절한다 · 실패를 뭉뚱그려 삼키지 않는다.
- **감사 기록**: 화면은 읽기만 하고 고치거나 지우는 길을 만들지 않는다 · 보안 로그와 파일 열람 기록은 관리자만, 변경 기록은 자기 것만 본다 · 기록에는 고객 이름까지만 담고 연락처 · 주소는 담지 않는다 · 대리 로그인 표시를 잃지 않는다 · 기록이 실패해도 하던 일은 끝나고, 하던 일이 실패하면 기록도 남지 않는다(지금 차례 그대로: 기록 → 저장 → 커밋).
- **사용자 지우기**: 줄을 지우지 않고 꺼 둔다(기록의 '누가'를 지킨다) · 자기 자신과 마지막 관리자는 지우지 못한다 · 아이디는 알아볼 수 없게 바꾼다 · 걸린 자료를 떼지 못하면 거절한다 · 줄을 정말 지우는 것은 가입 거절(승인 대기)뿐이다 · 협력사 계정은 협력사 화면에서만 고친다.
- **비밀번호**: 강한 비밀번호 규칙 · 옛 방식 계정을 다시 켤 때는 새 비밀번호를 함께 받는다 · 관리자가 바꾸면 기록을 남긴다.
- **백업 심박 · 측정 받기**: 서명을 확인하고, 비밀 값이 없으면 모두 거절하며, 거절한 까닭을 나눠 알려 주지 않는다. 로그인 없이 받는 측정 값은 정해진 것만 걸러 받는다.

## 2. 한 덩이냐 여럿이냐 — 셋으로 나눈다

- 이 구역의 화면은 거의 관리자 전용이다(전 직원이 보는 것은 `/change-logs` 하나). 그래서 스위치를 '관리자만'으로 켜도 쓰는 사람은 거의 모두 새 화면을 본다. 조금씩 켜려면 덩이를 나눠 따로 켜는 수밖에 없다.
- 그렇다고 '관리자만'이 '모두'와 같은 것은 아니다. 이 단계에서는 관리자로 로그인한 요청만 새 코드로 간다(`foms/platform/area_switch.py` 의 `_choose` — 확인). 로그인 없이 오는 백업 심박, 관리자가 아닌 사람의 브라우저가 보내는 측정값, 관리자가 아닌 사람을 돌려보내는 일은 옛 코드가 답한다. 그래서 운영 점검은 스테이징에서 '모두'로 켜고 본다.
- 저장이 없는 기록 보기를 먼저 켜서 길을 닦고, 계정 · 권한을 저장하는 회사 관리를 마지막에 켠다.
- 여러 회사가 쓸 때 기록 보기와 회사 관리는 회사마다 열고, 운영 점검은 바깥 회사에 아예 열지 않는다. 폴더가 이 선으로 갈려 있어야 한다.
- 이름은 `templates/admin/` 과 겹치지 않게 지었다(`records` · `operations` · `company_admin` 폴더는 지금 없다 — 확인). 스위치 화면에 보이는 이름은 '기록 보기' · '운영 점검' · '회사 관리'다.
- 버린 길: ① 한 덩이 — 계정 화면이 탈 나면 기록 화면까지 함께 되돌려야 한다. ② 관리자 화면 / 기록 · 점검 둘 — 회사마다 것과 프로그램 전체 것이 한 폴더에 섞인다.

## 3. 옛 파일 → 새 파일 (줄 수는 어림)

'그대로'는 줄을 옮기고 이름만 바로잡는 것, '새로'는 긴 함수나 템플릿 속 스크립트를 풀어 다시 쓰는 것이다. 새 자리는 `foms/areas/<구역>/` · `templates/<구역>/` · `frontend/<구역>/` 아래다.

### 3-1. 기록 보기 `records` — 회사마다 것 (옛 1,643 → 새 1,500쯤)

| 옛 파일(줄) | 새 파일(어림) | |
|---|---|---|
| `foms/web/admin/audit.py` 의 보안 로그 · 파일 열람(400쯤) | `routes/security.py` 70 · `routes/file_access.py` 60 · `service/security_log.py` 180 · `service/file_access.py` 110 · `queries/logs.py` 170 · `schemas.py` 80 | 새로(63줄 함수) |
| 같은 파일의 변경 기록 · 변경 사유(170쯤) | `routes/changes.py` 50 · `service/changes.py` 90 · `queries/changes.py` 60 | 그대로 |
| `security_logs.html` 224 · `file_access_logs.html` 172 | `security.html` 200 · `file_access.html` 150 | 새로(템플릿 속 script · style 을 뺀다) |
| `change_logs.html` 385 · `change_reasons.html` 33 | `changes.html` 120 · `reasons.html` 30 · `frontend/records/changes/` TS 셋 280 | 새로(템플릿 속 스크립트가 대부분이다) |
| `audit-tables.css` 111 · `audit-table-columns.js` 146 | `frontend/records/css/tables.css` 130 · `css/changes.css` 90 · `table-columns.ts` 150 · `filters.ts` 80 · `main.ts` 30 | 옛 CSS 는 알림 화면도 실으므로 지우지 않는다 |

### 3-2. 운영 점검 `operations` — 프로그램 전체 것 (옛 1,607 → 새 1,500쯤)

| 옛 파일(줄) | 새 파일(어림) | |
|---|---|---|
| `web/admin/backup_status.py` 78 · `services/backup_status.py` 164 · `backup_status.html` 47 | `routes/backup.py` 60 · `service/backup.py` 150 · `backup.html` 47 | 그대로 |
| `web/admin/ops_approvals.py` 110 · `ops_approval_review.html` 40 | `routes/approvals.py` 70 · `service/approvals.py` 50 · `approval.html` 40 | 그대로(`style=` 하나를 CSS 로) |
| `foms_rum.py` 304 · `foms_rum_stuck.py` 55 · `rum_aggregate.py` 441 | `routes/rum.py` 60 · `service/rum_payload.py` 200 · `service/rum_store.py` 200 · `service/rum_report.py` 220 | 새로(71 · 81줄 함수) |
| `ops_drift.py` 168 · `ops_worker_heartbeat.py` 200 | `routes/checks.py` 70 · `service/drift.py` 110 · `service/worker_heartbeats.py` 160 · `queries/heartbeats.py` 40 | 새로(80줄 함수) |

### 3-3. 회사 관리 `company_admin` — 회사마다 것 (옛 3,124 → 새 2,900쯤)

| 옛 파일(줄) | 새 파일(어림) | |
|---|---|---|
| `web/admin/routes.py` 의 홈 · 메뉴 저장 44 · `menu_config.py` 67 · `admin.html` 186 | `routes/home.py` 50 · `service/menu.py` 50 · `home.html` 130 · `frontend/company_admin/home.ts` 90 | 새로. 메뉴 저장은 10절 1번의 답에 따른다 |
| `sent_unregistered_drafts.py` 126 · `.html` 81 | `routes/drafts.py` 60 · `service/drafts.py` 70 · `queries/drafts.py` 40 · `drafts.html` 80 · `drafts.ts` 30 | 그대로 |
| `auth/team_menus.py` 254 · `team_menus.html` 65 · `team-menus.js` 86 · `.css` 39 | `routes/team_menus.py` 80 · `service/team_menus.py` 170 · `team_menus.html` 65 · `team-menus.ts` 90 · `css/team-menus.css` 40 | 새로(82줄 함수) |
| `auth/routes.py` 의 사용자 관리(710쯤) | `routes/users.py` 200 · `routes/user_edit.py` 90 · `service/user_form.py` 200 · `service/user_save.py` 220 · `service/user_requests.py` 120 · `queries/users.py` 80 | 새로(179 · 74 · 71 · 63 · 58줄 함수) |
| `user_deletion.py` 358 · `auth/menu_choice_form.py` 144 | `service/user_removal.py` 330 · `service/menu_choice_form.py` 140 | 그대로 |
| `user_list.html` 268 · `add_user.html` 141 · `edit_user.html` 262 | `users.html` 250 · `user_add.html` 130 · `user_edit.html` 240 | 새로(템플릿 속 style · script · `onclick` 을 뺀다) |
| `user-menu-choice.js` 149 · `.css` 24 · `user-list-mobile.css` 120 | `users/menu-choice.ts` 150 · `users/confirm.ts` 30 · `css/users.css` 150 | 새로 |

## 4. 빌려 쓰는 이름 · 부르는 옛 코드 · `foms/core/`

### 4-1. 기록을 남기는 도구는 이번에 옮기지 않는다

- 다른 구역이 이 구역의 이름을 빌려 쓰는 곳은 278군데다(기능 목록. 파일 하나가 이름 하나를 쓰면 한 군데로 센다). 그 가운데 182군데, 파일로는 106개가 이 도구들을 쓴다(`order_audit_context` 46 · `log_handled_exception` 39 · `describe_order_action` 37 · `normalize_security_detail` 20 …). 워커(`run_domain_side_effect_outbox`)와 밤 작업 둘, 대기열 작업 다섯도 부른다(확인).
- import 로 바로 부르는 길이라 스위치가 없다. 옮기면 되돌릴 방법이 배포뿐이다.
- `audit_message_display.py` 는 12월 10일 뒤로 11번 바뀌었다(확인). 다른 창들이 기능을 넣을 때마다 이름표를 더하는 파일이라, 옮기는 동안 계속 부딪힌다.
- 감사 시험이 이 도구의 소스 글자를 직접 읽고(`tests/domains/test_audit_failure_scope.py` · `test_audit_coverage_inventory.py`), 이 구역의 소스 글자를 읽는 시험이 쉰 개쯤, 모듈을 이름으로 바꿔치기하는 시험이 마흔 개쯤 있다(어림. 화면 쪽 모듈까지 함께 센 수다).
- 새 화면은 기록 글을 만들 때 옛 함수를 그대로 부르고(`clean_area.py` 가 막지 않는다), 기록을 남길 때는 `foms/core/auth.py` 의 `log_access` 를 쓴다.

### 4-2. 다른 구역이 빌려 쓰는 것과 처리

| 이름 | 빌려 쓰는 곳 | 처리 |
|---|---|---|
| `user_deletion` 의 넷 | 첨부 보이기 · 상담 AI 지식 · 사용자 화면 | 새 본체는 `company_admin/service`. 옛 자리는 R3-f1 에서 한 줄로 바꾼다 |
| `rum_aggregate` 의 셋 | `tools/perf/rum_report.py` | 위와 같다. Redis 열쇠 이름은 글자까지 같아야 한다 |
| `menu_config.load_menu_config` | 모든 화면의 메뉴(`context_processors.py`) | 옛 자리 그대로. 읽는 쪽은 공용 틀 것이다 |
| `foms.web.auth` 의 `TEAMS` · `ROLES` | 팀 메뉴 · 사용자 화면 · 알림 · 모든 화면의 메뉴 | 두 표를 `foms/core/auth.py` 로 옮기고, 옛 자리는 거기서 불러온다. 지금 쓰는 곳은 고치지 않아도 된다. `TEAMS` 안에 날짜와 지난 일을 적은 주석은 옮기지 않는다(깨끗한 구역 검사가 잡는다) |
| blueprint(`admin_bp` · `team_menus_bp` · `auth_bp` …) | `blueprints.py` 와 다른 구역 관리자 화면 다섯 | 이름과 endpoint 를 그대로 둔다. 새 view 는 스위치가 옛 주소에 나란히 단다 |
| `audit-tables.css`(알림 화면) · `user-notif-choice.js` · `.css`(알림 것을 사용자 고치기 화면이 실음) | | 옛 파일을 그대로 싣는다. 알림 구역이 옮길 때 끊는다 |

### 4-3. 바탕에 더할 것 (R3-c0)

`foms/core` 는 `foms.web` 과 `foms.api` 를 부르지 못한다(`clean_area.py core` 가 막는다. 확인). 거기 있는 것이 필요하면 본체를 아래로 옮기고, 옛 자리가 아래에서 불러오게 한다.

| 파일 | 더하는 것 | 까닭 |
|---|---|---|
| `foms/core/auth.py` | `roles_required`(옛 `role_required` 와 같은 안내 글 · 돌려보내기 · '권한 없는 접근' 기록) · `is_platform_operator`(지금은 관리자와 같다) · `check_password` · `TEAMS` 와 `ROLES` 의 본체 | 구역 코드는 `foms.web` 을 부르지 못한다. 운영 점검 화면은 `is_platform_operator` 만 쓴다 — 여러 회사가 쓰게 되면 회사 관리자와 프로그램 운영자를 여기 한 곳에서 가른다 |
| `foms/core/settings.py` | 프로그램 전체 설정 쓰기 · 비밀 값 읽기 | 백업 심박이 `system_settings` 에 쓰고 환경변수의 비밀 값을 읽는다 |
| `foms/core/cache.py`(새로) | Redis 문과 이름 짓기(회사마다 · 프로그램 전체) | 측정 집계가 Redis 에 쓴다. 구역 코드는 열쇠 이름을 직접 짓지 못한다 |
| `foms/services/order_draft_attachments.py` | 초안 첨부 지우기 예약의 본체(지금은 `foms/api/erp_order_draft.py` 의 `_enqueue_draft_attachment_cleanup` 과 그 도우미) | 구역 코드도 `foms.api` 를 부르지 못한다. 초안은 주문 구역(20번) 것이라 `foms/core` 에는 두지 않는다. 옛 자리 둘과 새 화면이 여기서 불러온다 |

## 5. 준비물과 장면 (가장 먼저 만든다)

- 준비물 `tools/qa/fixtures/admin_records.py` 하나로 세 덩이를 모두 띄운다. 계정은 `people.LOGINS` 를 쓴다(관리자 · 팀장 · 직원 · 협력사 · 꺼진 계정). 이름은 모두 지어낸다.
- 있어야 하는 자료(갈래마다 한 건 이상. 빈 장면은 '같음'이 아니라 실패다):
  - 보안 로그: 행위 종류 여섯 넘게 · 거절 기록 두 종류 · 대리 로그인 표시 · 지워진 사용자가 남긴 줄 · 51줄 넘게(쪽 나누기) · 자정 앞뒤 한 줄씩 · 바뀐 칸과 값으로 거를 줄.
  - 파일 열람 기록: 행위 종류마다 · 옛 방식 기록 · 주문 번호와 파일 열쇠로 거를 줄. 변경 기록: 내 변경이 없는 계정 · 있는 계정 · 되돌릴 수 있는 것과 없는 것.
  - 사용자: 승인 대기 · 재설정 요청 대기 · 꺼진 계정 · 옛 비밀번호 방식 계정 · 관리자가 한 명일 때와 두 명일 때 · 협력사 · 프리랜서 · 2공장 생산 · AS 담당 기사 · 팀 기본과 메뉴가 다른 사람 · 지우려는데 걸린 자료가 있는 계정.
  - 팀 메뉴: 잠긴 메뉴 · 누군가의 메뉴가 하나도 남지 않는 저장(거절) · 두 사람이 함께 고친 충돌. 미등록 초안: 보낸 적 있는 것(첨부 있음 · 없음)과 보낸 적 없는 것.
  - 백업: 심박 없음 · 방금 · 늦음(심박은 설정 한 줄이라 준비물 하나에 셋을 함께 담지 못한다. 정산의 `FOMS_FIXTURE_CHANNEL_SYNC` 처럼 환경변수로 고르고, 표의 `ApiRun` 과 `ScreenRun` 에 `env` 를 달리 적어 셋을 한 번씩 돌린다). 승인: 대기 · 이미 승인 · 기한 지남 · 다 씀 · 번호 모양이 틀림. 점검: 어긋난 주문과 맞는 주문 · 살아 있는 워커와 멈춘 워커. 측정: 받는 값과 거르는 값.
- 주소 목록 `tools/qa/urls/` 여덟: `records_read` · `records_screens` · `operations_read` · `operations_write` · `operations_screens` · `company_admin_read` · `company_admin_write` · `company_admin_screens`(PC 와 휴대폰). 주소마다 계정 넷(`admin` · `cs_manager` · `sales` · `partner`)으로 거절 장면까지 적는다. 꺼진 계정은 로그인하지 못하니 사용자 목록에만 나온다.
  - 주소 목록에는 머리글을 적을 수 없다. 서명 없이 온 심박(거절)은 목록에 적고, 서명이 맞는 심박은 측정처럼 R3-b2 의 시험을 옛 코드와 새 코드로 한 번씩 돌려 본다.
  - 이 구역의 화면은 거의 모두 서버가 그려서 HTML 로 보낸다. 새 화면은 새 틀로 그려 HTML 이 늘 다르기 때문에, [비교]로는 내용이 같은지 알 수 없다. 거르기 · 쪽 넘기기 · 계정마다 달라지는 화면은 장면 목록(`*_screens`)에도 모두 적어, 보이는 글과 모양을 [화면]이 견주게 한다.
- 견주기 도구가 읽는 표 `tools/qa/profiles/<구역>.py` 와 시험 목록 `tools/qa/test_lists/<구역>.txt` 는 `records` · `operations` · `company_admin` 셋씩 만든다(쓰는 법은 `tools/qa/area_profiles.py` 맨 위). 하나로 묶을 수는 없다. 도구가 표의 파일 이름을 그대로 스위치 이름과 `foms/areas/` 의 폴더 이름으로 쓴다(확인). 준비물 칸에는 셋 다 `admin_records` 를 적는다.
  - 덩이마다 화면이 여럿이다. 표의 `page` 에는 첫 화면을 적고, 나머지 화면은 장면과 누를 것(`shots` · `presses` · `stage_steps`)에서 `go("<주소>")` 로 열어 함께 본다. `root` 에는 화면의 뿌리를 쉼표로 이어 모두 적는다. 차례로 누르며 보낸 요청까지 견줄 것은 눌러 보는 묶음(`tools/qa/behave/`)에 적는다.
  - 도구는 첫 화면에 `dist/<구역>.js` 가 실렸는지 보고 스위치가 바뀐 것을 안다(`tools/qa/fixture_browser.py` 의 `AreaSwitch`). 그래서 첫 화면이 싣는 엔트리는 구역 이름대로 `records` · `company-admin` 으로 짓는다(`vite.config.mjs`. `_` 는 `-` 로 쓴다). 운영 점검은 화면 스크립트가 없으니, 표의 `new_mark` 에 새 화면의 HTML 에만 있는 글(`dist/operations.css` 처럼)을 적는다.
- 메뉴 저장(`POST /admin/update_menu`)은 DB 가 아니라 저장소에 든 파일 `data/admin/menu_config.json` 을 고쳐 쓴다(확인). 견주기 도구는 넘겨준 폴더 안에서 서버를 띄우므로, 이 장면을 돌리면 그 폴더의 파일이 바뀐다. 돌린 뒤에는 `git checkout -- data/admin/menu_config.json` 으로 되돌리고, 이 파일은 보고와 커밋에 넣지 않는다.
- 답이 HTML 인 주소는 `compare_area.py` 와 `stage_same.py` 가 '화면 HTML' 로 따로 센다(확인). 새 틀로 그려 늘 다르기 때문이다. 내려받는 CSV 와 `/admin/api/…` 의 답은 '내용'으로 세니, 거기서 나온 다름은 까닭을 끝까지 찾는다. HTML 이 달라도 새 코드가 SQL 을 더 부르면 '다름 SQL' 이 따로 한 줄 나온다.
- 지금 있는 시험(주소 글자로 센 것 — 확인): 보안 로그 35 · 사용자 23 · 측정 5 · 파일 열람 4 · 어긋남 점검 4. 백업 상태 · 승인 화면 · 메뉴 저장 · 변경 기록은 0 이라 R3-b2 에서 먼저 만든다.

## 6. 작업 목록 (모두 19개)

끝났다는 기준의 줄임말: [앱] `python -c "import app; print(\"APP_OK\")"` · [깨끗] `python -X utf8 tools/qa/clean_area.py <구역>` 종료 0 · [시험] `FOMS_NEW_AREAS=<구역> python -m pytest <파일> -q` · [틀림] 코드를 일부러 틀리게 고쳐 시험이 빨개지는 것을 본 뒤 되돌림(권한 · 저장 · 날짜 · 개인정보 가리기 차례로, 본 것을 보고에 적는다) · [빌드] `npm run build` 와 `npm test` · [비교] `before_after.py` 에서 다른 것 0 · [화면] `same_styles.py` 에서 다른 것 0.
새 코드를 옛 코드와 견주는 방법은 지침서 3절 6번의 여섯 가지가 정본이다. [비교]와 [화면]은 그 첫째에 들어 있고 `compare_area.py` 가 함께 돌린다. 옛 코드끼리 견줄 때(R3-b1)는 두 도구를 바로 돌린다. `compare_area.py` 는 늘 한쪽에 새 코드를 켠다. 이 도구에는 `git clone --shared` 로 뜬 사본을 준다. 작업 폴더를 그대로 주면 거절한다.
새 코드와 견주면 화면이 같아도 '다름'으로 나오는 것이 둘 있다(`compare_area.py` 맨 위). 화면 주소의 HTML(새 틀로 그려서 늘 다르다)과 CSS 규칙 목록(요소마다 잰 모양은 모두 같을 때)이다. [비교]와 [화면]의 0 은 이 둘을 빼고 센 것이다.
새 코드 작업은 모두 [앱] · [깨끗] · [틀림] 을 함께 채운다. 화면 코드는 크롬 80 · 사파리 14 에 있는 기능만 쓰고, `startScreen` 으로 시작하며, 다른 구역의 화면 코드를 부르지 않는다. 옛 결함은 고치지 않고 8절에 더한다.

| 번호 | 할 일 | 만드는 · 고치는 파일 | 끝났다는 기준 | 앞선 작업 | 누구 |
|---|---|---|---|---|---|
| R3-a1 | 경계를 도구에 옮긴다. 1절대로 넣고 빼고, 기능 목록을 다시 뽑고, '주소'와 '뒤에서 도는 일' 절의 '새 위치' 칸을 채운다(옮길 자리는 3절과 4-2 의 표에 있다. 나머지 칸은 R3-d3 다음에 도구가 채운다). 새 폴더 셋(`foms/areas/` · `frontend/` · `templates/` 아래의 `records` · `operations` · `company_admin`)을 이 구역으로 세는 줄을 `AREAS` 맨 앞에 더한다(꼴: `^(?:foms/areas|frontend|templates)/(?:records|operations|company_admin)/`). 지금은 `operations/service/drift.py` 나 `records/routes/changes.py` 가 공용 틀로 세어진다. 한 파일에 섞인 곳은 1절의 표로 나눈다 | `tools/qa/areas.py` · 기능 목록 · 이 계획 1절 | `areas.py --list` 에 1절에서 넣기로 한 파일이 모두 있고 빼기로 한 파일은 없다 · 한 파일에 섞인 곳마다 어느 함수가 이 구역 것인지 1절 표에 적혀 있고 지금 코드와 맞다 · 두 절의 '새 위치'에 빈칸이 없다 · `area_of` 에 3절 표의 새 파일 이름을 넣으면 모두 이 구역이 나온다 | — | fixer(Sonnet) medium |
| R3-b1 | 준비물 · 주소 목록 여덟 · 견주기 표 셋 · 눌러 보는 묶음을 만든다(5절). 옛 코드끼리 견줘 다른 것이 0 이고 빈 장면이 없는지 본다 | `tools/qa/fixtures/admin_records.py` · `tools/qa/urls/` 여덟 · `tools/qa/profiles/` 셋 · `tools/qa/behave/` | 옛 대 옛 [비교] · [화면] 0, `screen_features.py` 0, 5절 갈래마다 장면이 있다 | a1 | fixer(Opus) high |
| R3-b2 | 시험 표 셋과 시험 목록 셋을 만들고 지금 있는 시험을 표로 돌린다. 시험이 없는 넷(백업 상태 · 승인 · 메뉴 저장 · 변경 기록)과 1절 '지켜야 할 것'을 옛 코드에 대고 시험으로 고정한다. 측정은 가짜 Redis 를 끼워 받기부터 보고까지 보는 시험을 더한다(7절 작은 시험 3). 서명이 맞는 백업 심박이 설정 줄에 남기는 값도 시험으로 본다(5절). 메뉴 저장 시험은 `monkeypatch.chdir(tmp_path)` 로 임시 폴더에서 돌린다. 저장소의 파일을 고쳐 쓰기 때문이다(5절) | `tests/support/{records,operations,company_admin}_paths.py` · `tools/qa/test_lists/` 셋 · 새 시험(자리는 시범을 따른다) | 옛 코드로 모두 초록, 지켜야 할 것마다 시험 이름이 있다 | a1 | fixer(Opus) high |
| R3-c0 | 바탕. 4-3 을 만들고 세 구역의 빈 틀을 놓는다: 폴더 · 3절 표대로 나눈 `routes/` 파일과 그것을 모으는 `routes/__init__.py` · `new_areas.py` 세 줄 · `vite.config.mjs` 엔트리와 그 엔트리가 가리키는 빈 `main.ts` · `main.css`. 빈 표는 `NEW_VIEWS = MappingProxyType({})` 로 적는다(`{}` 는 `clean_area.py` 가 '모듈 전역에 자료를 담는다'로 막는다. 확인). 스위치 화면의 endpoint 가 어느 `NEW_VIEWS` 에도 없다는 시험을 단다. 감사 범위 도구가 새 구역의 저장 주소까지 셈에 넣게 고친다(7절 작은 시험 1). 뒤에 옮기는 구역도 이것으로 지킨다 | `foms/core/{auth,settings,cache}.py` · `foms/web/auth/routes.py` · `foms/services/order_draft_attachments.py` · `foms/api/erp_order_draft.py` · `foms/web/admin/sent_unregistered_drafts.py` · 세 구역의 빈 틀 · `foms/platform/new_areas.py` · `vite.config.mjs` · `tools/harness/audit_coverage_scan.py` · `tests/domains/test_audit_coverage_inventory.py` | [앱] · [깨끗] core 와 새 구역 셋 · [빌드] · [틀림] · 스위치 셋이 스위치 화면에 보인다 · 새 코드에서 기록을 일부러 빼면 감사 범위 시험이 빨개진다(`roles_required` 를 단 주소도) | a1 | fixer(Opus) high |
| R3-c1 | 보안 로그와 파일 열람 기록 화면(서버 · 템플릿 · CSS · TS) | 3-1 의 첫째 · 셋째 · 다섯째 줄(`css/changes.css` 는 R3-c2 몫) | [시험] · [빌드] · 새 대 옛 [비교] · [화면] 0(자정 앞뒤 두 시각) | b1 · b2 · c0 | fixer(Opus) high |
| R3-c2 | 변경 기록과 변경 사유 화면 | 3-1 의 둘째 · 넷째 줄 · `css/changes.css` | 위와 같다. 되돌리기 단추가 옛 주소를 그대로 부른다 | b1 · b2 · c0 | fixer(Sonnet) high |
| R3-c3 | 백업 상태 화면 · 백업 심박 주소 · 승인 화면 | 3-2 의 첫째 · 둘째 줄 | [시험] · [비교] · [화면] 0. 서명 · 비밀번호 다시 묻기 · 한 번만 쓰기를 [틀림] 으로 본다 | b1 · b2 · c0 | fixer(Opus) high |
| R3-c4 | 측정 받기 · 측정 보고 · 어긋남 점검 · 워커 심박(화면 없음) | 3-2 의 셋째 · 넷째 줄 · `docs/harness/foms_audit_coverage_allowlist.json`(측정 받기는 기록하지 않는다는 줄) | [시험] · [비교] 0. 어긋남 점검과 워커 심박의 응답이 글자 그대로 같다. 측정 둘은 [비교]로 볼 수 없으니 R3-b2 의 시험을 옛 코드와 새 코드로 한 번씩 돌려(`area_tests.py operations`) 열쇠 이름 · 쌓인 값 · 보고의 답이 같은지 본다 | b1 · b2 · c0 | fixer(Opus) high |
| R3-c5 | 관리자 홈 · 메뉴 저장 · 미등록 초안 · 팀 메뉴 | 3-3 의 첫째 ~ 셋째 줄 | [시험] · [빌드] · [비교] · [화면] 0. '메뉴 관리' 탭을 빼기로 하셨으면 관리자 홈 장면만 따로 `ScreenRun` 하나로 두고 `without=("#adminTabs", "#adminTabContent")` 를 적어 나머지가 0 인지 본다. 이때 `company_admin` 표의 `page` 는 `/admin/users` 로 적고(사용자 목록이 `dist/company-admin.js` 를 싣는다), 관리자 홈은 `shots` · `presses` · `stage_steps` · `root` 에서 빼서 그 `ScreenRun` 하나로만 본다. `POST /admin/update_menu` 는 새 표에 넣지 않는다. 스위치를 켜도 옛 코드가 답하고, R3-f1 에서 옛 코드와 함께 없앤다 | b1 · b2 · c0 · 10절 1번의 답 | fixer(Sonnet) high |
| R3-c6 | 사용자 목록 · 추가 · 승인 · 거절 · 재설정 처리 · 지우기 | 3-3 의 `routes/users.py` · `service/user_form.py` · `user_requests.py` · `user_removal.py` · `queries/users.py` · `users.html` · `user_add.html` · `css/users.css` | [시험] · [빌드] · [비교] · [화면] 0(PC · 휴대폰). 마지막 관리자 · 자기 자신 · 걸린 자료를 [틀림] 으로 본다 | b1 · b2 · c0 | fixer(Opus) high |
| R3-c7 | 사용자 고치기 | `routes/user_edit.py` · `service/user_save.py` · `menu_choice_form.py` · `user_edit.html` · `users/menu-choice.ts` | 위와 같다. `--must-run` 으로 돌지 않은 갈래가 없다 | c6 | fixer(Opus) high(모자라면 올린다) |
| R3-d1 | 기록 보기 비교: 지침서 3절 6번의 여섯 가지(빠진 기능은 R3-d3 다음에 한 번에) · 계정 넷의 거절 장면 | 고치지 않는다(보고만) | 다른 것 0, 보고에 본 장면 수를 적는다 | c1 · c2 | reviewer(Opus) high |
| R3-d2 | 운영 점검 비교: 위와 같고 바깥에서 읽는 보고 주소 셋을 더 본다. 스테이징에서는 '모두'로 켜고 본다(2절) | 〃 | 〃 | c3 · c4 | reviewer(Opus) high |
| R3-d3 | 회사 관리 비교: 위와 같고 저장 뒤 DB 모든 줄 · 남은 기록 · 휴대폰 크기를 더 본다 | 〃 | 〃. Fable 검토를 한 번 더 붙인다(계정 · 권한) | c5 · c6 · c7 | reviewer(Opus) high → planner(Fable) high |
| R3-d4 | 기능 목록의 빈칸을 모두 채운다. 덩이마다 `feature_seen.py` 로 모은 뒤 `feature_match.py records operations company_admin --list admin-records --seen <폴더> --write` 를 한 번에 돌린다(목록이 하나라 셋을 함께 적어야 빈칸이 0 이 된다. 도구는 폴더 둘까지만 돌려 봤다). 못 채운 줄은 옛 코드와 새 코드를 읽어 손으로 적고, 없는 기능이면 새 코드에 넣는다 | `docs/plans/areas/admin-records.md` | 같은 명령을 `--write` 없이 돌려 종료 0. 새 코드에 없는 기능은 '메뉴 관리' 탭처럼 빼기로 하신 것뿐이다 | d1 ~ d3 | fixer(Opus) high |
| R3-e1 | 기록 보기를 켠다(9절 차례) | 스위치 값만 | 운영 '모두'로 이틀 탈 없음 | d1 · d4 | 총괄 |
| R3-e2 | 운영 점검을 켠다. 켜기 전에 백업 상태 화면의 마지막 심박 시각과 측정 보고의 수를 적어 두고, '모두'로 켠 다음 날 아침에 심박이 새로 왔는지 · 수가 늘었는지 본다 | 스위치 값만 | 〃 | d2 · e1 | 총괄 |
| R3-e3 | 회사 관리를 켠다. 켜기 전에 스테이징에서 '모두'로 켠 채 스위치 화면에서 되돌려 본다 | 스위치 값만 | 운영 '모두'로 나흘 탈 없음 | d3 · e2 | 총괄 |
| R3-f1 | 옛 코드를 지우고, 다른 구역이 부르는 옛 자리는 새 service 를 가리키는 한 줄로 바꾸고, 시험 표의 옛 자리를 걷는다 | 3절의 옛 파일 · `tests/support/*_paths.py` | `PARTIAL` 값 없이 [시험] 초록 · `open_tabs.py` 0. 스위치 화면이 기대는 것(옛 틀 · `area_switch.py`)은 남아 있다 | e1 ~ e3 | fixer(Sonnet) medium + reviewer(Opus) high |

### 차례

1. R3-a1
2. R3-b1 ∥ R3-b2 ∥ R3-c0. 고치는 파일은 겹치지 않지만 서로 기댄다. 도구 시험(`tests/harness/test_area_tools.py`)이 표마다 새 구역 폴더(c0)와 시험 목록(b2)이 있는지 보기 때문이다. c0 → b2 → b1 차례로 합치고, 셋을 다 합친 뒤 한 번에 올린다. `area_tests.py` 도 셋이 합쳐진 뒤에야 돈다
3. R3-c1 ∥ R3-c2 ∥ R3-c3 ∥ R3-c4 ∥ R3-c5 ∥ R3-c6 → R3-c7 (여섯을 함께 돌려도 된다. c7 만 c6 뒤)
   - 같은 덩이의 작업이 함께 손대는 파일은 셋이다: `main.ts` · `main.css` · `tests/support/<구역>_paths.py`. 일꾼은 자기 사본에서 자기 줄만 넣어 돌려 보고 그 줄을 보고에 적는다. 총괄이 합칠 때 모아 넣는다. `routes/__init__.py` 는 c0 이 다 만들어 두므로 손대지 않는다
4. R3-d1 ∥ R3-d2 ∥ R3-d3 → R3-d4. 여기까지가 만들기 창의 일이다
5. R3-e1 → R3-e2 → R3-e3 (켜기 창)
6. R3-f1 (덩이마다 자리 잡은 뒤 한 번에. 지우기 창)

## 7. 위험한 곳과 막는 방법

| 위험 | 막는 방법 |
|---|---|
| 기록을 남기는 길은 스위치로 가를 수 없다 | 이번에 옮기지 않는다(4-1). 새 화면이 기록을 빠뜨리지 않는지는 R3-b2 의 시험, [비교](DB 모든 줄), R3-c0 에서 고친 감사 범위 시험이 잡는다 |
| '관리자만'으로 켜도 화면을 쓰는 사람은 거의 모두 새 코드를 쓴다. 그러면서 심박 · 측정 · 거절은 옛 코드가 답한다(2절) | 덩이 셋을 따로 켠다. 거절 장면은 비교 서버에서 계정 넷으로 견주고, 운영 점검은 스테이징에서 '모두'로 켜고 본다. 운영은 일이 적은 시간에 켜고 바로 훑는다 |
| 새 사용자 화면이 탈 나 관리자가 계정을 고치지 못한다 | 스위치 화면은 어느 스위치 뒤에도 없고 옛 틀에 기댄다(R3-c0 의 시험). 주소를 바로 쳐서 들어가 되돌린다. R3-e3 앞에서 실제로 해 본다 |
| 관리자가 0명이 되거나 권한이 잘못 저장된다 | 마지막 관리자 지키기 · 역할과 팀 검사를 [틀림] 으로 본다. 관리자가 한 명일 때와 두 명일 때를 준비물에 둔다 |
| 179줄 함수(사용자 고치기)에서 갈래를 빠뜨린다 | 갈래마다 자료 한 건, `--must-run` 으로 돌지 않은 줄 확인, 그 작업만 따로 뗐다(R3-c7) |
| 고객 이름 · 전화 · 주소가 보이는 화면(보안 로그 · 파일 열람 · 미등록 초안) | 기록 글은 옛 함수가 만든 것을 그대로 쓴다. 가리기를 [틀림] 으로 본다. 준비물은 지어낸 이름만 쓴다 |
| 날짜 거르기(우리 시각 날짜 → DB 시각 경계) | `--clock` 을 자정 앞뒤 두 시각으로 돌린다 |
| 측정 받기는 모든 화면이 로그인 없이 보낸다. 새 코드가 거절하면 조용히 빈다 | 옛 코드와 새 코드가 같은 Redis 열쇠에 같은 값을 더하는지 시험으로 확인한다(R3-c4). '모두'로 켠 뒤 보고 주소의 수가 쌓이는지 본다(R3-e2) |
| 백업 심박은 밤에 한 번만 온다. 12월 6일 조사에서는 32일 동안 한 번도 오지 않았다(`docs/specs/2026-12-06-code-cleanup_SPEC.md` 2절. 그 뒤는 확인하지 못했다) | '모두'로 켠 다음 날 아침에 확인한다(R3-e2). 심박이 지금도 오지 않고 있으면 이렇게는 알 수 없다. 그때는 사장님께 말씀드리고, 새 코드는 시험으로만 확인한다. 서명 확인은 [틀림] 으로 본다 |
| 다른 창이 같은 파일을 고친다 | 12월 10일 뒤 바뀐 횟수(확인): 사용자 · 팀 메뉴 쪽 2 ~ 4번, 기록 화면 템플릿 3번, 나머지 0 ~ 1번. 회사 관리를 시작할 때 '이 구역만 잠시 미룸'을 알리고, 시작 직전에 다시 센다 |
| 옛 틀을 다른 구역 열세 개가 쓴다 | 옛 틀 둘(`admin/layout.html` · `auth/layout.html`, 글자가 같다)은 그대로 두고 새 템플릿도 이것을 쓴다. 검사는 새 폴더만 본다(확인) |

### 먼저 해 볼 작은 시험 셋

1. **기록을 일부러 빼면 빨개지는가(R3-c0).** 새 코드에서 기록을 빼고 감사 범위 시험(`tests/domains/test_audit_coverage_inventory.py`)이 빨개지는지 본다. 지금은 빨개지지 않는다(확인). 도구(`tools/harness/audit_coverage_scan.py`)에서 고칠 것이 둘이다.
   - 도구는 `@…route(…)` 를 단 함수만 센다. 새 구역은 `NEW_VIEWS` 표나 `add_url_rule` 로 주소를 달기 때문에 하나도 세지 않는다. 이 둘로 단 주소도 셈에 넣는다.
   - 도구는 함수에 붙은 권한 장식(`role_required`) 안까지 따라가서, 거기 있는 '권한 없는 접근' 기록을 보고 기록이 있다고 답한다. 옛 코드에서 사용자 관리의 저장 주소 여섯이 남기는 기록을 모두 빼 봐도 그대로 '기록 있음'이었다(확인). 장식은 따라가지 않게 고친다. 그렇게 해도 지금 있는 주소의 판정은 하나도 바뀌지 않는다(확인).
2. **옛 탭에서 이 구역으로 올 때 화면을 통째로 새로 읽는가(R3-b1).** 코드로는 그렇다(확인). 본문만 갈아 끼우는 셸은 `/erp/` 로 시작하는 화면에만 실리고(`templates/partials/shared/layout_scripts.html`), 그 셸이 갈아 끼우는 주소에도 이 구역은 없다(`static/js/runtime/erp-shell.js` 의 `isShellFragmentSwapUrl`). 브라우저에서 `/erp/dashboard` → `/admin` → `/security_logs` 로 한 번 옮겨 본다. 통째로 새로 읽지 않으면 `startScreen` 에 옛 스크립트 이름을 화면마다 적고, R3-d1 에서 화면을 두 번 갈아 끼워 본다.
3. **측정을 시험으로 볼 수 있는가(R3-b2).** 비교 서버에는 Redis 가 없어서, 보낸 측정값이 쌓이지 않고 보고는 503 으로 답한다(확인). 그래서 [비교]로는 볼 수 없고, 같은 시험을 옛 코드와 새 코드로 한 번씩 돌려 본다. 방법은 이미 있다. 가짜 Redis(`tests/support/fragver_fake_redis.py` 의 `FakeRedis`)를 `dashboard_cache.get_dashboard_redis` 자리에 끼운다(`tests/domains/test_rum_ingest.py` 가 이 자리를 바꿔 끼운다). 진짜 주소로 값을 보내고 보고를 불러 열쇠 이름 · 쌓인 값 · 보고의 답을 본다. 새 코드에서 끼울 자리는 `tests/support/operations_paths.py` 의 `patches` 에 적는다. 새 패키지는 들지 않는다.

## 8. 옛 동작대로 옮기고 따로 보고할 것

1. 관리자 홈에서 저장한 메뉴는 서버 디스크의 파일에 들어가서, 배포하면 저장소에 있던 값으로 돌아가고 서버 두 대 가운데 한 대에만 들어간다(`2026-12-22-clean-code-legacy.md` 5절 2번에 이미 있다). 새 구역 규칙(파일에 쓰기 · 모듈에 담아 두기 금지)과도 부딪힌다 → 10절.
2. `/admin/change-reasons` 로 가는 링크를 템플릿과 화면 스크립트에서 찾지 못했다(확인). 쓰는지는 운영 접속 기록을 봐야 안다.
3. 사용자 목록은 모든 사용자를 읽은 뒤 서버에서 가른다. 사람이 열 배로 늘면 느려진다(재지 않았다).
4. 보안 로그의 거르기 목록은 요즘 5,000줄에서만 뽑는다. 오래된 행위 종류는 목록에 나오지 않는다.
5. 관리자 홈의 '채널톡 지표' 카드 제목에 옛 시범 때 이름이 남아 있다.
6. **사진이 붙은 주문 초안은 PostgreSQL 에서 버리지 못하고 500 이 난다**(시험용 PostgreSQL 에서 확인. 운영에서도 나는지는 보지 않았다). `foms/api/erp_order_draft.py` 의 `_enqueue_draft_attachment_cleanup` 이 파일 지우기를 예약하면서 초안 번호를 `wizard_pending_id` 에 넣는데, 이 칸은 `drawing_wizard_pending` 의 번호만 받는다. 그 표에 같은 번호가 없으면 외래키 오류가 나고, 우연히 있으면 상관없는 줄에 묶인다. 관리자의 '미등록 초안 버리기'와 주문 등록 화면의 `DELETE /order-draft` 가 이 함수를 함께 쓴다. SQLite 는 외래키를 살피지 않아 시험에서는 드러나지 않았다. 고치는 일은 주문 등록 구역 몫이다.
7. 파일 열람 기록의 내용이 사전 꼴이 아니면 기기 요약과 행위 이름이 빈칸으로 나온다.
8. 보안 로그에서 쪽을 넘기면 `changed_field` · `changed_value` 조건이 풀린다.
9. 보안 로그의 행위 후보에 빈 글자가 섞일 수 있다.
10. 되돌리기에 실패했을 때 까닭이 없으면 알림에 `undefined` 가 보일 수 있다.
11. 변경 기록에서 새로고침을 빠르게 두 번 누르면 목록이 두 벌 나올 수 있다.
12. 팀 메뉴 저장에 JSON 목록을 보내면 500 이 난다. 화면에서는 이렇게 보내지 않는다.
13. 보안 로그와 파일 열람 기록에서 끝 날짜를 `9999-12-31` 로, 또는 시작 날짜를 `0001-01-01` 로 넣으면 날짜 계산이 넘쳐 오류가 난다(옛 함수와 새 함수를 돌려 확인. 화면으로는 열어 보지 않았다).
14. 변경 기록에서 되돌리기를 보내는 동안 단추가 잠기지 않는다. 한 번 더 누르면 요청이 두 번 가서, 되돌리기가 됐는데도 실패 알림이 이어서 뜰 수 있다.
15. 관리자가 한 명뿐이면 사용자 수정 화면의 역할 칸이 잠겨 값이 가지 않는다. 그래서 이름만 고쳐도 "마지막 관리자의 역할은 변경할 수 없습니다."가 뜨고 저장되지 않는다(역할 없이 보내 확인. 칸이 잠기는 것은 코드로 봤다).
16. 사용자 수정 화면에서 새 비밀번호는 맞고 도면방 번호가 틀리면 "비밀번호가 변경되었습니다."가 뜨지만 실제로는 바뀌지 않는다(코드로 봤다).
17. 사용자 추가 화면은 비밀번호에 대문자 · 소문자 · 숫자가 모두 있어야 한다고 안내하지만, 실제로는 8자 이상에 영문자와 숫자만 있으면 된다(코드로 봤다).
18. 사용자를 추가할 때는 아이디 앞뒤 빈칸을 떼지 않고 2~64자인지도 보지 않는다. 수정할 때는 둘 다 본다(코드로 봤다).
19. 백업 기록에 파일 크기가 글자로 들어오면 백업 화면이 500 이 난다(코드로 봤다).
20. 가입 신청을 한 관리자가 거절하는 바로 그 순간에 다른 관리자가 승인하면, 두 사람 모두 성공 안내를 보지만 계정은 지워진다(시험용 PostgreSQL 에서 확인).
21. 비밀번호 재설정 요청에서 '처리함'과 '무시함'을 두 사람이 동시에 누르면 둘 다 성공으로 뜨고, 기록이 두 줄 남는다(시험용 PostgreSQL 에서 확인).
22. 사용자를 가리키는 칸 가운데 29개는 지우기 목록에도 없고 DB 의 지우기 규칙도 없다. 이런 자료가 걸린 가입 신청을 거절하면 까닭 없이 "가입 거절 처리 중 오류가 발생했습니다."만 뜨고, 신청은 대기로 남는다(칸 둘로 확인).
23. 팀별 메뉴를 저장한 뒤 브라우저의 '뒤로'를 누르고 다시 저장하면, 그사이 다른 관리자가 저장한 것이 경고 없이 지워진다. 체크칸은 예전에 고른 대로 되살아나는데 숨은 `base_version` 은 새 번호로 와서 충돌 검사를 지나간다(크로미움에서 확인). 양식에 `autocomplete="off"` 를 넣으면 막힐 것으로 보이나 해 보지는 않았다.
24. 팀별 메뉴에서 '뒤로' 온 화면은 개수 글이 실제 체크와 다르다. 9개만 켜져 있는데 "11개 중 11개 보임"으로 나왔다(크로미움에서 확인).
25. 팀별 메뉴에서 두 팀을 함께 고치다가 한 팀만 저장하면, 다른 팀에서 고르던 것이 안내 없이 사라진다(크로미움에서 확인).
26. 같은 초안을 두 사람이 동시에 버리면 둘 다 성공했다고 나오고 기록도 두 번 남는다(초안 줄이 먼저 없어진 상황을 만들어 확인).
27. '보냈지만 등록하지 않은 초안'은 최근 200건을 먼저 뽑은 다음 발송 실패를 거른다. 그래서 201건 가운데 둘이 실패면 199건이 아니라 198건만 보인다.
28. 관리자 홈의 채널톡 지표는 새로고침을 잇달아 누르면 늦게 온 앞 답이 새 답을 덮을 수 있고, 불러오지 못해도 앞 숫자가 그대로 남는다(코드로만 봄).
29. 초안 목록의 날짜에 연도가 없어 해를 넘긴 초안을 가려내기 어렵다.
30. 화면 속도 보고는 Redis 가 아예 없으면 503 이지만, 연결된 뒤 읽다가 끊기면 500 이다.
31. 직원을 관리자로 올릴 때 메뉴 칸을 건드리지 않고 저장하면, 새 역할에서 열리는 메뉴가 '이 사람만 숨김'으로 저장된다(CS팀에서 '정산'으로 확인). 잠겨 있던 칸은 값이 오지 않는데 서버가 끈 것으로 보기 때문이다.
32. 사용자 화면은 주문 이력이 있으면 "삭제가 거부됩니다"라고 안내하지만, 실제로는 계정이 꺼지고 이름 · 아이디 · 비밀번호가 바뀐다.
33. 사용을 중지한 계정은 목록에서 사라져, 비밀번호 재설정 요청이 없으면 화면에서 다시 켤 길이 없다(코드로 봄).
34. 팀을 바꾸면서 메뉴를 모두 끄면 서버는 받아 주는데 화면이 먼저 막는다(코드로 봄).
35. 자기 아이디를 바꾸다가 저장에 실패해도 로그인해 있는 동안 쓰는 아이디는 새것으로 바뀐다(코드로 봄).
36. 사용자 수정 화면을 연 지 5초가 지나면 "보이는 메뉴를 하나 이상 남겨 주세요" 안내가 지워진다(`static/js/runtime/script.js:9`). 그 뒤 메뉴를 모두 끄고 저장하면 아무 말 없이 저장되지 않는다.

새 코드가 옛것과 다른 곳은 하나다. 관리자가 자기 역할을 관리자가 아닌 것으로 바꾸면서 도면방을 틀리게 적으면 양쪽 다 거절한다. 다시 뜬 화면에서 옛것은 아이디 칸이 잠겨 있고 새것은 고칠 수 있다. 저장되는 값은 같다.

## 9. 정한 것 (까닭과 함께. 총괄이 뒤집을 수 있다)

1. 기록을 남기는 도구와 운영 명령 승인 도구는 이번에 옮기지 않는다(4-1). 그래서 이 구역이 끝나도 큰 계획 표의 10,776줄 가운데 3,400줄쯤은 옛 자리에 남는다. 사장님 말씀 "완전한 클린코드로 복제"는 공용 틀 차례에서 채운다.
2. 사용자 관리와 팀 메뉴를 공용 틀에서 들여온다(1절).
3. 프리랜서 설정 · 알림 발송 화면 · 관리자 강제 진행 · 주문 칸 점검은 주인 구역으로 넘긴다(1절).
4. 스위치는 셋, 이름은 `records` · `operations` · `company_admin`.
5. 운영 점검 화면은 `is_platform_operator` 로만 막는다. 지금은 관리자와 같아서 동작이 바뀌지 않는다.
6. 운영은 '관리자만' 단계를 그대로 거친다. 기록 보기에서는 뜻이 있고(`/change-logs`), 나머지에서는 하루 뒤 '모두'로 넘긴다. 그동안 백업 심박과 측정 받기를 옛 코드가 받아도 괜찮다. 옛 코드와 새 코드가 `system_settings` 의 같은 줄과 같은 Redis 열쇠에 쓰니, 옛 코드가 받은 것도 새 화면과 보고에 그대로 보인다. 다만 이 단계에서 탈이 없었다고 두 주소의 새 코드까지 확인된 것은 아니다. 두 주소는 '모두'로 넘긴 다음 날 아침에 본다(R3-e2).
7. 되돌리기: 스위치 화면에서 '옛 코드'(3초) → Railway Rollback → 운영 가지에서 커밋 되돌리기. 이번 범위에는 워커와 밤 작업이 도는 코드가 없어서(백업 심박은 web 주소다) 모두 스위치로 되돌릴 수 있다.
8. 관리자 홈의 구역 스위치 링크는 큰 계획대로 시범(P-1e)이 단다. R3-c5 는 시작할 때 옛 `admin.html` 을 다시 읽고 같은 링크를 넣는다.

## 10. 사장님께 여쭐 것

1. **관리자 홈의 '메뉴 관리' 탭을 새 코드에 옮길까요, 뺄까요?** 지금 이 탭에서 저장한 메뉴는 배포할 때마다 원래 값으로 돌아갑니다. 메뉴 파일이 마지막으로 바뀐 것도 8월에 개발 쪽에서 고친 것입니다. 12월 20일에 '팀 기본 메뉴'와 사람별 '보이는 메뉴' 화면이 따로 생겼습니다. 빼는 쪽을 권합니다(메뉴 자체는 그대로 보입니다. 글상자로 고치는 탭만 없어집니다). 쓰고 계시면 그대로 옮기고, 저장이 사라지는 문제는 따로 고칩니다.
2. **'변경 사유' 화면(`/admin/change-reasons`)** 은 여쭙지 않고 그대로 옮긴다. 약속이 '모든 기능 100%'다. 들어가는 단추는 찾지 못했지만(8절 2번), 쓰는 사람이 있는지 보려면 운영 접속 기록을 읽어야 한다.
   - **2번은 2026-12-25 에 바뀌었다.** 사장님이 '변경 사유 집계'를 새 화면에서 빼기로 하셨다. 새 코드로 옮기지 않고, 이 구역을 새 코드로 바꾸는 날까지 옛 화면이 그대로 열린다. 위 3절 표와 R3-c2 에 적힌 '변경 사유'도 만들지 않는다.
