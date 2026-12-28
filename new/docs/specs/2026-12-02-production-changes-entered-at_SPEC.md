# 생산 '바뀐 것' — 생산에 넘어온 때를 바르게 읽기 Spec
> 작성일: 2026-12-02 | 상태: 승인 · 1단계 만듦(사장님 답 205, 10절) — 사장님 답 198 "둘 다 고치기" 가운데 ②. ①(같은 1초 안의 재전달 · 수정 요청)은 커밋 `d4a097eaa` 로 따로 고쳤다.

## 사장님이 읽는 부분

1. 생산 화면 '바뀐 것'은 생산으로 넘어온 뒤에 바뀐 것만 보여 줍니다. 그러려면 "언제 생산으로 넘어왔는지"를 알아야 합니다.
2. 그런데 프로그램이 이것을 "단계가 마지막으로 바뀐 때"로 읽는 주문이 있습니다. 그래서 제작 완료 → 완료 취소, 수정 제작처럼 생산 안에서 단계만 옮겨도 그 전에 들어온 도면 재전달 · 수정 요청 · 시공일 변경이 '바뀐 것'과 '확인한 것'에서 한꺼번에 사라집니다.
3. 처음에는 기록이 없는 옛 주문만 그런 줄 알았는데, 시험해 보니 요즘 주문도 보통 길(도면 확정 → 고객 컨펌 → 생산)로 왔으면 똑같이 사라집니다.
4. 고치면 생산 안에서 단계를 몇 번 옮겨도 생산으로 넘어온 뒤 바뀐 것은 그대로 남습니다. 고객 컨펌을 기다리던 동안 바뀐 것은 지금처럼 안 보입니다.
5. 넘어온 기록이 아예 없는 옛 주문은 남은 흔적(제작 시작 기록 같은 것)으로 넘어온 때를 짐작합니다.
6. 여쭐 것은 두 가지입니다. 고치는 방법(권고: 이미 있는 기록으로 다시 셈 — DB 는 안 바꿈)과, 기록 없는 옛 주문을 어디부터 보여 줄지입니다(맨 아래 9절).
7. **정해진 것(사장님 답 205, 12-02)**: "이미 있는 기록으로 다시 셈하기". 기록이 아예 없는 옛 주문은 확실한 흔적부터만 보여 줍니다. DB 는 안 바꿉니다.
8. 운영에 올리면 생산 중인 주문 가운데 **완료 취소나 수정 제작을 거친 주문**에서, 그 전에 들어왔다가 사라졌던 '바뀐 것' 줄이 다시 보입니다. 그 주문을 그 뒤에 [확인했어요] 누른 사람에게는 '확인한 것'으로만 가고, 안 누른 사람에게는 빨간 '바뀐 것'으로 다시 뜹니다(10절). 폰 · 벨 알림은 새로 안 갑니다.

---

## 만드는 사람 부분

### 1. 지금 무엇이 일어나는가 (코드 읽기 + 시험으로 확인)

