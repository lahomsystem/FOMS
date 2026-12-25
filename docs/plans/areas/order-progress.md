# 주문(order) 진행 글

구역 총괄이 적는다. 창이 요약되면 `docs/guides/AREA_MOVE_GUIDE.md` 와 이 글을 다시 읽고 이어서 한다. 가지는 `clean/order` 하나다.

## 덩이마다 어디까지 왔나

끝난 덩이는 아직 없다.

## 작업마다 상태

| 작업 | 상태 | 메모 |
|---|---|---|
| R20-a1 표와 목록 | 됨 | 도면 파일 둘을 빼고 `erp_actions` 의 `notify` · `notice_retry` 를 `order_inbox` 표에 넣었다. 안 쓰인 주소 목록은 도구가 없어 전체 총괄 몫 |
| R20-c0 빈 틀 | 됨 | 파이썬 폴더 14개, 화면이 있는 덩이 9개에 `entries.json` 과 빈 `main.ts`. 빌드 · 형 검사 · `npm test` · ruff 종료 0 |
| R20-m0 파이썬 옮기기 | 하는 중 | 표 14장 모두 `--write`. `same_code.py` 14장 까닭 없는 다름 0. 앱 주소 수 앞뒤 701. 템플릿과 CSS 56개는 글자 그대로 복사했다. 남은 것: 등록을 세는 시험(p2 가 함께 만든다) |
| R20-h1 여럿이 쓰는 조각 | 됨 | 여덟 조각을 `templates/order_rules/shared/` 에 두었다. `test_same_h1.py` 14 passed |
| R20-p1 준비물 · 주소 목록 · 장면 | 하는 중 | 일꾼이 사본에서 한다 |
| R20-p2 시험 목록 · 고정 시험 | 하는 중 | 일꾼이 사본에서 한다 |
| R20-m1 스크립트 옮기기 | 하는 중 | 일꾼이 사본에서 한다 |
| R20-r1 주문 쓰기 문 | 됨 | `test_same_r1.py` 11 passed(PostgreSQL 에서 옛 함수와 나란히 돌려 답 · 영수증 · 주문 값 · 오류를 견준다). `same_code.py` 의 다름 둘은 나눈 `execute_order_mutation` 과 자리를 옮긴 `if_match_enforced` 다. 일부러 틀리게 해 보는 확인은 p1 의 자료가 온 뒤에 한다 |
| 나머지 | 아직 | 차례는 계획서 6절. 옮긴 그대로라 `clean_area.py` 에는 아직 810줄이 걸린다. 손보는 작업에서 없앤다 |

## 전체 총괄이 알린 것

- 푸시는 `git push origin HEAD:refs/heads/clean/order 2>&1 | tail -2` 꼴만 쓰고, 결과를 변수가 든 자리에 남기지 않는다. `git checkout -- <파일>` · `git reset --hard` · `git add -f` · 강제 푸시 · `psql` 로 DB 고치기는 쓰지 않는다. 고친 파일을 되돌릴 때는 `git restore <파일>` 을 쓴다. 일꾼에게도 그대로 넘긴다.
- 덩이가 끝나지 않았어도 한 시간에 한 번은 올린다.

## 정한 것과 까닭

