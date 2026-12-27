# 주문(order) 진행 글

**가드 끝** (12-27). 가드 시험 `1 failed, 265 passed`. 남은 하나는 `foms/areas/order_save/service/draft_cookie.py` 의 `flask.session` 이고, 전체 총괄이 바탕의 `foms.core.browser` 로 바꾸기로 한 자리다. 가드로 고친 화면은 진짜 브라우저로 다시 눌러 견주었다. 결과는 `order_compare.md` 의 '가드로 고친 뒤 다시 눌러 본 결과'에 있다.

구역 총괄이 적는다. 창이 요약되면 `docs/guides/AREA_MOVE_GUIDE.md` 와 이 글을 다시 읽고 이어서 한다. 가지는 `clean/order` 하나다.

## 지금 하는 것 · 다음에 할 것

- 지금 하는 것: 없음. 맡은 열네 덩이와 가드 목록이 끝났다
- 다음에 할 것: 전체 총괄의 검토를 기다린다

## 덩이마다 어디까지 왔나

- 덩이 order_inbox(받은 요청) 끝. 견주기 `갈래 11 · 같음 11 · 다름 0 · 못 돎 0`, 관문 `통과 11 · 실패 0`, 구역 시험은 아래 한 가지만 남았다. 새 코드가 order_field · order_quest · order_rules · order_stage 의 새 코드를 부르니 스테이징에는 그 넷의 파일도 함께 올린다(네 스위치를 켤 필요는 없다).
- 덩이 order_list(주문 목록) 끝. 견주기: 누르기 17 · 저장 · 휴대폰 읽기는 같음. 읽기에서 나온 다름 51은 화면 HTML 의 글자 모양(class · 속성 차례)이고 화면 견주기는 `요소 0 다름`, CSS 규칙 30은 이름을 화면 안으로 좁힌 것이다. 관문은 나눠 돌려 모두 통과했다. 화면 시험은 통째로 돌릴 때 컴퓨터가 바빠 기사님 정산 시험 파일 둘(다섯 건)이 시간을 넘겼고, 그 둘만 다시 돌려 `31 passed`. order_new · order_rules 의 파일을 함께 올린다.
- 덩이 order_detail(주문 상세) 끝. 누르기 `갈래 2 · 같음 2 · 다름 0 · 못 돎 0`. 읽기 · 쓰기의 다름은 스타일 파일 주소 · 단계 색을 클래스로 바꾼 자리 · 라벨 인쇄 스크립트가 파일로 나간 것뿐이고, 화면 견주기는 휴대폰 · 태블릿 모두 `CSS 규칙만 26` 이다(요소는 같음). 관문 `통과 9 · 실패 0`, 구역 시험은 새 자리를 보게 고친 둘을 다시 돌려 통과했고 아래 한 가지만 남는다. order_edit · order_trash · order_rules 의 파일을 함께 올린다.
- 아래 덩이들의 관문은 열네 덩이를 한꺼번에 돌렸다: same_code · same_script · same_template · same_css · ruff · npm_check · npm_build · npm_test · new_areas · in_step 통과. clean_area 는 한 건(`order_save/service/draft_cookie.py` 의 `flask.session`)만 남았고, 바탕에 세션 이름이 생기면 바꾼다. 구역 시험은 제 스위치만 켠 결과다.
- 덩이 order_trash(휴지통) 끝. 누르기 `갈래 2 · 같음 2 · 다름 0 · 못 돎 0`, 화면은 PC · 태블릿 · 휴대폰 모두 `요소 0 다름`(CSS 규칙은 이름만 좁힘), 구역 시험 `407 passed`.
- 덩이 order_changes(바뀐 내역) 끝. 견주기 `갈래 6 · 같음 6 · 다름 0 · 못 돎 0`, 구역 시험 `670 passed`.
- 덩이 order_quest(할 일) 끝. 견주기 `갈래 5 · 같음 5 · 다름 0 · 못 돎 0`, 구역 시험 `682 passed`.
- 덩이 order_field(칸 하나 고치기) 끝. 견주기 `갈래 2 · 같음 2 · 다름 0 · 못 돎 0`, 구역 시험 `1431 passed`.
- 덩이 order_stage(단계 바꾸기) 끝. 견주기 `갈래 15 · 같음 15 · 다름 0 · 못 돎 0`, 구역 시험 `1101 passed`.
- 덩이 order_save(주문 저장) 끝. 견주기 `갈래 9 · 같음 8 · 다름 1`, 다르게 나온 시트 장면은 옛것끼리 돌려도 같은 다름이 나왔다(제품 목록이 옆 칸의 가장 길었던 높이로 굳어 10~19px 이 갈림). 견주기가 다 뜬 뒤 다시 재게 고치니 `비교 3 · 다름 0`. 구역 시험 `1801 passed`. clean_area 한 건은 위에 적은 세션 이름이다.
- 덩이 order_lookup(찾아보기) 끝. 견주기 `갈래 1 · 같음 1 · 다름 0 · 못 돎 0`, 구역 시험 `194 passed`.
- 덩이 order_rules(규칙) 끝. 화면이 없다. 구역 시험 `5579 passed, 3 skipped`. 규칙을 부르는 덩이들의 견주기가 이것까지 함께 본다.
- 덩이 order_upkeep(뒷일) 끝. 화면이 없다. 구역 시험 `366 passed, 3 skipped`.
- 덩이 order_new(새 주문) 끝. 누르기 보기 `비교 7 · 다름 0`, 저장 `비교 3 · 다름 0`(DB 줄과 밖으로 나간 일까지 같음). 화면은 PC · 태블릿 · 휴대폰 모두 요소가 같고 CSS 규칙만 다르다. 읽기 · 쓰기의 다름은 스타일과 스크립트 주소가 바뀐 화면 HTML 뿐이다. 보기 글의 사람 이름을 홍길동으로 바꾼 것은 일부러 다르게 한 것이다. 구역 시험 `1794 passed`.
- 덩이 order_edit(주문 고치기) 끝. 누르기 장면 여덟과 글 넣기 · 막힌 저장 모두 `다름 0`, 화면은 PC · 휴대폰 모두 요소가 같다. 태블릿 한 장면(제품이 많은 주문)은 제품 목록 옆 칸의 높이가 5~7px 갈리는데, 옛것끼리 견주어도 같은 자리에서 갈린다(옛 스크립트가 글자가 다 뜨기 전의 높이를 굳혀 둘 때가 있다). 구역 시험 `2849 passed`.
- 돈 · 저장 검토(R20-v1): 주문 쓰기 문 · 통째 저장 · 칸 고치기 · 입금 확인 · 단계 바꾸기 · 승인 · 날짜와 입금 맞추기를 옛것과 줄마다 견주었다. 나온 다름은 하나였다: 실측일을 넣어 저장하면 저절로 옮겨지는 단계의 영수증에 요청의 열쇠(`Idempotency-Key`)가 빠졌다. 고치고 시험을 붙였다. 기록에 남는 이름이 새 경로로 바뀐 열여섯 곳도 옛 이름으로 맞췄다.
- 세 덩이의 구역 시험: 옛 코드 `1 failed, 2597 passed`, 새 코드도 그 하나만 남는다. 남은 하나는 `test_our_new_code_is_clean` 으로, 저장소 전체를 보는 시험이라 주문 고치기 · 새 주문 템플릿이 끝나야 통과한다.

