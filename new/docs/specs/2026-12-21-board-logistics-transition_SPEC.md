# 보드 체크리스트가 '설치예정'을 정식 절차로 쓰게 하기 (설계서, 2026-12-21)

상태: **승인됨(2026-12-21)** — 여쭐 것 답: ① 완료 주문은 막기 ② 보류 주문은 예전 방식 그대로. 지방 보드 완료 칸의 상차일 저장은 상태를 다시 쓰지 않는다.

## 왜

- 12-21 <가림>(#6367)이 시공을 끝냈는데 완료 탭에 안 떴다. 실측 · 지방 보드 체크리스트가 상태 칸에
  '설치예정(SCHEDULED)'을 바로 써 놓았고, 완료 처리가 그 표시를 닫지 않아 상태가 SCHEDULED 로 남았다.
- 완료가 표시를 닫는 쪽은 이미 고쳐 운영에 올렸다(PR #1321, `close_logistics_on_complete`).
- 남은 문제: 보드가 여전히 상태 칸을 바로 쓴다. 그래서 (1) 주문 기록에 누가 언제 바꿨는지가 안 남고,
  (2) 본 단계를 바꾸는 저장이 표시를 남겨 두면 다음 계산에서 SCHEDULED 가 되살아난다.

## 지금 상태 칸을 바로 쓰는 곳

| 화면 | 자리 | 쓰는 값 |
|---|---|---|
| 실측 보드 | `templates/measurement/self_measurement_dashboard.html:912` · `:915` · `:1161-1172` → `:1192` | 체크 = SCHEDULED, 체크 해제 = MEASURED |
| 지방 보드 | `templates/measurement/regional_dashboard.html:1418` · `:1424` · `:1451-1452` | 체크 = SCHEDULED, 해제 = MEASURED, 출고일 저장마다 지난 날 = SCHEDULED · 아니면 SHIPPED_PENDING |
| 수도권 보드 | `templates/measurement/metropolitan_dashboard.html:1365` → `/api/update_order_status` | 상태 고르기 |
| 주문 목록 | `orders/index.html:661,668` → `/api/bulk_update_order_status` | 여러 건 한꺼번에 |

서버에서 받는 곳: `foms/api/orders/field_update.py:964`, `foms/api/orders/status.py:450`, `status.py:750`.

## 고치는 방법

1. **물류 값은 전환 엔진으로** — `foms/api/orders/status.py` 에 `should_canonicalize_logistics_status`
   (ERP 주문이고, 값이 물류 값(NONE 제외)이고, 보류 · AS · 삭제가 아닐 때)와 `apply_canonical_logistics` 를 둔다.
   세 받는 곳이 이 판정에 걸리면 상태 칸을 바로 쓰지 않고 `SET_LOGISTICS_STATUS` 를 부른다.
   - 같은 값이면 아무것도 안 한다(출고일 저장마다 기록이 쌓이는 것을 막는다).
   - 체크 해제(MEASURED)도 물류 값이라 SCHEDULED→MEASURED 전환으로 남는다.
2. **본 단계를 바꿀 때는 표시를 먼저 닫는다** — 본 단계 쓰기 앞(`field_update.py:922`, `status.py:437`,
   `status.py:724`)과 `foms/api/orders/stage_override.py:402`(또는 services 쪽 — 만들 때 확인), `foms/web/orders/listing.py:662`, `foms/web/orders/edit.py:737` 에서
   물류 표시를 NONE 으로 닫은 뒤 본 단계를 쓴다. 안 그러면 SCHEDULED 가 되살아난다.
3. **옛 화면 저장이 표시를 되살리지 못하게** — `foms/api/erp_orders_structured.py:502` 의 `_SHIPMENT_SERVER_OWNED_KEYS` 에
   `logistics_status` 를 넣는다. 오래 열어 둔 주문 수정 화면을 저장해도 물류 표시는 서버 값이 이긴다.
4. 화면(JS)은 바꾸지 않는다. 보내는 값은 그대로이고 서버가 받는 방식만 바뀐다.

## 시험

- 새 시험: 보드 체크 → 주문 기록에 LOGISTICS_STATUS_CHANGED 1건 · 같은 값 두 번 → 기록 1건 그대로(대조군) ·
  체크 해제 → MEASURED · 표시가 있는 주문의 본 단계 변경 → 상태가 SCHEDULED 로 안 돌아감 ·
  보류 · AS 주문은 예전 방식 그대로(대조군) · 옛 화면 저장이 표시를 되살리지 못함.
- 고칠 시험: `test_status_write_logistics_keeps_stage.py:95,139`, `test_logistics_dashboard_status.py:94`.
- 쓰기 길 목록(인벤토리) 새로 고침.

## 기존 데이터

- 운영에서 완료됐는데 표시가 남은 주문은 12-21 에 `tools/ops/close_completed_logistics.py` 로 정리했다(#6367 한 건).
- #6448 · #6492 · #5376 · #6223 은 진행 중이라 손대지 않는다.

## 위험

- 놓친 쓰기 길 — 서버 받는 곳 세 군데에서 막으니 화면을 다 못 찾아도 기록은 남는다.
- 기록 늘어남 — 같은 값이면 쓰지 않는 장치로 막는다. 물류 알림은 기록만 하고 받는 곳이 없어 밖으로 나가는 알림은 없다.

## 사장님께 여쭐 것

1. 완료된 주문에 보드에서 '설치예정'이 다시 찍히면 막을까요? (추천: 막는다 — 완료 탭에서 또 사라진다)
2. 보류 중인 주문은 예전 방식 그대로 둘까요? (추천: 그대로 — 보류가 풀릴 때 따로 다룬다)
