# 한 현장 날짜 나눠 시공 — 생산 탭에서만 날짜별로 나누기 (설계서)

- 날짜: 2026-12-17 · 상태: 초안(사장님 확인 전) · 등급: 코어(생산 단계 쓰기 · 밤 자동 넘김) → 설계 → 승인 → 구현
- 바탕 브랜치: `session/tablet-prod-ui` @ `6c80fcf33`
- 앞 결정: `docs/specs/2026-11-21-item-construction-done_SPEC.md:190-198`("제품별 생산 완료 표시는 만들지 않는다"). 이 문서는 그 결정을 **생산 탭에서만** 바꾼다.

## 1. 왜 하나

운영 주문 6385 는 제품 6개 가운데 4개가 12/16, 2개가 12/17 시공이다. 밤 자동 넘김(`tools/cron/auto_advance_production.py` → `foms/services/production/auto_advance.py`)이 12/16 에 주문 전체를 시공 대기로 넘겨서, 12/17 제품이 생산 탭에서 사라졌다.

사장님 말씀(글자 그대로):
- "한 현장에 제품별로 날짜 나눠 시공하는 건은 제품 개별로 생산탭에 날짜별로 표기 돼야지"
- "erporder > 항목시공일에 각 각 돼 있어"
- 자동 넘김 → "2건으로 각각 나눠야지" → 다시 여쭌 답: "생산 탭에서만 날짜별 2건"
- 오늘 제품 → "생산팀에는 내일것 부터 보이면 되지"
- 완료 단추 → "날짜별 완료 단추 만들기"
- 제품에 이어지지 않은 도면 → 날짜 줄마다 모두 보인다(총괄이 정리해 넘긴 결정).

**뜻을 정리하면**: 영업 · 출고 · 돈에서는 지금처럼 주문 한 건이다. 생산 탭에서만 같은 날 시공하는 제품끼리 한 묶음(이하 "날짜 묶음")이 되고, 묶음마다 줄 · 카드 · 완료가 따로 있다. 묶음을 완료하면 그 날 제품만 시공 쪽에 "제작 끝남"으로 보인다.

### 코드에서 확인한 사실
- 제품 시공일 = `structured_data.items[].construction_date`(쉼표로 여러 날). 비면 주문 날 `schedule.construction.date` 를 물려받는다(`foms/services/orders/item_construction_done.py:110-134` `item_lines`).
- 주문 칸 `erp_construction_date` 는 쉼표 글 전체가 아니라 **첫 10글자(첫 날)만** 담는다(`foms/services/erp_sync_columns.py:125` → `foms/services/erp_display.py:184-205`). 그래서 6385 는 `^YYYY-MM-DD$` 거르기(`auto_advance.py:52-67`)에 걸려 12/16 에 넘어갔다. (운영 DB 값은 보지 않았다 — 코드로만 확인.)
- 날짜를 모을 때 제품과 날의 짝이 사라진다: `construction_dates.py:59-70` `all_construction_dates` → `ship_dates.py:105-107` `_build_days` → `ship_dates.py:179-246`(`ship_fields` · `placed_days` · `pane_slots`).
- 장(pane)마다 그 날로 다시 센 얕은 사본을 이미 만든다: `production_home_days.py:196-216` `_pane_row`, 놓는 곳 `:300-303`. 이 자리를 그대로 쓴다.
- 도면 → 제품 잇기: `drawing_confirm_partial.py:148` `file_item_uids`, 쓰는 곳 `part_color.py:56` `linked_items`.
- 공장별 완료가 같은 꼴의 본보기다: 표지 `sd.production.factory_done`(`drawing_factory.py:260-273` `factory_done_entry` — 새 장이 오면 저절로 풀림), 쓰기 `factory_complete.py:130-165`, 마지막이면 제작 완료 길(`:168`).
- 시공 쪽은 이미 "생산 단계인데 먼저 시공하는 제품" 주문을 목록에 싣는다: `item_construction_view.py:198-226` `annotate_split_rows`(글 "생산 · 부분 시공" · "생산 중 — 먼저 시공하는 제품만 기록해요"), `foms/api/construction/orders.py:219` `split_production_start_allowed`.