## 작업마다 상태

| 작업 | 상태 | 메모 |
|---|---|---|
| R20-a1 표와 목록 | 됨 | 도면 파일 둘을 빼고 `erp_actions` 의 `notify` · `notice_retry` 를 `order_inbox` 표에 넣었다. 안 쓰인 주소 목록은 도구가 없어 전체 총괄 몫 |
| R20-c0 빈 틀 | 됨 | 파이썬 폴더 14개, 화면이 있는 덩이 9개에 `entries.json` 과 빈 `main.ts`. 빌드 · 형 검사 · `npm test` · ruff 종료 0 |
| R20-m0 파이썬 옮기기 | 하는 중 | 표 14장 모두 `--write`. `same_code.py` 14장 까닭 없는 다름 0. 앱 주소 수 앞뒤 701. 템플릿과 CSS 56개는 글자 그대로 복사했다. 남은 것: 등록을 세는 시험(p2 가 함께 만든다) |
| R20-h1 여럿이 쓰는 조각 | 됨 | 여덟 조각을 `templates/order_rules/shared/` 에 두었다. `test_same_h1.py` 14 passed |
| R20-p1 준비물 · 주소 목록 · 장면 | 하는 중 | 프로필 열넷이 모두 있고, 주소가 있는 열두 덩이는 옛 코드끼리 견줘 모두 같음이다(rules · upkeep 은 주소가 없다). 남은 것: 화면 찍기, 누르기 |
| R20-p2 시험 목록 · 고정 시험 | 하는 중 | `test_who_can.py` 73 · `test_shapes_stay.py` 56 · `test_registered_once.py` 12 passed. 남은 것: 바꿔치기 표 |
| R20-m1 스크립트 옮기기 | 됨 | 표 16장을 모두 옮겼다. 없어진 함수 0. 형은 작업마다 달아 나가므로 그때까지 `npm run check` 는 실패한다 |
| R20-r1 주문 쓰기 문 | 됨 | `test_same_r1.py` 11 passed(PostgreSQL 에서 옛 함수와 나란히 돌려 답 · 영수증 · 주문 값 · 오류를 견준다). `same_code.py` 의 다름 둘은 나눈 `execute_order_mutation` 과 자리를 옮긴 `if_match_enforced` 다. 일부러 틀리게 해 보는 확인은 p1 의 자료가 온 뒤에 한다 |
| R20-r2 화면에 보일 글과 순서 | 됨 | `test_same_r2.py` 80 passed |
| R20-r3 단계 전이 | 됨 | `test_same_r3.py` 76 passed. 명령 · 단계 쌍 · 막히는 까닭마다 답 · 기록 · 뒷일 상자 · 오류가 같다. 딥링크 도우미 `_deeplink` 는 고정 글자로 바꿔 없앴고, 요청 안과 밖에서 옛것과 같은 주소가 나오는지 시험이 본다 |
| R20-r4 날짜 · 입금 · 색인 칸 맞추기 | 됨 | `test_same_r4.py` 53 passed. 서른세 군데를 틀리게 바꿔 모두 잡혔다. 옛것은 날짜 듣개 등록을 두 번 부르면 두 번 걸리고 새것은 한 번만 걸린다(유일한 차이) |
| R20-r5 품목 · 이름 | 됨 | `test_same_r5.py` 20 passed |
| R20-r6 담당 · 직접 배송 · 바로 가는 주소 | 됨 | `test_same_r6.py` 7 passed. 아홉 군데를 틀리게 바꿔 모두 잡혔다. 영업 직접 배송을 읽는 일은 `queries/sales_delivery_map.py` 로 나눴다 |
| R20-r8 표시 칸 | 됨 | `test_same_r8.py` 9 passed. 열여덟 군데를 틀리게 바꿔 모두 잡혔다(결과가 같은 바꿈 하나는 뺐다) |
| R20-r7 카드 | 됨 | `test_same_r7a.py` · `test_same_r7b.py` 52 passed. 둘째 몫은 스물한 군데를 틀리게 바꿔 모두 잡혔다. 첨부와 지난 일을 묶어 읽는 일은 `queries/card_files.py` 에 있다 |
| R20-r9 시공일 · 완료 | 됨 | `test_same_r9a.py` 15 passed · `test_same_r9b.py` 44 passed. 틀리게 바꾼 서른한 군데가 모두 잡혔다. 완료로 보내는 함수들의 답은 응답 객체가 아니라 `(본문, 번호)` 다. 부르는 쪽(t · q2 · f1)에서 맞춘다 |
| R20-q1 할 일 규칙 | 됨 | `test_same_q1a.py` 60 passed · `test_same_q1b.py` 105 passed. 틀리게 바꾼 쉰두 군데 가운데 쉰 군데가 잡혔고, 나머지 둘은 지워도 답이 같은 줄이다. 이로써 `clean_area.py order_rules` 가 0줄이다 |
| R20-n1 주문 등록의 몸 | 됨 | 만들기 · 첨부 · 문서로 바꾸기 · 쓰다 만 주문 저장 |
| R20-s3 초안 자동 저장의 몸 | 됨 | 만들기 · 저절로 저장 · 복원 안내 · 버리기. 브라우저 세션을 읽고 쓰는 파일 하나(`draft_cookie.py`)는 바탕 이름을 기다린다 |
| R20-q2 할 일 승인 | 됨 | `test_same_q2a.py` · `test_same_q2b.py` 43 passed. 승인 · 읽기 · 만들기 · 상태 바꾸기 네 주소의 답과 저장된 줄, SQL 차례가 옛것과 같다 |
| R20-t2 단계 강제로 바꾸기 | 됨 | `test_same_t2a.py` · `test_same_t2b.py`. 옛 주소와 새 주소에 같은 것을 보내 답 · 머리글 · SQL 차례 · DB 줄을 견줬다. 틀리게 바꾼 예순한 군데가 모두 잡혔다. 행 잠금은 SQLite 라 못 봤고 z1 에서 PostgreSQL 로 본다 |
| R20-k1 주문 찾기 | 됨 | `test_same_k1.py`(PostgreSQL). 달력 · 가까운 주문 · 같은 고객의 열린 주문 |
| R20-i2 할 일 상자의 몸 | 됨 | 옮긴 그대로라 손보지 않았다. `same_code.py` 까닭 없는 다름 0, `moved_same.py order_inbox --kind py` 모자란 것 0 |
| R20-t3 CS 완료 · 시공 되돌리기 | 됨 | `test_same_t3.py` 28 passed. 틀리게 바꾼 열두 군데가 모두 잡혔다. `_idempotency_key` 가 `status_common.py` 에도 있어 t1 에서 하나로 합친다 |
| 나머지 | 아직 | 차례는 계획서 6절. 옮긴 그대로라 `clean_area.py` 에는 아직 810줄이 걸린다. 손보는 작업에서 없앤다 |

## 전체 총괄이 알린 것

