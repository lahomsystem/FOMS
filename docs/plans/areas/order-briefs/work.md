# 손보는 작업 하나 (모든 손보기 작업이 함께 쓰는 글)
먼저 같은 폴더의 common.md 를 끝까지 읽는다. 작업 이름 · 사본 폴더 · 맡은 새 파일은 부르는 말에 적혀 있다. 메모는 /tmp/order-<작업>-memo.md 이고, 창이 요약되면 이 글 · 메모만 다시 읽는다.

1. 사본: `git clone --shared /home/user/FOMS /tmp/order-<작업>`(새로 뜬다). 스크립트 작업이면 `npm ci --prefer-offline` 도 한다.
2. 새 파일은 도구가 이미 옮겨 두었다. 다시 옮기지 않는다. `python -X utf8 tools/qa/same_code.py tools/qa/moves/order/R20-<작업>.json` 과 `python -X utf8 tools/qa/clean_area.py <스위치>` 를 돌려 파일로 받고, 맡은 파일에 걸린 줄만 본다.
3. 걸린 것만 고친다. 규칙: 함수 50줄(설명글 포함) · 복잡도 10 · 중첩 3 · 파일 500줄 · 넓은 except(BLE001) · 함수 안 import · global · DB 층 규칙(routes→service→queries→schemas, `sqlalchemy.text` 는 queries 에서만, flask 는 routes 에서만). 넓은 except 가 동작에 꼭 필요하면 그 줄에 `# noqa: BLE001 — 까닭` 을 달고, 기록(logger)을 이미 남기던 자리는 그대로 남긴다. 기록이 없던 자리에 `logger.warning(..., exc_info=True)` 를 하나 더하는 것은 괜찮다. 함수 안 import 는 맨 위로 올리되 돌고 도는 import 면 까닭을 적는다.
4. 예외 하나: 저장이 도는 차례, SQL 을 부르는 차례와 횟수, 답의 칸 차례, 기록 글, 커밋 자리는 옛것과 똑같이 둔다. 나눈 함수 이름은 하는 일을 말하게 짓는다. 잘게 부순 조각이 원래보다 읽기 어려우면 안 된다.
5. 도구가 튜플로 푼 상수를 옛 모듈에서 불러오고 있으면 새 자리에 적는다. 새 구역 안에 이미 있는 것은 새 것을 부른다. 회사 이름 · 전화 같은 값은 `foms.core.company.current_company()` 에서 읽는다. 아직 옛 자리를 불러야 하면 `tools/qa/moves/<스위치>/borrowed.json` 에 까닭이 있어야 한다.
6. 손본 함수마다 옛 함수와 같은 자료를 넣어 답(과 DB 줄, 바깥 일 상자 줄, 예외 종류와 글)을 견주는 시험을 `tests/areas/<스위치>/test_same_<작업>.py` 에 만든다. 갈래가 모두 지나가게 자료를 고른다. 본보기: `tests/areas/order_rules/test_same_r1.py`(PostgreSQL) · `test_same_r2.py`(DB 없이). 주문 번호는 작업마다 다른 큰 수에서 고른다.
7. 틀리게 바꿔 보기: 손본 함수마다 한두 군데(조건 뒤집기, 칸 이름, 빼먹기)를 손으로 틀리게 고쳐 시험이 빨개지는지 보고 되돌린다(`git restore` 는 고치던 것까지 지우니 바꾼 글자만 되돌린다). 안 빨개지면 시험을 채운다.
8. 끝 확인: same_code 의 '다름'이 손본 함수뿐이고 '없어짐' 0(없어졌으면 까닭) · clean_area 에서 맡은 파일 0줄 · 새 시험 초록 · `python -m ruff check <고친 파일>` · `python -m pytest -q tests/domains/test_new_areas.py` · `python -c "import app; print('APP_OK')"`.
9. 손본 함수마다 까닭: tools/qa/moves/order/R20-<작업>.by_hand.json 에 {"옛 이름": {"why": "까닭 한 줄", "test": "tests/areas/<스위치>/test_same_<작업>.py::시험 이름"}}. 까닭은 실제로 바꾼 것만 적는다(본보기 R20-r3.by_hand.json). 이름이 겹치면 "옛 파일길:이름". 부르는 것이 달라진 것도 적는다. 이미 있는 파일이면 줄만 더한다. 확인은 same_code.py 가 종료 코드 0. moved_same.py <스위치> --kind py 에 내 표의 [모자람] 이 0.
10. 옛 함수와 새 함수를 요청 없이 견줄 때 스위치를 묻는 코드가 끼면 from foms.core.area import one_job 의 with one_job(): 으로 감싼다. 옛 코드에 갈림 줄이 필요하면 넣지 말고 어느 파일 어느 함수인지 보고한다(총괄이 넣는다).
11. 옛 파일 맨 바깥에서 import 할 때 한 번 도는 줄(등록 · setdefault)은 도구가 안 옮긴다. 빠진 것이 없는지 본다.
12. 돌리지 않는다: in_step.py · leave_names.py · compare_area · area_tests · area_gate(총괄 몫).
13. 돌려줄 글은 40줄 안쪽: 바꾼 파일, 나눈 함수 이름, 확인 명령의 결과 원문, 옛 결함 후보, 막힌 것.