## 2. 날짜 묶음 정하기

새 모듈 `foms/services/production/date_groups.py` 한 곳에서만 정한다.

1. 대상 제품 = `item_lines(sd)` (취소 제품은 이미 빠짐) 가운데 `is_no_drawing(item)`(`item_no_drawing.py`)이 아닌 것.
2. 제품의 **묶음 날 = 그 제품의 첫 시공일**(`line.dates[0]`). 날이 빈 제품은 물려받은 주문 날의 첫 날. 생산은 첫 시공일까지 끝나야 하므로 첫 날로 묶는다.
3. 서로 다른 묶음 날이 **둘 이상**이고 확정 도면이 1장 이상이면 "날짜 나눔 주문"이다. 아니면 지금 코드 길을 그대로 탄다(5절).
4. 묶음의 도면 = `file_item_uids` 가 그 묶음 제품에 닿는 도면 + **어느 제품에도 안 이어진 도면**(모든 묶음에 든다).
5. 결과 꼴(읽기 전용, 쿼리 0):
```python
DateGroup(day="2026-12-16", uids=("u1","u2","u3","u4"), keys=("k1","k2","k9"), names=("붙박이장", ...))
date_groups(sd) -> list[DateGroup]   # 날 순. 나눔 주문이 아니면 []
```

## 3. 저장 꼴 (마이그레이션 없음)

`structured_data.production.date_done` 에 날짜마다 표지 하나. 공장 표지(`factory_done`)와 같은 꼴 · 같은 "살아 있음" 판정이다.
```json
"production": {
  "date_done": {
    "2026-12-16": {"at": "2026-12-16T05:10:00", "by": 41, "by_name": "윤검수",
                   "uids": ["u1","u2","u3","u4"], "keys": ["k1","k2","k9"],
                   "source": "button", "batch": null}
  }
}
```
- `source` = `button`(사람) · `auto`(밤 자동 넘김, `batch` = `advance-YYYY-MM-DD`) · `final`(마지막 완료가 남은 날을 같이 씀).
- **살아 있음** = 지금 그 날 묶음의 `uids` ⊆ 저장 `uids` 이고 `keys` ⊆ 저장 `keys`. 새 도면 · 새 제품이 그 날에 들어오면 저절로 풀린다. 그 날 묶음이 사라지면(제품 날짜를 옮김) 표지는 버린다(읽을 때 무시).
- 쓰기는 늘 규약대로:
```python
sd = copy.deepcopy(_ensure_dict(order.structured_data))
prod = sd.setdefault("production", {})
prod.setdefault("date_done", {})[day] = entry      # 취소면 .pop(day, None)
order.structured_data = sd
flag_modified(order, "structured_data")
```
- 쓰기 자리는 `execute_order_mutation` 콜백 안(공장 완료와 같은 정책 꼴). REV-99 허용 목록 `docs/harness/foms_order_mutation_writer_allowlist.json` 에 새 쓰기 파일을 올린다.

## 4. 단계가 움직이는 때

| 일 | 주문 단계 | 날짜 표지 |
|---|---|---|
| 앞 날 묶음 완료 | **생산 그대로** | 그 날 표지 씀 |
| 마지막으로 남은 묶음 완료 | 생산 → 시공 대기(지금 제작 완료 길 그대로) | 남은 날 표지를 `final` 로 같이 씀 |
| 지금의 [제작 완료](주문 통째) | 생산 → 시공 대기 | 안 쓴 날 표지를 모두 `final` 로 |
| 마지막 공장 완료(2공장) | 생산 → 시공 대기 | 같음 — 모든 공장 끝 = 모든 장 끝이라 모든 묶음이 이미 준비됨 |

