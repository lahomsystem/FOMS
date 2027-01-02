# 사용자마다 받을 알림 고르기 — 설계서 (2026-12-18)

작업 카드: w-1217-49f65d14 · 앞 설계서: `2026-12-17-notification-text-and-link_SPEC.md`

## 1. 사장님 말씀과 고르신 답 (글자 그대로)

- 원문: "이렇게 하자. 사용자 관리에서 모들 알람을 종류별로리스트업 하고, 사용자마다 받을 알림을 선택하게"
- 보여 줄 단위 → **묶음으로, 펼치면 하나씩 (추천)**
- 끄는 범위 → **폰 알림과 종 목록 둘 다 끔**
- 긴급 알림 → **긴급도 끌 수 있음**
- 고치는 사람 → **관리자만, 사용자 관리에서 (추천)**

## 2. 무엇이 바뀌나 — 한 문단

관리자가 사용자 수정 화면(`/admin/users/edit/<번호>`)에서 그 사람이 받을 알림을 고릅니다. 알림은 묶음 열한 개로
보이고, 묶음을 펼치면 알림 줄마다 켜고 끌 수 있습니다. 끈 알림은 그 사람에게 아예 가지 않습니다. 폰도 안 울리고,
종 목록 · 숫자 배지 · 화면에 바로 뜨는 창(빨간 긴급 창 포함)에도 나오지 않습니다. 아무것도 안 고른 사람은 지금처럼
다 받습니다. 새 알림 종류가 생기면 처음에는 모두 켜진 채로 갑니다.

## 3. 저장

- `users.notification_off` 칸을 새로 만듭니다(JSONB, 비워 둘 수 있음). **끈 줄의 이름 목록**만 담습니다. 비어 있으면 다 받습니다.
  - 켠 목록이 아니라 끈 목록을 담는 까닭: 새 알림 종류가 생겨도 따로 손대지 않아야 켜진 채로 가기 때문입니다.
- 마이그레이션 `notifoff_01`, deploy 의 마지막 머리(지금 `prodmat_00` 뒤로 이어지는 끝) 뒤에 붙입니다.
- 줄 이름은 알림 종류 값이 아니라 **고를 줄 이름**입니다. 한 줄이 종류 여러 개를 묶을 수 있습니다(예: 공장 '작업 멈춤' 한 줄 = `PRODUCTION_FLOOR_STOP_*` 일곱 종류).
- 저장할 때 사용자 변경 기록(`_user_audit_snapshot`)에 함께 남깁니다.

## 4. 묶음과 고를 줄 (화면 글 그대로)

새 모듈 `foms/services/notifications/choice_catalog.py` 가 정본입니다. 시험이 "코드에서 만드는 알림 종류는 모두 어느 한 줄에 들어 있다"를 맞춰 봅니다. 빠진 종류가 생기면 시험이 실패합니다.

