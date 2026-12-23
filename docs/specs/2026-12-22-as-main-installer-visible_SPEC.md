# AS 를 접수해도 본 시공자는 남고, AS 기사는 따로 정하고, 이력은 끊기지 않게

- 날짜: 2026-12-22 · 상태: 운영 반영(#1380, 2026-12-23) · 옛 자료 채우기(U9)는 2026-12-23 목록을 보신 뒤 "둘 다 그대로 두기"로 정하셔서 채우지 않는다 · AS 완료 권한은 2026-12-23 "담당 기사와 사무실만"으로 정해져 2026-12-16 "시공팀 누구나"를 바꿨다
- 등급: 코어 변경(주문 JSON · AS 접수 API · 완료 탭) — 설계 → 승인 → 구현
- 앞선 설계서와의 관계
  - `docs/specs/2026-12-15-as-main-installer-and-as-pay_SPEC.md` — 본 시공자 칸을 만든 설계. 그 §3 의 "AS 접수가 시공자 칸을 비우는 규칙은 안 바꾼다"를 이번에 바꾼다(AS 기사를 고르면 비우는 대신 그 이름을 넣는다). 돈 셈 규칙(§2.3 · §2.4)은 안 바꾼다.
  - `docs/specs/2026-12-16-as-installer-as-tab_SPEC.md` §6 — 완료 탭에 AS 방문을 날짜별로 보이는 설계. 이번 설계는 그 위에 얹는다.
- 다른 창과 겹치는 파일: 카드 `w-1221-dc77a1e5` 가 `completion-as-visit.js` · `completion-desk.js` · `completion-feed.js` · `completion_scripts.html` 을 고치는 중일 수 있다(그 카드에는 지시 글이 없어 범위를 직접 확인하지 못했다). 완료 탭 단위(§8 의 U1 · U7)는 그 카드가 끝난 뒤에 시작한다.
- 시안: 없다(새 화면이 아니라 있는 화면에 칸 · 줄을 더하는 일). 그래서 시안 비교 보고서도 없다.

## 0. 사장님 말씀(글자 그대로)

1. "(고객 이름 가림, #6432)이 완료 탭에 안떠"
2. "메인 시공자는 as 접수를 해도 빠지면 안 돼. 원래 시공자는 그대로 있고, as 접수 시에는 별도 지정 할 수 있어야 되며, 이어 받은 시공자가 계속 남아 있어야 돼 / workflow 및 처리 process 확인 해 봐"
3. 질문 창 답 — 고치는 방법: "보이는 곳 넓히기(추천)"(원래 시공자는 "본 시공자" 칸에 이미 남아 있으니, 주문 화면과 AS 탭에 "본 시공자"와 "AS 기사"를 나란히 보여 줍니다. AS 접수 창에는 AS 기사를 고르는 칸을 넣습니다. AS 마다 어느 기사가 나갔는지도 기록으로 남깁니다. 정산과 출고 화면은 지금처럼 그대로.) 에 덧붙이신 말: "1+ 시공 완료 후 as 접수 후에도 본 시공자의 본 시공일 완료 탭에는 시공 완료 사진이 보여야 돼"
4. 질문 창 답 — "이어받은 시공자"의 뜻: "둘 다"(AS 를 접수한 기사와 AS 에 나간 기사를 모두 기록에 남긴다)
5. "최초 :  고동일 > AS : 이기복 > AS : 김대수 이런 히스토리도 남아야 돼"
6. "그리고 각 각 완료/ 미완료 내역은 사진을 올리기 때문에 완료탭 당일에 다 보여 줘야 돼"

## 1. 지금 무슨 일이 일어나나 (코드로 확인한 사실)

### 1.1 주문 #6432 에서 일어난 일

| 차례 | 한 일 | 그 결과 |
|---|---|---|
| 1 | 12-21 본 시공자가 시공 완료 서명 | 주문이 완료 단계로 닫힘 |
| 2 | 1분 뒤 같은 기사가 AS 접수 | 이미 닫힌 주문이라 "칸 유지" 조건(`keep_workers`)에 안 걸림 → 시공자 칸 `["본 시공자"] → []`. 본 시공자 칸 `main_installers` 와 `main_installers_until=2026-12-21` 은 남음. 방문 날짜는 없음 |
| 3 | 완료 탭을 엶 | 서버 목록에는 들어 있다(내 일 판정 `is_order_related_to_user` · `build_mine_sql_filter` 가 본 시공자 칸을 이미 본다 — `foms/services/erp_permissions.py` 211 · 337줄). 빠지는 곳은 화면 |

화면이 이 집을 거르는 곳은 세 군데다.

- `static/js/cs/completion-feed.js` 의 `mainFinished` — 상태가 완료 · CS 일 때만 참. AS 접수 집은 12-21 결정(5d8171315)으로 빠졌다 → PC 완료 칸과 관리자 폰 완료에서 사라짐.
- 같은 파일 `isDone` — 기사 폰 [끝남]은 다 끝난 집만 → 사라짐. 기사 [오늘] 카드는 시공일이 오늘인 날에만 보이고 이튿날부터는 없다.
- `static/js/cs/completion-desk.js` 의 `deskAs` — 열린 AS 는 방문 날짜(`as_visit_date`)가 고른 날 안에 있을 때만 → 방문 날짜가 없으니 AS 칸에서도 사라짐.

그래서 이 집은 12-22 부터 완료 탭 어느 칸에도 없다. 자료가 지워진 것은 아니다.

### 1.2 칸 셋의 뜻과 지금 기록되는 것

| 칸 | 뜻 | 지금 |
|---|---|---|
| 시공자 칸 `shipment.construction_workers` | 지금 이 집을 맡은 사람(AS 중이면 AS 기사). 읽는 곳이 서른 군데쯤 | 닫힌 주문에 AS 를 접수하면 비운다(`register_as_cycle`). 뜻은 이번에도 안 바꾼다 |
| 본 시공자 칸 `shipment.main_installers`(+ `main_item_workers` · `main_installers_until`) | 본 시공을 한 사람 | 접수가 칸을 처음 비울 때 한 번 적힌다(`remember_main`). 접수 뒤 기사를 바꿀 때도 채운다(`keep_main_on_change`). 화면에는 출고 화면에만 보인다 — 주문 화면 · AS 탭 템플릿과 JS 에는 이 칸을 읽는 곳이 없다 |
| AS 차수 `as_lifecycle.cycles[]` | AS 한 번(접수 ~ 완료) | 접수한 사람은 `opened_by`(사용자 id 만, 이름 없음). 접수 전 시공자 칸은 `pre_register.construction_workers.before`. AS 기사 이름을 적는 칸은 없다 |
| AS 기록 `shipment.as_log[]` | 접수 · 처리 · 판정 글 | 접수 줄에 `by` · `cycle_id`, 처리 줄(`completion`)에 `by` · `round` · `cycle_id` 와 사진 묶음, 판정 줄(`verdict`)에 완결 · 미결 |

### 1.3 흐름에서 이름이 끊기는 곳

- 접수 창에 AS 기사를 고르는 칸이 없다. 접수 API 의 `construction_worker_name` 인자는 2026-11-23 부터 쓰지 않는 채로 남아 있다.
- 접수 뒤 기사를 바꾸는 길 세 곳(AS 탭 칸 고치기 `foms/api/orders/field_update.py` 1030줄쯤, 출고 화면 `foms/services/shipment/writer.py` 215줄, 주문 화면 저장 `foms/api/erp_orders_structured.py` 262줄) 모두 시공자 칸만 덮어쓴다. 차수 기록에는 아무것도 안 남는다.
- 그래서 1차 AS 기사 이름은 2차 AS 가 접수돼 칸이 비워질 때 2차의 `pre_register...before` 에 우연히 남을 뿐이고, 한 차수 안에서 바뀐 이름은 변경 원장(`order_field_changes`)에만 있다.
- AS 완료(`complete_as_cycle`)는 시공자 칸을 건드리지 않는다(총괄이 확인해 준 사실).

### 1.4 날마다 한 일 가운데 완료 탭에 안 보이는 것

| 한 일 | 기록이 있는 곳 | 지금 완료 탭 | 숨는 까닭 |
|---|---|---|---|
| 본 시공 완료 | `OrderConstructionAttempt.completed_at` · 시공 사진 · 서명 | 주문 상태가 완료 · CS 일 때만 | 줄이 "지금 상태"에 매여 있다. AS 가 접수되면 줄이 사라진다 |
| AS 완결 · 미결(AS 담당 판정) | `as_log` 판정 줄 + 그 회차 처리 줄의 사진 | 날짜별로 보임(`as_visits`) | 본 시공자에게는 남이 나간 AS 줄이 안 보인다(`can_see_visit`) |
| 기사가 누른 [AS 처리 완료] | `as_log` 처리 줄(`foms/api/cs/as_installer_done.py`) | 주문이 AS 완료인 동안만 | 판정 줄을 안 남겨 `as_visits` 에 줄이 안 생긴다. 다음 AS 가 접수되면 사라진다 |
| 사무실이 완료일만 적어 끝낸 AS | 차수 `completed_date`(`complete_as_cycle`) | 주문이 AS 완료인 동안만 | `as_log` 에 기록이 없다. 다음 AS 가 접수되면 사라진다 |
| 본 시공을 일부만 끝낸 날 | `item_construction_done`(제품별 날짜 · 누가) | 없음 | 주문이 아직 시공 단계라 완료 탭 목록(`_completion_base_query`)에 아예 안 실린다 |
| 시공하러 갔다 못 한 날 | `construction_fail_history` | 없음 | 위와 같다 |
| AS 접수(방문 날짜 미정) | 차수 `received_date` | 없음 | 12-21 결정(87168bc84)으로 AS 칸은 그날 방문한 AS 만 |

## 2. 완료 기준 (사장님 말씀마다 하나)

| 번호 | 사장님 말씀 | 끝났다고 볼 기준 — 전부 시험으로 잰다 |
|---|---|---|
| C1 | "(고객 이름 가림, #6432)이 완료 탭에 안떠" | 시공 완료 뒤 AS 가 접수되고 방문 날짜가 없는 주문이 ① PC 완료 칸의 본 시공일 ② 본 시공자 폰 [끝남]의 본 시공일 ③ 관리자 폰 완료에 "시공 완료" 줄로 보인다. 시공 사진 · 서명이 함께 보이고 "AS 접수" 배지가 붙는다 |
| C2 | "메인 시공자는 as 접수를 해도 빠지면 안 돼. 원래 시공자는 그대로 있고" | 어느 접수 창에서 접수하든, AS 기사를 고르든 안 고르든, 접수 직후 본 시공자 칸이 접수 전 시공자 칸과 같다. 두 번째 · 세 번째 접수에도 안 바뀐다. 주문 화면 · AS 탭 · 기사 폰 AS 상세에 "본 시공자" 이름이 보인다 |
| C3 | "as 접수 시에는 별도 지정 할 수 있어야 되며" | 접수 창 다섯 곳(§5.2)에 "AS 기사" 칸이 있다. 고른 이름이 접수 직후 시공자 칸과 차수 기록에 들어간다. 안 고르면 지금처럼 "미정" |
| C4 | "이어 받은 시공자가 계속 남아 있어야 돼" · "둘 다" | 차수마다 접수한 사람 이름과 AS 기사(맡긴 사람 · 실제 나간 사람)가 기록에 남고, 다음 접수 · AS 완료 · 기사 바꾸기 뒤에도 안 지워진다 |
| C5 | "최초 :  고동일 > AS : 이기복 > AS : 김대수 이런 히스토리도 남아야 돼" | 시공(고동일) → AS 접수(이기복) → AS 완료 → AS 접수(김대수) 뒤 화면 한 줄이 `최초 고동일 › AS 이기복 › AS 김대수`. 접수 뒤 AS 탭 · 출고 화면 · 주문 화면에서 기사를 바꿔도 그 이름이 순서대로 이어 붙는다 |
| C6 | "시공 완료 후 as 접수 후에도 본 시공자의 본 시공일 완료 탭에는 시공 완료 사진이 보여야 돼" | 주문 상태가 AS 접수 · AS 완료 · 다시 AS 접수 가운데 무엇이든 본 시공일 줄이 그대로 있다. 본 시공자 계정으로 열었을 때도 보인다 |
| C7 | "각 각 완료/ 미완료 내역은 사진을 올리기 때문에 완료탭 당일에 다 보여 줘야 돼" | 한 집에 시공 하루 · AS 미결 하루 · AS 완결 하루가 있으면 세 날짜에 한 줄씩, 그날 올린 사진과 함께 보인다. 그 뒤 AS 가 또 접수돼도 세 줄이 그대로다. 기사가 [AS 처리 완료]로 끝낸 방문도 줄이 된다 |
| C8 | "workflow 및 처리 process 확인 해 봐" | §1 · §3 의 흐름이 접수 → 기사 바꾸기 → 완료 → 다시 접수 → 접수 취소까지 시험으로 고정된다 |

## 3. 데이터 — 무엇을 어디에 남기나

### 3.1 차수 기록에 더하는 칸 두 개

- `cycle.opened_by_name` — 접수한 사람 이름. 접수할 때 적는다. 옛 차수는 그 차수 접수 줄(`as_log` 의 `reception`, `cycle_id` 가 같은 것)의 `by` 로 읽는다.
- `cycle.assignees[]` — 이 차수를 맡은 AS 기사 이력. 덧붙이기만 하고 지우거나 고치지 않는다.

```json
{"names": ["이기복"], "at": "2026-12-22T10:05:00+09:00", "by_id": 12, "by": "접수한 사람", "via": "register"}
```

`via` 는 `register`(접수 창) · `as_tab` · `shipment`(출고 화면) · `order`(주문 화면) · `seal`(다음 접수 · AS 완료 때 그때 칸으로 굳힘) · `backfill`(옛 자료 채우기) 가운데 하나. `names` 가 빈 목록이면 "미정으로 돌림"이다. 지금 AS 기사는 늘 마지막 항목과 같다.

실제 나간 사람은 새로 적지 않는다. 이미 처리 줄(`as_log` 의 `completion`)에 `by` · `cycle_id` 가 있다.

이 칸을 적고 읽는 일은 새 모듈 하나(`foms/services/orders/as_assignees.py`, 순수 함수)에 모은다: 덧붙이기 · 굳히기 · 차수마다 사람 읽기 · 이력 한 줄 만들기.

### 3.2 접수할 때

접수 본문에 `as_worker_names`(이름 목록, 없어도 됨)를 받는다. `register_as_cycle` 의 죽은 인자 `construction_worker_name` 자리를 이 목록으로 바꾼다.

| 경우 | 시공자 칸 | 본 시공자 칸 | 차수 기록 |
|---|---|---|---|
| 닫힌 주문 + AS 기사 고름 | 접수 전 이름 → 고른 이름 | 처음이면 접수 전 이름을 적음(`remember_main`), 이미 있으면 그대로 | `pre_register.construction_workers = {before, after: 고른 이름}` · `assignees` 첫 항목 |
| 닫힌 주문 + 안 고름 | 지금처럼 비움(미정) | 위와 같음 | `after: []`, `assignees` 없음 |
| 시공팀이 현장에서 닫고 접수 + 안 고름 | 지금처럼 그대로 둠(12-14 규칙) | 이번부터 접수 때 바로 적음(지금은 나중에 기사를 바꿀 때에야 적힌다) | `assignees` 첫 항목 = 그 이름 |
| 시공팀이 현장에서 닫고 접수 + 고름 | 고른 이름 | 접수 전 이름을 적음 | 첫 줄과 같음 |
| 시공이 아직 남은 단계의 사무실 접수 | 안 건드림(본 시공 사람들 칸이다) | 안 적음 | 안 적음. 접수 창에서 AS 기사 칸을 감춘다 |

- 접수 원장 투영(`foms/api/cs/as_orders.py` 의 `_register_ledger_after`)도 같은 규칙으로 바꾼다. 지금은 "시공 인원: 누구 → 비움"만 안다.
- 접수 응답의 `construction_workers` 는 지금처럼 접수 뒤 칸을 그대로 돌려준다(주문 화면이 이 값으로 칸을 다시 그린다).

### 3.3 접수 뒤 기사를 바꿀 때

§1.3 의 세 곳 모두 `keep_main_on_change` 를 부르는 바로 옆에서 같은 꼴 함수 하나(`note_assign_on_change(old_sd, new_sd, actor)`)를 부른다. 열린 차수가 있고 시공자 칸이 달라졌으면 `assignees` 에 덧붙인다. 빠진 길이 있어도 이름이 끊기지 않게 두 겹을 더 둔다.

1. 굳히기 — 다음 접수(`_issue_new_cycle`)와 AS 완료(`complete_as_cycle`) 때, 그때 시공자 칸이 직전 차수의 마지막 기록과 다르면 `via: seal` 로 한 줄 덧붙인다.
2. 읽을 때 맞추기 — 열린 차수의 마지막 기록과 지금 칸이 다르면 지금 칸을 가장 새 이름으로 본다.

세 곳의 호출은 호출부 목록 시험으로 고정한다(새 쓰기 길이 생기면 시험이 빨갛게 된다).

### 3.4 AS 완료 · 다음 접수 · 접수 취소

- AS 완료: 시공자 칸은 지금처럼 그대로(끝낸 AS 기사 이름이 남는다). 차수는 굳힌다.
- 다음 접수: 직전 차수는 굳혀져 있으므로 이름이 남는다. 새 차수는 §3.2 표대로. 본 시공자 칸은 이미 있으니 안 바뀐다.
- 접수 취소(`foms/services/orders/as_cycle_cancel.py`): 차수가 통째로 `cancelled_cycles[]` 로 가므로 그 차수의 `assignees` 도 함께 빠진다. 시공자 칸은 지금 규칙 그대로 "칸이 `after` 와 같을 때만" `before` 로 되돌린다 — 그래서 `after` 에 고른 이름을 꼭 적어야 한다. 접수 뒤 누가 기사를 또 바꿨으면 안 건드린다. 이 접수가 본 시공자 칸을 처음 적었으면(`wrote_main_installers`) 그것도 지운다.

### 3.5 이력 한 줄을 만드는 규칙

- 첫 마디 `최초 <본 시공자>` = 본 시공자 칸. AS 를 한 번도 안 받은 주문은 한 줄을 그리지 않는다(시공자 칸만 보인다).
- 그 뒤로 차수 순서대로 `AS <이름>`. 한 차수 안에서는 맡은 순서대로 모두 적고, 실제 나간 사람(처리 줄의 `by`)이 그 안에 없으면 뒤에 붙인다.
- 바로 이어진 같은 이름은 하나로 합친다. 단 `최초` 와 `AS` 는 같은 사람이어도 합치지 않는다(`최초 고동일 › AS 고동일`).
- 두 사람이 같이 맡았으면 `AS 이기복 · 김대수`. 이름이 하나도 없는 차수는 건너뛴다. 취소한 접수는 안 나온다.
- 구분 글자는 `›`. 차수 번호 · 날짜 · 접수한 사람은 한 줄에 넣지 않고 차수 자세히 칸에 보인다.

## 4. 이미 지난 차수는 무엇으로 되살리나

읽을 때 아래 차례로 찾는다. ①~④는 주문 한 건의 JSON 만으로 되므로 쓰기 없이 화면에서 바로 읽는다.

| 차례 | 근거 | 알 수 있는 것 | 한계 |
|---|---|---|---|
| ① | 그 차수 `assignees` | 맡은 사람 전부 | 이번 고침 뒤 차수만 |
| ② | 그 차수 처리 줄(`completion`)의 `by` | 실제 나간 사람 | 처리 글을 남긴 차수만 |
| ③ | 다음 차수의 `pre_register.construction_workers.before` | 이 차수가 끝날 때 맡고 있던 사람 | 다음 접수가 칸을 비운 경우에만(2026-11-23 이후) |
| ④ | 마지막 차수면 지금 시공자 칸 | 지금 AS 기사 | — |
| ⑤ | 변경 원장 `order_field_changes`(path `shipment.construction_workers`, 바뀐 시각이 그 차수 접수 ~ 다음 접수 사이) | 한 차수 안에서 바뀐 이름 | DB 를 더 읽어야 해서 화면에서 매번 하지 않는다 |

- ⑤까지 써서 옛 차수의 `assignees` 를 한 번 채워 넣는 일은 도구로 한다(기본은 바꾸지 않고 목록만 뽑기, `via: backfill`). 운영 자료를 쓰는 일이므로 목록을 사장님께 먼저 보여 드리고 승인받은 뒤에만 돌린다.
- 근거가 하나도 없는 차수는 비워 둔다. 이름을 지어내지 않는다.
- `최초` 는 본 시공자 칸이다. 12-15 설계서 §2.7 에 옛 주문의 이 칸을 되살리는 일이 있으나 운영에 적용됐는지는 확인하지 못했다. 빈 주문이 남았는지는 §7 로 재 봐야 안다.

## 5. 화면

### 5.1 "본 시공자"와 "AS 기사"를 나란히 + 이력 한 줄

AS 를 한 번이라도 받은 주문에만 보인다. 값은 서버 한 곳(`as_assignees` → 차수 요약을 내려 주는 `foms/services/orders/as_cycle_view.py`)에서 만들어 내려 주고, 화면마다 따로 셈하지 않는다.

| 화면 | 넣을 자리(파일) | 보일 것 |
|---|---|---|
| 주문 화면 PC | `templates/orders/partials/erp_order_tab.html` 230줄쯤 "시공 담당자" 칸 아래 | 본 시공자 · AS 기사 · 이력 한 줄 |
| 주문 화면 폰 | `templates/orders/partials/erp_order_tab_mobile.html` 411줄쯤 | 같음 |
| AS 탭 카드 · 자세히 | `templates/cs/partials/as_card_macros.html` 303줄 `render_as_construction_workers` 옆, `as_mobile_order_card.html` 281줄쯤, `as_card_detail_partial.html` | 고치는 칸의 이름표를 "AS 기사"로, 그 위에 본 시공자, 아래에 이력 한 줄 |
| 기사 폰 AS 상세 | `foms/services/construction/as_installer_detail.py` · `templates/cs/partials/as_installer_detail.html` 69-71줄(시공일 · 시공자가 이미 있다) | 이력 한 줄 추가 |
| 완료 탭 자세히 칸 | `static/js/cs/completion-desk.js` 의 `factsHtml` "시공 기사" | 본 시공자는 지금도 나온다(`worker_names`). 이력 한 줄 추가 |

화면 글(직원이 지금 쓰는 말에 맞춤 — `docs/harness/policy/ui_words.json` 에는 아직 없어 이번에 등재한다)

| 자리 | 글 |
|---|---|
| 이름표 | 본 시공자 · AS 기사 · 시공자 이력 |
| 값이 없을 때 | 미정 |
| 이력 한 줄 | 최초 고동일 › AS 이기복 › AS 김대수 |
| 차수 자세히 | 접수 고동일 · AS 기사 이기복 |

### 5.2 AS 접수 창에 "AS 기사" 칸

| 접수 창 | 파일 |
|---|---|
| 주문 화면 PC `#asReceiveModal` | `templates/orders/partials/erp_order_tab.html` 675줄쯤 · 제출 `static/js/orders/erp-order-shared.js` 3994줄쯤 |
| 주문 화면 폰(같은 id) | `templates/orders/partials/erp_order_tab_mobile.html` 630줄쯤 |
| AS 탭 재접수 시트 | `templates/cs/partials/as_reintake_sheet.html` · `static/js/cs/as-reintake-sheet.js` 232줄쯤 |
| 완료 탭 폰 시트 | `static/js/cs/completion-viewer.js` 265-295줄(이 파일은 297줄로 300줄 상한에 닿아 있다 — 시트 부분을 새 파일로 옮기며 넣는다) |
| 시공 탭 폰 카드 | `static/js/construction/dashboard.js` 874줄쯤 |

- 고르기 부품: AS 탭이 이미 쓰는 방식 그대로 — 글 칸 + `datalist`, 명단은 `/api/erp/shipment-settings` 의 시공자 명단과 AS 기사 명단을 합친 것(`static/js/cs/as-dashboard.js` 275-289줄). 새 부품을 만들지 않는다.
- 이름표 "AS 기사", 칸 아래 한 줄 "안 고르면 미정으로 둡니다." 창을 열 때는 비워 둔다(본 시공자를 미리 넣어 두면 그냥 누른 접수가 전부 본 시공자 몫이 된다).
- 강제 단계 변경(`erp-stage-override.js`)은 주문 화면 접수 창을 다시 쓰므로 따로 손대지 않아도 따라온다(확인은 시험으로). 협력사 접수 창(`templates/partner/partials/as_receive_modal.html`)은 이번 범위 밖이다.

## 6. 완료 탭 — "지금 상태 한 줄"에서 "그날 한 일 한 줄"로

### 6.1 원칙

줄의 날짜와 종류는 그날 남긴 기록에서 온다. 주문의 지금 상태는 줄을 넣고 빼는 데 쓰지 않고 배지에만 쓴다. 한 집에 시공일 하루와 AS 방문 여러 날이 있으면 날마다 한 줄씩 따로 보이고, 뒤에 상태가 바뀌어도 지난 날의 줄은 그대로 남는다.

| 줄 | 날짜 | 근거 | 함께 보일 사진 | 단계 |
|---|---|---|---|---|
| 시공 완료 | 본 시공일(시공일 → 없으면 완료 시각) | 시공 완료 기록 | 시공 사진 · 서명 | 1 |
| AS 완결 · AS 미결 | 판정한 날 | `as_log` 판정 줄 | 그 회차 처리 줄에 묶인 AS 사진 | 지금도 됨 |
| AS 처리 완료(기사) | 처리한 날 | `as_log` 처리 줄(판정 줄이 없는 것) | 같은 처리 줄의 AS 사진 | 2 |
| AS 처리 완료(사무실) | 적은 완료일 | 차수 `completed_date`(판정 · 처리 줄이 없는 것, 방문 없이 종료는 뺀다) | 없음 | 2 |
| AS 접수(방문 날짜 미정) | 접수한 날 | 차수 `received_date` | 접수 때 올린 사진이 있으면 | 1 |
| 시공 일부만 끝냄 | 끝낸 날 | `item_construction_done` | 그날 올린 시공 사진 | 3 |
| 시공 못 함 | 간 날 | `construction_fail_history` | 그날 올린 사진 | 3 |

### 6.2 12-21 결정과 함께 서는 법

12-21 에 정한 것: ① 기사 · 영업 [끝남]은 다 끝난 집만(359580999) ② 관리자 · PC 완료 칸에서도 AS 접수 집을 뺀다(5d8171315) ③ AS 칸은 그날 방문한 AS 만(87168bc84). 이번 말씀(§0 의 3번 · 6번)은 ②와 정면으로 부딪히고 ①과도 겹친다. "집"과 "날"을 갈라서 함께 세운다.

- 집을 세는 곳 — [끝남] 탭 숫자, 고리, "다 끝난 집" 수: 12-21 그대로. AS 가 열린 집은 끝난 집으로 세지 않는다.
- 날을 보는 곳 — PC 완료 칸의 고른 날, 폰 [오늘], [끝남] 안의 날짜 묶음: 그날 시공을 끝낸 기록이 있으면 "시공 완료" 줄을 보이고, 그 집에 지금 AS 가 열려 있으면 줄에 "AS 접수" 배지를 붙인다. 12-18 말씀("원래 완료 시공 사진도 보여 줘야지", e9f6e2719)으로 돌아가되 배지로 끝난 집과 구분한다.
- AS 칸 — "그날 일"이라는 뜻은 그대로 두고, 접수도 그날 일로 친다. 방문 날짜가 없는 AS 접수 집은 접수한 날 칸에 "방문 날짜 미정"으로 보인다. 방문 날짜가 잡히면 지금처럼 그 날짜 칸으로 옮겨 간다. 12-21 에 뺀 "날짜 미정" 묶음 칩은 되살리지 않는다.
- AS 칸에서 고른 집의 자세히 칸에 시공 사진을 함께 그리는 것(5d8171315)은 그대로 둔다.

이 정리는 12-21 에 사장님이 직접 고르신 답을 일부 되돌리므로 만들기 전에 다시 여쭌다(§12 의 1 · 2번).

### 6.3 단계

- 1단계(급함 — C1 · C6): 화면만 고친다. 서버 목록에는 이미 실려 있다.
  - `mainFinished` 를 "시공 완료 기록이 있고 재시공이 열려 있지 않은 집"으로 바꾸고, 본 시공 줄의 날짜는 주문 상태와 상관없이 본 시공일로 잡는다(지금은 AS 완료 주문이면 AS 끝낸 날로 잡혀 본 시공일 줄이 없다).
  - 기사 [끝남] 목록에 본 시공일 줄을 넣되 탭 숫자는 `isDone` 만 센다.
  - `deskAs` 의 열린 AS 날짜를 "방문 날짜 → 없으면 접수한 날"로 바꾼다(`as_received_date` 는 이미 내려온다).
  - 줄 그리기와 배지는 새 파일(`static/js/cs/completion-day-rows.js`)에 둔다. feed 299줄 · desk 294줄 · viewer 297줄이라 기존 파일에는 자리가 없다.
- 2단계(C7 의 AS 쪽): `foms/services/cs/completion_as_visits.py` 가 판정 줄이 없는 처리 줄도 방문 줄로 만든다(같은 회차에 판정 줄이 있으면 판정 줄 하나만). 기사가 [AS 처리 완료]로 끝낸 방문이 다음 접수 뒤에도 남는다.
- 3단계(C7 의 본 시공 쪽 — §12 의 5번 답을 듣고): 시공을 일부만 끝낸 날 · 못 한 날을 줄로. 이 주문들은 시공 단계에 있어 완료 탭 목록 조건을 넓혀야 하고, 완료 기록을 주문마다 마지막 하나만 읽는 `latest_attempts` 도 날마다 읽게 바꿔야 한다. 그날 사진을 묶을 열쇠가 올린 시각뿐이라 먼저 작은 시험으로 잰다(§10).

본 시공자가 남이 나간 AS 방문 줄을 보는 문제(`can_see_visit`)는 이번에 안 바꾼다. 사장님 말씀은 본 시공자에게 본 시공일 줄이 보여야 한다는 것이고, 그 줄은 내 일 판정으로 이미 본 시공자에게 실린다. 다만 사무실 계정(관리자 화면 갈래)은 다른 줄과 같이 AS 방문 줄도 전부 본다(2026-12-22 판정 뒤 맞춤).

## 7. 이미 비워진 운영 주문

- #6432 는 본 시공자 칸이 남아 있어 되살릴 것이 없다. 1단계만 나가면 보인다.
- 본 시공자 칸이 있는 주문은 모두 같다. 걱정할 것은 "AS 상태인데 시공자 칸도 본 시공자 칸도 빈 주문"뿐이다. 12-15 설계서 §2.7 에 옛 자료 되살리기가 있으나 운영에 적용됐는지는 확인하지 못했다.
- 아래는 재 볼 읽기 전용 질의다. **이 설계에서는 돌리지 않았다.** 돌릴 때는 운영 읽기 전용 길로, 칼럼 이름을 `models.py` 로 한 번 더 확인하고 돌린다.

```sql
-- (가) AS 상태 주문을 "시공자 칸 · 본 시공자 칸 · 방문 날짜 · 차수 수"로 갈라 센다
WITH o AS (
  SELECT id, status,
         structured_data->'shipment' AS sh,
         structured_data->'as_lifecycle'->'cycles' AS cycles,
         structured_data->'schedule'->'as_visit'->>'date' AS visit_date
  FROM orders
  WHERE deleted_at IS NULL AND status IN ('AS_RECEIVED', 'AS_COMPLETED')
)
SELECT status,
       (jsonb_typeof(sh->'construction_workers') = 'array'
          AND jsonb_array_length(sh->'construction_workers') > 0) AS has_now,
       (jsonb_typeof(sh->'main_installers') = 'array'
          AND jsonb_array_length(sh->'main_installers') > 0)      AS has_main,
       (coalesce(visit_date, '') = '')                              AS no_visit,
       (jsonb_typeof(cycles) = 'array' AND jsonb_array_length(cycles) >= 2) AS many_cycles,
       count(*)
FROM o GROUP BY 1, 2, 3, 4, 5 ORDER BY 1, 2, 3, 4, 5;

-- (나) 차수마다 "접수 전 시공자 칸"이 남아 있는 비율(§4 의 ③ 근거가 얼마나 있나)
SELECT count(*) AS cycles,
       count(*) FILTER (WHERE c->'pre_register'->'construction_workers' ? 'before') AS with_before
FROM orders o, jsonb_array_elements(o.structured_data->'as_lifecycle'->'cycles') AS c
WHERE o.deleted_at IS NULL
  AND jsonb_typeof(o.structured_data->'as_lifecycle'->'cycles') = 'array';

-- (다) 변경 원장에 시공자 칸이 바뀐 기록이 얼마나 있나(§4 의 ⑤ 근거)
SELECT count(*) AS changes, count(DISTINCT order_id) AS orders, min(created_at) AS oldest
FROM order_field_changes
WHERE path = 'shipment.construction_workers';
```

- 읽는 법: (가)에서 `has_now=false · has_main=false` 줄이 되살릴 후보 수다. `has_now=false · has_main=true · no_visit=true` 줄이 #6432 와 같은 꼴(화면만 고치면 보이는 집)이다. `many_cycles=true` 줄이 이력 한 줄에 `AS` 마디가 둘 이상 나올 집이다.
- 결과에는 고객 이름 · 주소를 뽑지 않는다(수만 센다). 이 저장소는 공개라 결과 표를 가지에 올리지 않는다.

## 8. 구현 순서와 일꾼 단위

한 화면은 한 일꾼이 맡는다. 같은 파일을 두 단위가 고치지 않는다.

| 단위 | 누구 · effort | 파일 | 완료 기준 |
|---|---|---|---|
| U0 사장님 확인 | 총괄 | — | §12 의 1 · 2 · 3번 답을 받는다 |
| U1 완료 탭 1단계 | fixer · high | `completion-feed.js` · `completion-desk.js` · `completion-as-visit.js` · 새 `completion-day-rows.js` · `completion_scripts.html`(판 번호) · `static/css/components/foms-completion-desk.css` · `foms-completion-field.css` | C1 · C6 시험 통과, PC · 폰 화면을 찍어 확인. 카드 `w-1221-dc77a1e5` 가 끝난 뒤 시작 |
| U2 차수 기록과 접수 | fixer · high | 새 `foms/services/orders/as_assignees.py` · `as_cycle_service.py` · `as_cycle_cancel.py` · `foms/api/cs/as_orders.py` · `foms/services/orders/as_cycle_view.py` | C2 · C3(서버) · C4 · C8 시험 통과, 접수 → 취소 왕복에서 칸이 접수 전과 같다 |
| U3 기사 바꾸는 길 세 곳 | fixer · medium | `foms/api/orders/field_update.py` · `foms/services/shipment/writer.py` · `foms/api/erp_orders_structured.py` · 호출부 목록 시험 | C5 의 "바꿔도 이어 붙는다" 시험 통과(U2 뒤) |
| U4 주문 화면(PC · 폰) | fixer · high | `erp_order_tab.html` · `erp_order_tab_mobile.html` · `erp-order-shared.js` · 주문 화면 CSS · `docs/harness/policy/ui_words.json` | 나란히 칸 · 이력 한 줄 · 접수 창 AS 기사 칸이 PC · 폰 화면에 보인다(U2 뒤) |
| U5 AS 탭 | fixer · medium | `as_card_macros.html` · `as_mobile_order_card.html` · `as_card_detail_partial.html` · `as_reintake_sheet.html` · `as-reintake-sheet.js` | 카드 · 자세히 · 재접수 시트에서 같은 값이 보인다(U2 뒤) |
| U6 기사 폰 | fixer · medium | `as_installer_detail.py` · `as_installer_detail.html` · `static/js/construction/dashboard.js` | 기사 폰 AS 상세에 이력 한 줄, 시공 탭 카드 접수 창에 AS 기사 칸(U2 뒤) |
| U7 완료 탭 2 · 3단계 | 서버 fixer · high(`completion_as_visits.py` · `completion_feed.py` · `foms/api/cs/dashboard.py`), 화면은 U1 을 맡았던 일꾼(`completion-day-rows.js` · `completion-viewer.js` 의 접수 시트를 새 파일로) | 왼쪽 | C7 시험 통과. 3단계는 §12 의 5번 답과 §10 의 작은 시험 뒤 |
| U8 검토 | reviewer · high | 고친 것 전부 | 돈 셈 · 출고 · AS 보드 · 알림 글 회귀 없음, 접수 취소 왕복, 12-21 결정과 어긋난 곳 없음 |
| U9 옛 자료 | Explore · low(§7 질의 재기) → fixer · medium(채우기 도구, `scripts/maintenance/`, 기본은 목록만) | 도구 하나 · 시험 하나 | 사장님이 목록을 보고 승인하신 뒤에만 운영 적용 |

- 차례: U0 → U1(혼자 먼저 나갈 수 있다) ∥ U2 → U3 ∥ U4 ∥ U5 ∥ U6 → U7 → U8. U9 는 U2 뒤 아무 때나.
- `ui_words.json` 은 U4 만 고친다. 다른 화면 일꾼은 §5.1 의 글 표를 그대로 쓴다.
- 주문 화면이 이력 값을 서버 어느 응답에서 받는지는 끝까지 확인하지 못했다(주문 화면 템플릿 · JS 에 본 시공자 칸을 읽는 곳이 없다는 것까지만 확인). U4 가 시작할 때 먼저 찾고, U2 의 파일을 건드려야 하면 총괄에게 알린다.

## 9. 시험 목록

- 차수 기록(U2): 접수 표 다섯 경우마다 시공자 칸 · 본 시공자 칸 · `pre_register` · `assignees` 값 / 두 번째 접수에서 본 시공자 칸이 안 바뀜 / 접수한 사람 이름이 남음 / 접수 취소 왕복(고른 경우 · 안 고른 경우 · 접수 뒤 기사를 바꾼 경우) / 원장 투영 글.
- 이력 한 줄(U2 · U3): `최초 고동일 › AS 이기복 › AS 김대수` / 한 차수 안에서 바꾼 이름 / 이어진 같은 이름 합치기 / `최초` 와 `AS` 가 같은 사람 / 이름 없는 차수 건너뛰기 / 취소한 접수 빠짐 / 옛 차수(§4 의 ②③④ 근거만 있는 주문) / 세 길의 호출부 목록.
- 화면(U4 · U5 · U6): 접수 창 다섯 곳이 `as_worker_names` 를 보낸다 / 시공이 남은 단계에서는 칸이 안 보인다 / AS 를 안 받은 주문에는 나란히 칸 · 이력 한 줄이 없다.
- 완료 탭(U1 · U7): #6432 꼴 준비물(시공 완료 → AS 접수 · 방문 날짜 없음)이 PC 완료 칸 · 본 시공자 [끝남] · 관리자 폰에 보이고 배지가 붙는다 / [끝남] 탭 숫자는 안 늘어난다 / AS 완료 · 다시 접수 뒤에도 본 시공일 줄이 남는다 / 방문 날짜 없는 AS 가 접수한 날 AS 칸에 보인다 / 시공 하루 + AS 미결 하루 + AS 완결 하루 = 세 줄, 날마다 제 사진 / [AS 처리 완료]로 끝낸 방문이 다음 접수 뒤에도 남는다.
- 회귀(이미 있는 시험을 그대로 통과): `tests/domains/test_as_main_installers.py` · `test_as_main_keep_on_change.py` · `test_main_installer_mine.py` · `test_as_register_keeps_workers_before_production_1201.py` · `test_as_worker_blank_and_technicians.py` · `test_installer_pay_as_main.py` · `test_shipment_as_main_installer_rows.py` · `test_completion_as_visits.py` · `test_completion_as_after_done_photos.py` · `test_completion_tab_feed.py` · `test_completion_remake_tab.py`. 12-21 결정을 고정한 시험 가운데 이번에 뜻이 바뀌는 것은 지우지 말고 새 뜻으로 고쳐 쓴다.
- 준비물은 주입한 가짜 줄이 아니라 실제 접수 · 완료 API 를 거쳐 만든다. 운영 자료는 건드리지 않는다.

## 10. 위험과 먼저 해 볼 작은 시험

| 위험 | 까닭 | 다루는 법 |
|---|---|---|
| 접수 직후 시공자 칸에 이름이 들어간다 | 이 칸을 읽는 곳이 서른 군데쯤 — 출고 AS 줄 이름판, AS 보드 묶음(`foms/services/construction/as_board.py`), AS 알림 글의 시공자 줄, 정산 AS 줄(`foms/services/installer_pay/order_input.py`) | 뜻("지금 맡은 사람")은 그대로라 값만 일찍 찬다. U8 이 네 곳을 하나씩 본다. 정산 AS 줄은 방문 날짜가 있어야 생기므로 셈은 안 바뀔 것으로 보나(추측) 시험으로 굳힌다 |
| 12-15 설계서의 "비우는 규칙은 안 바꾼다"를 뒤집는다 | 그 설계서를 믿고 쓴 시험 · 글이 있다 | 12-15 설계서에 "12-22 에 바뀜" 한 줄을 U2 가 덧붙인다 |
| 현장 접수에서 본 시공자 칸을 접수 때 바로 적는다 | 본 시공자 칸이 있으면 정산 본 시공 줄이 그 칸을 따른다 | 그 순간 두 칸이 같아 값은 같다. `test_installer_pay_as_main.py` 에 이 경우를 더한다 |
| 완료 탭 줄이 늘어난다 | 한 집이 여러 날에 보인다. 3단계는 목록 조건도 넓힌다 | 주문마다 따로 묻지 않고 한 번에 읽는다. 3단계 전에 운영 건수를 먼저 잰다 |
| 12-21 결정을 되돌린다 | 사장님이 하루 전에 직접 고르신 답이다 | §12 의 1 · 2번 답 없이는 U1 을 시작하지 않는다 |
| 다른 창과 같은 파일 | 완료 탭 JS 네 개 | U1 은 그 카드가 끝난 뒤. 새 그리기는 새 파일 |
| 설계서에 고객 이름 | §0 의 1번 말씀에 고객 이름이 들어 있고 저장소는 공개다 | 커밋하기 전에 그 이름을 가릴지 총괄이 정한다 |

먼저 해 볼 작은 시험

1. 로컬 준비물 서버에서 #6432 꼴 주문을 만들고 `mainFinished` 한 줄만 바꿔 PC 완료 칸 · 기사 [끝남]에 뜨는지 본다(1단계가 정말 화면만의 일인지 — 30분).
2. 접수 본문에 이름을 실어 `register_as_cycle` 이 칸을 채우게 한 뒤 접수 취소를 눌러 칸이 접수 전으로 돌아오는지 본다(`after` 규칙).
3. 3단계 전: 시공 사진의 올린 시각으로 "그날 올린 사진"을 묶을 수 있는지 스테이징 주문 몇 건으로 잰다(다음 날 올린 사진이 얼마나 되는지). 확인 전에는 3단계를 약속하지 않는다.

## 11. 안 바꾸는 것

- 시공자 칸의 뜻(지금 맡은 사람). 정산 셈 규칙. 출고 화면의 줄과 칸.
- 시공이 남은 단계에서 접수하면 시공자 칸을 그대로 두는 규칙(12-01 · 12-14).
- [끝남] 탭 숫자와 "다 끝난 집"의 뜻(12-21). 재시공 탭.
- 시공팀 · 영업이 AS 방문 줄을 자기 것만 보는 규칙(`can_see_visit`).
- 협력사 접수 창.

## 12. 사장님께 여쭐 것

1. 어제(12-21) "AS 접수 집은 관리자 · PC 완료 칸에서도 뺀다"로 정하셨는데, 오늘 말씀대로 하면 그 집이 본 시공일 칸에 다시 보입니다. "시공 완료 줄로 보이되 AS 접수 배지를 붙이고, 끝난 집 숫자에는 안 센다"로 해도 될까요? 기사님 폰 [끝남]에도 같은 식으로 보일까요?
2. 방문 날짜를 아직 안 잡은 AS 는 접수한 날 AS 칸에 "방문 날짜 미정"으로 보여도 될까요? (어제 정하신 "그날 방문한 AS 만"에 "그날 접수한 AS"를 더하는 것입니다.)
3. 기사님이 폰에서 접수할 때도 AS 기사를 고르게 할까요, 사무실 접수 창에만 둘까요? 안 고르면 지금처럼 "미정"으로 둡니다.
4. 접수 창에서 잘못 골라 바로 고친 이름도 이력 한 줄에 남길까요? 권하는 것은 "전부 남긴다"입니다("계속 남아 있어야 돼").
5. 본 시공의 "미완료"는 어느 날을 말씀하시는 건가요 — 여러 제품 가운데 일부만 끝낸 날, 시공하러 갔다 못 한 날, 둘 다? AS 미결은 지금도 그날 칸에 사진과 함께 보입니다.
6. 지난 AS 의 기사 이력을 운영 자료에 한 번에 채워 넣을까요? 목록을 먼저 보여 드리고 승인하신 뒤에 합니다.

### 12.1 사장님 답(2026-12-22, 질문 창 — 글자 그대로)
- 1번 → "바꿔도 돼 (추천)"
- 2번 → "접수한 날에 보여 (추천)"
- 3번 → "사무실 접수 창만" — 기사 폰 접수 창에는 AS 기사 칸을 넣지 않는다(U6 은 상세 이력 한 줄만).
- 5번 → "둘 다"
- 4번은 권한 대로 "전부 남긴다", 6번은 목록을 먼저 보여 드리고 승인 뒤에 한다.
