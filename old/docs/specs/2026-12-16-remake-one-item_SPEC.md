# 재시공(장 하나만 다시 만들기) 설계서

- 날짜: 2026-12-16 · 상태: 사장님 승인 대기
- 시안(정본, 이대로 만든다): 캔버스 https://claude.ai/artifact/M1fYGon3jsBS6WM4wKwUrN
  - 파일 폴더 `C:\Users\USER\AppData\Local\Temp\claude\s\568054000956\scratchpad\remake-mock\project\`
  - Main(0. 전체 흐름) · PhoneReport(1. 기사님 접수) · DrawingQueue(2. 도면팀) · FactoryTablet(3. 공장) · ShipmentPC(4. 출고) · PhoneRevisit(5. 재방문 카드) · InstallerPay(6. 시공비 정산)

## 사장님 원문
"시공을 나갔는데, 장을 잘못 제작 해서 장을 재 제작 해야 되는 경우가 있어 / 이런 경우 > 도면에서 도면을 다시 만들고 > 출고 스케쥴에 올려서 다시 시공자 지정 해서 나가야 되는데 / 1. 시공자가 휴대폰에서 어떻게 접수? / 2. 어떤 workflow process를 거쳐야 될까? / 목업으로 만들어 봐 > FOMS UI 그대로 적용 해서"

## 사장님 결정(질문 창 답 원문)
- 범위: "그 장만 다시 만들기 (추천)" · 이름: "재시공 으로 하자" · "왜 다시 만드나요에 모름 도 추가" · 모름 → 도면팀 판단 설명: "그대로 두기 (추천)" · 다음: "이대로 만들기"
- 접수 단추: "새 단추 따로 (추천)" — [재시공 접수]를 [시공 불가] 옆에 두고, [시공 불가]는 현장 문제(벽 · 바닥) 전용으로 남긴다.
- 공장: "공장이 곧 쓸 건데, 2027년 1월 2일 부터 사용 예정" → "공장은 2027년 1월 중으로 사용 예정, 접수 때부터 잡게 일단 해" — 출고는 접수 때부터 재방문 날짜를 잡는다. 공장 [제작 시작] [제작 완료]는 진행 표시이고 막지 않는다.
- 출고 화면: "맨 위 재시공 묶음 (추천)"
- 시공비: "확인 필요 없이 > 기사들 정산 내역 리스트에 다 띄워 놓고 그 리스트에서 한번에 보는게 어때?" → 비교 시안(InstallerPay) 뒤 "목록에서 그때마다 정하기 (추천)" — 재방문 줄은 기사님 내역 목록에 날짜 순서로 '재시공' 줄로 들어가고, 금액 칸 + [정하기]로 정한다. 정하기 전에는 합계에 넣지 않는다. 운임은 센다. 처음 시공비 · 처음 시공자는 그대로.
- 출고 알림: "ERP 알림으로 (추천)" — 출고 담당에게 ERP 알림. 도면방에는 "재시공 접수 · 고객 이름 · 장 이름"까지만. 시공팀에는 알림을 보내지 않는다(사장님 "그냥 시공팀은 알람을 안 받게 하자").

## 1. 지금 코드 (조사 결과)
- [시공 불가](`foms/api/construction/orders.py:684`)와 공장 [수정 제작](`foms/api/production/orders.py:704`)은 주문 전체를 앞 단계로 되돌린다 → 재시공에 쓰지 않는다.
- 단계는 두고 방문만 닫는 선례: `foms/api/construction/visit_fail.py`.
- AS 는 단계와 따로 도는 축(`sd['as_lifecycle']` + `orders.as_axis_status` 부분 색인, `as_cycle_service.py`) → 같은 꼴로 재시공 축을 세운다.
- 시공 단계에서도 도면 한 장씩 고치기가 된다(`foms/services/orders/drawing_fix.py`).
- 밤 자동 완료(`tools/ops/bulk_complete_past_construction_core.py`)에 재시공 건너뛰기가 없다 → 반드시 더한다.

## 2. 고른 길
주문 단계는 시공 그대로 두고 `structured_data['remake']`(회차 목록) + 평면 칸 `orders.remake_status`(부분 색인)로 재시공 축을 돌린다. 재방문 날짜는 재시공 건 안에 두고 일정 종류 `remake_visit` 로 내보낸다. 재방문 시공자는 AS 선례대로 본 시공자를 `shipment.main_installers` 에 기억한 뒤 출고 저장 때 시공자 칸에 쓴다.

버린 길: AS 회차에 넣기(정산 · 화면이 다름), 지금 [시공 불가] · [수정 제작] 쓰기(주문 전체가 되돌아감), 재방문 날을 시공일 칸에 얹기(처음 시공비가 재방문 날 · 기사로 옮겨 감).

## 3. 데이터
- `sd['remake'] = {current_cycle_id, cycles:[{cycle_id, no, status, opened_at, opened_by, items[{uid,index,name,spec}], reason(make|drawing|measure|unknown), decided_reason, route, note, photo_ids, rest_installed, first_installers, fix_idents, visit{date,time,workers,set_by,set_at}, pay{amount,set_by,set_at}, transitions[]}]}`
- `remake` 를 `_OPERATIONAL_TOP_LEVEL_KEYS`(`foms/api/erp_orders_structured.py:248`)에 올려 폼 저장이 덮지 못하게 한다.
- 마이그레이션 1건: `orders.remake_status` String(16) nullable + 부분 색인. 열린 건만 값이 있다.
- 회차 "재시공 N회": 취소되지 않은 건의 차례 번호. 한 주문에 열린 건은 하나(또 접수하면 409).
- 상태: RECEIVED(재시공 접수) → DRAWING_FIX(도면 고치는 중) 또는 TO_FACTORY(제작 대기) → MAKING(제작 중) → MADE(제작 완료) → 재방문 [시공 완료]로 닫힘(NULL). 재방문 날짜 · 시공자는 상태와 따로 언제든 잡는다.

## 4. API (새 Blueprint, `{'success','data','error'}`, 멱등 열쇠)
| 누가 | 경로 | 권한 · 막힘 |
|---|---|---|
| 기사님 시트 열기 | `GET /api/orders/<id>/remake/form` | 배정된 시공자 |
| 기사님 사진 | `POST /api/orders/<id>/remake/photos` | 같음 |
| 기사님 [재시공 접수] | `POST /api/orders/<id>/remake` | 시공 단계가 아니면 · 열린 재시공 · 열린 AS · 보류면 409, 장 · 까닭 비면 400 |
| 도면팀 두 단추 | `POST /api/orders/<id>/remake/decide` | 도면 [수정 시작] 권한, RECEIVED 아니면 409 |
| 공장 두 단추 | `POST /api/orders/<id>/remake/make` | 생산 쓰기 권한, 순서 틀리면 409 |
| 출고 [저장] | `POST /api/orders/<id>/remake/visit` | 출고 쓰기 권한 |
| 정산 [정하기] | `POST /api/installer-pay/remake-line` | 정산 권한 |
| 기사님 재방문 [시공 완료] | 지금 `construction/complete` | 재방문 날짜 · 시공자가 잡혀 있어야 함 |

접수가 하는 일: 지금 방문 줄 닫기(나머지 설치 = VISITED, 전부 못 함 = REWORKED), 본 시공자 기억, 건 열기. 도면 고치기는 지금 [수정 시작] 길을 쓰고, 고친 장을 전달해 막힘이 모두 풀리면 TO_FACTORY. 고객컨펌은 다시 받지 않는다.

알림(커밋 뒤, 실패해도 본 쓰기는 그대로): 접수 → 도면방 + 담당 개인방(고객 이름 · 장 이름만) · 출고 담당 ERP 알림. 공장으로 넘어감 → 반장 ERP 알림. 제작 완료 → 출고 담당 ERP 알림. 시공팀 0건.

## 5. 맞물리는 곳
- [시공 완료] 문지기에 `REMAKE_OPEN`(재방문 미정이면 막음), 재방문 완료가 건을 닫고 주문을 완료로.
- 밤 자동 완료 · [시공 불가] · 기사님 [AS 접수] · 공장 [수정 제작]: 재시공 열려 있으면 건너뜀 / 409.
- 주문 취소 시 재시공 건도 닫음.
- 일정: `order_date_sync` 가 `remake_visit` 줄을 냄. 폰 첫 화면 · 출고 표가 읽음. 출고 집계 캐시 열쇠 올림.
- 정산: 재방문 줄을 기사님 내역 목록에 넣는다(InstallerPay 시안). 금액은 `pay.amount` 가 있을 때만 합계에 든다. 운임 셈에는 든다.
- 정산 덧붙임(사장님 2026-12-21 "재시공 1건의 경우 원 시공비의 절반을 정산 해 줘야 한다 / 따라서 해당 일의 정산 내역에 전부 표기가 되야 한다"): 재시공으로 접수된 품목은 처음 시공한 날 시공비를 절반만 센다(자수 · 줄은 그대로, 줄에 "재시공이라 절반"). 취소된 접수는 다시 전액. 재방문 날 금액은 그대로 담당이 [정하기](질문 창 답 "담당이 정하기"). 코드 `remake_lines.remake_item_keys` · `lines.add_line`, 시험 `tests/domains/test_remake_pay_half_first_day.py`.
- 스위치 `FOMS_REMAKE_ENABLED`(기본 꺼짐, web · WORKER · FOMS-cron 같은 값). 꺼지면 화면이 지금과 같다. 켜는 것은 밤 자동 완료 막기가 들어간 뒤.

## 6. 화면 (시안 줄 그대로)
- 기사님 접수 시트: PhoneReport 23-65줄 → 새 `templates/construction/partials/remake_report_sheet.html` + `static/js/construction/foms-remake-report.js`. 여는 단추는 `mobile_site_card.html:75`, `mobile_site_detail.html:158-161` 의 [시공 불가] 옆. 사진 칸은 AS 완료 칸 부품(여러 장 · `data-foms-no-capture`).
- 재방문 카드: PhoneRevisit 21-37줄 → `foms/services/construction/phone_home.py`, `mobile_site_card.html`. [시공 완료]는 지금 완료 창.
- 도면팀: DrawingQueue 21-54줄 → `workbench_board_b4.html`(칩), 새 `workbench_remake_card.html`, 새 `static/js/drawing/workbench-remake.js`.
- 공장 태블릿: FactoryTablet 17-43줄 → `home_body.html`(칩), 새 `home_remake.html`, `foms/services/production/remake_rows.py`, 새 `foms-production-remake.js`. 영어 보기 글 포함.
- 출고 PC: ShipmentPC 22-47줄 → 화면 맨 위 새 `remake_board.html`(include 한 줄) + 새 `shipment-remake.js`. 날짜가 잡히면 그날 표에도 '재시공 방문'.
- 시공비 정산: InstallerPay [바뀐 뒤] → 내역 창 재시공 줄, 시공자 표 [재시공 1건], 머리 [재시공 금액 정하기 N건].
- 기록: Main 66-69줄 → `order_event_display.py` 한 줄.
- 색 · 글자는 `erp-pro.css` 등 CSS 파일(인라인 금지), 글자 크기 `calc(Npx * var(--foms-fs, 1))`, 모바일 셸은 `layout_head.html` 까지.

## 7. 시안과 다른 곳
1. 시안의 메뉴 줄 · 다른 칩 숫자는 그림용 — 실제 화면 칩 · 탭에 맞추고 재시공 칩은 1건 이상일 때만.
2. 공장 카드 "재방문 희망 12/19"는 출고가 날짜를 잡았을 때만 보인다.
3. 재방문 카드에 [시공 시작]이 없음 — [시공 완료] 한 번에 방문 줄을 열고 완료 창을 띄운다.
4. 잘못 접수한 건 취소: 도면팀이 정하기 전(접수됨)이면 폰 카드 · 현장 상세의 [재시공 취소 · AS 접수]로 취소하고 바로 AS 접수 창을 연다(사장님 2026-12-21, `POST /api/orders/<id>/remake/cancel`). 취소는 접수 때 닫은 방문 줄(완료 사진 · 서명)을 되살린다. 정한 뒤에는 사무실이 서비스 함수로 정리한다.

## 8. 일꾼 순서 (같은 파일 둘이 안 고침)
E0 먼저 확인(Explore) → U0a 자료 · 서비스 · 마이그레이션 → U0b 문지기 · 일정 · 밤 자동 완료 → U0c API · 등재 · 매니페스트 → U1 기사님 폰 · U2 도면 · U3 공장 · U4 출고 · U5 정산 · U6 알림 · 기록(나란히) → U7 검토(Opus) + 시안 7장 나란히 찍어 맞추기.

## 9. 위험
- 밤 자동 완료 막기 전에 켜면 재시공 열린 주문이 완료로 닫힌다.
- 스테이징 도면방은 운영 실제 방 — 알림 시험은 로컬 준비물 서버.
- 줄 수 래칫이 꽉 찬 파일(`dashboard.js`, `shipment-dashboard.js`, `dashboard_main.html`)에는 새 파일 + include 한 줄.
- 운영 승격 때 마이그레이션 · web · WORKER 같이.
