# 시공팀 휴무 신청 · 배정 알림 · 시공 완료 알림 설계서 (2026-12-17)

## 사장님 지시(글자 그대로)
1. "시공팀 비번신청 할 수 있게 - 시공팀 휴일 체크 관련 해서 > 시공 & 출고담당 persona로 생각 해서 기존 모바일 UI바탕으로 목업 브라우저로 띄워"
   안내 문구: "*최소 7일전에 휴무신청을 해주셔야 합니다." / "*월 4회 이상 휴무시에는 물량 배정에 불리하실수 있습니다."
2. "출고 담당이 시공자 배정시 알림 기능 추가"
3. "시공 완료시 출고,cs,회계 담당에 알림 기능 추가"
- "PC 화면도 같이 목업 띄워"

## 질문 창 답(글자 그대로)
- 받아 주기: "출고 담당이 받아 줌 (추천)"
- 배정 알림: "배정 알림만 푸시로 (추천)"
- 완료 알림 받는 사람: "영업도 받아야 되겠네" → "영업은 그 주문 담당만 (추천)"
- 폰 들어가는 길: "① 메뉴 안에 한 줄"

## 시안
`docs/specs/2026-12-17-installer-dayoff_mockup.html`(탭 다섯 개). 시안 그대로 만든다.
- 기사님 폰(① 187-236): 메뉴 줄 203, 주 달력 휴무 표시 219. 신청 창은 `sheetTpl` 422-441이다(제목 428, 안내 문구 429, 신청 단추 437).
  내 휴무 목록은 ② 탭 270-283에 있다. ② 탭의 첫 화면 단추(258)는 **만들지 않는다**(답 "① 메뉴 안에 한 줄").
- 출고 담당 폰(③ 291-355): 첫 화면 위 줄 297, 신청 목록 311, 안 됨 까닭 창 334.
- PC 출고 대시보드(④ 356-393): 머리 줄 단추 361, 날짜 줄의 "휴무 박준호" 369 · 372, 신청 창 383.
- PC 출고 설정 › 시공자(⑤ 394-421): 신청 표 403. 기다리는 날은 달력에 노랑으로 표시한다.

## 1. 휴무 신청
**자료**: 새 표 `installer_dayoff_requests`. 마이그레이션 `dayoff_01`, down_revision 은 그때의 `alembic heads`.
칸: id, user_id(신청한 기사님), worker_name(출고 설정 시공자 이름), dates(JSON 날짜 목록), memo, status(`WAITING|APPROVED|REJECTED|CANCELED`), reject_reason, decided_by, decided_at, created_at.

**규칙**
- 기사님(CONSTRUCTION 팀)만 신청한다.
- 7일 규칙: 오늘(KST)+7일보다 앞선 날은 고를 수 없다. 서버도 막는다.
- 월 4회 이상이면 신청은 받되 빨간 안내만 한 줄 띄운다. 막지 않는다.
- 이미 받은 날이나 기다리는 날은 다시 고를 수 없다. 기다리는 신청은 기사님이 취소할 수 있다.
- 기사님 이름과 출고 설정 시공자 이름은 `norm_name(user.name)` 로 맞춘다. 맞는 이름이 없으면 신청 창에 "출고 설정에 이름이 없습니다"를 띄우고 막는다.

**받아 주기**: 출고 담당(SHIPMENT 팀과 관리자)이 누른다.
- 출고 설정 줄을 `FOR UPDATE` 로 잠근다. 그 기사님의 `off_dates` 에만 날짜를 더한 뒤 버전 +1 해서 저장한다. 지금 `update_shipment_reference_lists` 의 잠금 · 버전 규칙을 그대로 쓴다.
- 그날 이미 잡힌 시공 수는 목록에서 빨간 줄로만 알린다. 받아 주기를 막지는 않는다.

**안 됨**: 까닭을 한 줄 적는다(빠른 문구 두 개). 기사님의 "내 휴무"에 보인다.

**API**(`foms/api/construction/dayoff.py`, `foms/api/shipment/dayoff.py`)
- `GET/POST /api/construction/dayoff`
- `POST /api/construction/dayoff/<id>/cancel`
- `GET /api/shipment/dayoff?status=WAITING`
- `POST /api/shipment/dayoff/<id>/approve`
- `POST /api/shipment/dayoff/<id>/reject`