- 마지막 판정은 주문 행을 잠근 뒤 "이 표지를 쓰면 모든 묶음이 살아 있나"로 한다(두 사람이 동시에 눌러도 한쪽만 마지막 — 공장 완료와 같은 방식).
- 마지막 완료는 `complete_order._apply_complete_side_effects`(`complete_order.py:94-124`)를 그대로 부르고, 그 안에서 `mark_remaining_factories` 옆에 `mark_remaining_dates(sd, user)` 한 줄을 더한다.

### 시공 쪽이 읽는 법
- 시공 화면은 이미 생산 단계 나눔 주문을 "생산 · 부분 시공" 줄로 싣는다(`item_construction_view.py:198-226`). 새 칸 · 새 배지는 만들지 않고, **같은 줄의 안내 한 줄(`split_production_note`)만** 바꾼다.
  - 그 날 표지가 살아 있으면: "12/16 제품은 제작이 끝났어요"
  - 아니면 지금 글 그대로: "생산 중 — 먼저 시공하는 제품만 기록해요"
- 주의: 시공 쪽 나눔 판정(`is_split_order`)은 제품의 **마지막** 날로 가른다. 생산 쪽은 **첫** 날로 가른다. 제품마다 날이 하나뿐인 보통 경우(6385 포함)는 둘이 같다. 다른 경우는 안내 한 줄이 안 붙을 뿐 동작은 지금과 같다.

## 5. 지금과 똑같아야 하는 주문(음성 대조군)

`date_groups(sd) == []` 이면 아래 어디에서도 새 길을 타지 않는다. 화면 HTML · JSON · 자동 넘김 결과가 바이트까지 같아야 한다.
- 제품이 모두 같은 날(날이 하나).
- 이틀 연속 시공인데 제품 날짜를 따로 안 나눔(모든 제품이 주문 날 "16,17"을 물려받아 첫 날이 모두 16).
- 제품 A "16", 제품 B "16,17"(첫 날이 같음).
- 다른 날 제품이 모두 "도면 없음"(운임추가 · 철거비)뿐.
- 다른 날 제품이 모두 취소됨.
- 확정 도면이 0장(주문 카드 `@order` 한 장 주문).
- 스위치 `FOMS_PRODUCTION_DATE_SPLIT_ENABLED=0`.

## 6. 밤 자동 넘김 (묶음마다)

`auto_advance.py` 를 아래처럼 바꾼다. 나눔 주문이 아니면 지금 `advance_one` 그대로다.
1. **후보 넓히기**: 지금 거르기(`erp_construction_date <= limit`)는 주문 칸 첫 날만 본다. 제품 날이 주문 칸 첫 날보다 이른 주문을 놓치지 않게, 생산 단계 ERP 주문 가운데 `schedule.construction.date` 에 쉼표가 있거나 제품 `construction_date` 가 있는 주문을 한 번 더 읽어(쿼리 1번) 파이썬에서 `date_groups` 로 거른다. 밤 한 번이라 화면 성능과 무관하다.
2. 주문 단위 건너뛰기(`skip_reason` `auto_advance.py:69-94`)는 그대로 먼저 본다: `gone` · `draft` · `stage_changed` · `as` · `on_hold`. 보류는 주문 통째라 모든 묶음이 멈춘다.
3. 그 다음 `day <= limit` 이고 표지가 살아 있지 않은 묶음마다:
   - `drawing_revising`: 주문 통째 막힘이거나, 막힌 도면이 그 묶음 `keys` 에 들면 그 묶음만 건너뜀.
   - `production_in_progress`: 그 묶음 장에 진행 기록이 하나라도 있는데 그 묶음이 다 끝나지 않았으면 건너뜀(판정 = `complete_ready(sd, marks, keys=group.keys)`, 7절).
   - 통과하면 표지를 `source="auto"`, `batch` 로 쓴다. 그게 마지막 묶음이면 지금 `advance_one` 의 전이 길을 탄다.
4. 결과 글: 묶음마다 `advanced_date:2026-12-16` · `skip_date:2026-12-17:production_in_progress` 처럼 남겨 아침 보고에 날짜가 보이게 한다.

