# p1a — `as_board`(AS 화면 읽기) 준비물과 견주기 표   폴더 /tmp/p1a

먼저 /tmp/briefs/common.md 를 읽는다. 작업 번호 R16-p1 의 앞 절반이다. 뒤 절반(as_visits 저장)은 다른 일꾼(p1b)이 한다.

**만들 파일(이것만)**: `tools/qa/fixtures/as_board.py`, `tools/qa/urls/as_board_read.txt`, `as_board_screens_pc.txt`, `as_board_screens_phone.txt`, `tools/qa/profiles/as_board.py`. 모두 합쳐 800줄 안쪽.

**본보기**: `tools/qa/profiles/completion.py`, `tools/qa/fixtures/completion_as.py`·`as_owners.py`·`as_finish.py`, `tools/qa/urls/completion_*.txt`. 쓰는 법은 `tools/qa/area_profiles.py` 맨 위.

**할 일**: 계획서 5절의 "목록"과 "기록 창" 갈래마다 장면이 하나씩 있게 한다. 주소는 `/erp/as`, `/erp/as/timeline/<id>`, `/erp/as/card-detail…` 등 `foms/areas/as_board/routes/__init__.py` 의 NEW_VIEWS 셋. 주소 인자는 옛 `foms/web/cs/as_dashboard.py` 와 `foms/areas/as_board/schemas/filters.py` 에서 읽는다. 준비물은 DB 에 줄을 바로 꽂지 말고 저장 주소를 거쳐 만든다(as_owners.py 처럼). 있는 준비물을 불러 써도 된다. 날짜는 오늘을 기준으로 계산하되 같은 자료가 다시 만들어지게 한다.
눌러 보는 장면(`tools/qa/behave/as_board.py`)은 화면 작업 뒤에 따로 만드니 여기서는 만들지 않는다. 표에서 그 자리는 비워 두고 보고에 적는다.

**끝났다는 기준**
1. 옛 코드 대 옛 코드로 견주기를 돌려 다른 것 0, 빈 장면 0. 견주기 방법은 `python -X utf8 tools/qa/compare_area.py --help` 와 지침서 2절(클라우드에서 일할 때). 사본이 필요하면 `/tmp/p1a-cmp` 에 뜬다(그 사본 안에서만 커밋해도 된다).
2. 새 코드(스위치 as_board)로도 한 번 돌려 결과를 있는 그대로 보고한다. 서버 코드는 이미 옮겨져 있고 템플릿은 옛 것을 그리므로 같아야 한다. 다르면 어디가 왜 다른지 적고, 서버 코드는 고치지 않는다.
3. 갈래 → 장면 이름 표를 `/tmp/briefs/p1a-scenes.md` 에 적는다.
4. ruff 통과.