| 묶음 | 고를 줄(화면 글) | 들어가는 종류 |
|---|---|---|
| 긴급 | 긴급 호출 | URGENT_MENTION |
| | 긴급 전체 알림 | URGENT_ANNOUNCEMENT |
| | 긴급 알림 미확인 다시 알림 | URGENT_ESCALATION |
| 도면 | 도면 도착 · 전달 취소 | DRAWING_TRANSFERRED, DRAWING_TRANSFER_CANCELLED |
| | 도면 수정 요청 · 요청 취소 | DRAWING_REVISION, DRAWING_REVISION_CANCELLED |
| | 공장 도면 수정 요청 · 반려 | DRAWING_FACTORY_REQUEST, DRAWING_FACTORY_REQUEST_REJECTED |
| | 고객 도면 확정 | DRAWING_CUSTOMER_CONFIRMED |
| | 도면 한 장 빠짐 | DRAWING_FILE_REMOVED |
| | 생산으로 넘김 · 넘김 늦음 | DRAWING_HANDED_TO_PRODUCTION, DRAWING_HANDOFF_DUE |
| | 도면 마감 | DRAWING_DEADLINE_DUE |
| | 도면 있는 주문 내용 바뀜 | ERP_ORDER_CHANGED |
| | AI 도면팀원 노트 | DRAWING_AGENT_NOTE |
| 생산 | 생산 주문 변경(시공일 · 품목 취소 · 주문 취소 · 도면 바뀜) | PRODUCTION_ORDER_CHANGED |
| | 생산 불량 | PRODUCTION_DEFECT_ALERT |
| | 공장 작업 멈춤 알람(빨간 전체 화면) | PRODUCTION_FLOOR_NEW_GIVEN, PRODUCTION_FLOOR_STOP_* |
| | 공장 작업 안내 띠 | PRODUCTION_FLOOR_NOTICE_* |
| 출고 · 시공 | 출고 시공일 변경 | SHIPMENT_ORDER_CHANGED |
| | 상차 공장 바뀜 | SHIPMENT_LOAD_CHANGED |
| | 시공 완료 | CONSTRUCTION_DONE |
| | 시공 배정 · 휴무 결과 | INSTALLER_ASSIGNED, INSTALLER_DAYOFF_DECIDED |
| | 협력사 희망 시공일 | PARTNER_CONSTRUCTION_REQUESTED |
| 재시공 · AS | 재시공 접수 · 공장 전달 · 제작 끝 | REMAKE_REGISTERED, REMAKE_TO_FACTORY, REMAKE_MADE |
| | AS 도면(요청 · 도착 · 수정 · 확인) | AS_DRAWING, AS_DRAWING_REQUEST, AS_DRAWING_TRANSFERRED, AS_DRAWING_REVISION |
| | 협력사 AS 접수 | PARTNER_AS_REGISTERED |
| 영업 · 실측 | 오늘 실측 추가 | MEASURE_SAME_DAY_ADDED |
| | 새 주문 배정 | SALES_ORDER_ASSIGNED |
| | 주문 보류 · 보류 풀림 · 보류 확인하는 날 | ORDER_HOLD_ON, ORDER_HOLD_OFF, ORDER_HOLD_CHECK |
| | 수수료 차감 | SALES_COMMISSION_DEDUCTION |
| | 주문 등록 안 된 초안 | DRAFT_NOT_REGISTERED, DRAFT_SENT_NOT_REGISTERED |
| | 지방 주문 도면 다시 보낼까요 · 지방 주문 빠짐 | REGIONAL_SHARE_ASK, REGIONAL_ORDER_MISSING |
| 상담 | 하우드 상담 새 글 | HAUD_CONSULT_MESSAGE |
| | AI 상담 초안 | CS_DRAFT_READY |
| | 상담 아침 보고 · 약속 기한 넘김 | CS_MORNING_REPORT, CS_PROMISE_OVERDUE |
| | 상담 수집 점검(웹훅 밀림 · 빠진 글) | CS_WEBHOOK_PENDING, CS_INBOUND_MISSING |
| | 상담 메모 확인 | CS_MEMO_PUBLIC, CS_MEMO_UNVERIFIED |
| | 상담 AI 모델 바뀜 | CS_MODEL_CHANGED |
| 네이버 | 네이버 취소 · 반품 | NAVER_ORDER_CLAIMED |
| | 네이버 자동 발송 | NAVER_AUTO_DISPATCH |
| | 네이버 앱 인증 만료 | NAVER_APP_EXPIRY |
| 협력사 주문 | 협력사 새 주문 · 고침 · 지움 | PARTNER_ORDER_CREATED, PARTNER_ORDER_INFO_EDITED, PARTNER_ORDER_ITEMS_EDITED, PARTNER_ORDER_DELETED |
| | 협력사 명세서 발행 대기 | PARTNER_STATEMENT_DUE |
| 공지 · 물어보기 | 사내 공지 | FOMS_NOTICE |
| | 전체 알림 | ANNOUNCEMENT |
| | 팀에 묻기 | BRAIN_ASK_TEAM |
| | 회사 지식 고침 요청 결과 | BRAIN_CHANGE_REQUEST |
| | AI 할 일 제안 | ERP_ACTION_PROPOSAL |
| 관리 | 가입 신청 · 비밀번호 재설정 요청 | ACCOUNT_SIGNUP, ACCOUNT_RESET_REQUEST |
| | 서버 작업 멈춤 · 복구 | WORKER_STALLED, WORKER_RECOVERED |
| | 새 화면에 오류가 이어져 옛 화면으로 되돌림 | AREA_RETURNED |

빠지는 것: 협력사 직원만 받는 알림(PARTNER_NOTICE · PARTNER_DRAWING_READY · PARTNER_CONSTRUCTION_DATE · PARTNER_AS_VISIT · PARTNER_CONSTRUCTION_DONE). 협력사 계정은 이 화면에서 고치지 않기 때문입니다(협력사 관리 화면 몫).

## 5. 화면 — 사용자 수정 화면에 칸 하나

