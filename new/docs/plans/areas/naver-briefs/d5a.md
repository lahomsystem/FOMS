# R18-d5a: 워크벤치 화면을 그리는 주소
먼저 `/tmp/naver-briefs/common.md`, 그다음 `/tmp/naver-briefs/address.md` 를 끝까지 읽는다. 일할 폴더 `/tmp/naver-d5a`. 스위치 `naver_desk`, 옮긴 표 `tools/qa/moves/naver/R18-d5.json`.
고칠 파일: `foms/areas/naver_desk/routes/workbench.py` 와 거기서 나누는 새 파일 · 시험 `tests/areas/naver/test_twin_d5a.py`(필요할 때만). 다른 파일은 읽기만 한다.
- 나눌 함수: `_render_workbench`(150) · `_triage_pane`(96) · `_pane_context`(88). 큰 dict 를 덩이별 함수로 나누고, 값 만들기는 service 의 새 파일로 내린다.
- `routes/{counts,history,lookups,page,viewer}.py` 는 다른 일꾼 몫이다.
- 이 화면은 이미 센 집 수를 flask `g.wb_actionable_count` 에 넣고 `service/badge_count.py` 가 읽는다. service 는 flask 를 보지 않으니 `foms.core.memo.once_per_request("naver_desk.actionable_count", …)` 로 둘 다 바꾼다(화면이 먼저 부르면 배지는 그 값을 받는다). `badge_count.py` 는 이 한 자리만 고쳐도 된다. 스위치가 꺼진 동안 메뉴의 배지는 옛 `triage_count` 가 `g` 에서 읽으니, 새 화면이 켜졌을 때 배지를 부르는 쪽(메뉴 틀)이 옛 함수라면 조회가 늘지 않는지 보고 결과에 적는다.
- `R18-d5.by_hand.json` 은 이미 있다. 그 아래에 이어 적는다.
- 맡은 파일의 설명글 · 주석에 있는 손님 이름 · 주문번호(`#` 와 숫자 넷 · 긴 숫자) · 날짜 · 작업 번호는 지우고, 까닭은 상황으로 적는다.
- 손으로 달라진 함수의 까닭과 시험은 `tools/qa/moves/naver/R18-d5.by_hand.json` 에 이어 적는다(있으면 지우지 않고, 없으면 만든다). `python -X utf8 tools/qa/moved_same.py naver_desk --kind py 2>&1 | grep '^\[모자람\]'` 에 제 함수가 없어야 한다.

## 먼저 할 것: 앞 일꾼이 남긴 시험 네 자리 (`tests/areas/naver/test_twin_d4b.py` 에 더한다)
코드를 일부러 틀리게 바꿔도 지금 시험이 초록인 자리다. 시험을 더한 뒤 정말 빨개지는지 틀린 코드로 한 번씩 본다.
1. `routes/workbench.py` 의 `_ghost_discard_view(…, role=_request_role())` 에서 역할을 늘 관리자로 바꿔도 초록이다. 역할마다(관리자 · 직원 · 상담 관리자) `_pane_context` 를 옛것과 견준다. 그 까닭과 시험을 `R18-d5.by_hand.json` 에 적는다.
2. `service/pane_views.py` 의 `_origin_view`: 옆 창에 연 집을 옛 주문에서 빼는 규칙.
3. `service/pane_views.py` 의 `_ghost_discard_view`: 연 집(`group_key`)에 따라 달라지는 막는 글.
4. `service/household_counts.py` 의 `_index_of_groups`: 주문번호가 없을 때 빈 답.
