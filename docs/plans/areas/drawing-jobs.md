# 도면 구역 — 서브에이전트마다 준 작업 글

공통 지시는 `drawing-worker-notes.md` 끝에 있다. 끝난 작업의 글은 지운다.

## 작업 d1 — 작업실 상세 화면 주소와 도면 한 장 주소 나누기(서버)
사본: `git clone -q --shared -b clean/drawing /home/user/FOMS /tmp/r19-d1`. npm 은 필요 없다.
대상: `foms/areas/drawing_detail/` 전부. `clean_area.py drawing_detail` 에 걸린 줄을 모두 없앤다: `erp_drawing_workbench_detail` 288줄 · 갈래 22, `service/detail_page.py` 503줄 · 깊이 · `_build_handoff_thread` 63줄 · `_detail_button_permissions` 64줄 · 같은 코드, `api_blueprint_complete` 51줄, `routes/blueprint.py` 의 같은 코드, 설명글의 날짜 · 번호. 새 파일 대여섯 개 안쪽. 화면 문맥은 묶음별 함수(머리 · 도면 · 주고받은 기록 · 단추 권한 · AS · 공장 · 고객 보내기)로 만든다.
- 템플릿에 넘기는 값의 이름과 값 · 권한 · 접근 기록 · 읽음 표시(커밋) · SQL 수를 그대로 둔다.
- 옛 시험이 바꿔 끼우는 자리는 새 자리표 `tests/support/drawing_detail_paths.py`(본보기 `drawing_confirm_paths.py`)로 돌려 두 갈래(그냥 / `FOMS_NEW_AREAS=drawing_detail FOMS_NEW_AREAS_PARTIAL=1`)가 모두 통과하게 한다. 주문을 쓰는 자리를 옮기면 `docs/harness/foms_order_mutation_writer_allowlist.json` 의 path 를 맞춘다(`test_rev_99.py` 의 기준값은 늘리지 않는다).
- 견주는 시험 `tests/areas/drawing_detail/`: 템플릿에 넘긴 문맥 전체 · 답 · 저장한 것 · 기록 · SQL 수. 장면: 단계마다 · 사람마다 · `drawing_key · tab · event_id · target_no · fix` · 도면 없음 · 한 장 빠짐 · AS · 고치기 요청 · 공장 둘 · 고객 확인 · 확정 · 취소 제품 · 지운 주문 · 깨진 문서, 도면 한 장 주소 넷(올리기 · 완료 · 읽기 · 지우기)의 성공과 실패.
- `wrong_copies.py` 로 놓친 자리를 메우고 `/tmp/r19-d1-by_hand.json` 을 쓴다. 표의 `from` 이 바뀌면 적는다.

## 작업 h1 — 도면 전달(perform_drawing_transfer 430줄) 나누기
사본: `git clone -q --shared -b clean/drawing /home/user/FOMS /tmp/r19-h1`. npm 은 필요 없다.
대상: `foms/areas/drawing_handoff/routes/transfer.py`, `service/{transfer,transfer_hotfix,transfer_marks,transfer_plan}.py`. `clean_area.py drawing_handoff` 에 걸린 12줄이 모두 여기 것이다.
- 이 구역에서 가장 위험한 함수다. **문서 고치기 → 저장(커밋) → 실시간 신호 → 폰 알림** 차례와 커밋 횟수 · 잠그는 때 · 되돌리는 때 · 답 글을 그대로 둔다. 먼저 함수를 끝까지 읽고 `/tmp/r19-h1-memo.md` 에 단계와 단계 사이로 넘어가는 값을 적은 뒤 나눈다. 값이 많으면 `@dataclass` 하나로 넘긴다.
- 나눈 것은 `service/transfer_*.py`(규칙) · `queries/transfer*.py`(DB 읽기 · 알림 줄 · 기록 줄)로. 새 파일 대여섯 개 안쪽. `perform_drawing_transfer` 의 이름 · 인자 · 돌려주는 값은 그대로(남의 구역이 부른다).
- 옛 시험이 바꿔 끼우는 자리는 `tests/support/drawing_handoff_paths.py` 표에 줄을 더해 두 갈래 모두 돌게 한다(`grep -rln "erp_orders_drawing\b" tests/domains`). 주문을 쓰는 자리를 옮기면 `docs/harness/foms_order_mutation_writer_allowlist.json` 의 path 와 `tests/domains/test_rev_99.py` 를 맞춘다(기준값은 늘리지 않는다).
- 견주는 시험 `tests/areas/drawing_handoff/transfer_sides.py`(돕는 파일)와 `test_same_transfer*.py`: 답 · 문서(키 차례까지) · 기록 줄 · 알림 줄 · 실시간 · 폰 알림 · 채널톡 · 부르는 차례. 장면: 첫 전달 · 다시 전달 · 한 장만 · 모두 바꿔 보내기 · 공장이 둘 · 고치기 전달 · AS · 수정 요청이 열려 있음 · 확정 뒤 · 단계 안 맞음 · 권한 없음 · 지운 주문 · 관리자 건너뛰기(까닭 있음 · 없음) · 같은 열쇠 다시 · 판 번호 다름 · 커밋 실패 · 신호 실패 · 알림 실패. 같은 폴더에 다른 일꾼(h2t)도 시험을 쓰니 파일 이름에 transfer 를 넣는다.
- `wrong_copies.py` 로 놓친 자리를 메우고 `/tmp/r19-h1-by_hand.json`(옛 파일:옛 이름 → why · test)을 쓴다. 새 파일로 옮긴 함수가 있으면 표(R19-m0)의 `from` 을 어디로 바꿀지도 적는다.