#### 1.1 판정 길
- '바뀐 것' 창 시작 = `compute_window_start`(`foms/services/production_change_alerts.py:102-125`) = **늦은 쪽(바닥선, D22 전 기준선)** — 123행 `if floor is not None and (window is None or floor > window)`.
- 바닥선 `_production_entry_floor`(128-143) = 단계 이동 사건 넷(`STAGE_CHANGED` · `STAGE_OVERRIDE` · `CUSTOMER_CONFIRMED` · `PRODUCTION_STARTED`, 71행) 가운데 `to` 가 생산 · 시공이고 `from` 이 그 밖인 마지막 것. 이것이 진짜 "생산으로 넘어온 때"다.
- D22 전 기준선 `_window_before_floor`(159-179) = 본인 확인 → `STAGE_CHANGED` 로 파이프라인(컨펌 포함)에 들어온 때 → **`erp_stage_updated_at`(177-178)** → `created_at`.
- `erp_stage_updated_at` 은 "들어온 때"가 아니라 **마지막 단계 쓰기 시각**이다. 생산 안쪽 이동도 이 값을 민다.
  - 전이 엔진 `_apply_main`(`foms/services/orders/order_transition_service.py:112-125`) — 제작 완료 `PRODUCTION_COMPLETE`(생산 → 시공) · 완료 취소 `PRODUCTION_UNCOMPLETE`(시공 → 생산)(`foms/api/production/orders.py:267-284`).
  - 수정 제작(`foms/api/production/orders.py:782-784`, 사건은 `PRODUCTION_REWORK_STARTED` — 단계 이동 사건 아님).
  - 강제 단계 변경(`foms/services/orders/stage_override.py:413-415`) · 칸 하나 고치기(`foms/api/orders/field_update.py:805-808`) · 상태 API(`foms/api/orders/status.py:296-299`) → `sync_erp_flat_columns`(`foms/services/erp_sync_columns.py:136-139`).
- 줄 나누기 `_classify`(`production_change_alerts.py` 의 `_build_change_lists` 안)는 창 시작 앞 줄을 **알림 · 이력 둘 다에서** 뺀다. 확인을 누른 사람의 알림 창도 먼저 이 창(`entry_window`, 385행)을 거치므로, 안쪽 이동 전 줄은 **모두에게서** 사라진다.

#### 1.2 보통 길 주문도 걸리는 까닭
- 도면 → 컨펌은 도면 수령 확정 명령이 옮기고, 남기는 사건은 `DRAWING_RECEIPT_CONFIRMED` 다(`foms/services/orders/drawing_receipt_command.py:46-56`). `STAGE_CHANGED` 가 아니다. 사람이 고르는 단계 변경으로는 도면 → 컨펌 · 컨펌 → 생산을 못 한다(전용 단추만 — `field_update.py:715-727`).
- 그래서 보통 길 주문은 `_window_before_floor` 가 컨펌 진입 기록을 못 찾고 `erp_stage_updated_at` 으로 떨어진다. 생산 진입 사건(`CUSTOMER_CONFIRMED` · `PRODUCTION_STARTED`)이 있어 바닥선은 서지만, 안쪽 이동이 `erp_stage_updated_at` 을 밀면 123행의 "늦은 쪽"이 그 값을 고른다.
- 11-28 원장(`docs/plans/2026-11-09-tablet-production-ui-ledger.md` 348행)에 "`erp_stage_updated_at` 은 제작 완료 · 수정 제작 때도 갱신돼 바닥으로 안 씀"이라고 적었지만, 늦은 쪽 고르기 안에 그 값이 남아 있었다.

#### 1.3 직접 돌려 본 것 (임시 시험 — 커밋 안 하고 지움)
실제 전이 엔진 명령으로 단계를 옮기고(`transition_order`, `erp_stage_updated_at` 이 실제로 움직인다) `collect_production_change_alerts` 의 이력을 봤다. 바뀐 것 둘 = 01:00 시공일 변경 사건 · 02:00 도면 바로 반영 재전달.

| 주문 | 처음 | 제작 완료(03:00) 뒤 | 완료 취소(04:00) 뒤 |
|---|---|---|---|
| A. 단계 이동 사건이 하나도 없는 주문(생산, 단계 시각 00:00) | 둘 다 보임 · 창 00:00 | **빈 목록** · 창 03:00 | **빈 목록** · 창 04:00 |
| B. 보통 길(00:10 도면 수령 확정 → 00:30 고객 컨펌) | 둘 다 보임 · 창 00:30 | **빈 목록** · 창 03:00 | **빈 목록** · 창 04:00 |

