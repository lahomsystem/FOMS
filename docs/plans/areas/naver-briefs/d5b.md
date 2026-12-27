# R18-d5b: 워크벤치의 나머지 읽기 주소
먼저 `/tmp/naver-briefs/common.md`, 그다음 `/tmp/naver-briefs/address.md` 를 끝까지 읽는다. 일할 폴더 `/tmp/naver-d5b`. 스위치 `naver_desk`, 옮긴 표 `tools/qa/moves/naver/R18-d5.json`.
고칠 파일: `foms/areas/naver_desk/routes/{counts,history,lookups,page,viewer}.py` 와 거기서 나누는 새 파일 · 시험 `tests/areas/naver/test_twin_d5b.py`(필요할 때만). 다른 파일은 읽기만 한다.
- 나눌 함수: `_history_view`(78). 나머지는 설명글과 도구가 짚은 줄만 고친다.
- `routes/workbench.py` 는 다른 일꾼 몫이다.
- `R18-d5.by_hand.json` 은 이미 있다. 그 아래에 이어 적는다.
- 맡은 파일의 설명글 · 주석에 있는 손님 이름 · 주문번호(`#` 와 숫자 넷 · 긴 숫자) · 날짜 · 작업 번호는 지우고, 까닭은 상황으로 적는다.
- 손으로 달라진 함수의 까닭과 시험은 `tools/qa/moves/naver/R18-d5.by_hand.json` 에 이어 적는다(있으면 지우지 않고, 없으면 만든다). `python -X utf8 tools/qa/moved_same.py naver_desk --kind py 2>&1 | grep '^\[모자람\]'` 에 제 함수가 없어야 한다.
- `routes/history.py` 는 `queries/history_page.py` · `service/history_*.py` 를 부른다. 이력 적힌 설명글 셋도 이때 고친다.