되돌리기: 지금처럼 `batch` 이름으로 찾는다. 날짜 표지에도 `batch` 가 있어 같은 도구가 지울 수 있다.

## 7. 다른 기능과 만나는 곳

- **완료 판정**: `part_progress.py` 의 `part_progress` · `complete_state` · `complete_ready`(`:198-268`)에 `keys: Optional[Iterable[str]] = None` 을 더한다. `keys` 가 오면 `sheet_keys` 결과를 그 안으로 줄인다. `None` 이면 지금과 같다.
  - 카드를 안 쓰는 주문(공정 칸 손 체크)은 칸이 주문에 하나뿐이라 날짜로 못 나눈다. 이때는 지금 주문 규칙을 그대로 쓴다(칸을 하나도 안 켰으면 막지 않고, 하나라도 켰으면 4칸 모두).
- **날짜 완료 취소**: 생산 단계일 때만, 반장 · 관리자(`can_revert_completed`, 공장 완료 취소와 같은 문). 표지만 지운다.
- **[완료 취소](시공 대기 → 생산)**: 도면을 고르면(`read_uncomplete_pick`, 12-10) 고른 도면이 든 묶음의 표지만 지운다. 안 고르면 모든 날 표지를 지운다. 이미 시공일이 지난 날의 표지도 같이 지워질 수 있으니 확인 창에 날짜를 적는다(지금 확인 창 글 자리).
- **[수정 제작]**: 고른 도면이 든 묶음의 표지만 지운다. 고른 것이 공정이면(도면 없는 주문) 모든 날 표지를 지운다.
- **보류**: 주문 통째. 보류 중에는 날짜 완료도 막는다(409 `HOLD_ACTIVE`, 같은 글).
- **공장별 완료**: 공장 표지와 날짜 표지는 서로 따로 산다. 날짜 완료 판정은 공장을 가리지 않고 그 날 장 전부(`factory=None`)를 본다. 어느 쪽 길이든 마지막이면 남은 공장 · 남은 날 표지를 같이 쓴다.
- **"도면 없음" 제품**: 묶음을 만들지 않는다(2절 1). 그 제품만 있는 날은 생산 탭에 줄이 안 선다.
- **취소 제품**: 묶음에서 빠진다. 묶음 제품이 모두 취소되면 그 묶음은 사라지고 표지는 무시된다.
- **날이 빈 제품**: 주문 날의 첫 날 묶음에 든다.
- **제품 날짜를 옮김**: 묶음이 새로 짜인다. 옮겨 간 제품 uid 가 저장 `uids` 에 없으면 그 날 표지는 저절로 풀린다(살아 있음 판정).
- **제품에 안 이어진 도면**: 모든 날 줄에 보이고, 모든 묶음의 완료 조건에 든다(첫 날 전에 끝내야 첫 날을 완료할 수 있다). 카드 표시는 (주문, 도면, 파트) 하나라 한 장에서 체크하면 다른 날 줄에도 같이 체크돼 보인다.

## 8. 화면 (새 칩 · 요약 상자 없음 — 있는 자리만)

**8-1 태블릿 날짜 탭 줄 · 카드** (`ship_dates.py` · `production_home_days.py` · `home_date_macros.html`)
- `pane_slots`(`ship_dates.py:239-246`): 나눔 행이면 `placed_days` 대신 묶음 날마다 `pane_key(day)` 를 쓴다. 오늘 묶음은 지금 규칙대로 "지난 7일" 장으로 간다("생산팀에는 내일것 부터 보이면 되지"). 나눔이 아니면 지금 줄 그대로.
- `_pane_row`(`production_home_days.py:196-216`): 사본에 `date_group`(날 · uids · keys)을 싣고, 품목 글(`v3_product_label`, `production_dashboard_display.py:270`의 같은 함수)을 **그 날 제품만으로** 다시 만든다. 그 날 표지가 살아 있으면 `home_view='done'` · 단계 글 "제작 완료"로 바꿔 그 장의 "제작 완료" 칸에 선다.
- 줄 그림(`home_date_macros.html:91-92` `fph_row`)은 고치지 않는다. 시공일 표(`:28-31` `fph_due`)는 사본의 `day_label` 이 이미 그 날이라 그대로 맞다.