[새 바탕 이름] foms.core.auth(login_required·role_required·log_access·event_actor_and_source·get_user_by_id·user_team …) · foms.core.files(get_storage·file_view_url·file_download_url) · foms.core.notify(배지 비우기) · foms.core.cache(옛 dashboard_cache 의 비우기 함수) · foms.core.address · foms.core.alimtalk. 회사 값은 current_company() 의 default_orderer(똑같은지)·brand_keyword(들어 있는지)·factory2_label·cs_team_short. 새 파일이 옛 모듈(foms.services.common.dashboard_cache 등)에서 부르고 있으면 이 이름으로 바꾸고, 표의 keep_calling 에 "옛 모듈": "새 모듈" 을 적는다(이미 있으면 그대로).
[명령] 명령마다 앞에 `. /tmp/foms-env.sh;` 를 붙인다. 2분 넘는 명령은 run_in_background 로. `git checkout -- 파일` · `git reset --hard` · `git add -f` · 강제 푸시 · psql 로 DB 고치기는 쓰지 않는다. 커밋 · 푸시도 하지 않는다. 파일을 통째로 cat 하지 않고 한 번에 200줄 안쪽만 본다. 이미 깨끗한 함수는 읽지도 고치지도 않는다.
[검사] 검사 도구가 거절하면 다른 길로 돌아가지 말고 까닭을 읽고 그 안에서 고치거나 보고한다.

## 새로 정한 것 (12-25 밤, 앞의 글보다 먼저)
- 다른 파일이 부르는 이름에는 밑줄을 붙이지 않는다. 함수를 나누다 다른 파일이 부르게 되면 밑줄을 떼고, 옮김 표와 합본 표에 `"옛 파일:_이름 as 이름"` 으로 적는다(keep_calling 에 그 이름이 있으면 그것도). 앞 작업들의 이름도 이미 뗐다: `_ensure_dict` → `ensure_dict`, `_idempotency_key` → `idempotency_key_of`, `_actor_name` → `read_actor_name` 들. 지시 글에 밑줄 이름이 적혀 있으면 새 코드에서 grep 으로 지금 이름을 찾는다.
- 시험에서 옛 이름 하나로 옛것과 새것을 함께 찾을 때는 `tests/support/new_names.py` 의 `find` · `name_in` 을 쓴다.
- 새 설명글에는 옛 작업 번호(REV-00 · T11 꼴), 영어 설명, '정본 · 등재 · 물질화' 같은 말을 적지 않는다. 손대는 함수의 설명글에 남아 있으면 지우고 쉬운 우리말로 적는다. 사람 이름은 홍길동 · 김철수 · 이영희만 쓴다.
- 새 시험은 `static/dist` 가 없어도 통과해야 하고, 시험을 돕는 파일도 500줄을 넘기지 않는다.
