# R18-d4b: 옆 창에 보일 값과 한 집 찾기
먼저 `/tmp/naver-briefs/common.md`, 그다음 `/tmp/naver-briefs/address.md` 를 끝까지 읽는다. 일할 폴더 `/tmp/naver-d4b`. 스위치 `naver_desk`, 옮긴 표 `tools/qa/moves/naver/R18-d4.json`.
고칠 파일: `foms/areas/naver_desk/service/{pane_views,siblings}.py` 와 거기서 나누는 새 파일 · 시험 `tests/areas/naver/test_twin_d4b.py`(필요할 때만). 다른 파일은 읽기만 한다.
- 나눌 함수: `_build_sibling_index`(55) · `_origin_view`(53).
- `_ghost_discard_view` 가 routes 의 `_request_role` 을 부른다. 역할을 인자로 받게 고치고, 부르는 쪽 한 줄도 함께 고친다(고친 줄을 돌려주는 글에 적는다).
- `pane_views.py` 가 service 에서 `flask.url_for` 를 부른다. service 는 Flask 를 보지 않으니 주소 상수(`/admin/naver-ingest/triage`)와 `?link_id=` 로 바꾼다. 옛 답의 주소 글자와 한 글자도 다르지 않아야 한다.
- `tools/qa/moves/naver/R18-d4.by_hand.json` 이 있으면 지우지 말고 나눈 함수의 까닭과 시험을 이어 적는다(없으면 만든다). `python -X utf8 tools/qa/moved_same.py naver_desk --kind py 2>&1 | grep '^\[모자람\]'` 에 제 함수가 없어야 한다.
- 맡은 파일의 설명글 · 주석에 있는 손님 이름 · 주문번호(`#` 와 숫자 넷 · 긴 숫자) · 날짜 · 작업 번호는 지우고, 까닭은 상황으로 적는다.
- `service/siblings.py` 의 한 줄 세기와 `service/household_counts.py:_count_row` 는 하는 일이 비슷하다. 답이 똑같이 유지되면 하나로 합쳐 함께 쓰고(`household_counts.py` 의 그 자리도 고쳐도 된다), 다르면 다른 점을 적고 둔다.