**8-2 도면 카드 판** (`part_board.py:389-405`)
- 498줄이라 줄을 더할 자리가 없다. `files = ctx["files"][int(row["id"])]` 한 줄을 `files = group_files(row, ctx["files"][int(row["id"])])`(새 모듈 `date_groups.py`)로 바꾼다. 나눔 사본이면 그 묶음 `keys` 장만, 아니면 받은 목록 그대로. 줄 수는 늘지 않는다.
- 마지막 검수 뒤 "제작 완료할까요?" 묻기(`foms-production-parts-finish.js`)는 나눔 주문이면 "12/16 제품 제작 완료할까요?"로 묻고 날짜 완료 API 를 부른다.

**8-3 PC 시트** (`pc_view.py:119-154`)
- 사본의 `build_day` 가 이미 묶음 날이라 `_due_day` 는 그대로 그 날을 쓴다. "외 n" 은 나눔 사본이면 0으로(그 줄은 그 날 제품뿐). 품목 글은 8-1 과 같은 사본 값.

**8-4 내 공정 탭 · 아침 칩** (`my_steps.py:52-56` `strip_key`, `part_screen.py:95`)
- 둘 다 `pane_slots(row, today)[0]` 로 카드의 날을 정한다. 카드(도면 key)를 받아 그 도면이 든 **가장 이른 묶음 날**로 고른다: `date_groups.key_day(row, key, today)`. 나눔이 아니면 지금 값.

**8-5 작업 시트** (`templates/production/sheet.html`)
- 나눔 주문이면 [제작 완료] 단추 자리에 날짜 단추를 날 순으로 놓는다: [12/16 제작 완료] · [12/17 제작 완료]. 끝난 날은 [12/16 완료 취소](반장 · 관리자만). 공장 단추(`foms-production-sheet-factory.js`)와 같은 꼴 · 같은 확인 창 · 회색이면 서버가 준 까닭을 상태 줄에.
- 새 JS `static/js/production/foms-production-sheet-date.js`(공장 파일을 본떠 100줄 안팎). 나눔 주문일 때만 싣는다.
- 지금 [제작 완료] 확인 창 글(`production_split_note`)은 나눔 주문에서는 안 쓴다(날짜 단추가 대신 말한다).
- **그날 도면만(사장님 2026-12-24 답 ①)**: 날짜 줄 · 도면 카드에서 연 시트는 주소에 `?day=2026-12-30` 을 달고 그 날 묶음 도면만 놓는다(`sheet_day.py`). 도면 칸 위 날짜 단추로 다른 날을 본다. 도면 번호는 주문 전체 번호 그대로, 머리 시공일은 고른 날. 제품이 안 정해진 도면은 모든 날에 보인다. 날 없이 열면 전부. 나눔이 아닌 주문 · AS 주문은 지금 그대로.
- **자재 칸도 그날 수로(답 ③)**: 날짜 줄의 자재 칸은 그 날 도면만 센다(`material_progress_by_order(days=…)`, 쿼리는 그대로 1번). 저장 응답에도 `days` 를 실어 칸을 날마다 다시 칠하고, 그 칸에서 열면 그 날 도면이 먼저 골라진다. 통계 · 저장 규칙은 그대로.

**8-6 휴대폰 목록**: 생산 탭 휴대폰 목록도 같은 장 · 같은 사본을 쓰므로 날짜 줄이 둘로 보인다. 따로 배지를 더하지 않는다.

## 9. API · 기록

