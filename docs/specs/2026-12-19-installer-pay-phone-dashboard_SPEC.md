# 기사님 폰 '내 시공비' 정산 내역 대시보드 설계서

- 날짜: 2026-12-19
- 상태: 사장님 승인(2026-12-19 "이대로 만들기 시작") — 코어 변경 포함(새 표 · 새 API · 새 알림 종류 · 설정 칸)
- 시안: `C:/tmp/installer-pay-mock/installer-pay-dashboard.html` (저장소에 넣지 않음, 탭 8개)
- 앞선 설계서: `docs/specs/2026-12-09-installer-pay_SPEC.md` (§5.6.4 ④ 기사님 명세서, §5.8 계정 짝)

## 1. 사장님 지시 원문

> 시공팀 모바일> 시공비 정산내역 대시보드를 만들어야 돼 / 필요한 모든걸 정리해서 목없 UI 만들어 ㅘ

질문 창 답(글자 그대로):

- 마감 전에 보여 줄지: "숫자까지 보여주게 만들고, 내가 한일, 금액만 보여줄 지 완전 다 보여줄 지 결정 할 수 있게"
- 보일 범위: "전부 보임"
- 문의 방법: "1 + 회계팅에 화면 알람 가게(누르면 이벤트로 바로 이동)" (1 = ERP 문의 + 전화 둘 다)
- 다음 단계: "이대로 설계서 쓰기"

설계서를 본 뒤 질문 창 답(글자 그대로):

- 문의 답: "답을 폰 알림으로 보냄 (추천)"
- 공개 수준 처음 값: "전부"
- 알림 받는 분: "회계팀 + 관리자(사장님)"
- 다음 단계: "이대로 만들기 시작"

이 답을 이렇게 읽었습니다.

1. 마감 전 달도 숫자를 늘 보여 드립니다.
2. 사무실이 PC 설정에서 공개 수준을 '한 일 · 금액만'과 '전부' 가운데 하나로 고릅니다. '전부'는 1자 단가, 같이 시공 나누기 전 자수, 세금 줄까지 보입니다.
3. 기사님은 줄마다 ERP 로 문의하거나 사무실에 전화합니다. 문의가 오면 회계팀 벨에 알림이 뜨고, 누르면 정산 화면의 그 기사님 상세 창 · 그 줄로 바로 갑니다.

## 2. 지금 있는 것