#### 1.4 지금 시험이 못 잡은 까닭
`tests/domains/test_production_change_window_d22.py::test_생산_안쪽_이동은_바닥선을_옮기지_않는다`(155행)는 사건 줄만 넣고 `erp_stage_updated_at` 은 처음 값 그대로 둔다(`_make_order`, 30행). 또 컨펌 진입을 `STAGE_CHANGED` 로 넣는다(`_to_confirm`, 48행) — 실제 보통 길과 다르다. 그래서 통과한다.

### 2. 갈래

#### 2.1 갈래 가 — 이미 있는 기록으로 되짚기 (읽는 쪽만 고침)
- `compute_window_start`: 지금 생산 · 시공 단계면 창 = **늦은 쪽(넘어온 때, 본인 확인)**. `_window_before_floor` 의 `erp_stage_updated_at` 꼬리를 거치지 않는다. 컨펌 단계 주문은 지금 그대로(바닥선 없음 — D22 그대로).
- 넘어온 때 = 바닥선(진입 사건). 없으면 새 함수 `_entry_from_traces`(쿼리 0)가 4.1 차례로 짐작한다.
- 읽는 사건 종류(`_RELEVANT_EVENT_TYPES`, 79-85행)에 안쪽 이동 셋 `PRODUCTION_COMPLETED` · `PRODUCTION_COMPLETE_REVERTED` · `PRODUCTION_REWORK_STARTED` 를 더한다(4.1 ②가 "안쪽 이동이 있었나"를 본다). 같은 이름(`PRODUCTION_CHANGE_EVENT_TYPES`)을 쓰는 곳은 지금 저장소 안에 이 모듈뿐이다(`git grep` 으로 확인).
- 마이그레이션: 없음. 쓰기 길 등재: 없음(쓰기 0 — 인벤토리 다섯 그대로).
- 쿼리 수: 그대로 — 주문 몇 개든 사건 읽기 1번. 읽는 줄만 주문마다 몇 줄 는다.
- 위험: ① 진입 사건 없이 생산에 넣는 길(칸 하나 고치기의 옛 길 · 단계를 골라 만드는 옛 주문 등록 `foms/web/orders/listing.py:376`)은 앞으로도 짐작에 기댄다 — 상태 쓰기 가드(STATE-GUARD-01, `EXTERNAL` 고정)가 새 길이 느는 것은 막는다. ② 사건 없이 안쪽 이동한 옛 주문(칸 하나 고치기로 생산 → 시공)은 4.1 ②가 "안쪽 이동 없음"으로 잘못 볼 수 있다.

#### 2.2 갈래 나 — 넘어온 때를 주문에 따로 적기 (새 칸 + 전역 훅)
- 칸: `orders.erp_production_entered_at`(DateTime, 비어도 됨, 색인 없음). `models.Order` + 마이그레이션 `prodentry_00_orders_production_entered_at`(upgrade = `add_column`, downgrade = `drop_column`). PostgreSQL 은 기본값 없는 빈 칸 더하기라 표를 다시 쓰지 않는다.
- 적는 곳: 전역 `before_flush` 훅 하나(시공일 변경 사건과 같은 꼴 — `foms/services/order_date_sync.py:709-735`). 주문의 `erp_stage_code` 가 바깥 → 생산 · 시공으로 바뀐 flush 에서 같은 쓰기의 `erp_stage_updated_at` 을 적는다. 엔진(`_apply_main`)과 `sync_erp_flat_columns` 가 모두 `erp_stage_code` 를 쓰므로 길마다 손대지 않는다. 처음부터 생산 단계로 만든 주문은 만든 때가 넘어온 때다.
- 읽는 곳: `compute_window_start` 가 이 칸을 넘어온 때로 쓴다. 비었으면 갈래 가의 되짚기.
- 쓰기 길 등재: 상태 쓰기 스캐너(`tools/harness/state_writer_scan.py`)가 보는 칸 목록에 새 칸을 넣고 훅 모듈을 `CANONICAL`(거울 칸)로 등재. ORM 을 안 타는 쓰기(`query.update` · 생 SQL — `orm_bypass_write_scan`)로 단계를 생산에 넣는 길이 없는지 확인(지금 ops 도구 둘 `bulk_complete_past_construction_core.py` · `data_doctor.py` 은 완료로 옮김). 감사는 안 남김(`erp_stage_updated_at` 같은 파생 칸).
- 쿼리 수: 0 더함(주문 줄에 딸려 옴).
- 위험: `before_flush` 훅끼리는 서로 결과를 못 본다(`foms/services/common/table_version_counter.py:23` 주석). 훅을 거치지 않는 시험 · 도구 길. 읽는 곳이 하나뿐인데 칸 · 훅 · 마이그레이션 · 되채우기 넷을 더 지켜야 한다.

