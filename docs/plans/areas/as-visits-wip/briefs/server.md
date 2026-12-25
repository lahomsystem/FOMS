# 서버 코드 손보기 — 모든 작업이 함께 지킬 것 (common.md 다음에 읽는다)

`foms/areas/as_visits/**` · `foms/areas/as_board/**` 는 옛 코드를 글자 그대로 옮긴 것이다. 이제 `clean_area.py` 기준에 맞게 나눈다. **답 · 저장된 것 · 밖으로 나간 일 · 그 차례 · 로그 문구 · 오류 문구가 옛 코드와 똑같아야 한다.**

1. **내 파일만** 고친다(작업 글에 적힌 것). 같은 층에 새 파일을 만들어도 된다. 다른 파일이 부르는 이름 · 인자 · 돌려주는 값은 바꾸지 않는다. `routes/answers.py` · `service/save.py` · `service/receipts.py` 의 이름과 인자는 아무도 바꾸지 않는다.
2. 함수 50줄 · 갈래 10 이하, 들여쓰기 3단 이하. 설명글과 주석에서 날짜 · 사람 · 작업 번호를 빼되 까닭은 남긴다. `# noqa: 규칙 — 까닭`. 함수 안 import 는 도는 import 가 아니면 맨 위로. 겹친 곳(50낱말 · 다섯 줄)은 함께 쓰는 함수로.
3. 층: routes(요청 읽기 · 답) → service(규칙) → queries(DB 읽기) / schemas(값 모양). 주소 함수가 DB 를 바로 읽으면 `queries/` 로 내린다. 줄마다 DB 를 읽게 만들지 않는다. 구역 코드에 `company_id` · 환경변수 · 캐시 이름 · 스레드 · `db` 직접 import 를 적지 않고 `foms/core` 를 쓴다. 글자로 쓴 SQL 은 queries 에만. JSONB 는 deepcopy → 고치기 → 재대입 → flag_modified. 하지만 저장 차례 · 잠금 차례 · commit 자리는 옛 것 그대로.
4. **나눈 함수마다 옛 함수와 견주는 시험**을 `tests/areas/<스위치>/test_*.py` 에 만든다: 옛 함수와 새 함수에 같은 값을 넣어 답과 저장된 것이 같은지. 갈래를 빠짐없이. `tools/qa/wrong_copies.py --help` 로 일부러 틀린 사본을 만들어 시험이나 견주기가 잡는지 본다. 못 잡은 것은 장면이나 시험을 더한다(견주기 표 파일은 고치지 말고, 더할 요청 줄을 보고에 적는다).
5. 손으로 다시 쓴 함수를 적는 장부 `tools/qa/moves/as-visits/R16-all.by_hand.json` 은 **고치지 말고**, 내 몫 줄을 `/tmp/briefs/<작업>-by_hand.json` 에 `{"옛 이름": {"why": "까닭", "test": "tests/areas/…py"}}` 꼴로 적는다(총괄이 합친다. 꼴은 `tools/qa/moves/crew-pay/*.by_hand.json` 참고).
6. 확인(사본 안에서): `python -X utf8 tools/qa/clean_area.py <스위치>` 에서 내 파일 걸림 0 · `same_code.py tools/qa/moves/as-visits/R16-all.json` 의 '다름'이 내가 손본 함수뿐 · `python -X utf8 tools/qa/compare_area.py <스위치> . api --here 1 --out /tmp/<작업>-out`(사본 안에서만 커밋해도 된다. 도구가 말하는 대로) 다름 0 이고 새 코드가 돌았음 · 관련 pytest(`tests/domains/test_new_areas.py`, 내 시험, `grep -rl` 로 찾은 AS 시험) · `ruff check`.
7. `tests/` 아래 이미 있는 시험은 옛 자리 · 새 자리 표(`tests/support/as_board_paths.py` · `as_visits_paths.py`)로 바꿔 두었다. 새 파일로 나눠 표의 자리가 달라지면 그 줄만 고치고 보고에 적는다. 시험의 뜻은 바꾸지 않는다.
8. 틀림 시험은 `wrong_copies.py try` 가 매우 느리다. `python -X utf8 tools/qa/wrong_copies.py make <목록.json> <내 파일…>` 로 목록만 만들고 `python -X utf8 /tmp/briefs/fastmut.py <목록.json> <내 시험 파일,…> 2 [이름 정규식]` 으로 돌린다(앱을 한 번만 읽고 기억 안에서만 틀리게 바꾸니 파일이 안 바뀐다. 시험이 그 모듈을 바로 부를 때만 믿을 수 있다). 백그라운드로 돌린다. 놓친 것마다 뜻이 같은 바꿈인지 보고, 아니면 시험을 더한다.
9. `by_hand` 의 `test` 는 `tests/…py::시험 이름`(대괄호 앞까지) 꼴이다. 본보기 시험: `tests/areas/as_board/test_round_chart_same.py`, 본보기로 나눈 코드: `foms/areas/as_board/service/round_*.py`. 끝나면 `python -X utf8 tools/qa/moved_same.py <스위치> --kind py` 로 모자란 것을 본다.
10. 컴퓨터를 다른 일꾼과 함께 쓴다. pytest 는 `-n 2` 까지만.