- 기사님 폰 명세서 `/erp/my-installer-pay` — `foms/web/installer_pay.py:382` `my_installer_pay`, 템플릿 `templates/installer_pay/my_statement.html`, CSS `static/css/contexts/installer_pay/my-statement.css`.
  - 마감한 달 사본(`InstallerPayStatement`)만 읽습니다. 마감 전 달은 "아직 마감 전입니다"(56줄 `NOTICE_OPEN`)만 나옵니다.
  - 고객 이름 · 주소 · 전화는 싣지 않고 주문 번호만 씁니다. 이 원칙은 그대로 둡니다.
  - 머리 띠가 진한 파랑(#3a4490)이라 시공팀 파스텔 화면과 따로 놉니다.
- 서랍 '내 시공비'는 시공비 설정에 계정이 붙은 기사님에게만 보입니다(`templates/partials/shared/erp_mobile_shell.html:84-89`).
- `/erp/...` 주소라 모바일 셸 두 문(layout.html 몸 class, layout_head.html CSS)은 자동으로 통과합니다. 스테이징에서 찍어 확인했습니다(`erp-mobile-v2-layout`, `foms-mobile-surfaces.css` 둘 다 들어옴).
- 계정 짝: 설계서 2026-12-09 기준 16명 가운데 6명만 이름이 맞습니다. 열기 전에 사무실이 짝을 지어야 합니다.

## 3. 만들 것

### 3.1 기사님 폰 화면 — 시안 ①②③④

`/erp/my-installer-pay` 를 새로 그립니다(새 주소를 만들지 않음). 색은 시공팀 토큰(`static/css/components/foms-field-construction.css:15-40`의 `--fld-*`)을 씁니다.

| 칸 | 시안 줄 | 내용 |
|---|---|---|
| 달 넘기기 | `monthBar` 347 부근 | 이번 달이 맨 처음. 앞 달로 넘기면 마감 사본 |
| 받으실 돈 | `screen1` 354 | 세금 뗀 뒤 금액 크게, 합계 · 지급 방식 한 줄, 마감 전이면 "숫자가 바뀔 수 있습니다" 안내 |
| 네 단계 | `stepsHtml` 305 | 셈하는 중 → 사무실 확인 → 마감 → 돈 드림. 배지 색 `ST` 297 |
| 숫자 세 칸 | `screen1` | 시공한 날 · 자수 · AS 건수 |
| 확인 중 | `screen1` | 금액 못 정한 재시공 · AS 건수. 합계에 안 든다는 안내 |
| 이번 달 내역 | `sumCard` 338 | 시공비 · 5자까지 채움 · AS · 재시공 · 운임 · 추가 · 지난달 조정 · 합계 · (세금 줄) · 받으실 돈 |
| 날짜별 내역 | `dayHtml` 322, `lineMeta` 309 | 최근 날짜부터, 첫 날만 펼침. 줄마다 주문 번호 · 자수 · 금액 |
| 지난 달 | `pastHtml` | 마감한 달 목록, 누르면 그 달 |
| 지난 달 화면 | `screen4` 383 | 마감 사본 그대로 + 지난달 조정 줄(전에 → 지금) |

상태 배지 색: 셈하는 중 하늘 · 사무실 확인 끝 보라 · 마감 살구 · 돈 드림 민트 · AS 복숭아(무채색 없음).

공개 수준에 따라 빠지는 것(시안 ② `screen2` 370):

| | 한 일 · 금액만 | 전부 |
|---|---|---|
| 날짜 · 제품 · 주문 번호 · 내 몫 자수 · 줄 금액 | 보임 | 보임 |
| 합계 · 받으실 돈 · 지급 방식 한 줄 | 보임 | 보임 |
| 1자 단가 | 안 보임 | 보임 |
| 같이 시공 나누기 전 자수(÷ 몇 명) | 안 보임 | 보임 |
| 소득세 · 지방소득세 · 부가세 줄 | 안 보임 | 보임 |

같이 간 분 이름은 두 수준 모두 보입니다(한 일에 들어감). 사무실이 직접 고친 표시와 까닭은 두 수준 모두 안 보입니다(지금 명세서와 같음).

**서버에서 뺍니다.** '한 일 · 금액만'이면 단가 · 나누기 전 자수 · 세금 줄을 템플릿에 넘기지 않습니다(화면에서 숨기는 것으로 끝내지 않음).

### 3.2 마감 전 달 셈 — 속도 먼저 잽니다

`month_view(db, month, worker=...)`(`foms/services/installer_pay/month_view.py:432`)는 달 전체를 센 뒤 한 사람을 거릅니다. 거리 읽기와 지난달 조정까지 다시 셉니다. 기사님 폰이 열 때마다 부르면 무겁습니다.

- 잰 값(2026-12-19 스테이징, `GET /api/installer-pay/month`, 기사님 3명): 첫 번째 0.37초, 그다음 0.14~0.17초. 스테이징은 자료가 적어 운영 규모를 대신하지 못합니다(운영 측정은 사장님 요청 때만).
- 그래서 처음부터 **한 프로세스 안 5분 캐시**를 둡니다. 열쇠는 (달, 설정 버전), 값은 달 전체 결과이고 한 사람은 거기서 거릅니다. 고침 · 추가 · 확인 끝 · 마감을 저장하면 그 달 캐시를 지웁니다.
- 셈에 걸린 시간을 로그 한 줄(`[INSTALLER_PAY] my live month=... ms=...`)로 남겨, 올린 뒤 운영 숫자로 다시 판단합니다. 1초를 자주 넘으면 그때 묵힌 결과 표(`installer_pay_live_snapshot`)를 더합니다.

### 3.3 PC 설정 칸 '기사님 폰에 보일 범위' — 시안 ⑦ `pc7` 437

- 설정 키: `installer_pay_settings.phone_visibility` = `"basic"`(한 일 · 금액만) | `"all"`(전부). 처음 값은 `"all"`(사장님 답).
- 서버 `foms/services/installer_pay/settings.py`: `default_settings()`(72줄)에 처음 값, `normalize_settings()`(379줄)에 `_clean_phone_visibility` 를 붙입니다. 빠지면 저장 때 조용히 사라집니다.
- 이 칸은 **지금 설정에서 읽습니다.** `calc_basis`(`month_view.py:157`)가 마감 때 설정 전체를 사본에 굳히지만, 공개 수준은 마감한 달에도 지금 값을 따릅니다.
- 화면: 설정 JS 두 파일(rules 264줄, extra 256줄)이 300줄 래칫에 빠듯하므로 새 파일 `static/js/settlement/installer-pay-settings-phone.js` 로 칸을 그리고, `installer-pay-settings-rules.js:259` 합치는 줄에 키를 더합니다. 새 파일은 템플릿 스크립트 목록과 자산 목록 시험에 등록합니다.
- 감사 기록 `settings_api.py:101-104` 요약에 바뀐 값을 한 줄 더합니다.

### 3.4 문의 — 시안 ⑤ `overlay5` 411, ⑧ `pc8` 457

새 표 `installer_pay_inquiry` (마이그레이션 하나):

| 칸 | 뜻 |
|---|---|
| id | |
| month | `YYYY-MM` |
| worker_key | 이름을 `norm_name` 으로 맞춘 값(상세 창 열쇠와 같음) |
| user_id | 보낸 기사님 계정 |
| line_ref JSONB | 날짜 · 주문 id · 줄 종류 · 제품 이름 · 보낸 때 금액(다시 셈해도 줄을 찾게) |
| reason | `UNITS` 자수 · `MATE` 같이 간 사람 · `MISSING_DAY` 빠진 날 · `FREIGHT_EXTRA` 운임 · 추가 · `OTHER` |
| message | 기사님이 적은 말(없어도 됨, 500자) |
| status | `OPEN` → `DONE` |
| answer, answered_by, answered_at | 회계 담당 처리 기록 |
| created_at | |

API (`foms/api/installer_pay/` 아래, 응답 `{'success','data','error'}`):

- `POST /api/installer-pay/my/inquiries` — 계정이 붙은 기사님만. `worker_key` 는 서버가 계정에서 찾고 몸에서 받지 않습니다(남의 이름으로 못 보냄).
- `GET /api/installer-pay/my/inquiries?month=` — 내 문의와 처리 상태.
- `GET /api/installer-pay/inquiries?month=&worker=` — `accounting_user()` 만.
- `PUT /api/installer-pay/inquiries/<id>` — 처리 끝 · 답. `accounting_user()` 만.

폰: 줄마다 [이 줄 문의하기] → 아래 창(무엇이 이상한지 고르기 + 한마디) → [문의 보내기]. 맨 아래 [사무실에 전화하기]는 `tel:` 링크로, 번호는 설정 칸 하나(`office_phone`)에서 읽습니다.

### 3.5 회계팀 화면 알림 → 바로 이동 — 시안 ⑧

- 종류 `INSTALLER_PAY_INQUIRY`. 글은 `foms/services/notifications/installer_notice_text.py`, 보내는 함수는 `installer_notices.py` 의 `_save_and_push` 를 본떠 `notify_installer_pay_inquiry(db, inquiry, actor_user_id)` 로 만들고 커밋 뒤에 부릅니다.
- 받는 사람: 회계팀 + 관리자(사장님 답). `is_accounting_or_admin` 으로 걸러 사람마다 `target_type="USER"` 줄을 만듭니다.
- 종류 등록 세 곳:
  1. `foms/services/notifications/link_target.py` — 주소 `/erp/settlement?tab=installer-pay&ip_month=YYYY-MM&ip_open=<worker_key>&ip_ask=<문의 id>`, `KNOWN_TYPES` 에 추가.
  2. `choice_catalog.py` `GROUPS` 에 한 줄(안 넣으면 `tests/domains/test_notification_choice.py` 실패).
  3. 회계 쪽 문의 알림은 폰 푸시(`type_catalog.py` `DEFAULT_P1_TYPES`)에 넣지 않습니다 — 사장님 말씀이 "화면 알람"입니다.
- 답 알림(사장님 답 "답을 폰 알림으로 보냄"): 회계 담당이 [답 보내기]를 누르면 종류 `INSTALLER_PAY_INQUIRY_ANSWERED` 를 그 기사님 계정(`target_type="USER"`)에 보냅니다.
  - 시공팀은 알림 목록을 안 보는 팀(`muted_teams.py:20`)이라 폰 푸시로만 갑니다. `PUSH_ALLOWED_FOR_MUTED_TYPES`(24줄)와 `DEFAULT_P1_TYPES` 둘 다에 넣고, 푸시 글은 `push_text.py` 표에 둡니다.
  - 운영에 `FOMS_PUSH_P1_TYPES` 환경변수가 있으면 목록을 통째로 덮어쓰므로, 승격 때 그 값에도 더해야 합니다(Railway web · WORKER · SIDEFX 확인).
  - 누르면 `/erp/my-installer-pay?month=YYYY-MM&ask=<id>` 로 가서 그 줄의 답을 펼칩니다. 폰 줄 아래에 '답 옴' 표시와 답 글이 보입니다.
- 정산 화면: `static/js/settlement/installer-pay-url.js` 가 이미 `ip_month` · `ip_open` 을 읽어 상세 창을 엽니다(`urlAfterLoad` 62-72줄). 여기에 `ip_ask` 를 더해, 창이 열리면 그 줄로 내려가 노랗게 비추고 문의 상자를 펼칩니다.
- 상세 창 위에 '기사님 문의 N건' 띠, 그 줄 아래 문의 상자([처리 끝], [자수 고치기] = 지금 고치는 창 열기, [기사님께 전화]).
- 처리 안 된 문의가 있는 기사님에게 '확인 끝'을 누르면 한 번 더 묻습니다.

### 3.6 들어오는 길 — 시안 ⑥ `screen6` 421, `overlay6` 427

- 서랍 '내 시공비'는 지금 그대로.
- 시공 홈(`templates/construction/partials/mobile_home.html`) 94줄 '☰ 전체 목록으로 보기'와 95줄 휴무 신청 단추 사이에 이번 달 칸 하나: 지금까지 받으실 돈 + 상태 배지, 누르면 ①. 계정이 붙은 기사님에게만 보입니다.

### 3.7 사무실 전화번호 · 돈 드리는 날 — 시안 ⑦ `pc7`

사장님 답(2026-12-19): 전화번호는 "⑦ 칸 안에 번호 칸 하나 (추천)", 지급일은 "설정에서 사무실이 정함".

- 설정 키 `office_phone`(글, 비면 폰의 [사무실에 전화하기] 단추를 숨김) · `pay_day`(1~31 정수, 비거나 범위 밖이면 없음).
- 폰 단계 칸 넷째 칸: `pay_day` 가 있으면 "돈 드림 · 매달 N일", 없으면 "돈 드림"만.

### 3.8 가불 — 시안 ⑨ `pc9`, 폰 ①② 이번 달 내역

사장님 답(2026-12-19): 지급일은 "보통 정해 져 있는데, 가끔 기사들이 가불을 하는 경우도 있음", 가불은 "이번에 같이 넣기".

- 저장: `installer_pay_entry` 에 종류 `ADVANCE` 를 더합니다(날짜 · 금액 · 메모). 새 표는 만들지 않습니다.
- PC: 기사님 상세 창 위 [가불 적기] → 드린 날 · 금액 · 메모. 그 날짜 줄에 '가불' 줄, 금액 줄에 가불 · 남은 실지급액.
- 폰: 공개 수준과 상관없이 "가불 · 12/08 − 금액" 줄과 "남은 받으실 돈". 맨 위 큰 숫자도 가불을 뺀 금액. 메모는 폰에 내보내지 않습니다(사장님 답 "날짜와 금액만 (추천)").
- 셈 규칙(사장님 답 2026-12-19 "이대로 좋음 (추천)"): 세금은 가불 빼기 전 합계로 셉니다 · 가불은 드린 날이 든 달의 실지급액에서 뺍니다 · 넘치면 그 달 0원, 남은 가불은 다음 달에서 뺍니다 · 적거나 지우면 그 기사님 '확인 끝'이 풀립니다 · 마감한 달에는 못 적습니다.
- 시험: 세금이 가불 전 합계로 나오는지, 넘친 가불이 다음 달로 가는지, basic 공개 수준에서도 가불 줄이 보이고 메모는 안 나가는지, 마감 달에 적기가 막히는지.

### 3.9 만들며 정한 것 (사장님 답 2026-12-19)

- 5자 채움 줄: "날마다 한 줄 (추천)" — 계산이 하루치를 한 줄로 합치고 고침도 그 한 줄이라, 폰도 PC 처럼 날마다 한 줄. 설명 글에 몇 집을 채웠는지 적는다(시안 ③은 집마다였음).
- 넘긴 가불: "안내 한 줄 더함 (추천)" — 남은 가불이 다음 달로 넘어가면 '남은 받으실 돈' 아래에 "남은 가불 N원은 다음 달 시공비에서 뺍니다."
- 계정 잇기: "시공팀 계정만 잇게 막기 (추천)" — 설정에서 시공팀이 아닌 계정을 기사님에 이으면 저장을 막고 "시공팀 계정만 이을 수 있습니다."
- 화면 글은 합니다체(시안의 사유 칩 해요체는 합니다체로 바꾼다).

## 4. 안 하는 것

- 기사님이 자기 금액을 직접 고치기.
- 고객 이름 · 주소 · 전화 보이기.
- 기사님마다 다른 공개 수준(사장님 답이 "하나로 정할 수 있게"라서 모두 같게).
- 회계 쪽 문의 알림의 폰 푸시(화면 알림만). 기사님 쪽 답 알림은 푸시로 갑니다.

## 5. 시험

- 공개 수준 'basic' 이면 응답 HTML 에 단가 · 나누기 전 자수 · 세금 줄 글자가 없다(서버에서 빠지는지).
- 'all' 이면 셋 다 있다.
- 마감 전 달도 숫자가 나온다. 마감한 달은 사본 숫자 그대로다.
- 계정이 안 붙은 사람 · 다른 기사님 이름으로 문의 보내기 → 403.
- 문의 보내면 회계팀 알림 1건, 주소가 `ip_open` · `ip_ask` 를 담는다. 시공팀 · 영업에게는 안 간다.
- `normalize_settings` 가 `phone_visibility` 를 지킨다, 엉뚱한 값은 처음 값 'all'.
- 래칫: JS 300줄, 인라인 스타일(`test_inline_style_ratchet`), 정산 템플릿 인라인 스타일 시험.
- 시안과 실제 화면을 Playwright 로 나란히 찍어 맞춰 봅니다(폰 390, PC 1600, 탭마다).

## 6. 아직 남은 것

없음.