- 계획서와 `owners.md` 가 다르면 `owners.md` 를 따른다. 도면 파일 둘(`erp_orders_blueprint.py` · `blueprint_projection.py`)은 도면 구역으로 보내고, `erp_actions/notify.py` 와 `notice_retry.py` 는 `order_inbox` 가 맡는다.
- `foms/services/orders/` 와 `static/js/orders/` 에는 다른 구역 파일이 섞여 있다. 폴더를 통째로 다루지 않고 `areas.py --list "주문"` 에 나온 파일만 다룬다. 그 목록에 든 `foms/areas/my_tasks/` 와 `templates/my_tasks/` 는 이미 만든 다른 구역이라 뺀다.
- `order_rules` 와 `order_upkeep` 에는 내놓을 주소가 없다. `foms/platform/new_areas.py` 에 적힌 대로 `routes` 폴더를 두지 않는다. 계획서에는 빈 `NEW_VIEWS` 를 두라고 되어 있다.
- 주문을 쓰는 새 파일 열은 옛 파일과 같은 갈래로 저장 길 명단(`foms_order_mutation_writer_allowlist.json`)에 올렸다. 계약이 없는 자리는 올리지 않고 `test_rev_99.py` 의 기준값을 34에서 47로 올렸다. 열은 옛 자리에도 있던 것의 사본이고, 셋(초안 자동 저장 · 칸 하나 고치기 · 입금 확인)은 옛 파일이 통째로 명단에 올라 있어 가려져 있던 자리다.
- 튜플로 한꺼번에 담는 상수(`AUDIT_*` · `DECIDED_*` · `MODE_*` · `STATUS_*` · `KIND_*` · `OUTCOME_*` 등)는 표에 적을 수 없어 새 코드가 옛 모듈에서 불러온다. 손보는 작업에서 새 자리에 적는다.
- `erp_actions/notify.py` 의 세션 듣개 둘과 `_send_pending` 은 옮기지 않았다. 새것도 달면 알림이 두 번 나간다. 옛 듣개가 새 코드가 적은 것까지 한 번만 보낸다. 옛 코드를 지울 때 옮겨야 한다.
- `parts` 라는 폴더는 `.gitignore` 가 무시한다. 그래서 `templates/order_rules/shared/` 와 `templates/order_edit/panels/` 로 이름을 바꾸고 계획서와 작업표도 고쳤다.
- 잔금 배지 조각(`order_rules/shared/deposit_coin_badge.html`)은 회사 이름을 값 `brand_label` 로 받는다. 끼우는 화면이 `current_company().brand_label` 을 넘겨야 한다. 이 조각을 새로 끼우는 다른 구역도 같다.
- `if_match_enforced` 는 요청 설정을 읽어서 `order_save/routes/if_match.py` 로 보냈다(`flask` 는 `routes` 에서만 쓸 수 있다). 부르는 곳은 주문 저장 하나뿐이다. 옛 파일에 이름만 남길 때는 그 이름을 거기서 다시 내보내면 된다.

## 갈림 줄을 넣은 곳

아직 없다.

## 안내서에서 막히거나 모호했던 것 (2026-12-25)

막힌 것

1. **안내서에 나오는 도구 셋이 `clean/base` 에 없다.** `tools/qa/in_step.py` · `tools/qa/leave_names.py` · `tests/support/moved_in_place.py` 다. `in_step.py` 가 없으면 덩이 끝 확인 가운데 하나를 못 하고 장부도 못 만든다. 안내서에는 장부 없이 새 코드를 올리면 자동 검사가 빨개진다고 적혀 있는데, 도구가 올라오기 전에 새 코드를 가지에 올려도 되는지 알 수 없다. 우선 올리고, 도구가 오면 장부부터 만들겠다.
2. **`foms/core/area.py` 의 `uses_new` 가 아직 없다.** 함수로 갈아 끼우는 덩이(`order_rules` 등)는 새 코드와 시험까지만 만들고 옛 함수에 문을 거는 일은 뒤로 미룬다.
3. **`tools/qa/unused_by_area.py` 가 저장소에 없다.** 계획서의 R20-a1 은 이 도구로 30일 동안 안 쓰인 주소를 뽑으라고 한다. 클라우드에서는 할 수 없으니 전체 총괄이 해 주어야 한다. 그동안은 하나도 빼지 않고 모두 옮긴다.

모호한 것

4. 옛 파일에 이름만 남기는 작업(R20-y1)과 옛 코드를 지우는 작업(R20-w1)이 작업표에 있다. 안내서 3절에는 옛 파일을 얇게 바꾸는 커밋을 따로 만들라고 되어 있고, 1절에는 옛 코드를 건드리지 말라고 되어 있다. 클라우드에서 y1 을 어디까지 해야 하는지 알 수 없다. 켜기 전까지의 작업을 먼저 하고 y1 과 w1 은 손대지 않겠다.
5. 틀 템플릿은 건드리지 않는 파일인데, 갈림 줄은 틀 템플릿에도 넣어도 된다고 되어 있다. 갈림 줄만 예외라고 읽었다.
6. 2절에서 진행 글을 읽으라고 하지만 처음에는 그 글이 없다. "없으면 만든다"고 적어 주면 좋겠다.
7. 계획서는 `move_script.mjs` 에 미리 보기가 없다고 하는데 안내서에는 `--dry` 가 있다. 안내서를 따른다.
8. 옛 구역 이름을 계획서에서는 `orders` 라고도 부르지만 `areas.py` 가 아는 이름은 `주문` 이다. `OLD_AREA` 에도 `주문` 을 적는다.
9. 작업표의 R20-a1 은 `areas.py --list "주문"` 이 `order-boundary.tsv` 와 같아야 한다고 한다. 경계 표는 한 칸에 파일을 여럿 묶고 까닭을 적은 글이라 그대로 맞댈 수 없다. 주인은 `area_owners.tsv` 로 확인한다.