- 푸시는 `git push origin HEAD:refs/heads/clean/order 2>&1 | tail -2` 꼴만 쓰고, 결과를 변수가 든 자리에 남기지 않는다. `git checkout -- <파일>` · `git reset --hard` · `git add -f` · 강제 푸시 · `psql` 로 DB 고치기는 쓰지 않는다. 고친 파일을 되돌릴 때는 `git restore <파일>` 을 쓴다. 일꾼에게도 그대로 넘긴다.
- 덩이가 끝나지 않았어도 한 시간에 한 번은 올린다.

## 정한 것과 까닭

- 옛 파일 하나를 여러 표로 나눈 곳에는 `after` 를 따로 적지 않았다. 앞 표에서 옮긴 이름을 새 자리에서 부르는 줄이 표마다 `keep_calling` 에 이미 있어 결과가 같다.
- 수납장 주문 현황 화면은 빼기로 하셨다(2026-12-25). 옮겨 두었던 새 파일과 화면 폴더, 옮김 표(R20-k2), 주소 목록을 지웠다. 옛 화면은 그대로 열린다. 기능 목록(`order.md` · `files.md`)에 '뺌'으로 적었다. 남은 작업은 58개다. `order_lookup` 에는 이제 제 화면이 없다. 옛 파일 `foms/web/admin/storage.py` · `templates/admin/storage_dashboard.html` · `tests/domains/test_storage_writer.py` 는 옛 코드를 지울 때 함께 지운다.
- 계획서와 `owners.md` 가 다르면 `owners.md` 를 따른다. 도면 파일 둘(`erp_orders_blueprint.py` · `blueprint_projection.py`)은 도면 구역으로 보내고, `erp_actions/notify.py` 와 `notice_retry.py` 는 `order_inbox` 가 맡는다.
- `foms/services/orders/` 와 `static/js/orders/` 에는 다른 구역 파일이 섞여 있다. 폴더를 통째로 다루지 않고 `areas.py --list "주문"` 에 나온 파일만 다룬다. 그 목록에 든 `foms/areas/my_tasks/` 와 `templates/my_tasks/` 는 이미 만든 다른 구역이라 뺀다.
- `order_rules` 와 `order_upkeep` 에는 내놓을 주소가 없다. `foms/platform/new_areas.py` 에 적힌 대로 `routes` 폴더를 두지 않는다. 계획서에는 빈 `NEW_VIEWS` 를 두라고 되어 있다.
- 주문을 쓰는 새 파일 열은 옛 파일과 같은 갈래로 저장 길 명단(`foms_order_mutation_writer_allowlist.json`)에 올렸다. 계약이 없는 자리는 올리지 않고 `test_rev_99.py` 의 기준값을 34에서 47로 올렸다. 열은 옛 자리에도 있던 것의 사본이고, 셋(초안 자동 저장 · 칸 하나 고치기 · 입금 확인)은 옛 파일이 통째로 명단에 올라 있어 가려져 있던 자리다.
- 튜플로 한꺼번에 담는 상수(`AUDIT_*` · `DECIDED_*` · `MODE_*` · `STATUS_*` · `KIND_*` · `OUTCOME_*` 등)는 표에 적을 수 없어 새 코드가 옛 모듈에서 불러온다. 손보는 작업에서 새 자리에 적는다.
- `erp_actions/notify.py` 의 세션 듣개 둘과 `_send_pending` 은 옮기지 않았다. 새것도 달면 알림이 두 번 나간다. 옛 듣개가 새 코드가 적은 것까지 한 번만 보낸다. 옛 코드를 지울 때 옮겨야 한다.
- `parts` 라는 폴더는 `.gitignore` 가 무시한다. 그래서 `templates/order_rules/shared/` 와 `templates/order_edit/panels/` 로 이름을 바꾸고 계획서와 작업표도 고쳤다.
- 잔금 배지 조각(`order_rules/shared/deposit_coin_badge.html`)은 회사 이름을 값 `brand_label` 로 받는다. 끼우는 화면이 `current_company().brand_label` 을 넘겨야 한다. 이 조각을 새로 끼우는 다른 구역도 같다.
- `if_match_enforced` 는 요청 설정을 읽어서 `order_save/routes/if_match.py` 로 보냈다(`flask` 는 `routes` 에서만 쓸 수 있다). 부르는 곳은 주문 저장 하나뿐이다. 옛 파일에 이름만 남길 때는 그 이름을 거기서 다시 내보내면 된다.
- 규칙 구역(`order_rules`)의 오류 클래스는 한 벌만 둔다. 스위치를 덩이마다 켜면 새 규칙이 낸 오류를 옛 라우트가 받는 때가 있는데, 클래스가 두 벌이면 `except` 가 받지 못해 500 이 난다. 그래서 지금은 새 파일이 옛 모듈의 클래스를 불러 쓴다(`tests/areas/order_rules/test_errors_one_body.py`). 옛 파일에 이름만 남길 때(y1)는 클래스 본체를 새 파일로 먼저 옮겨야 서로 불러 멈추는 일이 없다.
- 팀 이름표를 한 곳에서만 쓰는지 보는 시험(`tests/contracts/runtime/test_team_labels_single_source.py`)을 고쳤다. 옛 자리와 새 자리 둘을 모두 정본으로 보고, 둘의 내용이 같은지 견준다.
- 옛 코드가 오류를 말없이 삼키던 33곳을 새 코드에서는 기록하게 했다(2026-12-27). 답은 그대로다. 정상 거절 셋(AS 규칙에 어긋남 · 주문 등록의 담당자 거절 · 되살리기의 번호가 아닌 값)은 따로 받아 고장으로 적지 않는다. 옛 주문의 옵션 글처럼 늘 있는 여섯 자리는 `logger.info` 로 적고 까닭을 옆에 달았다. `_SWALLOW_BASELINE` 은 146 으로 되돌렸다.
- 다른 구역도 읽는 창 이름은 `declare global` 로 적지 않고 `window as unknown as {…}` 로 그 파일 안에서만 형을 단다(예: `frontend/order_edit/estimate/html2canvas.ts` 의 `page`). 공유 링크 구역의 선언과 부딪혀 고쳤다(2026-12-27). `draft_cookie.py` 의 세션 읽기는 전체 총괄이 받을 때 `foms/core/browser.py` 로 바꾼다.

## 알고 있는 실패(손보는 작업이 끝나면 v1 에서 맞춘다)

- 새 파일이 옛 파일의 사본이라, 파일 이름을 적어 둔 옛 시험이 새 파일을 모른다고 빨갛다: `test_deleted_at_write_convention.py` · `test_attachment_lifecycle.py` · `test_confirm_drawing_gate.py` · `test_as_timeline_contract.py` · `test_state_guard.py`. 파일이 계속 나뉘므로 마지막 길로 한 번에 올린다.
- 손보면 저절로 줄어드는 것: 함수 안 import 수 · 기록 없는 넓은 except 수 · 100줄 넘는 함수 · 파일 길이 · `test_our_new_code_is_clean` · 화면 묶음을 부르는 템플릿이 없다는 `test_every_built_file_is_called_by_a_template`.
- 바탕(`clean/base`)에서도 똑같이 실패하는 것 다섯: `test_settlement_channel_export_scope.py` 의 `test_stopping_partway_closes_the_database_cursor` 와 `tests/harness/test_mockup_compare_fill.py` 넷. 이 구역과 상관없다.
- 옮긴 스크립트에 형이 없어 `npm run check` 가 실패한다.