- `POST /api/orders/<id>/production/date-done` 몸 `{date: "YYYY-MM-DD", done: true|false, idempotency_key}`
  - 문: 로그인 → 생산 쓰기(`_production_steps_edit_required`) → 완료는 `can_complete_order`(반장 · 관리자 · 검수 파트), 취소는 `can_revert_completed`.
  - 거절(409, `data.code`): `NOT_SPLIT`(나눔 주문 아님) · `NO_DATE_GROUP` · `INVALID_STAGE` · `HOLD_ACTIVE` · `DRAWING_REVISING` · `DATE_NOT_READY`(+`left`) · `DATE_DONE_ALREADY`(다른 사람이 먼저).
  - 응답 `{success, data: {date_done: {날: 표지|None}, stage, final, changed}, error}`.
- 이벤트(`OrderEvent`): `PRODUCTION_DATE_COMPLETED` · `PRODUCTION_DATE_UNCOMPLETED`, payload `{date, uids, keys, by_name, source, batch?}`. 정책 id `PRODUCTION_DATE_DONE`. 감사 줄(SecurityLog)은 API 층 `_audit_production` 으로 한 줄. 마지막 완료는 지금 `PRODUCTION_COMPLETED` 이벤트에 `final_date` 만 더한다.
- 스위치 `FOMS_PRODUCTION_DATE_SPLIT_ENABLED`(기본 켜짐, `feature_flags.py`). 밤 단계가 읽으므로 web · WORKER · FOMS-cron · SIDEFX 에 같은 값을 둔다. 끄면 5절대로 지금과 같다(이미 쓴 표지는 무시).

## 10. 일꾼 나누기 (fixer 크기)

| 갈래 | 맡는 것 | 파일 |
|---|---|---|
| F1 묶음 · 표지 핵심 | 2 · 3절, 판정 `keys` | `production/date_groups.py`(새) · `part_progress.py` · `feature_flags.py` · `complete_order.py`(`mark_remaining_dates`) · 허용 목록 json |
| F2 쓰기 API | 9절, 7절 취소 · 수정 제작 | `production/date_complete.py`(새, `factory_complete.py` 본뜸) · `api/production/date_done.py`(새) · `platform/blueprints.py` · `api/production/orders.py`(`_apply_uncomplete_side_effects` · 수정 제작에서 표지 지우기) |
| F3 자동 넘김 | 6절 | `production/auto_advance.py` · `tools/cron/auto_advance_production.py` · 되돌리기 도구(배치 이름으로 찾는 곳) |
| F4 놓기 · 읽기 | 8-1 · 8-4 | `ship_dates.py` · `production_home_days.py` · `production_home_read_model.py` · `my_steps.py` · `part_screen.py` |
| F5 판 · 시트 · 시공 글 | 8-2 · 8-3 · 8-5 · 4절 시공 글 | `part_board.py`(한 줄) · `pc_view.py` · `templates/production/sheet.html` · `foms-production-sheet-date.js`(새) · `foms-production-parts-finish.js` · `orders/item_construction_view.py` |

- 순서: F1 먼저(모양 고정) → F2 · F3 · F4 나란히 → F5. 같은 파일을 둘이 고치지 않는다.
- 새 CSS 가 필요하면 `static/css/foundation/erp-pro.css` 에만(인라인 금지). 날짜 단추는 공장 단추 class 를 그대로 쓴다.

## 11. 시험

**음성 대조군(필수, 먼저 만든다)** — `tests/domains/test_production_date_split_negative.py`
- 5절 주문 7가지마다: 날짜 탭 장 묶음 · 카드 판 · PC 칸 · 내 공정 칸 · 작업 시트 HTML · `skip_reason`/`advance_one` 결과를 스위치 켬/끔으로 뽑아 **바이트 같음**을 본다.