## 작업 h2t — 전달 취소 · 담당 지정 · 수정 확인 · 변경 확인을 옛것과 견주는 시험
사본: `git clone -q --shared -b clean/drawing /home/user/FOMS /tmp/r19-h2t`. npm 은 필요 없다.
코드는 이미 나눠 두었다(`foms/areas/drawing_handoff/{routes,service,queries}/{cancel_transfer,draftsman,revision_check}*.py`, `service/{assignee_write,cancel_transfer_save}.py`). 견주는 시험이 없다.
1. `tests/areas/drawing_handoff/` 에 옛 함수와 새 함수를 같은 값으로 돌려 답(번호 · 본문) · 저장된 문서(키 차례까지) · 기록 줄 · 알림 줄 · 바깥으로 나간 일(실시간 · 폰 알림 · 채널톡) · 기록 글을 견주는 시험을 쓴다. 본보기 `tests/areas/drawing_confirm/{revision_sides,receipt_sides}.py` 와 그 시험들. 새 코드만 남기는 기록 셋(마지막 전달 실행자 번호를 못 읽음 · 일괄 지정에서 한 건이 막힘 · 담당 지정 실패)만 거른다.
   갈래마다 장면을 둔다: 권한 없음 · 없는 주문 · 지운 주문 · 단계가 안 맞음 · 전달 이력 없음 · 이력이 None · 같은 열쇠 다시 보내기 · 판 번호 다름 · 프리랜서 · 여러 건 가운데 한 건 실패 · 마법사 저장한 사람 자동 지정.
2. `python -X utf8 tools/qa/wrong_copies.py make <목록> <파일…>` → `try <목록> --area drawing_handoff --tests tests/areas/drawing_handoff --jobs 2` 로 놓친 자리를 보고 시험을 더한다. 결과가 같은 자리면 까닭을 적는다. 오래 걸리면 `--only`·`--part` 로 나눈다.
3. `/tmp/r19-h2t-by_hand.json` 에 옛 함수 일곱(`foms/api/drawing/` 의 `api_order_cancel_transfer` · `api_orders_batch_assign_draftsman` · `api_order_assign_draftsman` · `assign_draftsman_from_payload` · `api_order_request_revision_check` · `api_ack_drawing_order_change` · `maybe_auto_assign_wizard_saver`. 실제 옛 파일 길은 표에서 확인)의 `{"옛 파일:옛 이름": {"why","test"}}` 를 쓴다.
4. Postgres 줄 잠금 시험 둘(`tests/postgres/test_drawing_{route,send_edit}_row_lock_pg.py`)을 두 갈래(그냥 / `FOMS_NEW_AREAS=drawing_handoff FOMS_NEW_AREAS_PARTIAL=1`)로 돌린다. Postgres 는 `/tmp/foms-env.sh` 와 `tests/postgres/conftest.py` 를 본다. 못 돌리면 까닭을 적는다.
`transfer*.py` 는 다른 일꾼(h1) 몫이니 건드리지 않는다. 코드에서 옛것과 다른 자리를 찾으면 새 코드를 고친다.