**화면**
- 기사님 폰: 메뉴 drawer(`erp_mobile_shell.html` 의 "내 시공비" 줄 옆, `_construction_only`). 신청 창과 내 휴무 목록. 주 달력 칸에 "휴무" 표시(`mobile_home.html` 주 달력).
- 출고 담당 폰: 출고 첫 화면 위에 "휴무 신청 n건" 줄.
- PC 출고 대시보드: 머리 줄 단추, 신청 창, 날짜별 시공 줄의 "휴무 이름".
- PC 출고 설정 › 시공자: 신청 표, 달력에 노랑.

## 2. 시공자 배정 알림(푸시만)
- 새 알림 종류 `INSTALLER_ASSIGNED` 와 `INSTALLER_DAYOFF_DECIDED` 를 둔다.
- 두 종류만 `muted_teams.PUSH_ALLOWED_FOR_MUTED_TYPES` 에 넣는다. 시공팀에게도 상태 행과 푸시는 만들되, 알림 목록 · 배지 · 실시간 창은 지금처럼 막는다.
- 바꿀 곳: `recipients.ensure_user_states` 와 `push_sender._send_push_impl` 의 걸러 내는 줄, 그리고 `_DEFAULT_P1_TYPES` · 제목 · 본문 · 이동 주소.
- 배정 감지: `api_erp_shipment_update` 에서 저장 전과 후의 `order_names(sd)` 를 비교한다. 새로 들어간 이름에게만, 커밋 뒤에, 같은 요청을 다시 보낸 것이 아닐 때만 보낸다.
- 같은 감지를 `field_update`(construction_workers) 에도 넣는다. 재시공 재방문 · AS 추천 적용 · 연결 AS 동기화 경로는 첫 판에서 뺀다(아래 "이번에 안 하는 것").
- 문구: "[배정] 12/23(수) 홍길동 · 가짜시 가짜구 시공로 1". 누르면 그날 시공 첫 화면으로 간다.
- 이름을 사람으로 바꾸는 일은 `_recipients_by_name` 을 쓴다(CONSTRUCTION 팀, 활동 중인 사람).

## 3. 시공 완료 알림
- 새 알림 종류 `CONSTRUCTION_DONE` 를 둔다. 받는 사람:
  - SHIPMENT · CS · ACCOUNTING 팀 전원(팀마다 알림 행 하나)
  - 그 주문의 영업 담당만(`sales_names(db, order)` → `target_manager_name`)
- 보내는 곳: `api_construction_complete`(같은 요청을 다시 보낸 것이 아닐 때, 커밋 뒤)와 `item_done._full_complete`.
- CS 완료 · 지방 완료 · AS 닫기처럼 사람이 사무실에서 완료로 바꾸는 길은 보내지 않는다. 사장님 말은 "시공 완료시"이고, 기사님이 [시공 완료]를 누른 때로 읽었다.
- 문구: "[시공 완료] 홍길동 · 박준호 기사님 · 12/17 15:20". 누르면 주문 화면으로 간다.

## 이번에 안 하는 것
- 재시공 재방문 · AS 추천 적용 · 연결 AS 동기화 때의 배정 알림
- 사무실에서 완료로 바꿀 때의 완료 알림
- 휴무를 받아 준 뒤 그날 이미 잡힌 시공을 자동으로 옮기는 일

## 시험
- 7일 규칙(서버), 4회 안내, 받아 주기가 off_dates 에 들어가고 버전이 오르는지, 같은 날 두 번 신청 막기
- 시공팀이 배정 · 휴무 결정 알림은 푸시로 받고, 목록 · 배지에는 여전히 0인지(대조군: 다른 알림은 여전히 막힘)
- 완료 알림이 세 팀과 영업 담당 한 사람에게만 가는지(대조군: 다른 영업은 안 받음), 같은 요청을 다시 보내면 두 번 가지 않는지
- 시안 비교: 탭 ① · ③ · ④ · ⑤를 실제 화면과 나란히 찍는다