**양성**
- 6385 꼴(4개 16 · 2개 17): 15일엔 16 · 17 장에 줄이 하나씩, 품목 글이 그 날 제품만. 16일엔 16 줄이 "지난 7일"로.
- 도면 판: 16 줄엔 16 제품 도면 + 안 이어진 도면, 17 줄엔 17 제품 도면 + 안 이어진 도면.
- 16 완료 → 단계 생산 그대로, 표지 1개, 이벤트 1줄, 시공 쪽 글 "12/16 제품은 제작이 끝났어요". 17 완료 → 시공 대기 · 표지 2개.
- 마지막 동시 두 요청 → 전이 한 번.
- 16 완료 뒤 16 제품에 새 도면 확정 → 표지 저절로 풀림.
- 자동 넘김: 16일 밤 16만 표지 · 단계 그대로 / 17 장에 기록이 있는데 덜 끝남 → `skip_date:…:production_in_progress` / 주문 칸 첫 날이 17인데 제품이 16 → 후보에 든다.
- 보류 · 도면 고치는 중(통째 · 그 묶음 도면만) · AS · 초안 → 묶음 쓰기 0.
- [완료 취소] 도면 고름 → 그 묶음 표지만 / 안 고름 → 전부. [수정 제작] 같음.
- 2공장: 1공장 완료 + 16 완료 + 2공장 완료(마지막) → 남은 날 표지 `final`.
- 취소 제품만 남은 날 · "도면 없음"만 있는 날 → 묶음 없음.
- 권한: 파트 계정이 날짜 완료 취소 → 403 `LEAD_REQUIRED`.
- PG 레인: 표지 JSONB 쓰기 · `flag_modified` 반영 · 허용 목록 시험.
- 화면: Playwright 로 태블릿 날짜 탭 · 도면 판 · PC · 작업 시트를 6385 꼴 시드로 찍어 둔다(실데이터 시드, 주입 행 금지).

## 12. 위험

1. **품목 글 재계산 비용**: 장마다 사본을 만들 때 제품 이름만 다시 모은다(쿼리 0). 나눔 주문만이라 영향이 작지만 `pre_push_smoke` 성능 가드로 잰다.
2. **안 이어진 도면이 첫 날 완료를 막는다**: 마법사 밖에서 올린 도면은 `item_uids` 가 없을 수 있다. 첫 날 완료가 "17 제품 도면까지 끝내야" 되는 것처럼 보일 수 있다 → 열린 질문 2.
3. **시공 쪽과 판정 기준이 다르다**(생산 = 첫 날, 시공 = 마지막 날). 한 제품에 날이 둘인 주문에서 시공 쪽 안내 글이 안 붙을 수 있다. 동작은 지금과 같다.
4. **11-21 결정을 뒤집는다**: 그 설계서 12절 "하지 않는 것" 줄에 이 문서를 가리키는 한 줄을 적는다(구현 갈래 F1 이 함께).
5. **문지기**: 주문 단계는 생산이므로 영업 · 출고 · 정산 화면은 지금과 같다. 출고 화면이 "12/16 제품 제작 끝남"을 보지 않는 것은 사장님 지시 범위대로다.
6. **`part_board.py` 500줄 상한**: 한 줄 바꾸기만 허용. 더 필요하면 `part_board_ctx.py` 로 옮긴다.

## 13. 사장님 답 (2026-12-16, 질문 창 원문 그대로)

1. 날짜 완료 취소 = 반장 · 관리자만 → "만들기 (추천)" 으로 승인.
2. 안 이어진 도면 → "17일 몫에서만 따지기". **마지막 날 묶음의 완료 조건에만 든다.** 앞 날 묶음은 그 날 제품 도면만 끝나면 완료할 수 있다(보이기는 날짜 줄마다 그대로). 7절 · 11절 · 12절 2의 "모든 묶음의 완료 조건" 은 이 줄로 고친다.
3. 카드 없는 주문 → "지금 규칙 그대로 (추천)".
4. 두 날 제품 → "그런경우는 없지 한 제품은 당일시공 됨". 운영에 쉼표 두 날 제품 칸이 17개 있으나 입력 흔적으로 보고, 첫 날 묶음 규칙은 안전장치로만 둔다.
5. 6385 → "17일 건은 다시 17일에 보이게 해야지". 기능 운영 반영 뒤, 생산 단계로 되돌리고 12-16 묶음만 완료로 적는 운영 자료 고치기를 따로 여쭌 뒤 한다.
6. 구현 승인 → "만들기 (추천)".