#### 2.3 갈래 다 — 옛 주문 되채우기 (갈래 나와 짝)
- 갈래 나를 고르면 지금 생산 · 시공 단계 주문의 새 칸을 4.1 차례로 한 번 채운다(감사 남는 되채우기 — STATE-GUARD-01 `AUDITED_BACKFILL`, `--dry-run` 먼저, 표 버전 카운터 `mark_tables_dirty('orders')`).
- 갈래 가는 같은 차례를 읽을 때마다 셈하므로 되채우기가 따로 없다.

#### 2.4 안 고른 길 — 사건 표에 '넘어옴' 사건을 지어 넣기
사건 표는 일어난 일의 기록이다. 지어 넣으면 주문 기록 화면(`order_timeline_v3` 가 `STAGE_CHANGED` 를 '단계 변경'으로 보임)에 없던 일이 뜬다. 쓰지 않는다.

| | 가 되짚기 | 나 새 칸 (+다 되채우기) |
|---|---|---|
| 마이그레이션 | 없음 | 칸 하나 + 되채우기 |
| 쓰기 길 등재 | 없음 | 상태 쓰기 스캐너 · 훅 모듈 |
| 쿼리 수 | 1 → 1 | 1 → 1 |
| 보통 길 주문(1.3 B) | 바르게 고쳐짐(진입 사건이 있다) | 바르게 고쳐짐 |
| 기록 없는 옛 주문(1.3 A) | 4.1 짐작 — 읽을 때마다 | 4.1 짐작 — 한 번 적음 |
| 앞으로 사건 없이 넣는 길 | 짐작에 기댐 | 훅이 바르게 적음 |

### 3. 권고 — 갈래 가

- **뿌리가 "마지막 단계 쓰기"를 "넘어온 때"로 쓴 것**이다. 넘어온 때는 이미 사건 표에 있다(진입 사건 넷). 고칠 곳은 그 값을 덮어쓰는 늦은 쪽 고르기 한 줄 — 1.3 에서 사라진 B(보통 길)는 모두 진입 사건이 있어 새 칸 없이 바로 고쳐진다.
- 기록 없는 옛 주문은 갈래 나를 골라도 같은 짐작(4.1)으로 채울 수밖에 없다 — 새 칸은 짐작을 한 번 적어 둘 뿐 더 정확해지지 않는다.
- DB · 쓰기 길 · 마이그레이션이 그대로라 되돌리기 쉽고, 쿼리 수도 그대로다.
- 갈래 나는 5절 SQL 로 "진입 사건 없이 생산에 든 주문"이 꾸준히 생기는지(옛 주문이 아니라 요즘 주문에서) 본 뒤, 그렇다면 그때 연다.

### 4. 옛 주문 다루기

#### 4.1 넘어온 때를 짐작하는 차례 (진입 사건이 없을 때)
1. **안쪽 이동 사건이 하나도 없으면** `erp_stage_updated_at` — 마지막 단계 쓰기가 곧 넘어온 때다(제작 시작은 단계를 안 옮겨 이 값을 안 민다 — `foms/api/production/orders.py:602-628`).
2. 그 밖에는 `workflow.history` 에서 마지막 바깥 단계 줄 뒤에 오는 **첫 생산 · 시공 줄의 `updated_at`**. 제작 시작이 남기는 줄은 그때의 단계 시각을 적는다(`foms/services/production/start_run.py:64`) — 안쪽 이동 전이면 넘어온 때와 같다.
3. 그것도 없으면 **못 채우는 주문**(4.2).

