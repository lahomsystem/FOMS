# R18-j4 첫 몫: 한꺼번에 발송 고르기(날짜 묶음 · 미리 보기 · 대상)
먼저 `/tmp/naver-briefs/common.md` 를 끝까지 읽는다. 일할 폴더 `/tmp/naver-j4a`.
고칠 파일: `foms/areas/naver/service/{dispatch_day,dispatch_preview,dispatch_targets}.py` 와 거기서 나누는 새 파일(SQL 은 queries 아래) · 시험 `tests/areas/naver/test_twin_j4a.py`.
까닭: 오늘 보낼 물건을 고른다. 고르기가 틀리면 보내지 말아야 할 주문이 발송 처리된다.
- 나눌 함수: `build_preview`(103) · `_build_target`(95) · `classify_unsendable`(91) · `build_day_summary`(53). `classify_unsendable` 은 막는 까닭의 차례가 뜻이다(먼저 걸린 것이 답). 차례를 바꾸지 않는다.
- 답의 칸 이름과 차례, 화면에 나가는 글은 그대로다.
- `dispatch_preview.py` 의 회사 이름과 환경변수는 `foms/core/company.py` · `foms.core.settings` 에 이미 있는 것으로만 바꾼다. 없으면 그대로 두고 `naver-needs.tsv` 에 넣을 한 줄을 돌려주는 글에 적는다.
- `dispatch.py` · `auto_dispatch*.py` · `unlinked_matches.py` 는 다른 일꾼 몫이다. 읽기만 한다.
끝났다는 기준: `clean_area.py naver` 에 제 파일 줄 0(남으면 까닭) · 옛 시험(`naver.txt` · `naver_act.txt`)을 새 코드로 돌려 초록 · 돈 · 저장 · 막는 규칙의 틀린 사본이 살아남지 않음 · `test_new_areas.py` 초록 · APP_OK.
- 회사 이름은 이미 `brand_keyword` 로 바꿨고, 견줌 시험 `tests/areas/naver/test_twin_j4.py` 와 `tools/qa/moves/naver/R18-j4.by_hand.json` 이 있다. 까닭은 이 파일에 더하고, 돌려주는 글에 더한 줄을 적는다.