## 작업 r1 — 작업실 목록 화면 주소와 보드 나누기(서버)
사본: `git clone -q --shared -b clean/drawing /home/user/FOMS /tmp/r19-r1`. npm 은 필요 없다.
대상: `foms/areas/drawing_workbench/` 의 `routes/{list_page,board}.py`, `service/{board,list_filter,list_rows,list_status,handover_badge}.py`. `clean_area.py drawing_workbench` 의 줄 가운데 이 파일들 것을 모두 없앤다: `erp_drawing_workbench_dashboard` 207줄, `_filter_workbench_rows` 갈래 15, `list_rows.py` 504줄 · `_row_latest_fields` 60줄 · `_build_workbench_row` 99줄, `build_board_b4` 54줄, 설명글의 날짜 · 번호. 새 파일 대여섯 개 안쪽.
- 화면 주소가 템플릿에 넘기는 값의 이름과 값, 캐시 열쇠, 데워 둔 값을 읽는 길, 304 · 조각(fragment) 답, 휴대폰 · 태블릿 가림을 그대로 둔다. 새 코드가 옛 코드보다 DB 를 더 부르면 안 된다.
- 옛 시험이 바꿔 끼우는 자리는 `tests/support/drawing_workbench_paths.py` 에 줄을 더해 두 갈래(그냥 / `FOMS_NEW_AREAS=drawing_workbench FOMS_NEW_AREAS_PARTIAL=1`)가 모두 통과하게 한다.
- 견주는 시험 `tests/areas/drawing_workbench/test_same_{list_page,list_rows,board}.py`: 템플릿에 넘긴 문맥 전체 · 답 머리글 · SQL 수. 장면: `status · unread · due_today · overdue · dday3 · pending · include_confirmed · assignee · sort · page · focus_order · q` 하나씩과 섞은 것, 사람마다(도면 · 영업 · 관리자 · 보는 사람만 · 프리랜서), 빈 목록, 깨진 문서.
- `wrong_copies.py` 로 놓친 자리를 메우고 `/tmp/r19-r1-by_hand.json` 을 쓴다. 표의 `from` 이 바뀌면 적는다.

## 작업 r2a — 작업실 요청 서랍 나누기
사본: `git clone -q --shared -b clean/drawing /home/user/FOMS /tmp/r19-r2a2`. npm 은 필요 없다.
대상: `foms/areas/drawing_workbench/{queries,routes,service}/request_drawer.py`, `service/{request_drawer_as,request_drawer_rows,tablet_pc_same}.py`. `clean_area.py drawing_workbench` 의 줄 가운데 이 파일들 것만 없앤다: `_team_notes` 갈래 11, `request_drawer_as.py:64` 깊이, `build_items` 63줄 · 갈래 15, `_item` 55줄 · 갈래 15, `queries/request_drawer.py:8` 이 service 를 부름(규칙 함수는 인자로 받거나 자리를 바꾼다), `tablet_pc_same.py:32` 와 `request_drawer.py:35` 의 같은 코드.
- 옛 시험이 바꿔 끼우는 자리는 새 자리표 `tests/support/drawing_workbench_paths.py`(본보기 `drawing_confirm_paths.py`)로 돌려 두 갈래 모두 통과하게 한다.
- 견주는 시험 `tests/areas/drawing_workbench/`: 답 본문(키 차례까지) · 부른 SQL 수 · 지우기(dismiss) 저장 · 기록. 장면: 팀마다 · 보는 사람만(VIEWER) · 관리자 · 수정 요청 · 요청 취소 · 고친 도면 · AS 요청 · 주문 바뀜 · 마감 순서(지남 · 오늘 · 나중 · 없음) · 이미 확인함 · 겹치는 요청 · 스위치 `FOMS_DRAWING_REQUEST_DRAWER=0`.
- `wrong_copies.py` 로 놓친 자리를 메우고 `/tmp/r19-r2a-by_hand.json` 을 쓴다. 함수를 다른 새 파일로 옮겼으면 표(R19-m0)의 `from` 을 어디로 바꿀지도 적는다.

## 작업 r2b — 작업실 읽기 모델 · 태블릿 옆 창 · AS 줄 · 생산 탭 나누기
사본: `git clone -q --shared -b clean/drawing /home/user/FOMS /tmp/r19-r2b`. npm 은 필요 없다.
대상: `foms/areas/drawing_workbench/` 의 `service/{display,read_model,tablet_sheet,as_rows,as_search,production}.py`, `routes/tablet_sheet.py`, `queries/as_rows.py`. `clean_area.py drawing_workbench` 의 줄 가운데 이 파일들 것만 없앤다: `erp_drawing_workbench_tablet_sheet` 78줄, `resolve_row_image_list` 61줄, `build_drawing_queue_filter` 51줄, 설명글의 날짜 · 번호. 나머지 함수는 손대지 않는다. service 에 DB 읽기가 있으면 queries 로 내린다.
- 옛 시험이 바꿔 끼우는 자리는 자리표 `tests/support/drawing_workbench_paths.py` 에 줄을 더해 두 갈래(그냥 / `FOMS_NEW_AREAS=drawing_workbench FOMS_NEW_AREAS_PARTIAL=1`)가 모두 통과하게 한다.
- 견주는 시험 `tests/areas/drawing_workbench/test_same_{tablet_sheet,read_model,display}.py`: 답 · 화면에 넘기는 값(템플릿에 들어가는 문맥) · 만든 SQL 조건으로 고른 주문 번호 · SQL 수. 장면: 단계마다 · 담당 있음 · 없음 · 마감 지남 · 오늘 · 사흘 안 · 프리랜서 · 협력사 · 지운 주문 · 도면 없음 · 깨진 문서 · AS.
- `wrong_copies.py` 로 놓친 자리를 메우고 `/tmp/r19-r2b-by_hand.json` 을 쓴다. 표의 `from` 이 바뀌면 적는다.