#### 4.2 못 채우는 주문 — 여쭐 것 2
진입 사건도 제작 시작 기록도 없이 안쪽 이동만 남은 주문이다. 넘어온 때는 첫 안쪽 이동 앞 어딘가인데 기록으로 가를 수 없다.
- 가(권고): 첫 안쪽 이동 사건의 때부터 보여 준다. 컨펌 기다리던 때 바뀐 것은 다시 안 뜬다(D22 그대로). 넘어온 뒤 ~ 첫 안쪽 이동 사이 바뀐 것은 빠질 수 있다.
- 나: 마지막 도면 수령 확정(`DRAWING_RECEIPT_CONFIRMED` 사건 또는 도면 이력 `CONFIRM_RECEIPT`) 뒤부터 보여 준다. 놓치지 않지만 컨펌 기다리던 때 바뀐 것이 다시 뜰 수 있다.

### 5. 운영에 몇 건인지 재는 SQL (읽기 전용 — 이번에는 안 돌림)
운영 DB 읽기는 사장님 허락을 받은 뒤 한 번. `orders.structured_data` · `order_events.payload` 는 PostgreSQL 에서 JSONB 다.

```sql
-- 5-1. 지금 생산 · 시공 단계 ERP 주문 가운데: 진입 사건 없음 / 그중 안쪽 이동까지 함 / 그중 제작 시작 기록도 없음(못 채움) /
--      지금 '바뀐 것' 창이 안쪽 이동으로 밀려 이력이 잘린 주문
WITH base AS (
  SELECT o.id, o.erp_stage_updated_at, o.structured_data
  FROM orders o
  WHERE o.is_erp_order IS TRUE
    AND o.deleted_at IS NULL
    AND o.erp_stage_code IN ('PRODUCTION', '생산', 'CONSTRUCTION', '시공')
), d AS (
  SELECT b.*,
    (SELECT max(e.created_at) FROM order_events e
      WHERE e.order_id = b.id
        AND e.event_type IN ('STAGE_CHANGED', 'STAGE_OVERRIDE', 'CUSTOMER_CONFIRMED', 'PRODUCTION_STARTED')
        AND e.payload->>'to' IN ('PRODUCTION', '생산', 'CONSTRUCTION', '시공')
        AND coalesce(e.payload->>'from', '') NOT IN ('PRODUCTION', '생산', 'CONSTRUCTION', '시공')) AS entry_at,
    (SELECT max(e.created_at) FROM order_events e
      WHERE e.order_id = b.id
        AND e.event_type = 'STAGE_CHANGED'
        AND e.payload->>'to' IN ('CONFIRM', '고객컨펌', 'PRODUCTION', '생산', 'CONSTRUCTION', '시공')
        AND coalesce(e.payload->>'from', '') NOT IN ('CONFIRM', '고객컨펌', 'PRODUCTION', '생산', 'CONSTRUCTION', '시공')) AS pipe_at,
    (SELECT min(e.created_at) FROM order_events e
      WHERE e.order_id = b.id
        AND (e.event_type IN ('PRODUCTION_COMPLETED', 'PRODUCTION_COMPLETE_REVERTED', 'PRODUCTION_REWORK_STARTED')
             OR (e.event_type IN ('STAGE_CHANGED', 'STAGE_OVERRIDE')
                 AND e.payload->>'from' IN ('PRODUCTION', '생산', 'CONSTRUCTION', '시공')
                 AND e.payload->>'to' IN ('PRODUCTION', '생산', 'CONSTRUCTION', '시공')))) AS first_inner_at
  FROM base b
)
SELECT
  count(*) AS in_production,
  count(*) FILTER (WHERE entry_at IS NULL) AS no_entry_event,
  count(*) FILTER (WHERE entry_at IS NULL AND first_inner_at IS NOT NULL) AS no_entry_moved_inside,
  count(*) FILTER (WHERE entry_at IS NULL AND first_inner_at IS NOT NULL
                     AND NOT jsonb_path_exists(structured_data,
                       '$.workflow.history[*] ? (@.stage == "PRODUCTION" || @.stage == "생산")')) AS cannot_fill,
  count(*) FILTER (WHERE pipe_at IS NULL
                     AND (erp_stage_updated_at > entry_at
                          OR (entry_at IS NULL AND first_inner_at IS NOT NULL))) AS history_cut_now
FROM d;
```