- 자리: '담당자 도면방' 칸 아래, '비밀번호 변경' 위. 다른 칸은 건드리지 않습니다.
- 제목 "받을 알림", 그 밑 안내 한 줄: "끈 알림은 이 사람에게 아예 가지 않습니다. 폰도 울리지 않고 종 목록에도 나오지 않습니다."
- 묶음마다 한 줄: 묶음 이름 · 켠 수(예: "도면 9개 중 7개 받음") · 묶음 전체 켜기/끄기 체크 · 펼치기 단추.
- 펼치면 고를 줄마다 체크 하나(켜짐이 기본). 긴급 묶음은 줄 옆에 빨간 글씨로 "끄면 빨간 긴급 창도 뜨지 않습니다."
- 맨 위에 [모두 받기] 단추 하나(실수로 많이 껐을 때 되돌리기 — 사장님 답 3).
- 사용자 목록(`/admin/users`)은 바꾸지 않습니다.
- 폰 · 태블릿 폭에서도 한 줄씩 쌓이게 합니다. 인라인 스타일 없이 `erp-pro.css` 계열 CSS 파일에 둡니다.
- 새 화면 시안은 만들지 않고, 기존 양식 칸 모양(체크 줄 · 작은 안내 글)을 그대로 씁니다. 만든 뒤 PC · 폰 화면을 찍어 보여 드립니다.

## 6. 막는 자리 — 하나의 판정 함수를 모든 길에 끼움

판정 함수 `choice_catalog.users_who_turned_off(db, user_ids, notification_type) -> set[int]`(한 번 조회).
지금 있는 '시공팀 알림 끄기'(`muted_teams`)를 막는 자리와 같은 곳에 나란히 끼웁니다.

1. 받는 사람 줄 만들기 `recipients.ensure_user_states` — 일반 알림이 다 지나는 길.
2. 받는 사람 줄을 직접 만드는 네 곳 — 긴급 호출(`api/notifications/__init__.py` 907줄), 하우드 상담(`haud_consult_alert.py`), 지방 주문 빠짐(`regional_missing_alert.py`), 공장 현장 알람(`production/floor_alarm.py`).
3. 폰 푸시 `push_sender._send_push_impl` — 한 번 더 거릅니다(다른 길로 줄이 이미 생겼어도 안 울리게).
4. 화면에 바로 뜨는 창 `realtime_notifications.emit_erp_notification_to_users` — 실어 보내는 알림 종류로 받는 사람을 거릅니다. 지금 이 길을 부르는 곳이 스무 곳이 넘고, 받는 사람을 따로 다시 세는 곳이 많아서 한곳(보내는 함수 안)에서 거릅니다.
5. 공지 팝업(`notices` 의 팝업 · 안 읽은 수) — 사내 공지를 끈 사람에게는 팝업도 띄우지 않습니다.

이미 쌓인 알림은 지우지 않습니다. 끈 뒤부터 새로 오는 알림만 막습니다.

## 7. 시험

- 카탈로그: 코드에서 만드는 알림 종류가 모두 한 줄에 들어 있다(빠지면 실패) · 줄 이름이 겹치지 않는다.
- 막는 자리 다섯 곳: 끈 사람에게 줄 · 푸시 · 실시간 창 · 공지 팝업이 안 간다, 안 끈 사람은 그대로 받는다.
- 화면: 저장하면 칸에 끈 목록이 남고, [모두 받기]면 칸이 비워진다. 관리자 아닌 사람은 못 바꾼다.
- PG 레인: 새 칸 마이그레이션이 머리 하나로 이어진다.

## 8. 사장님 답 (2026-12-18, 글자 그대로)

1. 긴급 호출을 끈 사람을 긴급 호출하면 → **보낸 사람에게 알려 줌 (추천)**. 긴급 호출 보내기 응답에 끈 사람 이름을 싣고, 보내는 창에 "○○님은 긴급 호출을 꺼 두었습니다"를 띄웁니다.
2. 관리 알림 → **끌 수 있게, 단 마지막 한 명은 못 끔 (추천)**. 관리 묶음 두 줄(가입 신청 · 비밀번호 재설정 요청 / 서버 작업 멈춤 · 복구)은 줄마다, 켜 둔 활성 관리자가 한 명도 남지 않게 되는 저장을 막고 "이 알림을 받는 관리자가 한 명은 있어야 합니다"를 띄웁니다.
3. [모두 받기] 단추 → **넣음 (추천)**.
4. 구현 → **바로 만들기 시작 (추천)**.

## 9. 하지 않는 것

- 직원이 스스로 바꾸는 화면(사장님 답: 관리자만).
- 시공팀 알림 통째 끄기 규칙은 그대로 둡니다.
- 협력사 직원 알림 설정.
