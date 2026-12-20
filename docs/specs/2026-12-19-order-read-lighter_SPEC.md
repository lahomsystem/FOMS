# 주문 읽기 가볍게 — 설계서 (2026-12-19)

상태: 2026-12-19 대상 3 의 ② 운영 반영(#1295). 2026-12-20 운영 DB 를 읽기만 해서 쟀습니다(5절). 그 결과 대상 1(달력 금액) · 4.3.2(완료 초성)는 기준을 넘어 **함**, 대상 3 의 ①은 **함(작음)**, 대상 2 는 켜진 프리랜서가 1명이라 **미룸**, 4.3.1 은 **하지 않음**. 사장님이 세 군데 모두 고치기로 하셨고(12-20), 같은 날 만들었습니다 — 달력 금액은 짝 읽기 + 얇은 문서(`TOWER_PRICE_SD_SPEC`), 완료 초성은 필요한 칸만 2,000건 읽고 맞은 주문만 줄째(`completion_chosung_scan.py`), AS 방문 줄은 PG 에서 판정 기록 든 주문만 먼저 거름(`@>`). 옛 길과 맞대는 시험을 SQLite · PG 17 양쪽에서 돌렸습니다(운영 #1300). 같은 날 사장님이 미뤄 둔 대상 2 도 고치기로 하셔서 (라)로 만들었습니다 — 남은 자수 결과를 주문 묶음 캐시(300초, `shared_remaining_units_by_day`)에 두고 모든 프리랜서가 같이 씁니다. 고친 뒤 운영 숫자는 5절. DB 변경 없음.

## 0. 사장님이 읽는 요약

- 지금은 달력에 숫자 하나를 띄우려고 주문서를 여러 장 통째로 꺼내 읽습니다. 앞으로는 필요한 칸만 읽게 바꿉니다.
- 화면에 보이는 금액과 건수는 한 글자도 달라지지 않습니다. 옛 방식과 새 방식의 답을 나란히 놓고 같은지 시험으로 확인한 뒤에만 올립니다.
- DB 는 건드리지 않습니다. 새 칸도, 새 인덱스도 만들지 않습니다.
- 네 군데 가운데 이름 초성 찾기(ㅅㅈㄱ)는 이미 가벼워서 손대지 않기를 권합니다.
- 운영에서 재 보니(2026-12-20) 달력 금액과 완료 화면 초성 찾기가 기준을 넘었습니다. 기준을 넘는 곳만 고칩니다(5절).

## 1. 사장님이 정해야 할 것

1. **운영 DB 에서 주문 한 건의 크기를 한 번 재 봐도 될까요?** 읽기만 하고 아무것도 바꾸지 않습니다. 운영 주문이 실제로 얼마나 큰지는 지금까지 잰 적이 없습니다(2026-12-20 에 쟀습니다 — 5절).
   - 재 본다 (추천) — 스테이징보다 운영 주문이 훨씬 크면 고칠 값어치가 달라집니다.
   - 재지 않는다 — 스테이징과 로컬 4,000건 숫자로 어림합니다.
2. **기준에 못 미치는 곳은 고치지 않고 넘어가도 될까요?**
   - 기준을 넘는 곳만 고친다 (추천) — 느리지 않은 곳까지 고치면 얻는 것 없이 위험만 생깁니다.
   - 네 군데 다 고친다.
3. **DB 에 금액 칸을 새로 만드는 길까지 갈까요?** 가장 빠르지만 주문을 저장하는 모든 곳이 그 칸을 같이 고쳐야 해서, 한 곳이라도 빠지면 달력 금액이 틀립니다.
   - 이번에는 하지 않는다 (추천) — 필요한 칸만 읽는 것으로 먼저 줄이고, 그래도 느리면 다시 여쭙니다.
   - 이번에 같이 한다.

## 2. 무엇이 바뀌나 — 한 문단

주문 한 건의 `structured_data` 는 품목 · 도면 · 현장 · 진행 기록이 다 든 큰 문서입니다. 여러 건을 통째로 읽으면 DB 가 보내는 양, 파이썬이 푸는 시간, 메모리가 모두 건수만큼 듭니다. 이 설계서는 네 군데를 살펴 **계산하는 함수는 그대로 두고 그 함수에 넣는 문서만 얇게** 만듭니다. 이미 정산 화면(`foms/services/settlement_source.py`)과 네이버 처리 목록(`foms/web/admin/naver_list_snapshot.py:310`)이 쓰는 방식이고, 공용 조각은 `foms/services/common/jsonb_projection.py` 에 있습니다. 화면에 나가는 값, API 응답 모양, 캐시 키와 비우는 규칙은 바꾸지 않습니다.

## 3. 대상 1 — 모바일 홈 달력의 시공 금액

### 3.1 지금 흐름 (사실)

- 읽는 곳: `foms/services/orders/dashboard_control_tower.py:384-389`. 그 달 날짜에 걸린 시공 일정 줄마다 (날짜, 주문 번호, `structured_data` 통째)를 읽습니다.
- 일정 줄 하나에 문서 하나가 딸려 옵니다. 한 주문이 그 달에 시공 일정 줄을 여러 개 가지면 같은 문서가 그 수만큼 되풀이해 넘어옵니다. 394-399줄의 `seen` 은 계산만 한 번으로 줄일 뿐, 전송은 이미 끝난 뒤입니다. (실제 자료에 그런 주문이 얼마나 있는지는 확인하지 못했습니다.)
- 408줄: 확정을 기다리는 협력사 희망 시공일 주문도 통째로 읽습니다(`foms/services/partners/schedule_request.py:200-206`). 코드 주석에는 "몇 건뿐"이라고 적혀 있습니다.
- 실제로 쓰는 칸은 아래가 전부입니다.
  - 품목 합: `totals.items_total`, 없거나 못 읽으면 `items[].price` 의 합(`foms/services/erp_display.py:305-320`). 품목 목록이 비었는지, 몇 개인지도 답을 가릅니다.
  - 배송비 같은 자유 입력: `totals.free_input_amount`, `payment.free_input`, `payments.free_input`(`foms/services/estimate_service.py:239-304`).
  - 할인: `payment.discount`, `totals.discount_amount`(`estimate_service.py:225-236`).
  - 발주 · 영발 보냄 표시: `channeltalk_push.pushed`, `channeltalk_push_drawing.pushed`(`dashboard_control_tower.py:324-346`).
- 쓰지 않는 칸: 품목 이름 · 규격 · 도면 정보, 현장 주소, 진행 기록, 출고 · AS 기록, 메모 등 나머지 전부입니다.
- 부르는 곳과 캐시:
  - 모바일 홈 첫 화면: `foms/web/orders/dashboard.py:535-543`(캐시 조각 `mobile_control_tower`).
  - 달 넘기기: `dashboard.py:814-851`(`/dashboard/field-calendar`, 캐시 조각 `mobile_month_calendar`).
  - 협력사 시공 달력: `foms/services/partners/construction_calendar.py:77`. 이 화면에 캐시가 있는지는 확인하지 못했습니다.
  - 캐시는 300초(`foms/services/common/dashboard_cache.py:43`)이고, 키에 사람 · 오늘 날짜 · 내 것만 보기 · 색 기준 · 날씨 판이 들어가 사람마다 따로 계산합니다. 주문 저장이 `dashboard_families_for_order_save` 를 타면 주문 묶음(orders) 캐시는 늘 비워집니다(`dashboard_cache.py:902`). 그래서 일하는 시간에는 누가 주문을 저장할 때마다 다음에 홈을 여는 사람이 다시 계산하게 됩니다.
- 몇 건을 읽는지, 하루에 몇 번 불리는지는 확인하지 못했습니다(5절에서 잽니다).

### 3.2 견준 길

| 길 | 내용 | 판단 |
|---|---|---|
| (가) 필요한 칸만 뽑아 읽기 | 정산이 쓰는 `fetch_settlement_rows(db, columns, criteria, spec)` 에 이 달력용 칸 목록을 넘깁니다. 금액 함수는 손대지 않습니다. | **권함** |
| (나) SQL 에서 합계까지 | 금액 식을 SQL 로 다시 씁니다. | 버림 — 금액 읽기에는 쉼표 든 글자, 자유 입력 줄 풀이 같은 파이썬 규칙이 들어 있습니다. SQL 로 한 벌 더 만들면 두 벌이 1원이라도 어긋날 수 있습니다. |
| (다) 금액 칸을 DB 에 따로 두기 | `orders` 에 출고가 칸을 만들고 저장할 때마다 채웁니다. | 미룸 — 가장 빠르지만 마이그레이션과 옛 주문 채우기가 필요하고, 저장하는 곳이 한 곳이라도 빠지면 금액이 틀립니다. (가)를 하고도 기준을 넘을 때만 다시 올립니다. |

### 3.3 (가)를 이렇게 합니다

1. 그 달의 (날짜, 주문 번호) 짝만 먼저 읽습니다(문서 없이).
2. 그 주문 번호들의 얇은 문서를 한 번에 읽습니다(`fetch_settlement_rows(base.session, (Order.id,), (Order.id.in_(번호들),), spec=…)` — 이 함수는 DB 를 따로 받지 않아 지금도 `base.session` 을 씁니다, 291줄). 볼 수 있는 주문 범위는 1번에서 이미 걸렀으니 그대로입니다. 칸 목록은 아래와 같고, 정산 칸 목록(`settlement_source.py:77-86`)과 같은 규칙을 따릅니다(없는 칸은 채우지 않는다 · 품목 수와 순서는 그대로 둔다).

```python
TOWER_PRICE_SD_SPEC = {
    "items": {ARRAY_ITEMS: {"price": None}},
    "totals": None,
    "payment": None,
    "payments": None,
    "channeltalk_push": {"pushed": None},
    "channeltalk_push_drawing": {"pushed": None},
}
```

3. 뒤는 지금 그대로입니다(`_record_construction_price` → 시공일 수로 나누기 → 날짜별 합).
4. 쿼리 수는 3번에서 4번으로 하나 늡니다(짝 읽기가 따로 생김). 주문이 늘어도 4번 그대로여야 합니다.
5. PostgreSQL 16 미만과 SQLite 시험 환경에서는 `fetch_settlement_rows` 가 알아서 통째로 읽고 파이썬에서 얇게 만듭니다(`settlement_source.py:188-193`). 답은 같고 빠르기만 옛날 그대로입니다.
6. 희망 시공일 주문(408줄)은 그대로 둡니다. 건수가 적다는 것을 측정으로 확인한 뒤에 그렇게 합니다.

### 3.4 "한 글자도 다르지 않다"를 증명하는 법

- **읽는 칸 추적**: 문서를 읽을 때마다 어느 칸을 읽었는지 적어 주는 도우미(`tests/services/integrations/naver_list_snapshot_helpers.py:197` 의 `traced`)로 금액 함수를 돌려, 읽은 칸이 모두 위 목록 안에 있는지 봅니다. 목록에서 칸 하나를 빼면 시험이 깨지는 것도 같이 확인합니다(정산이 하는 방식: `tests/domains/test_settlement_products.py:268-295`).
- **옛 길 · 새 길 맞대기**: 모양이 제각각인 주문 표본(`tests/domains/settlement_source_helpers.py` 의 `SHAPES` — 값이 null 인 칸, 사전이 아닌 자리, 빈 품목, 문서 없음)에 발주만 · 영발만 · 둘 다 · 시공일 여러 날 · 희망 시공일을 더해, 통째로 읽은 결과와 얇게 읽은 결과가 네 값 모두(날짜별 금액 · 기간 합 · 칸 금액 · 이달 발주 합) 같은지 봅니다.
- **진짜 DB 에서 한 번 더**: PostgreSQL 시험 환경에서 SQL 이 만든 얇은 문서가 파이썬이 만든 것과 글자까지 같은지, 그리고 나간 SQL 에 `structured_data` 본문 칸이 통째로 실려 있지 않은지 봅니다(본보기 `tests/postgres/test_settlement_source_pg.py`).

## 4. 나머지 대상

### 4.1 대상 2 — 프리랜서 달력의 "남은 자수 · 남은 시공자"

**지금 흐름 (사실)**
- `foms/services/orders/calendar_company_load.py:58-62`. 오늘부터 그 달 말일까지(87줄) 시공일이 든 주문을 주문 줄째로 읽습니다. `orders` 의 모든 칸(원문 글 `raw_order_text` · 메모 포함)과 `structured_data` 통째, 그리고 시공 일정 줄이 같이 옵니다. 66줄의 희망 시공일 주문도 줄째로 읽습니다.
- 켜진 프리랜서에게만 계산합니다(`dashboard_control_tower.py:614`). AI 상담의 일정 안내(`foms/services/cs_agent/schedule_block.py:96`)도 같은 함수를 부릅니다.
- 따로 캐시가 없고, 대상 1 과 같은 타워 캐시 조각 안에 들어 있습니다. 회사 전체 숫자는 누가 봐도 같은 값인데 프리랜서마다 자기 캐시 안에서 따로 계산합니다.
- 읽는 칸은 넓습니다. 확인한 것만 적으면 `schedule.construction.date`, `schedule.as_visit.date`, `items[]` 의 시공일 · 취소 표시 · 자수 계산 칸 · 이름, `shipment` 의 `construction_workers` · `main_installers` · `item_workers` · `separate_items` · `sales_delivery`, 재시공 묶음입니다. 주문 칸으로는 `status` · `erp_stage_code` · `is_erp_order` · `is_regional` · `shipping_scheduled_date` · `scheduled_date` 를 봅니다. **잎 칸까지 다 적지는 못했습니다.** 집계가 출고 화면과 같이 쓰는 모듈을 여덟 개쯤 거치기 때문입니다(`shipment_read_model` · `shipment_dashboard_helpers` · `shipment/separate_install` · `shipment/item_workers` · `shipment/main_installers` · `shipment/remake_board` · `orders/schedule_row_kind` · `orders/drawing_confirm_partial`).

**견준 길**

| 길 | 판단 |
|---|---|
| (가) 필요한 칸만 뽑아 읽기 | 버림(이번에는). 읽는 칸이 넓고, 집계 함수들이 주문 줄 모양을 받도록 짜여 있어 흉내 낸 줄을 넘겨야 합니다. 칸 하나만 빠져도 오류 없이 남은 자수 숫자만 달라지고, 그 함수들은 출고 화면과 같이 쓰는 것이라 건드리는 범위가 큽니다. |
| (나) SQL 에서 집계 | 버림. 품목별 시공일 나누기, 자수 계산, 별도 시공 판정이 모두 파이썬 규칙입니다. |
| (라) 계산한 결과를 같이 쓰기 | **권함(기준을 넘을 때만)**. 읽는 방식은 그대로 두고, 날짜별 남은 자수 결과만 따로 캐시 조각으로 떼어 모든 프리랜서와 달 넘기기가 한 번 계산한 것을 같이 씁니다. 주문 묶음(orders)에 두고 300초를 넘기지 않으면 지금보다 낡은 숫자가 나올 일은 없습니다. |

증명: 캐시를 켠 결과와 끈 결과가 같은지, 주문 저장 · 출고 설정 저장 뒤 다음 요청에서 새 숫자가 나오는지 봅니다. 기존 시험 `tests/domains/test_separate_install_calendars_1203.py` · `tests/domains/test_cs_schedule_block.py` 는 그대로 통과해야 합니다.

### 4.2 대상 3 — 완료 탭의 AS 방문 줄

**지금 흐름 (사실)**
- `foms/services/cs/completion_as_visits.py:163-168`. AS 이력이 있는 주문 전부(`as_axis_status` 가 있는 주문, 부분 인덱스 `ix_orders_as_axis_status` — `models.py:145`)의 `shipment.as_log` 를 읽어 파이썬에서 판정 기록이 있는지 거릅니다(169줄).
- 172줄: 판정 기록이 하나라도 있는 주문을 **기간과 상관없이 전부** 주문 줄째로 다시 읽습니다. "최근 30일" 거르기는 그 뒤 183줄에서 합니다. 그래서 해가 갈수록 읽는 양이 늘기만 합니다.
- 캐시가 없습니다. 완료 탭을 열 때마다(`foms/api/cs/dashboard.py:397`, 기본 `period=recent`), "더 지난 것 보기"를 누를 때, 찾을 때마다 돕니다. 찾을 때는 기간이 빠져 전 기간을 읽습니다(`static/js/cs/completion-feed.js:209`).
- 줄을 만들 때 쓰는 칸: `shipment.as_log`, `shipment.construction_workers`, `shipment.as_content` · `as_content_2`, `parties.customer.name`, `parties`(담당자 이름표), 주문 칸 `id` · `customer_name` · `notes`. AS 담당이 아닌 사람에게는 볼 수 있는지 판정에 `assignments` · `workflow.current_quest` · `parties.manager` · `shipment.main_installers` 등이 더 쓰입니다(`foms/services/erp_permissions.py:165-225`).

**견준 길**

| 길 | 판단 |
|---|---|
| (가) 두 번째 읽기도 얇게 | 버림. 볼 수 있는지 판정이 읽는 칸이 넓어, 얻는 것에 비해 빠뜨릴 위험이 큽니다. |
| (나) 거르기를 앞당기기 | **권함**. ① 첫 읽기에 "판정 기록이 든 주문만" 조건을 SQL 로 겁니다(`as_log @> '[{"type":"verdict"}]'`). 지운 기록까지 걸리는 느슨한 조건이라 빠지는 주문이 없고, 정확한 판정은 지금 함수(`_has_verdict`)가 그대로 합니다. SQLite 시험 환경에서는 지금 방식 그대로 돕니다. ② 이미 손에 든 `as_log` 만으로 "이 기간에 줄이 될 판정 기록이 있는 주문"을 먼저 추려, 그 주문만 줄째로 읽습니다. 줄이 되는 조건(판정 값 · 날짜 · 기간)이 모두 `as_log` 안에 있어 결과가 같습니다. |
| (다) 마지막 판정 날짜 칸 + 인덱스 | 미룸. 마이그레이션이 필요합니다. (나)를 하고도 기준을 넘을 때만 다시 올립니다. |

증명: 지금 함수의 본문을 시험 안에 옛 길로 남겨 두고, 표본(판정 없음 · 지운 판정 · 30일 안팎 · 회차 여러 번 · `as_log` 가 목록이 아닌 주문 · 찾는 말 · 주문 하나만 보기 · 사람별 범위)에서 새 길과 줄 목록이 순서까지 같은지 봅니다. 기존 시험 `tests/domains/test_completion_as_visits.py`.

### 4.3 대상 4 — 초성 검색

**4.3.1 통합 검색 · 과거 이력의 초성 찾기 — 권고: 하지 않는다**
- `foms/services/foms_unified_search.py:390-423` 는 이미 번호와 이름 두 칸만 읽습니다(407-413줄). 코드에 "스테이징 3,500건 18ms"라는 기록이 있습니다(401줄, 제가 다시 재지는 않았습니다). 과거 이력 화면(`foms/web/orders/history.py:239`)은 이 번호 목록을 조건으로만 씁니다.
- 건수에 비례해 느려지는 구조이니, 4,000건에서 100ms 를 넘거나 주문이 15,000건을 넘어설 때 다시 봅니다. 그때의 길은 초성 칸을 따로 두고 인덱스를 거는 것이고, 마이그레이션이 필요합니다.
- 같이 본 것: 통합 검색 미리보기는 초성에 맞은 주문을 500건까지 줄째로 읽습니다(`foms_unified_search.py:374-381`, 상한 41줄). "ㄱ" 한 글자처럼 많이 걸리는 말에서 얼마나 걸리는지는 재 보지 않았습니다. 이번 범위에는 넣지 않고 측정 항목에만 올립니다.

**4.3.2 완료 화면의 초성 찾기 — 권고: 기준을 넘으면 고친다**
- `foms/api/cs/dashboard.py:167-176`. 초성으로 찾으면 완료 · AS 주문 최신 2,000건(67줄)을 줄째로 읽어 파이썬에서 맞춰 보고 500건까지 남깁니다. 완료 화면(`foms/web/cs/completion_dashboard.py:362`)과 완료 API 가 같은 함수를 씁니다. 캐시는 없습니다.
- 맞춰 보는 데 쓰는 칸은 `parties.customer.name` · `parties.customer.phone` 과 주문 칸 `id` · `customer_name` · `phone` · `erp_phone_digits` · `product` · `address` · `manager_name` 뿐입니다(`dashboard.py:120-129`, `foms_unified_search.py:145-160`).
- 길 (가) **권함**: 2,000건은 위 칸만 읽어 같은 함수로 맞춰 보고, 맞은 주문만 줄째로 읽습니다. 이름과 전화는 글자로 바꾸지 않고 `parties.customer` 가지를 그대로 받아 지금 함수(`_order_customer_name` · `_order_phone`)에 넣습니다. 글자로 바꿔 받으면 값이 글자가 아닌 주문에서 결과가 달라질 수 있기 때문입니다.
- 길 (다) 초성 칸 + 인덱스: 버림. 드물게 쓰는 기능에 DB 변경까지 할 까닭이 없습니다.
- 증명: 옛 길 · 새 길의 주문 번호 목록이 순서까지 같은지 봅니다(이름만 맞는 주문 · 주소만 맞는 주문 · 담당자만 맞는 주문 · 500건 넘게 맞는 경우 · 내 것만 보기). 기존 시험 `tests/domains/test_completion_search_api.py`.

## 5. 측정으로 확인할 것

2026-12-19 에 로컬 PostgreSQL 16 에 주문 4,000건(AS 400건 · 사용자 43명 · 첨부 8.7천 · 이벤트 2만)을 심어 쟀습니다. 운영 자료가 아니라 만든 자료이고, 재어진 것은 함수 하나가 아니라 화면 · API 한 번의 서버 시간입니다. 함수만 따로 잰 값은 아직 없어 "못 잼"으로 적었습니다.

| 대상 | 재는 것 | 시작 기준 | 측정값(로컬 4,000건) | 운영(2026-12-20) | 판정 |
|---|---|---|---|---|---|
| 공통 | `structured_data` 글자 크기 | 운영이 로컬보다 3배 넘게 크면 기준을 다시 잡는다 | 가운데 값 6.3KB | 주문 4,586건(ERP 4,493). 가운데 2.8KB · 90% 16KB · 99% 41KB · 최대 99KB. 저장 크기 가운데 1.9KB | 기준 그대로(가운데 값은 로컬보다 작음). 다만 꼬리가 길어, 달력처럼 진행 중인 주문만 읽으면 한 건 평균 22KB |
| 1. 달력 금액 | 캐시를 놓쳤을 때 `_construction_amount_parts` 한 번의 시간 | 50ms 이상이거나 타워 계산 시간의 5분의 1 이상 | 모바일 홈 전체가 79~97ms(캐시가 찬 뒤). 함수만은 못 잼 | 이달 시공 줄 341 · 주문 333(되풀이 8줄). 넘어오는 문서 7.4MB. DB 안 4.6ms, 파이썬 풀기만 148ms. 타워 전체 대비 비율은 못 잼 — 앱을 운영 DB 에 붙이지 않았음 | **함** — 풀기만 148ms 로 50ms 의 3배 |
| 1. 달력 금액 | 희망 시공일 주문 건수 | 20건을 넘으면 그 읽기도 얇게 한다 | 못 잼 | 이달 11건 · 152KB | 그대로 둠 — 20건 아래 |
| 2. 남은 자수 | `remaining_units_by_day` 한 번의 시간, 켜진 프리랜서 수 | 100ms 이상이고 프리랜서가 2명 이상 | 프리랜서 달력 화면 전체가 122ms. 함수만은 못 잼 | 오늘~말일 주문 96건 · 문서 1.7MB · 원문 0. 파이썬 풀기 28ms. 켜진 프리랜서 1명(설정에 2명) | 미룸이었으나 사장님 결정으로 **함**(12-20, 캐시 같이 쓰기) |
| 3. AS 방문 줄 | `load_as_visits(period="recent")` 시간 | 50ms 이상. 못 미쳐도 AS 주문을 2배로 늘렸을 때 넘으면 한다 | `/api/orders/completion` 전체가 170ms. 함수만은 못 잼, 2배 시험은 안 함 | AS 이력 주문 926 · 판정 든 주문 20(46배 차이). 첫 읽기 `as_log` 0.99MB, DB 안 18ms. ①을 하면 첫 읽기가 926건 → 20건 | ① **함(작음)** — 46배 차이. 다만 DB 가 926건을 훑는 것은 그대로라 줄어드는 것은 1MB 전송과 풀기(짐작 약 20ms, 재지 않음) |
| 4.3.1 초성 찾기 | `chosung_matching_order_ids` 시간 | 100ms 이상일 때만 다시 본다 | 초성 검색 요청 전체가 124ms | 이번에 재지 않음(두 칸만 읽어 문서 크기와 상관없음) | **하지 않음** |
| 4.3.1 미리보기 | "ㄱ" 한 글자로 미리보기 서버 시간 | 300ms 이상이면 따로 설계한다 | 못 잼 | 못 잼 — 이번 측정 범위 밖 | - |
| 4.3.2 완료 초성 | 완료 화면에서 초성으로 찾을 때 서버 시간 | 300ms 이상. 넘어오는 양 20MB 넘으면 경계 | 못 잼 | 완료 · AS 대상 3,496건(2,000 넘음). 최신 2,000건 문서 20.7MB · 원문 0. DB 안 9.4ms, 파이썬 풀기만 448ms | **함** — 풀기만 448ms 로 300ms 를 넘고, 넘어오는 양도 20MB 를 넘음 |

운영 측정 방법(2026-12-20, 일요일 낮):
- 운영 DB 를 읽기 전용 세션으로 열어 건수 · 크기 · 시간만 읽었습니다. 풀기 시간을 재려고 문서 본문(고객 칸 포함)을 통째로 받아 메모리에서 풀었습니다. 화면 · 파일 · 문서에는 크기와 시간 숫자만 남겼고 고객 정보는 찍지 않았지만, 인계 문서의 "문서 본문은 SELECT 하지 않는다" 규칙은 어긴 것입니다(12-20 바로잡음). claude_master 는 풀지 않았습니다. 같은 쿼리는 5번까지만 돌렸습니다.
- 조건은 손으로 옮기지 않았습니다. 코드의 SQLAlchemy 조건(`_tower_base_query` · `partner_request_on` · `shipment_dashboard_order_scope` · `load_as_visits` · `_completion_base_query`)을 DB 연결 없이 PostgreSQL 문장으로 바꿔 그대로 썼습니다. 달력 범위는 관리자(전체 보기) 기준입니다.
- "DB 안" 시간은 `EXPLAIN (ANALYZE, BUFFERS)` 값입니다. 이 값에는 큰 문서를 풀어 내보내는 일이 빠져 있어 실제보다 작습니다.
- "파이썬 풀기"는 문서를 글자로 받아 `json.loads` 로 푸는 데 든 시간이고, 4번 돌린 가운데 값입니다(측정한 PC 기준). 앱의 psycopg 도 jsonb 를 같은 방식으로 풉니다. 받는 시간(1.3초 · 2.8초)은 공용 인터넷을 거친 값이라 Railway 안쪽과 달라 판단에 쓰지 않았습니다.

고친 뒤 운영 다시 잼(2026-12-20, #1300 반영 뒤, 숫자만). 넘어오는 양은 DB 안에서 문서를 글자로 바꾼 바이트 수로, DB 안 시간은 처음과 같이 `EXPLAIN (ANALYZE, BUFFERS)` 로 쟀습니다. 달력 금액의 고치기 전 크기가 위 표의 7.4MB 와 아래 7.1MB 로 다른 까닭은 확인하지 못했습니다(주문 수도 333 → 336건으로 달라졌습니다). 아래 비교는 이번에 함께 잰 7.1MB 를 기준으로 했습니다. 파이썬 풀기 시간은 다시 재지 않았고, 크기에 비례한다고 보고 짐작한 값입니다. 얇은 문서에도 현금영수증 번호 · 입금 메모(달력 금액), 이름 · 전화(완료 초성)가 들어 있어, 고객 정보를 꺼내지 않는 규칙에 따라 재지 않기로 사장님이 정하셨습니다(12-20).
- 달력 금액: 넘어오는 문서 7.1MB(7,092,106B) → 0.23MB(229,489B)(주문 336건, 31분의 1). DB 안 시간은 짝 읽기 4.5ms + 얇은 문서 21ms(얇게 자르는 일을 DB 가 맡아서 옛 4.6ms 보다 늚). 파이썬 풀기는 크기에 비례해 148ms → 약 5ms 로 추정(못 잼 — 문서 본문을 꺼내지 않았음).
- 완료 초성: 첫 읽기 2,000건이 20.7MB → 0.63MB(33분의 1). DB 안 69ms(옛 9.4ms — 옛 값에는 큰 문서를 펼치는 일이 빠져 있었고, 새 길은 DB 안에서 `parties.customer` 가지를 꺼냄). 파이썬 풀기 448ms → 약 14ms 로 추정. 맞은 주문만 읽는 두 번째 쿼리는 건수에 따라 다름.
- AS 방문 줄: 첫 읽기 926건 · 0.99MB → 20건 · 59KB. DB 안 17ms(옛 18ms — 예상대로 훑는 양은 그대로).
- 정리: 넘어오는 양이 달력 금액 31분의 1, 완료 초성 33분의 1, AS 방문 줄 17분의 1 로 줄었습니다. 대신 달력 금액과 완료 초성은 DB 안 시간이 각각 약 21ms(4.6ms → 4.5 + 21ms) · 60ms(9.4ms → 69ms) 늘었습니다. 풀기에서 줄어든 시간(약 143ms · 434ms 추정)보다는 훨씬 작습니다.

### 5.1 측정이 말해 주는 것

- 로컬 측정만으로는 시작 기준을 뚜렷이 넘은 대상이 없었습니다. 운영에서 재 보니 진행 중인 주문의 문서가 커서(달력 대상 평균 22KB), 대상 1 과 4.3.2 는 문서를 푸는 시간만으로 기준을 넘습니다(2026-12-20).
- 같은 측정에서 사람이 실제로 겪는 느림은 다른 곳에서 나왔습니다. **한두 글자 검색**입니다. 세 글자부터는 trigram 인덱스를 타서 39~63ms 인데, 두 글자 이하는 ERP 주문 2,929줄을 다 훑고 JSON 경로 14개마다 `structured_data` 를 다시 풀어 `김민` 807ms, 대시보드 `김` 959ms 가 나왔습니다.
  - `foms/services/foms_unified_search.py:386` 의 앞 거르기 뒤에 `:615-623` 이 같은 조건으로 한 번 더 찾습니다.
  - `foms/web/orders/dashboard.py:317` · `:121-126` 때문에 대시보드는 같은 검색 조건을 네 번 돌립니다.
  - `static/js/foms/urgent-call-order.js:16` 은 두 글자부터 자동으로 검색을 부릅니다.
- 그래서 권하는 차례는 **한두 글자 검색을 먼저 따로 설계**하고, 이 설계서의 대상 1~4 는 운영 주문 크기를 확인한 뒤 기준을 넘는 것만 하는 것입니다.

재는 법: 서버 시간은 응답의 `Server-Timing: app;dur=` 값으로, 함수 하나는 캐시를 끄고 다섯 번 돌린 가운데 값으로 잽니다. 고친 뒤에는 같은 자료에서 다시 재서 앞뒤 숫자를 PR 본문에 적고, 바뀐 쿼리는 `EXPLAIN` 으로 순차 훑기가 새로 생기지 않았는지 봅니다(AGENTS.md 성능 규칙).

알아 둘 것: 필요한 칸만 읽어도 DB 가 큰 문서를 한 번 펼치는 일은 그대로입니다. 줄어드는 것은 보내는 양, 파이썬이 푸는 시간, 메모리입니다. 측정에서 시간 대부분이 DB 안에서 든다면 (가)로는 덜 빨라지고, 그때는 3번 결정(금액 칸)을 다시 여쭙니다.

## 6. 바뀌는 쿼리 · DB · 시험

| 대상 | 바뀌는 쿼리 | DB 변경 | 지금 있는 시험 | 새로 만들 시험 |
|---|---|---|---|---|
| 1 | 통째 읽기 1번 → (짝 읽기 + 얇은 문서 읽기) 2번. 함수 전체 3번 → 4번 | 없음 | `tests/domains/test_dashboard_control_tower.py` · `tests/domains/test_calendar_amount_colors.py` · `tests/security/test_partner_request_count.py` · `tests/security/test_partner_construction_calendar.py` · `tests/postgres/test_partner_request_count_pg.py` | 읽는 칸 추적 + 옛 길 · 새 길 맞대기(SQLite 환경), SQL 문서 맞대기(PostgreSQL 환경), 주문 수가 늘어도 쿼리 4번 |
| 2 | 없음(결과를 캐시 조각으로 뗌) | 없음 | `tests/domains/test_separate_install_calendars_1203.py` · `tests/domains/test_cs_schedule_block.py` | 캐시 켠 결과 = 끈 결과, 저장 뒤 새 숫자 |
| 3 | 첫 읽기에 조건 하나 추가, 두 번째 읽기 대상 줄어듦. 쿼리 수 그대로 | 없음 | `tests/domains/test_completion_as_visits.py` | 옛 길 · 새 길 줄 목록 맞대기(두 환경) |
| 4.3.1 | 없음 | 없음 | `tests/domains/test_search_word_rules.py` · `tests/domains/test_foms_search_overlay.py` · `tests/domains/test_history_dashboard_query_count.py` | 없음 |
| 4.3.2 | 줄째 2,000건 → 칸만 2,000건 + 맞은 주문만 줄째. 쿼리 1번 → 2번 | 없음 | `tests/domains/test_completion_search_api.py` | 옛 길 · 새 길 번호 목록 맞대기 |

- 타워 경로의 쿼리 수를 지키는 시험은 지금 없습니다(`tests/domains/test_orders_dashboard_query_count.py` 에 타워가 나오지 않음). 대상 1 에서 새로 만듭니다. 세는 도우미는 `tests/support/query_count.py` 입니다.
- 얇게 읽기의 본보기 시험: `tests/domains/test_settlement_source.py` · `tests/postgres/test_settlement_source_pg.py` · `tests/postgres/test_naver_workbench_list_snapshot_pg.py`.
- API 응답 모양은 건드리지 않습니다. 완료 API(`/api/orders/completion`)는 지금 `orders` · `as_visits` 를 맨 위에 싣고 있어 저장소 규약(`{'success','data','error'}`)과 다르지만, 화면이 그 모양을 읽고 있으니 이번 일에서는 그대로 둡니다.
- 마이그레이션은 없습니다. 나중에 (다)를 고르게 되면 그때 규약대로 합니다(`downgrade()` 포함, 인덱스는 CONCURRENTLY 와 세션 잠금).

## 7. 위험과 되돌리는 길

- **금액이 조용히 달라질 위험(대상 1)**: 칸 목록에서 하나가 빠지면 오류 없이 금액만 바뀝니다. 3.4 의 세 가지 시험으로 막고, 금액 함수가 나중에 새 칸을 읽기 시작해도 추적 시험이 깨져 알려 줍니다.
- **기존 시험의 가짜 쿼리**: `tests/domains/test_dashboard_control_tower.py:95` 의 `_FakeQuery` 는 `join` · `filter` · `with_entities` · `all` 만 흉내 내고 DB 연결(`session`)이 없습니다. 금액 함수는 DB 를 따로 받지 않고 `base.session` 으로 꺼내 쓰는데(`dashboard_control_tower.py:291`), 지금은 금액을 셀 주문이 없으면 거기까지 가지 않습니다. 새 길도 짝이 하나도 없으면 `base.session` 에 손대지 않고 바로 돌아가야 합니다. 이 가짜 쿼리를 쓰는 시험이 고친 뒤에도 그대로 통과하는지는 첫 작업에서 먼저 돌려 봅니다(저는 돌려 보지 않았습니다).
- **PostgreSQL 판**: 얇은 문서를 만드는 SQL 은 16 이상에서만 됩니다. 코드 주석에는 CI 16, 스테이징 · 운영 17 이라고 적혀 있으나(`jsonb_projection.py:27`) 제가 서버에서 확인하지는 않았습니다. 낮은 판에서는 저절로 옛 방식으로 돕니다.
- **대상 3 의 느슨한 조건**: SQL 조건이 지금 판정보다 좁아지면 줄이 빠집니다. 조건은 "판정 기록이 든 목록"까지만 보고, 지움 여부 · 판정 값 · 날짜는 지금 파이썬 함수에 맡깁니다. 줄은 `as_log` 가 진짜 목록이고 그 안에 `type` 이 `verdict` 인 기록이 있을 때만 만들어지므로(`completion_as_visits.py:30-36`, `179-180`) 이 조건에 안 걸리는 주문은 지금도 줄이 없습니다.
- **대상 2 의 캐시**: 캐시 조각 안에서 다른 캐시 조각을 부르게 됩니다. 잠금이 엉키지 않는지 시험으로 확인합니다. 시공팀 휴무를 바꿨을 때 주문 묶음 캐시가 비워지는지는 확인하지 못했는데, 이 점은 지금도 같은 조건입니다.
- **되돌리기**: 대상마다 커밋 하나로 올려 그 커밋만 되돌리면 됩니다. DB 변경이 없어 되돌릴 자료가 없습니다. 캐시에 든 값의 모양도 그대로라 키를 바꿀 일이 없습니다. 혹시 틀린 숫자가 캐시에 들어갔다면 주문 묶음을 한 번 비우면(`invalidate_dashboard_family("orders")`) 길어도 300초 안에 사라질 값이 바로 사라집니다.

## 8. 일 나누기와 차례

| 차례 | 누가 · 노력 | 할 일 | 파일 | 완료 기준 |
|---|---|---|---|---|
| 0 | 측정 일꾼(2026-12-20 끝) | 5절 표 채우기 | — | 빈칸이 모두 숫자로 찼고, 총괄이 기준과 견줘 할 대상을 골랐다 |
| 1 | fixer · high | 대상 1 (가) | `foms/services/orders/dashboard_control_tower.py`, 새 시험 두 개(`tests/domains/` · `tests/postgres/`) | 3.4 의 세 시험과 기존 타워 · 협력사 달력 시험이 통과하고, 나간 SQL 에 문서 통째 칸이 없다 |
| 2 | reviewer · high | 1 검토 | 위와 같음 | 칸 하나를 뺀 목록에서 시험이 실제로 깨지는 것을 직접 돌려 확인했다 |
| 3 | fixer · medium | 대상 3 (나) | `foms/services/cs/completion_as_visits.py`, `tests/domains/test_completion_as_visits.py`, 새 PostgreSQL 시험 | 옛 길 · 새 길 줄 목록이 두 환경에서 순서까지 같다 |
| 4 | fixer · medium | 대상 4.3.2 (가) | `foms/api/cs/dashboard.py`, `tests/domains/test_completion_search_api.py` | 옛 길 · 새 길 번호 목록이 같고, 초성 찾기에서 줄째 읽는 주문이 맞은 주문뿐이다 |
| 5 | fixer · medium | 대상 2 (라) — 기준을 넘을 때만 | `foms/services/orders/calendar_company_load.py`, `foms/services/orders/dashboard_control_tower.py`, `tests/domains/test_separate_install_calendars_1203.py` | 캐시 켠 결과와 끈 결과가 같고, 주문 저장 뒤 다음 요청에서 새 숫자가 나온다 |
| 6 | reviewer · high | 마무리 검토와 다시 재기 | — | 5절과 같은 자료에서 앞뒤 숫자를 PR 본문에 적었고 `EXPLAIN` 에 새 순차 훑기가 없다 |

- 1 과 5 는 같은 파일을 고치니 차례로 합니다. 3 과 4 는 파일이 달라 1 과 나란히 해도 됩니다. 두 창이 함께 고칠 때는 `python tools/harness/session_worktree.py create` 로 작업 폴더를 나눕니다.
- 일꾼은 바꾼 파일에 닿는 시험만 돌립니다. 전체 시험과 올리기는 총괄 몫입니다.

## 9. 하지 않는 것

- 금액 · 자수 · 판정을 계산하는 함수는 고치지 않습니다. 넣는 문서만 얇게 합니다.
- DB 칸 · 인덱스 추가, 마이그레이션.
- 캐시 시간(300초)과 비우는 규칙 바꾸기.
- 완료 탭의 기본 목록(최신 200건 줄째 읽기), 출고 화면, 통합 검색 미리보기의 500건 읽기. 이번 범위 밖이고, 미리보기만 측정 항목에 올렸습니다.
- 얇게 읽기 도구를 정산 모듈에서 공용 자리로 옮기는 정리. 지금은 정산 제품별 탭처럼 칸 목록만 넘겨 그대로 빌려 씁니다(`foms/services/settlement_products.py:213`).

## 10. 확인하지 못한 것

- 대상마다 실제로 몇 건을 읽는지, 하루에 몇 번 불리는지, 캐시를 얼마나 자주 놓치는지.
- 대상 2 가 읽는 잎 칸 전부(4.1).
- 협력사 시공 달력에 캐시가 있는지, 모든 주문 저장 경로가 캐시 비우기를 타는지.
- 스테이징의 PostgreSQL 판(코드 주석으로만 봄). 운영은 17.12 로 확인했습니다(2026-12-20).
- 운영 Railway 안쪽에서 함수 한 번이 실제로 걸리는 시간. 고치기 전에는 문서 크기 · DB 안 시간 · 풀기 시간을, 고친 뒤에는 넘어오는 양과 DB 안 시간만 쟀고(고친 뒤 풀기 시간은 짐작), 앱을 운영 DB 에 붙여 함수를 돌리지는 않았습니다.
- 운영에서는 시험이나 앱을 돌리지 않았습니다. 로컬에서는 5절처럼 주문 4,000건을 심어 화면 · API 한 번의 시간만 쟀고, 나머지는 코드를 읽고 썼습니다.
