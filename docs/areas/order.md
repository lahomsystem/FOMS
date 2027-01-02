# 주문 탭

지금 맞는 사실만 적는다. 바뀐 이력은 커밋에 있다. '확인 못 함'이라고 적은 것은 저장소만 보아서는 알 수 없는 것이다.

## 무엇에 쓰고 누가 쓰나

주문을 새로 넣고, 찾고, 고치고, 단계를 옮기고, 버리는 화면이다. 영업의 '내 할 일', 주문 보류, 바뀐 내역, 할 일 승인도 이 탭이 맡는다. 주문의 단계와 상태를 바꾸는 규칙은 모든 탭이 여기 것을 쓴다.

| 누구 | 할 수 있는 일 |
|---|---|
| 로그인한 직원 | 주문 목록을 본다 |
| 관리자 · 매니저 · 직원(조회 전용 계정은 빼고) | `/add` 와 `/edit` 를 연다. 칸마다 고칠 수 있는 팀이 다르다 |
| 관리자 · 매니저 | 목록에서 한꺼번에 바꾸기, 휴지통으로 보내기와 되살리기 |
| 관리자 | 사유를 적고 막힌 문을 넘는 '강제 진행' |

누가 무엇을 쓸 수 있는지는 `foms/services/orders/order_mutation_policy.py` 와 `foms/services/erp_permissions.py` 가 정한다.

## 주소

| 주소 | 하는 일 |
|---|---|
| `/` | 주문 목록. `/bulk_action` 은 고른 주문을 한꺼번에 바꾼다 |
| `/add` · `/edit/<주문 번호>` · `/erp/orders/<주문 번호>` | 새 주문 · 고치기 |
| `/trash` · `/delete/<주문 번호>` · `/restore_orders` | 휴지통 |
| `/api/orders/<주문 번호>/structured` | 주문 화면의 저장(PUT 은 통째로, `/fields` 는 칸 하나) |
| `/api/orders/erp/draft` 와 그 아래 · `/api/order-draft` | 쓰다 만 주문 |
| `/api/update_order_status` · `/api/bulk_update_order_status` | 상태 바꾸기(한 건 · 여러 건) |
| `/api/update_order_field` | 칸 하나 고치기. 여러 탭의 표가 함께 쓴다 |
| `/api/orders/<주문 번호>/workflow/stage-override` | 단계 강제로 바꾸기 |
| `/api/orders/<주문 번호>/quest` · `/events` · `/field-changes` | 할 일 승인 · 이력 · 바뀐 칸 |
| `/api/my-tasks` · `/api/orders/<주문 번호>/hold` | 내 할 일 · 주문 보류 |

## 주요 파일

**옛 코드(직원이 지금 쓰는 것)**

- 화면: `foms/web/orders/` 의 `listing.py`(목록 · 새 주문) · `edit.py` · `trash.py`, `templates/orders/`, `static/js/orders/`, `static/css/contexts/orders/`. 같은 폴더의 `dashboard.py` 와 `history.py` 는 대시보드 탭이 맡는다.
- 저장 주소: `foms/api/orders/`, `foms/api/erp_orders_structured.py`, `foms/api/erp_order_draft.py`, `foms/api/quest.py`, `foms/api/events.py`
- 업무 규칙: `foms/services/orders/`. 단계 전환은 `order_transition_service.py`, 상태를 읽는 규칙은 `state_axes.py` 다. 표의 칸을 맞추는 것은 `foms/services/erp_sync_columns.py` 다.

**새 코드**: `foms/areas/` 의 `order_` 로 시작하는 폴더와 `my_tasks`. 화면은 `frontend/` 와 `templates/` 의 같은 이름이다. `order_estimate` 만은 견적 탭 것이다.

- 꺼 놓은 것: `order_rules`(화면 없는 규칙) · `order_upkeep`(뒷일) · `order_list` · `order_new` · `order_edit` · `order_save` · `order_detail` · `order_stage` · `order_field` · `order_quest` · `order_changes` · `order_inbox` · `order_lookup` · `order_trash`
- 처음부터 새 코드로 만들어 지금 쓰는 것: `my_tasks` · `order_hold` · `order_extras`

**시험**: 옛 코드와 새 코드에 함께 돌릴 것은 `tools/qa/test_lists/order_*.txt`, 둘을 견주는 것은 `tests/areas/order_*`, 화면은 `tests/frontend/order_*` 다.

## 스위치와 지금 상태

- 새 코드는 관리자 화면 `/admin/area-switches` 에서 구역마다 켠다. 스테이징에는 올라가 있고 꺼 두었다고 `docs/AI_STATUS.md` 1월 2일 '코드 전면 재작성' 줄에 적혀 있다. 실제 값은 DB 에 있어 확인 못 함.
- 운영에는 꺼 놓은 새 코드가 없다. `git ls-tree --name-only origin/production foms/areas/` 로 본다.
- `FOMS_ORDER_HOLD`(주문 보류)와 `FOMS_MY_TASKS`(내 할 일)는 운영에 켰다고 `docs/AI_STATUS.md` 에 적혀 있다.
- 내 컴퓨터에서는 `FOMS_NEW_AREAS=order_stage,order_field` 처럼 적어 켠다.

## 꼭 지킬 규칙과 이유

