판정: 승인 (사장님 2026-12-29 — "열기 · 우리 직원만 확인", 설계서를 보고 "이대로 만들기")

# 협력사 주문의 AS 도면 열기 (2026-12-29)

바탕 설계서: `2026-11-11-as-drawing-after-completion_SPEC.md`. 그때 협력사 주문은 "1차에서 막는다"(§7)로 미뤄 두었다.

## 1. 왜

- AS 화면의 [도면팀 부탁]은 협력사 주문이면 나오지 않는다(#6594).
- 주문 화면의 AS 접수 창에서는 협력사 주문도 부탁이 된다. 그 뒤로는 작업실 카드 · 주문 화면 확인 단추가 모두 막혀 있어, #6187 은 도면이 온 채로 12-18 부터 멈춰 있다.

## 2. 바뀌는 것

1. **AS 화면** — 협력사 주문도 시공이 끝났고 AS 접수가 열려 있으면 [도면팀 부탁]이 나온다. 조건은 우리 주문과 같다.
2. **도면 작업실** — 협력사 주문의 AS 카드가 나온다. 그리기 · 파일 올리기 · 보내기 · 도면방 보내기를 우리 주문처럼 한다.
3. **주문 화면** — 온 AS 도면을 CS · 영업이 보고 [확인했어요] 또는 [고쳐 주세요]를 누른다. 도착 알림은 지금처럼 CS 팀에 간다.
4. **#6187** — 데이터는 손대지 않는다. 올린 뒤 주문 화면에서 [확인했어요]를 누르면 끝나고, 12-22 에 다시 접수된 AS 에 새로 부탁할 수 있다(같은 순서를 로컬에서 만들어 확인함).

## 3. 협력사 직원 화면을 지금 그대로 두려고 함께 하는 일

1. **부탁 사진을 협력사 화면에서 뺀다.** 막음만 풀면 [도면팀 부탁]에 붙인 사진이 협력사 화면 'AS 내역 · 처리 사진'에 나온다(로컬에서 확인. 부탁 글은 안 나온다). 도면 부탁 기록(`as_drawing.rounds[*].request_log_id`)에 묶인 사진은 협력사 화면의 두 목록에서 뺀다.
2. **AS 접수 없이 도면팀이 먼저 시작하는 길은 협력사 주문에서 닫아 둔다.** 그 길은 AS 접수를 새로 만들고, 그때 적은 글이 협력사 화면 '접수 내역'에 나온다. AS 접수가 열려 있으면 도면팀이 바로 시작할 수 있다. 접수가 없으면 "AS 접수부터 해 주세요."로 알린다(409 `AS_NOT_OPEN`). 작업실 검색 줄의 "AS 도면 시작할 수 있어요"도 이때는 같은 글로 바꾼다.
3. 협력사 계정이 AS 도면 주소를 부르면 지금처럼 403 이다.

## 4. 바꾸지 않는 것

알림 받는 사람, 영업 '내 할 일'(협력사 주문은 원래 나오지 않는다), 거래명세서와 돈 계산, 원래 최종 도면, DB 구조, 환경변수.

## 5. 고치는 곳

| 하는 일 | 옛 코드 | 새 코드 |
|---|---|---|
| 부탁 단추 조건에서 협력사 막음을 뺀다 | `foms/services/orders/as_drawing_views.py` `can_request` | `foms/areas/drawing_as/service/drawing_views.py` `can_request` |
| 서버의 협력사 막음(409 `PARTNER_ORDER`)을 뺀다 | `foms/api/drawing/as_drawing.py` `_load_order` | `foms/areas/drawing_as/routes/drawing.py` `load_order` |
| 접수 없는 협력사 주문의 시작을 막는다(409 `AS_NOT_OPEN`), `can_start` 도 같은 조건 | 같은 파일 `api_as_drawing_start` · `api_as_drawing_get` | 같은 파일의 같은 함수 |
| 작업실 카드 | `foms/services/drawing_workbench_as_rows.py` `build_as_drawing_detail` | `foms/areas/drawing_workbench/service/as_rows.py` `build_as_drawing_detail` |
| 작업실 검색 줄 글 | 같은 파일 `as_search_hit_row_fields` + `foms/web/drawing/workbench.py` `_row_add_queue_extras` | 같은 파일의 같은 함수 + `service/list_rows.py` `_row_add_queue_extras` |
| 부탁 사진을 협력사 화면에서 뺀다 | `foms/services/partners/as_history.py` `as_history_for_partner` · `completion.py` `as_progress_for_partner` | `foms/areas/partner_portal/service/as_history.py` · `completion.py` 의 같은 함수 |

작업실 카드의 규칙:

- `usable` 은 "시공이 끝난 주문"만 본다(협력사를 가르지 않는다).
- `can_start` 는 우리 주문이면 지금과 같고, 협력사 주문이면 열린 AS 접수가 있을 때만 참이다.
- `show` 는 우리 주문이면 지금과 같다. 협력사 주문은 지금 차수나 지난 차수가 있을 때, 또는 도면팀이고 열린 AS 접수가 있을 때 나온다.

바탕 설계서 §4.4-1 · §4.4-5 · §6.3 · §7 의 협력사 줄도 함께 고친다.

## 6. 시험

- 협력사 주문으로 부탁 → 시작 → 보내기 → 확인, 고쳐 주세요 → 다시 보내기.
- 보낸 도면이 남은 채 AS 가 끝나고 다시 접수된 주문(#6187 과 같은 순서)에서 확인과 새 부탁.
- 협력사 화면 두 목록에 부탁 사진이 없고, 접수 사진과 처리 사진은 그대로 나온다.
- 접수 없는 협력사 주문은 시작이 409, 우리 주문은 지금처럼 접수하며 시작된다.
- 협력사 계정은 AS 도면 주소가 모두 403.
- 지금 협력사 주문을 409 로 못 박은 시험(`test_as_drawing_dashboard_request.py`)은 새 규칙으로 바꾼다.

## 7. 올리는 순서

deploy → CI → 스테이징 화면 확인(직원 화면과 협력사 화면). 운영은 사장님이 말씀하실 때 올린다.