## 주문서 큰 스크립트를 이어서 손볼 사람에게

- 약 60개가 `window.이름 || function` 꼴이다. 묶음이 다시 돌면 앞 번 함수를 집으므로 `main.ts` 에 잇기 전에 푼다.
- 화면을 갈아 끼울 때는 `DOMContentLoaded` 가 다시 오지 않는다. `start.ts` 의 처리기를 부를 때를 `main.ts` 가 정한다.
- `ORDER_ID` 는 옛 `erp-order-shared.js` 와 한 화면에 함께 실리면 오류가 난다. 둘 가운데 하나만 싣는다.
- `erpTogglePayment` 는 옛 동작대로 `ERP_ORDER_ENABLED` 일 때만 밖에 내놓는다.
- 아직 전역으로 부르는 이름은 `docs/plans/areas/order-scripts-left.tsv` 에 있다.

## 손본 함수의 까닭

옛것과 달라진 함수는 `tools/qa/moves/order/R20-<작업>.by_hand.json` 에 까닭과 시험을 적는다. `python -X utf8 tools/qa/moved_same.py <스위치> --kind py` 가 빠진 것을 알려 준다. 지금 `order_rules` 에서 빠진 것은 없다. `order_save` 는 s1~s3 을 마치며 채운다.

## 갈림 줄을 넣은 곳

| 옛 파일 | 함수 | 스위치 | 가는 곳 |
|---|---|---|---|
| `foms/services/orders/order_mutation_policy.py` | `enforce_order_mutation_policy` · `_template_policy_can` | `order_save` | `foms/areas/order_save/routes/policy_guard.py` |