```sql
-- 5-2. 진입 사건이 있는데 창이 밀린 주문에서 지금 잘려 안 보이는 줄 수
--      (시공일 · 공장 바뀜 · 도면 수정 중/취소/반려 사건 + 도면 이력 재전달 · 수정 요청). 5-1 의 base · d 를 그대로 앞에 붙인다.
, cut AS (
  SELECT id, structured_data, entry_at AS from_at, erp_stage_updated_at AS to_at
  FROM d
  WHERE pipe_at IS NULL AND entry_at IS NOT NULL AND erp_stage_updated_at > entry_at
)
SELECT
  (SELECT count(*) FROM cut c JOIN order_events e ON e.order_id = c.id
    WHERE e.event_type IN ('CONSTRUCTION_DATE_CHANGED', 'DRAWING_SHEET_FACTORY_CHANGED',
                           'DRAWING_FIX_STARTED', 'DRAWING_FIX_STOPPED', 'DRAWING_FIX_REQUEST_REJECTED')
      AND e.created_at > c.from_at AND e.created_at < c.to_at) AS cut_event_lines,
  (SELECT count(*) FROM cut c
     CROSS JOIN LATERAL jsonb_array_elements(
       CASE WHEN jsonb_typeof(c.structured_data->'drawing_transfer_history') = 'array'
            THEN c.structured_data->'drawing_transfer_history' ELSE '[]'::jsonb END) h
    WHERE h->>'action' IN ('TRANSFER', 'REQUEST_REVISION')
      AND coalesce(nullif(h->>'at', ''), h->>'transferred_at') ~ '^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}'
      AND left(coalesce(nullif(h->>'at', ''), h->>'transferred_at'), 19)::timestamp >= date_trunc('second', c.from_at)
      AND left(coalesce(nullif(h->>'at', ''), h->>'transferred_at'), 19)::timestamp < date_trunc('second', c.to_at)) AS cut_drawing_lines;
```

5-1 `pipe_at` 이 있으면 지금 코드도 그 값을 쓰므로 밀리지 않는다(컨펌 진입을 `STAGE_CHANGED` 로 남긴 옛 길). 5-2 는 진입 사건이 있는 주문만 정확히 센다 — 진입 사건이 없는 주문은 넘어온 때를 몰라 잘린 줄을 셀 수 없다.

