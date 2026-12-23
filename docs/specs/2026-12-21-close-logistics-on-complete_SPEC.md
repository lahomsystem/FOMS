# 완료되면 '설치예정 · 출고 대기' 표시도 닫는다 (2026-12-21)

## 무슨 일이 있었나
- <가림> 님 주문(6367)은 12-18 에 기사님이 사진 9장 · 서명까지 받고 시공 완료를 눌렀다. 단계(workflow.stage)는 '완료'가 됐는데, 상태 칸(orders.status)은 '설치예정(SCHEDULED)'으로 남았다. 완료 탭은 상태 칸으로 거르므로 이 집이 빠졌다.
- 운영 기록(order_field_changes, path=status): 12-03 실측 · 지방 보드 체크리스트가 다 차서 상태 칸에 SCHEDULED 를 바로 썼다(`/api/update_order_field`, `foms/api/orders/field_update.py:964`). 이 길은 상태 칸만 쓰고 단계와 `shipment.logistics_status` 는 그대로 둔다.
- 상태 칸은 `legacy_status_projection` 이 `DELETED > ON_HOLD > AS > 물류 > 본 흐름` 순서로 다시 계산한다. `logistics_status` 가 비면 옛 상태 칸 글로 물류 겹을 읽는다(`foms/services/orders/state_axes.py:152`). 그래서 SCHEDULED 가 자기 자신을 붙잡아, 본 흐름이 완료가 돼도 계속 SCHEDULED 로 계산된다.
- 지방 완료만 이 겹을 닫는다(`foms/services/orders/cs_complete_service.py:253 _finish_regional_logistics`, 328줄 `if regional:`). 일반 완료 · 시공 완료에는 없다.

## 같은 꼴로 묶인 주문 (운영 12-21)
| 주문 | 상태 칸 | 단계 | 바뀐 날 |
|---|---|---|---|
| 6367 <가림> | SCHEDULED | 완료 | 12-03 |
| 6448 | SCHEDULED | 생산 | 12-17 |
| 6492 | SCHEDULED | 시공 | 12-17 |
| 5376 | SCHEDULED | 도면 | 09-23 |
| 6223 | SHIPPED_PENDING | 도면 | 11-23 |

진행 중인 네 건은 지금 고칠 필요가 없다. 아래 1번이 들어가면 완료를 누를 때 저절로 풀린다.

## 고칠 것
1. **본 흐름이 '완료'로 갈 때는 지방이든 아니든 물류 겹을 정식 전이로 닫는다.** `_finish_regional_logistics` 를 모든 완료(CS 완료 · 시공 완료 · 기사님 폰 완료)에서 부른다. `logistics_status="NONE"` 이 박히면 상태 칸이 '완료'로 계산된다. 진행 중 단계 이동에서는 닫지 않는다(진행 중인 집의 '설치예정' 표시는 그대로).
2. **6367 한 건 바로잡기.** 같은 정식 전이(`SET_LOGISTICS_STATUS`, SCHEDULED → NONE)를 한 번 돌린다. 이벤트가 남고, 상태 칸은 계산으로 '완료'가 된다. 운영 쓰기라 사장님 승인 뒤 운영 승인 절차로 돌린다.
3. 시험: 상태 칸이 SCHEDULED · SHIPPED_PENDING 인 일반 주문을 시공 완료 · CS 완료하면 상태 칸이 COMPLETED, 완료 탭에 보인다.

## 다른 화면 영향
- 실측 대시보드(`foms/web/measurement/dashboard.py` 807 · 1028 · 1144줄)의 '설치예정' 칸에서 완료된 집이 빠진다. 원래 의도대로다.
- 달력(`foms/api/orders/calendar.py`)에서 완료된 집이 '완료' 색으로 바뀐다.

## 이번에 하지 않는 것
- 보드 체크리스트가 상태 칸을 바로 쓰는 길을 정식 전이로 바꾸는 일. 이벤트를 남기는 개선일 뿐 이번 고장의 원인은 아니다. 필요하면 따로 한다.

## 고친 자리 (12-21 사장님 승인 뒤)
- 완료로 가는 네 길(CS 완료 · 지방 완료 · 관리자 강제 완료, 시공 완료 두 화면, 시공 끝 + AS 접수)이 모두 `apply_cs_complete_side_effects` 를 거친다. 그 첫 줄에서 `_close_logistics_on_complete`(옛 `_finish_regional_logistics`)를 부른다. 지방 전용 호출은 지웠다.
- 시험 `tests/domains/test_complete_closes_logistics.py` — 고치기 전 코드에서 3건 실패, 고친 뒤 통과. 물류 겹이 없던 주문과 보류로 막힌 주문은 물류 전이가 남지 않는다(음성 대조군).
