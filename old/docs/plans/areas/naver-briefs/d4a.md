# R18-d4a: 처리할 묶음 모으기
먼저 `/tmp/naver-briefs/common.md`, 그다음 `/tmp/naver-briefs/address.md` 를 끝까지 읽는다. 일할 폴더 `/tmp/naver-d4a`. 스위치 `naver_desk`, 옮긴 표 `tools/qa/moves/naver/R18-d4.json`.
고칠 파일: `foms/areas/naver_desk/service/{failure_rows,household_counts,work_groups}.py` 와 거기서 나누는 새 파일 · 시험 `tests/areas/naver/test_twin_d4a.py`(필요할 때만). 다른 파일은 읽기만 한다.
- 나눌 함수: `_work_groups`(96) · `_failure_rows`(78) · `_attach_household_counts`(74) · `_place_groups`(70). `household_counts.py:93` 은 깊이도 줄인다.
- `pane_views.py` · `siblings.py` 는 다른 일꾼 몫이다.
- `tools/qa/moves/naver/R18-d4.by_hand.json` 이 있으면 지우지 말고 나눈 함수의 까닭과 시험을 이어 적는다(없으면 만든다). `python -X utf8 tools/qa/moved_same.py naver_desk --kind py 2>&1 | grep '^\[모자람\]'` 에 제 함수가 없어야 한다.
- 맡은 파일의 설명글 · 주석에 있는 손님 이름 · 주문번호(`#` 와 숫자 넷 · 긴 숫자) · 날짜 · 작업 번호는 지우고, 까닭은 상황으로 적는다.