### 6. 시험 기준 (만들 때)
- **실제 쓰기 길로**: 보통 길(도면 수령 확정 → 고객 컨펌, 엔진 명령) 주문에 생산 뒤 시공일 변경 · 재전달 · 수정 요청 → 제작 완료 → 완료 취소 → 수정 제작을 거친 뒤에도 '바뀐 것' 알림 · 이력에 셋 다 남는다. `erp_stage_updated_at` 이 실제로 움직였는지 준비물에서 단언한다(1.4 의 구멍).
- 확인 누른 사람: 확인 뒤 것만 알림, 이력은 셋 다.
- D22 대조군: 컨펌 기다리던 때 바뀐 것은 안쪽 이동 뒤에도 안 보인다. 생산 → 컨펌으로 되돌렸다가 다시 생산이면 새로 넘어온 뒤 것만. 시공 → CS → 시공(밖에서 안으로)은 새로 넘어온 것.
- 기록 없는 주문: 4.1 ① · ② 하나씩, 4.2 는 고른 쪽으로.
- 그대로 초록: `test_production_change_window_d22.py` · `test_production_change_same_tick_1128.py`(11-28 같은 때 표지) · `test_production_change_same_second_1202.py`(① 같은 초).
- 생산 첫 화면 행(`build_production_home`)의 `has_changes` · 받은함 · 탭 숫자 · 작업 시트가 같은 답.
- 쿼리 수: `collect_production_change_alerts` 가 주문 셋에 1번(① 시험 `test_reading_changes_stays_one_query` 와 같은 꼴).
- 실화면: 로컬 준비물 서버에서 한 주문을 제작 완료 → 완료 취소한 뒤 '바뀐 것' · '확인한 것'을 찍어 전 · 후를 본다.

### 7. 단계 나눔
- 0단계: 사장님 답(9절) · 운영 숫자(5절 SQL — 허락 받은 뒤 읽기 전용 한 번).
- 1단계(갈래 가): `compute_window_start` 고침 + `_entry_from_traces` + 읽는 사건 종류 셋 + 6절 시험. `production_change_alerts.py` 는 485줄이라 500줄 한도(`tests/harness/test_file_size_ratchet.py`) 안에 넣으려면 되짚기 함수를 `foms/services/production/` 아래 작은 모듈로 둔다(① 의 `change_entry_time.py` 옆).
- 2단계(필요할 때만 — 갈래 나 + 다): 0단계 숫자에서 진입 사건 없는 요즘 주문이 꾸준히 보이면 그때 설계를 다시 보여 드린다.

### 8. 안 바꾸는 것
- D22(넘어온 뒤 바뀐 것만) · D20(만들 주문만 셈) · 11-28 같은 때 표지(`same_write`) · ① 같은 초 규칙.
- 컨펌 단계 주문의 창(지금 그대로 `_window_before_floor`).
- 현장 알람 · 벨 알림 — 쓰는 순간의 단계로 거르는 길이라 이 창을 안 쓴다(`foms/services/notifications/production_change.py:140-146`).

### 9. 사장님께 여쭐 것
1. 고치는 방법
   - **가(권고)**: 이미 있는 기록으로 넘어온 때를 다시 셈. DB 는 안 바꿈, 하루 안에 끝남.
   - 나: 넘어온 때를 주문에 새 칸으로 따로 적고 옛 주문은 한 번 채움. 앞으로 생길 빈틈에 더 단단하지만 손이 많이 감.
2. 넘어온 기록이 없는 옛 주문을 어디부터 보여 줄지
   - **가(권고)**: 확실한 흔적부터만(제작 시작 기록, 그것도 없으면 처음 제작 완료 · 완료 취소 때부터). 컨펌 기다리던 때 바뀐 것은 다시 안 뜸. 그 사이 바뀐 것은 빠질 수 있음.
   - 나: 넉넉하게(도면 확정 뒤 바뀐 것 모두). 놓치지 않지만 컨펌 기다리던 때 바뀐 것이 다시 뜰 수 있음.

**정해진 것(사장님 답 205, 2026-12-02, 글자 그대로)**: "이미 있는 기록으로 다시 셈하기 (Recommended)" — 1 은 가(되짚기, DB 그대로), 2 는 가(확실한 흔적부터만).

### 10. 만든 것(1단계, 2026-12-02)