## 작업 w4 — 마법사 몸통(static/js/drawing/wizard.js 7,428줄)을 가를 자리 정하기
사본: `git clone -q --shared -b clean/drawing /home/user/FOMS /tmp/r19-w4`, `ln -s /home/user/FOMS/node_modules node_modules`(링크는 커밋 대상이 아니다).
**이 파일을 통째로 읽지 않는다.** 도구와 작은 스크립트(node 의 파서. node_modules 에 있는 것)로 함수 이름 · 줄 · 쓰는 바깥 값 · 값을 넣는 자리를 표로 뽑아 놓고 그 표를 읽는다.
1. 옮길 표를 셋이 아니라 **여섯 안팎**으로 만든다(`tools/qa/moves/drawing/R19-w5a.json` … ). 표 하나는 새 파일 대여섯 개 · 새 줄 1,200줄 안쪽(일꾼 하나가 할 몫)이다. 표 꼴과 도구는 `node tools/qa/move_script.mjs --help`(또는 파일 맨 위 설명)와 이미 있는 `R19-x1.json` 을 본다. 새 파일은 `frontend/drawing_wizard/core/<이름>.ts`, 파일마다 300줄 안쪽. 이름은 하는 일로 짓는다(시트 · 그리기 · 선택 · 되돌리기 · 저장 …).
2. 여러 파일이 값을 넣는 변수는 한 파일에 모이게 묶고, 그래도 갈라지는 것은 상태 자리 `frontend/drawing_wizard/core/state.ts`(하나의 객체, 타입 있음)로. 도구가 이 바꿈을 해 줄 수 있는지 보고, 못 하면 어떻게 할지 적는다(도구는 고치지 않는다).
3. 저장하는 값의 모양을 만드는 함수(save · load)는 한 파일에 둔다. `sheetIndexById` 는 두 번 적혀 있고 지금은 뒤의 것이 이긴다. `wireStatic` 598줄은 가르는 법을 적는다.
4. 다른 스크립트 48개가 몸통의 무엇을 부르는지(전역 이름), 몸통이 그쪽의 무엇을 부르는지 표로 적는다. 새 코드에서는 한 엔트리로 묶여 import 하므로 도는 차례(`templates/drawing/wizard.html` 의 script 차례)를 지키는 법을 정한다.
5. 다음 일꾼들이 읽을 짧은 글 `docs/plans/areas/drawing-wizard-split.md`(150줄 안쪽): 표마다 새 파일 · 줄 수 · 손볼 함수 · 앞뒤 차례(어느 표가 먼저인지) · 상태 자리 · 부르는 이름 표 · 조심할 것. 아직 옮기지 않은 이름을 쓰는 표가 어떻게 타입 검사와 빌드를 지나는지도 적는다.
끝 기준: 표 모두 `move_script.mjs` 종료 0(파일을 쓰지 않는 확인 모드가 있으면 그것으로, 없으면 사본에서 돌린 뒤 `git restore`/지우기), 새 파일이 서로 겹치지 않음. 옮긴 결과는 커밋 대상으로 남기지 않는다. 표와 글만 남긴다.
6. 마법사 화면(`/erp/drawing-workbench/<주문>/wizard`)이 셸로 갈아 끼워지는 화면인지, 언제나 새로 읽는 화면인지 확인해 글에 적는다. 갈아 끼워지면 `__DWS_BOUND` · `__DWS_AS_BOUND` · `__DWS_FACTORY_BOUND` 때문에 첫 실행의 값이 남는 옛 동작까지 적고, 엔트리를 `shared` 로 할지 `screens` 로 할지 정한다. `body` 에 붙는 것(`review-card.js:65`, `wizard-as.js:158`)이 어디에 묶이는지도 적는다.