- 앱에는 옛 문지기만 달아 둔다. 요청이 올 때마다 스위치를 보고 새 문지기에 넘긴다. 새 문지기는 앱에 달지 않으므로 주소 표를 처음 볼 때 읽는다. 표가 비어 있는 채로 답하면 막아야 할 사람이 지나간다(`test_same_r2.py` 의 `test_the_old_guard_hands_over_when_the_switch_is_on` 이 본다).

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
- 새 바탕(19010f581)을 받았다. '쓰는 화면이 없는 CSS' 는 열여섯 줄만 남았고 모두 달력(flatpickr)이 붙이는 이름이라 그 줄에 까닭을 단다(e6 스타일 작업). R20-s1 첫 몫(지키기 파일의 설명글, 발주사 이름을 회사 값에서 읽기) 됨.
- R20-s1 됨: 저장 이벤트 · 폼 지키기 · 금액 합계를 깨끗한 함수로 나눴다. 로그인한 사람은 주소 함수가 넘긴다(시험 test_same_s1a · test_same_s1b). moved_same 에 남은 다섯은 s2 · s3 몫.
- 새 바탕(51f9058ae)을 받았다. 새 코드의 설명글 428곳에 옛 작업 번호가 남아 있다. 손보는 파일은 그 자리에서 고치고, 나머지는 v1 앞에서 한 번에 고친다. 새 코드에 있던 사람 이름 셋은 지어낸 이름으로 바꿨다. 보기 글 하나는 새 주문 템플릿 작업에서 바꾼다.
- R20-t1 첫 몫(한 건의 단계 바꾸기) 됨: `test_same_t1a.py` 384개. 틀리게 바꾼 서른다섯 군데가 모두 잡혔다. 여러 건 바꾸기(status_bulk)는 다음 몫.
- R20-n2 첫 몫(초안 저장 · 파일 올리기 · 주문 올리기) 됨: `test_same_n2a.py`. 새 주문 화면(page.py)과 안내 보내기(send.py)는 다음 몫.
- R20-s2 첫 몫(주문 통째 저장) 됨: `test_same_s2a.py`. 저장 뒤 단계 옮기기는 새 order_stage 의 함수를 부르고, 제품 지움 오류 클래스는 옛 모듈 것 하나만 쓴다. 칸 하나 고치기 · 입금 확인은 다음 몫.
- 복사해 둔 템플릿과 CSS 는 옮김 표가 없어 도구가 견주지 못하고 있었다. 화면마다 표 `R20-look-<덩이>.json` 여섯을 만들었고, 지금은 모두 옛것과 같다. 입금 배지 하나만 까닭을 적었다.
- R20-s2 됨: 칸 하나 고치기와 입금 확인을 작은 함수로 나눴다(시험 `test_same_s2b.py`). order_save 는 옛것과 견줘 모자란 함수가 0개다.
- R20-g1 첫 몫(주문에 있었던 일 · 바뀐 칸 · 바꾼 까닭 붙이기) 됨: `test_same_g1a.py`. 여러 주문의 일 목록과 되돌리기(change_events · undo)는 다음 몫.
- R20-t1 됨: 여러 주문의 단계를 한꺼번에 바꾸는 길을 작은 함수로 나누고, 한 건짜리와 같은 문 · 같은 옮기기 함수를 쓰게 했다(시험 `test_same_t1b.py`). order_stage 의 파이썬은 옛것과 견줘 모자란 함수가 0개이고 clean_area 도 0줄이다. 화면 스크립트 세 줄은 t4 몫.
- R20-g1 됨: 바뀜 목록과 되돌리기 둘을 작은 함수로 나누고 일은 service, 읽기는 queries 로 보냈다(시험 `test_same_g1b.py`). 합본 표 `area-order_changes.json` 과 R20-g2.json 도 새 자리로 고쳤다.
- R20-f1 첫 몫(칸을 고친 뒤 따라오는 일 — AS 완료일 · 팀 확인 · 관리자가 뚫은 완료 · 알림 · 캐시) 됨: `test_same_f1a.py`. 칸마다 값을 받아 저장하는 본체(field_update)는 다음 몫.
- R20-n2 둘째 몫(주문 등록 화면 열기 · 저장) 됨: `test_same_n2b.py`. 초안 안내 보내기(send)는 다음 몫.
- R20-g2 첫 몫(있었던 일을 우리말로 옮기는 글) 됨: `test_same_g2a.py`. 칸 되돌리기 · 바꾼 까닭은 다음 몫.
- R20-n2 셋째 몫(초안에서 알림톡 · 채널톡 보내기) 됨: `test_same_n2c.py`. n2 서버 몫 끝. 진짜 보내기는 하지 않고 가짜 함수로만 견줬다.
- R20-g2 둘째 몫(칸 되돌리기 · 바꾼 까닭) 됨: `test_same_g2b.py`. g2 끝.
- R20-f1 둘째 몫(칸 하나 고치기 본체) 됨: `test_same_f1b.py`. f1 끝.
- R20-i1 됨: 할 일 제안의 정리 · 목록 · 실행기를 나누고, 서로 옛 모듈을 부르던 자리를 새 모듈로 바꿨다. 실측일 옮기기는 새 칸 고치기(order_field)를 부른다. 값 꼴 오류 클래스는 옛 것 하나만 쓴다. 시험은 SQLite 로만 했다(행 잠금은 마지막에 PostgreSQL 로).
- R20-p1 다섯째 몫 됨: list · trash · inbox · detail 의 화면 찍기와 누르기. 옛 코드 둘을 맞세워 모두 같음, 빈 장면 0. 옛 코드끼리도 가끔 흔들리는 장면: list one_line, inbox chips · changed_since · approving, detail look 하나 — 여기만 다르면 한 번 더 돌린다. 알림톡 제안 승인의 성공한 모습은 준비물로 못 만들었다.
- R20-d1 서버 몫 됨: 통화 기록과 QR 그림을 주소 · 서비스 · 읽기로 나눴다. tests/areas/order_detail 과 test_new_areas 66 passed, moved_same 모자란 것 0. 화면 스크립트와 템플릿 · CSS 는 아직.
- R20-u1 첫 몫(휴지통 주문 아주 지우기) 됨: tests/areas/order_upkeep 과 test_new_areas 82 passed, moved_same 모자란 것 0. 덜 된 것: 틀리게 바꿔 보기 23곳 가운데 13번부터 22번까지 열 곳. 둘째 몫(u1b)은 아직.
- R20-x1 첫 몫(휴대폰에서 지우고 되살리기) 됨: test_same_x1a.py 48개, 틀리게 바꾼 27곳 가운데 26곳이 잡혔고 하나는 지워도 결과가 같다. u1a 의 남은 틀리게 바꿔 보기 10곳도 모두 잡혔다.
- R20-u1 둘째 몫(목록용 칸 다시 채우기) 됨: test_same_u1b.py 42개, 틀리게 바꾼 22곳이 모두 잡혔다. order_upkeep 은 clean_area 0줄, moved_same 모자란 것 0. u1 끝.
- R20-x1 둘째 몫 됨: test_same_x1b.py 29개, 틀리게 바꾼 27곳 모두 잡힘. order_trash 파이썬 clean_area 0줄. x1 서버 끝.
- R20-e1 첫 몫 됨: test_same_e1a.py 463개, 틀리게 바꾼 36곳 가운데 34곳 잡힘(남은 둘은 바꿔도 결과가 같은 자리). edit_form · edit_document · change_words · routes/edit_form 은 clean_area 0줄. 남은 것은 e1b(edit_order · 화면에 넘기는 값 · bootstrap).
- R20-l1 둘째 몫 됨: test_same_l1b.py 28개, 틀리게 바꾼 50곳 가운데 48곳 잡힘(남은 둘은 결과가 같은 자리), l1a 44곳은 시험 셋을 보태 모두 잡힘. order_list 파이썬 clean_area 0줄. 주문 만들기 오류 클래스는 옛 모듈의 것 하나로 합쳤다.
- R20-e3 첫 몫 됨: shared 의 words · amounts · payment-marks · names · orderer · order-id 와 새 types.ts. 시험 29개, 틀리게 바꾼 60곳 모두 잡힘. 형 오류 4116줄 → 3840줄.
- R20-t4 첫 몫 됨: override 의 words · rules · admin-ask 와 새 types.ts, 시험 19개, 틀리게 바꾼 16곳 모두 잡힘. 다른 파일이 부르는 화면 스크립트 이름 71개에서 밑줄을 뗐다(옛 전역 이름은 그대로). 화면 시험 2,584개 통과.
- R20-e1 둘째 몫 됨: test_same_e1b.py, order_edit 시험 883개, 틀리게 바꾼 29곳 모두 잡힘. order_edit 파이썬 clean_area 0줄. 저장이 실패하면 서버 기록에 경고 한 줄을 더 남긴다(답과 DB 는 같음). 서버 손보기는 설명글만 남음.
- R20-t4 화면 스크립트 됨: t4b.test.ts 33개, 틀리게 바꾼 45곳 가운데 44곳 잡힘(남은 하나는 결과가 같음). 화면을 갈아 끼울 때: 저장된 단계는 다시 시작할 때 비우고 기다리던 일은 이어 씀, 새 창에도 다시 묶음(옛것은 첫 창에만 묶여 취소해도 칸이 안 돌아옴 → 고침).
- R20-e3 둘째 몫 됨: e3-2.test.ts 23개, 틀리게 바꾼 99곳 가운데 97곳 잡힘(남은 둘은 결과가 같음). 화면을 갈아 끼울 때 봤고 옛것과 같다(잔금 메모 단추가 한 번만 묶이는 것도 옛것 그대로, 계획서 8절에 적음).
- R20-q3 · g3 화면 스크립트 됨: q3.test.ts · g3.test.ts 72개, 틀리게 바꾼 37곳 가운데 36곳 잡힘(남은 하나는 결과가 같음). 화면을 갈아 끼울 때: 까닭 창은 남고 눌리며, 바뀐 내역과 집계는 새 화면마다 새로 묶는다. 봤고 같다(승인 단추의 듣기를 하나로 두는 것은 main.ts 몫).
- R20-e3 셋째 몫 됨: e3-3.test.ts · e3-3-times.test.ts 21개, 틀리게 바꾼 67곳 모두 잡힘. 새 품목 줄은 품목 13가지를 PC · 모바일에서 옛것과 글자까지 견줌. 화면을 갈아 끼울 때 봤고 같다.
- R20-x1 화면 됨: x1.test.ts · main.test.ts 44개, test_same_x1w.py 7개, 틀리게 바꾼 30곳 모두 잡힘. order_trash clean_area 0줄. 묶음을 처음부터 다시 돌리는 시험을 붙임: 되돌리기 띠와 삭제 창은 화면을 갈아 끼워도 남고 눌린다(봤고 같다), 지우는 까닭 듣기는 두 번 실려도 하나다. 모든 화면에 실리는 옛 까닭 스크립트의 갈림 줄은 바깥 틀이라 order-needs.tsv 에 적음.
- R20-e3 넷째 몫 됨: e3-4.test.ts 26개, 틀리게 바꾼 57곳 모두 잡힘. 보내는 문서는 JSON 글자까지 견줌. 화면을 갈아 끼울 때: '저장하는 중' 값은 문서에 하나라야 해서 main.ts 가 처음 모듈을 이어 쓰게 한다.
- R20-e3 다섯째 몫 됨: e3-5.test.ts 25개, 틀리게 바꾼 81곳 모두 잡힘. 화면을 갈아 끼울 때: 보내는 중에 나갔다 돌아오기와 창이 뜬 채 옮기기를 봤고 같음. 같은 창에 두 번 묶이던 것을 창마다 한 번으로 고침.
- R20-e3 여섯째 몫 됨: e3-6.test.ts 25개, 틀리게 바꾼 64곳 모두 잡힘(둘은 준비물을 보탠 뒤). 화면을 갈아 끼울 때: 올리는 중에 나갔다 오기 · 품목 연결을 바꾸는 중에 나갔다 오기 · 남은 미리보기 창의 단추를 봤고 같음.
- R20-e3 일곱째 몫 됨: e3-7 시험 39개. 틀리게 바꾼 55곳 가운데 54곳 잡힘(남은 하나는 결과가 같음). 화면을 갈아 끼울 때: 올리거나 지우는 중에 다른 주문으로 가기를 봤고 같음. 처음 돈 묶음을 이어 쓰므로 목록은 떠 있는 주문 것을 받는다.
- R20-d1 화면 스크립트 됨: 시험 23개, 틀리게 바꾼 66곳 모두 잡힘. 화면을 갈아 끼울 때: 통화 메모 · 거르기 · 지난 일 창 · 급한 연락의 주문 고르기를 봤고 같음. 사진과 품목은 시작 함수를 다시 부르면 듣기가 겹쳐 한 번만 묶게 고침.
- R20-d3 첫 몫 됨: 시험 31개, 틀리게 바꾼 90곳 모두 잡힘. 화면을 갈아 끼울 때: 받아 둔 첨부 · 사진 묶음 · 칸 너비 · 알림 · 전체화면 단추를 봄. 시공 화면이 첨부 목록 이름을 제 것으로 바꿔 걸어도 지금 걸린 것을 읽게 고침.
- R20-d3 둘째 몫 됨: 시험 99개, 틀리게 바꾼 86곳 모두 잡힘. 화면을 갈아 끼울 때: 상세 다시 받기, 첨부 받는 중과 사진 올리는 중과 담당 저장 중에 옮기기를 봤고 같음.
- R20-e4 첫 몫 됨(저절로 저장): 시험 130개, 틀리게 바꾼 159곳 가운데 157곳 잡힘(남은 둘은 결과가 같음). 화면을 갈아 끼울 때: 끊긴 채 고치고 옮겼다가 이어진 뒤 돌아와 새로 고치기, 저장이 끝나기 전에 옮겼다가 돌아와 같은 칸 고치기, 이어쓸지 묻는 띠가 뜬 채 옮기기를 봤고 같음.
- '변경 사유 집계' 화면(/admin/change-reasons)은 새 코드로 옮기지 않고 옛 코드를 지울 때 함께 없앤다(전체 총괄 결정). 새 시작 파일 · 시험 · 옮김 표 줄을 지웠다. 그 화면이 부르는 `GET /api/orders/change-reason-stats` 는 스위치를 켜도 새 코드가 옛것과 똑같이 답한다.
- 긴급 호출 창의 주문 고르기(`js/foms/urgent-call-order.js`)는 알림 구역이 `frontend/alerts/call_order.ts` 로 이미 옮겼다. 두 벌이 되지 않게 order_detail 의 새 파일 · 옮김 표 · 시험을 지웠다.
- (12-27) 새 코드가 주문 규칙의 옛 자리(`foms.services…`)를 부르던 자리 가운데 같은 함수로 확인된 것을 모두 새 자리로 바꿨다(파일 58개, 구역 시험 3,420개 통과). 오류 클래스 본체와 다른 덩이로 옮긴 이름은 그대로 옛 자리를 부른다. 앞엣것은 한 벌만 두어야 하고, 뒤엣것은 끝난 덩이가 안 끝난 덩이에 기대지 않게 하려는 것이다. 다음은 스위치를 켠 채 옛 시험을 돌려, 바꿔 끼우는 자리를 새 자리로 맞추는 일이다.
- 전체 총괄이 알린 셋: ① 스타일 자리 — 주문 목록 · 휴지통은 head 블록으로 옮겼고(셸 조각도 head 블록을 맨 위에 그린다), 주문서는 옛 화면이 머리에서 싣던 다섯을 dist/order-edit-page.css 로 나눠 머리와 옆 칸 조각 맨 위에 싣는다. 새 주문에는 옛 화면에 없던 이 다섯이 이제 실리지 않는다. ② 문서에 건 듣기 — 봤고 같다(떼는 자리는 옛 코드도 떼던 둘뿐). ③ 넓은 except — 봤고, 거절을 함께 받는 자리가 없다. 머리글을 견주는 시험 셋에서 Date 를 뺐다.
| R20-n3h 새 주문 화면 | 됨 | 841줄을 75줄과 조각 넷 · 스크립트 여덟으로 나눴다. 179 passed · vitest 301 passed. 새 주문의 깨끗 검사가 0줄이다 |
- 휴지통의 새 화면 함수가 옛 템플릿을 그리고 있던 것을 고쳤다. 앞의 order_trash 견주기는 옛 화면끼리 견준 것이라 다시 돌린다. 같은 실수를 test_new_templates_used.py 가 막는다.
| R20-e3h-b 폰 주문서 탭 | 됨 | 787줄을 68줄과 조각 열로 나눴다. 912 passed · vitest 775 passed. 주문 고치기의 깨끗 검사가 0줄이다 |
- 덩이 order_trash · order_quest 견주기 끝: `갈래 11 · 같음 11 · 다름 0 · 못 돎 0`, `갈래 5 · 같음 5 · 다름 0 · 못 돎 0`. order_stage 는 17 가운데 15 같음이고, 남은 둘은 칸 하나 고치기 주소라 order_field 쪽 목록으로 옮겼다. order_changes 는 준비물의 기록 번호가 하나 밀려 목록을 고쳤다.
| R20-e3h-a PC 주문서 탭 | 됨 | 828줄을 91줄과 조각 열하나로 나눴다. vitest 774 passed · pytest 896 passed |
| R20-e6c 입력 칸 스타일 | 됨 | 화면 넷 크기에서 다른 요소 0개. 주문서가 싣던 옛 스타일 열둘을 새 묶음으로 바꿨다 |
| R20-e8c 주문서 창 · 띠 손보기 | 됨 | 일곱 상태를 옛 띠와 견줘 같다. 스타일은 설명글만 고쳤고 규칙은 그대로다 |
| R20-e2h-b 주문 고치기 화면 뒤 절반 | 됨 | 옛 화면의 스크립트를 열 파일로 나눴다. 크로미움으로 PC · 휴대폰 서른두 장면을 견줘 다른 요소 0개. 틀리게 바꾼 열 곳을 모두 잡았다 |
- 주문 상세: 견주기에서 진행 창의 단계 색이 사라진 것을 잡아 고쳤다. 창은 주문 현황 같은 다른 화면에서도 열리는데 새 CSS 는 주문 상세에만 실린다. 그래서 단계 색은 옛것처럼 줄마다 값으로 넘긴다.
- 누르기 준비: 바뀐 내역 · 단계 바꾸기 · 할 일 · 통째 저장(주문 고치기 묶음을 함께 씀)까지 만들어 옛 서버에서 모두 끝까지 눌러 봤다. 화면이 있는 덩이는 모두 견줄 준비가 됐다.
- 주문 고치기: 화면 장면 스물네 주소(세 크기)와 누르기 열여섯 묶음을 더함. 주문 목록: 눌러 보기 열일곱 묶음 모두 같음
- e2h-a: 주문 고치기 화면의 예전 주문서 스크립트(옵션 입력 · 실측시간 · 지방 주문 · 온라인 옵션 글)를 frontend/order_edit/page/ 로 옮김. vitest 690 · 구역 시험 867 통과
- e5c: 제품 항목 스타일을 왼쪽 목록과 오른쪽 상세로 나눔. main.css 에 넣는 것은 e6c · e8c 뒤에 한꺼번에. 크로미움 세 너비에서 다름 0
- 받은 요청: 옛 시험 둘이 바꿔 끼우는 모듈을 tests/support/order_inbox_paths.py 표로 찾게 함. 옛 코드 · 새 코드 모두 통과. 주문 고치는 길의 앞 문지기 갈림 줄은 층 기준선에 한 줄 더함
- 주문 고치기 스크립트가 적어 두던 회사 이름(기본 발주사 · 제2공장 표시)을 화면 값으로 받게 바꿈. 바탕 회사 값을 쓴다
- 주문 고치기의 틀(탭 이름 · 도면 탭 · 옛 방식 주문서 · 스크립트 묶음 · 목록 옆 칸에 끼우는 조각)을 옮기고, 옆 칸 주소가 새 템플릿을 그리게 했다. 묶음이 다시 돌 때는 새 탭에만 다시 잇는다. 크로미움 PC · 휴대폰 열네 장면과 옆 칸 아홉 장면이 옛것과 같았다. 화면 시험 670 · 구역 시험 통과.
- 마법사 템플릿과 스타일을 새 자리로 옮기고 화면 함수가 새 템플릿을 그리게 했다. 크로미움 네 너비에서 요소 5만여 개의 모양이 옛것과 같았다. body 에 이름을 붙이던 스크립트는 CSS `:has()` 로 바꿨다. 보기로 적힌 사람 이름만 홍길동으로 바뀐다. 구역 시험 163 · 화면 시험 277 통과.
- 주문 목록의 화면 안 스크립트를 `frontend/order_list/page/` 여덟 파일로 옮겼다. 다시 도는 자리를 봤고 같다: 문서 듣기는 탭에서 한 번만 걸고 나머지는 새 요소에 다시 건다. 구역 시험 140 · 화면 시험 17 통과.
| R20-l1h-b 주문 목록 몸 | 됨 | 새 템플릿을 부르게 이었다. `test_same_l1h_a.py` · `test_same_l1h_b.py` 를 비롯한 목록 시험 140 passed, 화면 시험 5, 틀리게 바꾼 22곳 가운데 20곳 잡힘 |
주문 목록 모양(l1h-a) · 견적서 탭(e7h) · 휴대폰 주문 상세와 라벨(d1h)을 옮기고 시작 파일과 스타일 묶음에 이었다. npm run build · check 통과, 화면 시험 805개 · 서버 시험 1891 passed, order_detail 은 clean_area 모두 지킴. 견적서의 깨진 인감 감추기는 문서에 한 번만 묶는다(화면을 다시 돌려도 늘지 않음). 타임라인 창의 점 색은 바깥 틀이 새 스타일을 실어야 나오므로 order-needs.tsv 에 적었다.
- 시작 파일 잇기 둘째 몫: 주문서(order-edit 하나로 스물둘) · 기준 일정 띠 · 새 주문 마법사(일곱). 주문서를 끼워 넣어 묶음이 다시 돌면 처음 돈 것이 새 주문서에 붙는다(저장하는 중 · 주문 번호 같은 값이 하나로 남는다). vi.resetModules() 뒤에 두 번 돌려 옛것과 견줬다: 처음에 거는 듣기 열여덟이 같고, 다시 돌 때 옛것이 하나씩 더 걸던 견적서의 창 너비 듣기는 더 걸지 않는다(고쳤다). order_edit 662 · order_new 277 passed.
- 시작 파일 잇기 첫 몫: 단계 바꾸기 둘 · 할 일 승인 · 바뀐 내역 셋 · 주문 상세 여섯 · 주문 고치기 둘 · 새 주문 둘. 전체 npm run build 와 형 확인 통과. 시작 파일을 vi.resetModules() 뒤에 두 번 돌려 문서와 창에 거는 듣기 수가 옛것과 같은지 13개를 견줬다(봤고 같다). 틀과 다른 구역 화면이 바꿔 실을 줄은 order-needs.tsv 에 적었다.
- n6w 끝: 새 주문 초안 저장 · 기기 사본 · 이어 쓰기. order_new 276 passed, 화면 스크립트 전체 형 오류 0. 출고 검토에서 나온 두 가지: 이어 쓰기 띠는 새 요소마다 한 번만 채우고, 떠난 화면의 저장 타이머와 듣기는 옛것처럼 처음 손잡이가 붙들고 끝까지 저장한다(봤고 같다).
- e7b 끝: 견적서 받기와 채우기 · 직접 넣은 줄 · 휴대폰 그림 · 채널톡 보내기 · 칸 너비. order_edit 화면 시험 모두 통과, 틀리게 바꿔 보기 139/146(여섯은 결과가 같고, 하나는 그림 뜨는 함수가 오류를 삼켜 시험에서 띄우지 못한 안내 글이다). 화면을 갈아 끼울 때: 화면을 옮길 때마다 쌓이던 문서 · 창 너비 듣기를 한 번만 걸게 고쳤고, 늦게 온 답은 떠난 화면의 값만 바꾼다.
- n4b 끝: 마법사의 제품 카드 · 규격 줄 · 단계 · 초안 되살리기 · 등록. 화면 시험 110개, 틀리게 바꿔 보기 67/67. 화면을 갈아 끼울 때: 저장이 가는 동안 나갔다 오기 · 복구 띠와 충돌 창이 떠 있을 때 옮기기 · 끊긴 채 고치고 돌아오기를 옛것과 나란히 돌려 봤고 같다.
- n5b 끝: 마법사의 첨부 · 주소와 연락처 거들기 · 같은 고객 안내. order_new 화면 시험 모두 통과, 틀리게 바꿔 보기 62/65(셋은 화면에서 차이가 없다). 화면을 갈아 끼울 때: 보고 있던 파일은 시작할 때 비우고, 같은 고객 안내의 값은 화면마다 새로 만든다(봤고 같다).
- n5a 끝: 마법사의 알림톡 · 실측 PUSH 보내기. 화면 시험 42개, 틀리게 바꿔 보기 46/46. 화면을 갈아 끼울 때: 누르기 듣기는 문서에 한 번만 묶고, 처음 돈 묶음을 이어 쓰므로 상태도 하나다(봤고 같다).
- n4a 끝: 마법사의 값 모으기 · 합치기 · 채우기 · 확인 · 요약 · 금액. order_new 화면 시험 59 passed, 형 오류 0, 까닭 없는 것 0, 틀리게 바꿔 보기 64/64. 화면을 갈아 끼울 때: 모듈 맨 위에 바뀌는 값이 없고, 금액 칸 듣기는 칸 자신에 한 번만 묶는다(봤고 같다).
- e8b(order_edit/panels 의 measure-done · construction-done · as-drift · same-customer · construction-only) 손봄. 시험 order_edit 612 passed, 까닭 없는 것 0. main.ts 차례: startSameCustomer → startConstructionOnly → startMeasureDone → startConstructionDone → startAsDrift. 화면을 갈아 끼울 때: 같은 고객 안내는 옛것처럼 새 자리에서 처음부터 다시 시작하게 했고, 나머지는 봤고 같다(다시 안 붙는 둘은 계획서 8절).
- e7a(order_edit/estimate 의 words · capture · sheet, 새 파일 html2canvas) 손봄. 형 오류 0, 바뀐 함수의 까닭을 모두 적음. 회사마다 다른 값 7줄(sheet.ts 71~88)은 템플릿 작업 때 회사 값으로 바꾼다. 화면을 갈아 끼울 때: 봤고 같다(그림 라이브러리를 싣는 도중에 옮기면 새것은 기다리던 것을 이어 쓴다).
- n3w(order_new/add 의 summary · product-rows · wizard-rows) 손봄. 까닭 없는 것 0, 형 오류 0. startProductItem 은 마법사 시작보다 먼저 부르고, 주문 고치기 화면도 쓰니 order_new 의 작은 묶음(제품 줄만)으로 따로 뽑아 두 화면이 싣게 한다. wizard/product-cards.ts · wizard/start.ts 는 ask('fomsProductItem') 로 묻게 고친다(n4b). 화면을 갈아 끼울 때: 문서 듣기 셋을 한 번만 걸게 고쳤고, 나머지는 봤고 같다.
- e5b(items 의 catalog · options · calc · calc-fields · view · wdc-split)와 e6w(fields 의 date-multi · name-chips · discounts · send-trace) 손봄. 시험 order_edit 539 passed, 맡은 파일 까닭 없는 것 0, 형 오류 0, clean_area 는 회사 이름 한 줄(items/catalog.ts:75)만 남음. main.ts 차례: startWdcSplit → startSpecPicker → startSpecCalc. startOrderItemsView 는 모든 화면에서 돌아야 하니 따로 싣는다. 화면을 갈아 끼울 때: 할인 줄은 시작할 때 비우게 고쳤고, 나머지는 봤고 같다.
- e8a(push-confirm · as-receive-draft · as-rounds · as-drawing) 손봄. 시험 order_edit 496 passed, 맡은 파일 까닭 없는 것 0, 형 오류 0. main.ts 차례: startPushConfirm · startAsReceiveDraft · startAsRounds 는 startErpOrderShared 앞, startAsDrawing 은 뒤. 화면을 갈아 끼울 때: 봤고 같다(옛것처럼 새 칸에 안 걸리는 둘은 계획서 8절).
- e4b(이어쓰기 · 화면 돌리기 · 칸 바로 저장)와 e5a(품목 목록 · 규격 고르기 창) 손봄. 시험 order_edit 443 passed, 맡은 파일 까닭 없는 것 0, 형 오류 0. main.ts 차례: startItemsMaster(./items/master), startSpecPicker(./items/pick-many), startOrderCohort(./autosave/cohort), startOrderAutosave(./autosave/start), 품목 스크립트 뒤 startInlineEdit(./autosave/inline). 화면을 갈아 끼울 때: 저장 중 옮기기 · 되돌리기 띠가 뜬 채 옮기기 · body 의 규격 창을 봤고 같다. 칸 바로 저장은 늦게 끝난 저장이 처음 주문에 남도록 화면마다 묶음을 새로 만든다.
- e4c(주문 상세의 첨부 · 담당자, autosave/detail*.ts 여섯) 손봄. 시험 order_edit · order_detail 524 passed, 맡은 파일 까닭 없는 것 0. main.ts: startOrderDetailFragment(./autosave/detail). 화면을 갈아 끼울 때: 봤고 같다.
- d3c(대시보드 시작 · 할 일 승인 · 고르기 막대 · 날짜 칸) 손봄. 시험 order_detail 138 passed, 까닭 없는 것 0, 형 오류 0. main.ts 차례: startDashboardCore, Gateway, Attachments, Drawing, Detail(startDashboardEntry 는 옛 묶음을 싣는 것이라 함께 부르지 않는다). 화면을 갈아 끼울 때: 봤고 같다.
- e3-8(주문서 시작 · 채널톡 보내기 · 날짜 달력) 손봄. 시험 order_edit 368 passed, R20-e3 까닭 없는 것 0. 화면을 갈아 끼울 때: 본문 교체, 떠 있는 실측 창, 보내는 중에 옮기기를 봤고 같다.
- 휴지통 덩이 확인(area_gate order_trash --skip smoke): 옮김 검사 · ruff · npm_test 통과. npm_check · npm_build 는 아직 손보지 않은 화면의 형 오류, area_tests 는 2014개 통과 · 2개 실패(함수 안 import 수, 새 코드 전체 깨끗함)로 다른 덩이가 끝나야 풀린다. 끝에서 다시 돌린다.
- 전체 총괄이 알린 두 가지(묶음이 다시 돌 때 새로 생기는 값 · body 에 남는 창): 주문 구역에서 볼 옛 스크립트 27개를 골라 지시 글 web.md 에 작업별로 적었다. e3-1 의 order-id.ts 에는 그런 값이 있다: 주문 번호가 옛 스크립트에서는 문서에 하나인데 새 묶음에서는 돌 때마다 따로 생겨, 처음에 묶은 '떠나시겠습니까' 듣기가 옛 번호를 본다. main.ts 가 처음 돈 모듈을 이어 쓰게 해서 한꺼번에 푼다(main.ts 를 이을 때 시험을 붙인다). t4a 의 세 파일은 t4b 에서 함께 본다. 나머지는 작업마다 본 것과 고친 것을 한 줄씩 적는다.
- 다른 파일이 부르는 밑줄 이름 179개에서 밑줄을 뗐다(지침서 10절). 옮김 표에는 '옛 이름 as 새 이름'으로 적었고, 시험은 tests/support/new_names.py 로 두 이름을 함께 찾는다. addEventListener 의 signal 은 쓴 곳이 없다. 시험 2,319개 통과, moved_same 모자란 것 0.
- 다음은 이것: 위의 덜 된 것 → u1b · l1b · x1a→x1b · e1a→e1b → 화면 스크립트(e3-1 이 가장 먼저) → 템플릿 · CSS → main.ts · main.css · entries.json 모으기 → words → v1 → z1. l1b 에는 order_list/routes/bulk.py 의 옛 _form_owner_user_id 를 order_new.service.page_form 것으로 바꾸라고 알린다. 지시 글 · 메모 · 도우미는 docs/plans/areas/order-briefs/ 에 있다(글 안의 /tmp 길은 새 컴퓨터에 맞게 바꾼다). 다음 시험 번호는 주문 1_210_001, 사람 1_110_001 부터.
- 덜 된 것: l1 첫 몫(목록 첫 화면)은 시험 112개 통과 · moved_same 모자란 것 0 이지만 '틀리게 바꿔 보기'를 하나도 안 했다. u1 첫 몫은 23곳 가운데 뒤쪽 10곳(13~22번)이 남았다(도우미 u1a_break.py). p1 의 화면 · 누르기는 new · edit · changes · quest · stage · save 여섯 덩이가 남았고 준비만 됐다. npm run check 와 npm run build 는 옮긴 스크립트의 형 오류로 아직 실패한다.
- **여기까지 했고 쉰다(12-25 저녁, 전체 총괄의 말).** 서버 쪽은 a1 · c0 · h1 · r1~r9 · q1 · q2 · t1~t3 · g1 · g2 · n1 · n2 · s1~s3 · k1 · i1 · i2 · f1 · d1 까지 끝났고, u1 과 l1 은 첫 몫만 됐다. 끝 확인(area_gate)을 통과한 덩이는 아직 없다.