- 창 시작은 여전히 `compute_window_start` 한 곳이다. 지금 생산 · 시공 단계면 창 = 늦은 쪽(넘어온 때, 본인 확인). 넘어온 때 = 바닥선(진입 사건), 없으면 `foms/services/production/change_entered_at.py` 의 `entered_by_traces`. 컨펌 등 그 밖 단계는 `_window_before_floor` 그대로. 같은 초 규칙(①, `change_entry_time.py`)은 새 창에도 그대로 걸린다.
- 읽는 사건 종류에 안쪽 이동 셋(`PRODUCTION_COMPLETED` · `PRODUCTION_COMPLETE_REVERTED` · `PRODUCTION_REWORK_STARTED`)을 더했다 — 사건 읽기는 주문 몇 개든 그대로 1번.
- 설계서와 다르게 한 것(작은 쪽):
  - 4.1 ② 는 "단계 기록 줄, 없으면 첫 안쪽 이동"이 아니라 **둘 가운데 이른 쪽**이다. 둘 다 '이때는 이미 생산에 있었다'는 확실한 흔적이라 이른 쪽이 넘어온 때에 더 가깝다. 강제 단계 변경 · 칸 하나 고치기는 단계 기록 줄을 안 남겨 기록 줄이 첫 안쪽 이동보다 늦을 수 있다.
  - 흔적(단계 기록 줄 · 안쪽 이동)은 생산 · 시공에서 밖으로 나간 마지막 사건 **뒤의 것만** 쓴다 — 나갔다가 사건 없이 다시 든 주문이 앞선 머묾의 흔적으로 창을 당기지 않게.
  - `_DOWNSTREAM_STAGES` · `_STAGE_MOVE_EVENT_TYPES` 의 정의를 새 모듈로 옮기고 `production_change_alerts.py` 에는 같은 이름으로 받아 둔다(500줄 한도 — 484줄).
  - 생산 · 시공 단계인데 진입 사건 없이 컨펌 진입 `STAGE_CHANGED`(옛 길)만 있는 주문은 예전엔 그 컨펌 진입 때부터 보였다. 이제는 되짚은 넘어온 때부터라 컨펌 기다리던 동안 바뀐 것이 빠진다(D22 와 같은 쪽 — 2.1 의 "꼬리를 거치지 않는다"를 그대로 따른 결과).
- 시험: `tests/domains/test_production_change_entered_at_1202.py`(실제 쓰기 길 — 고치기 전 코드에서 11개 가운데 9개 빨강 — 초록 둘은 안쪽 이동이 없는 주문 · 나간 뒤 다시 든 주문의 대조군, 고친 뒤 11개 초록).
- 운영에 올리면 달라져 보이는 것(코드로 추론, 운영 숫자는 5-2 SQL 로 잰다):
  - 다시 보이는 줄 = 지금 생산 · 시공 단계이고 진입 사건이 있고 컨펌 진입 `STAGE_CHANGED` 가 없는 주문에서, 생산에 넘어온 때와 마지막 안쪽 이동(완료 취소 · 수정 제작 · 제작 완료 · 강제 · 칸 하나 고치기) 사이에 들어온 시공일 변경 · 도면 재전달(바로 반영) · 수정 요청 · 도면 수정 중/취소/반려 · 공장 바뀜. 진입 사건 없는 옛 주문은 안쪽 이동 사건이 있을 때만, 되짚은 때와 마지막 단계 쓰기 사이의 줄(없으면 전과 같다).
  - 보는 사람마다: 그 주문을 그 줄 뒤에 [확인했어요] 누른 사람에게는 '확인한 것'에만 들고, 그 줄보다 앞에 눌렀거나 안 누른 사람에게는 빨간 '바뀐 것'(탭 숫자 · 받은함 · 날짜 줄 '바뀜' · 카드 표)으로 다시 뜬다.
  - 생산 첫 화면은 만들 주문(생산 단계)만 센다(D20) — 빨간 표가 늘어나는 것은 **완료 취소 · 수정 제작 뒤 지금 생산 단계에 있는 주문**뿐이다. 제작 완료(시공 단계) 주문은 작업 시트를 열었을 때만 이력 · 알림이 다시 보인다.
  - 폰 · 벨 알림은 새로 가지 않는다(쓰는 순간의 단계로 거르는 길이라 이 창을 안 쓴다, 8절).