1. **옛 코드를 고치면 새 코드도 함께 고친다.** 하나씩 맞춰 본 뒤 `python -X utf8 tools/qa/in_step.py seen order "<알려 준 이름>"` 으로 장부에 적는다. `listing.py` 를 고치면 `account` 와 `frame` 장부도 어긋났다고 나온다.
2. **단계와 AS 는 따로다.** 단계는 `workflow.stage`, AS 는 `as_lifecycle` 에 있고 `orders.status` 는 둘을 섞어 보여 주는 글이다. AS 로 바꿔도 단계를 덮지 않는다. 덮으면 도면 · 생산 · 시공 목록에서 빠진다.
3. **AS 탭은 `orders.as_axis_status` 칸만 본다.** `status` 를 바로 쓰는 길을 만들면 바로 뒤에 `sync_as_axis_after_status_write` 를 부른다. 문서를 함께 고치는 길은 `sync_erp_flat_columns` 가 맞춘다.
4. **`as_axis_status` 는 저절로 지우지 않는다.** 일괄 완료 한 번에 AS 목록이 통째로 사라진 적이 있다(2026-08-14). 비우는 길은 [AS 접수 취소] 하나다.
5. **열린 AS 가 있는 ERP 주문은 단계를 옮겨도 AS 글을 지킨다**(`open_as_outranks_main_status_write`).
6. **화면의 상태 고르기에는 완료와 AS 를 넣지 않는다.** 완료는 [완료], AS 는 [AS 접수]로만 한다. ERP 가 아닌 옛 주문의 수정 화면만 예외다.
7. **완료는 CS 완료 한 길로만 쓴다**(`complete_path_policy.py`).
8. **상태를 쓰기 전에 주문을 잠근다.** 먼저 읽으면 남이 저장하던 것을 덮는다. 여러 건은 번호 차례로 잠근다.

## 전에 문제가 생겼던 곳

- **상태만 AS 로 바꾼 주문이 AS 탭에 나오지 않았다**(1-02에 고침). 9월 4일에 AS 가 단계를 덮지 않게 하면서, 단계를 쓸 때만 돌던 칸 맞추기도 함께 건너뛰었다. 한 건 · 여러 건 · 칸 고치기 · 목록 일괄의 네 길이 그랬다. 수정 화면은 9월 8일에 먼저 고쳤다.
- **그 전에 바뀐 옛 주문은 저절로 고쳐지지 않는다.** 그 주문을 주문 화면에서 다시 저장하면 나온다. 한꺼번에 채우는 도구는 `tools/ops/backfill_as_axis_status.py` 다(`--apply` 를 붙이지 않으면 세기만 한다). 몇 건인지는 확인 못 함.
- **AS 로 바꿨다가 상태만 되돌리면 AS 탭에 남는다**(남은 문제). 위 4번 규칙 때문이다. ERP 가 아닌 주문은 AS 건이 없어 [AS 접수 취소]도 안 된다. ERP 주문은 'AS 완료'로 바꿨다가 되돌릴 때만 그렇다.
- **끝난 AS 가 있는 주문의 상태만 다시 'AS 접수'로 바꾸면 AS 탭의 '완료' 쪽에 나온다**(남은 문제). AS 건 기록이 상태 글보다 먼저다. 다시 접수하려면 [AS 접수]를 쓴다.

## 확인하는 법

명령 앞에는 모두 `. /tmp/foms-env.sh;` 를 붙인다. 이 파일은 `bash tools/qa/cloud_ready.sh` 를 돌리면 생긴다. 시간은 클라우드 컴퓨터(CPU 넷)에서 1월 2일에 잰 것이다.

| 무엇을 보나 | 명령 | 걸린 시간 |
|---|---|---|
| 옛 코드와 새 코드가 맞는지 | `python -X utf8 tools/qa/in_step.py` | 40초 |
| AS 칸 시험 | `python -m pytest -q -n 2 -p no:cacheprovider tests/domains/test_as_axis_projection.py` | 8초 |
| 단계 · 칸 · 목록 · 고치기, 옛 코드로 | 아래 첫째 줄 | 4분 17초 |
| 같은 것을 새 코드로 | 아래 둘째 줄 | 4분 56초 |
| 옛것과 새것을 견주는 시험 | `python -m pytest -q -n 4 -p no:cacheprovider tests/areas/order_{stage,field,list,edit,rules}` | 3분 |

```bash
. /tmp/foms-env.sh; python -m pytest -q -n 4 -p no:cacheprovider $(grep -hv '^#' tools/qa/test_lists/{order_stage,order_field,order_list,order_edit}.txt | sort -u)
. /tmp/foms-env.sh; FOMS_NEW_AREAS=order_stage,order_field,order_list,order_edit,order_rules FOMS_NEW_AREAS_PARTIAL=1 python -m pytest -q -n 4 -p no:cacheprovider $(grep -hv '^#' tools/qa/test_lists/{order_stage,order_field,order_list,order_edit}.txt | sort -u)
```

- 둘째 줄은 19개가 실패한다. 1월 2일의 고침 전에도 같은 19개가 실패했다. 왜 그런지는 아직 가리지 않았다.

## 지금 하는 것과 다음에 할 것

- 1월 2일 현재 고치고 있는 것은 없다.
- 다음: 위의 '남은 문제' 둘을 고칠지 정한다. 새 코드로 돌릴 때 실패하는 19개의 까닭을 가린다.

## 실제 기기로 사람이 볼 것

- 휴대폰: 새 주문을 네 걸음으로 넣기, '내 할 일' 서랍, 보류 알림
