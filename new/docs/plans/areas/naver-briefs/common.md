# 함께 지킬 것 (네이버 구역 R18 일꾼 모두)

## 까닭
FOMS(가구 주문 관리 프로그램, Flask + SQLAlchemy 2.0 + PostgreSQL + Jinja2)를 같은 동작 그대로 새 폴더 구조로 옮기고 있다. 네이버 구역은 폴더 넷이다: `naver`(서비스와 관리자 실행 주소) · `naver_desk`(작업대 보기) · `naver_act`(처리) · `naver_dock`(주문 화면 옆 원본 상자). 옛 코드 21,506줄은 이미 도구로 `foms/areas/naver*/` 에 옮겨 두었고 스위치가 꺼져 있어 지금은 옛 코드가 답한다.
사장님 말씀(글자 그대로):
- "최종목표 : 프로그램 전체를 완전한 클린코드로 복제(모든 기능, 동작 100% 확보) 후 운영 교체."
- "가장 중요한 명제. 운영 서비스가 멈추면 안돼"
- "많은 회사들이 사용 할 수 있게 설계 염두 해"
- "새 클린 코드가 기존과 모든 면에서(화면, 기능 , 동작)같음을 확인 후 교체 맞지? 문제 발생 시 이전으로 복원도 가능?"

## 먼저 읽을 것 (일할 폴더 안에서)
- `docs/guides/AREA_MOVE_GUIDE.md` 1 · 3 · 5 · 10절. 계획서와 다르면 이 글이 먼저다.
- `docs/guides/AREA_BASE_NAMES.md` (바탕 `foms/core` · `frontend/shell` 이 내주는 이름)
- `docs/plans/2026-12-25-r18-naver-plan.md` 3 · 5 · 7 · 8절과 `docs/plans/areas/naver-tasks.json` 의 제 작업 항목(`watch` 가 조심할 것이다)
- `AGENTS.md` 의 코딩 규약. 본으로 삼을 구역은 `foms/areas/completion` · `foms/areas/settlement`.

## 지킬 것
- 제 폴더(지시 글에 적힌 `/tmp/naver-…`)에서만 일한다. `/home/user/FOMS` 와 남의 폴더는 읽지도 고치지도 않는다. 커밋 · 푸시 · PR 을 하지 않는다. 총괄이 바뀐 파일을 읽고 옮긴다.
- 명령마다 앞에 `. /tmp/foms-env.sh;` 를 붙인다. 폴더 · 커밋 · 가지 이름은 셸 변수로 쓰지 말고 글자 그대로 적는다.
- 고칠 파일은 지시 글에 적힌 것만. 옛 코드(`foms/services/integrations/naver_commerce/**`, `foms/web/admin/naver_*.py`, 옛 템플릿 · CSS · JS), `foms/core/**`, `frontend/shell/**`, `foms/platform/**`, `tests/conftest.py`, `vite.config.mjs`, `package.json`, `tools/qa/*.py` 도구는 고치지 않는다. 바탕에 모자란 것이 있으면 결과에 적는다.
- 동작을 바꾸지 않는다. 옛 결함이 보여도 고치지 말고 결과에 적는다. 답의 칸 이름과 차례 · 상태 코드 · 오류 글 · commit 과 rollback 자리 · 바깥으로 부르는 차례 · 캐시 이름 · 설정 이름 · 잠금 이름 · 대기열 작업 길은 옛것 그대로다.
- 시험에서 진짜 네이버 · 채널톡 · 문자로 나가지 않는다. 스테이징 · 운영에 접속하지 않는다.
- 저장소는 공개다. 손님 · 직원 이름, 전화, 주소, 비밀 값을 적지 않는다. 시험 자료는 지어낸 것만 쓴다. 보안 약점을 찾으면 파일에 적지 말고 결과에만 적는다.
- 시험을 느슨하게 하거나 건너뛰게 하거나 지워서 초록으로 만들지 않는다.
- CPU 는 넷이고 일꾼 셋이 나눠 쓴다. `pytest -n` 은 2 를 넘기지 않는다. 내가 띄운 프로그램만 끈다. 결과는 파일로 남기고 필요한 줄만 본다.
- 한글로 내보내는 글은 전부(설명글 · 시험 이름 · 결과) 한글을 가장 잘 쓰는 한국 원어민(한글 마스터)의 말로 쓴다. 한국 사람이 평소에 하는 말인지 소리 내어 읽어 보고, 번역 투 · 토막 난 말 · 만든 사람만 아는 낱말이 있으면 다시 쓴다. 한자 글자는 쓰지 않는다.
- 설명글(docstring · 주석)은 지금 무엇을 하는지와 꼭 알아야 할 까닭만 적는다. 날짜 · 정한 사람 · 바뀐 이력 · 작업 번호를 적지 않는다.
- 창이 요약돼도 멈추지 말고 제 폴더의 `.notes.md`(깃에 넣지 않는 메모)를 다시 읽으며 끝까지 한다. 기준을 다 채웠거나 정말 막혔을 때만 끝낸다. 다른 일꾼을 부르지 않는다.

## 서버 코드를 다듬는 작업의 방법 (c · f · s · j · k · w · d · a)
1. `python -X utf8 tools/qa/clean_area.py <스위치>` 에서 제 파일이 든 줄이 할 일이다. 0 으로 만든다. 바탕이 없어 못 없애는 줄만 남기고 까닭을 적는다.
2. 도구가 같다고 한 함수는 설명글만 손보고 몸을 건드리지 않는다. 길이 50줄 · 갈래 · 깊이 · 층 규칙에 걸린 함수만 나눈다. 나누는 다섯 갈래는 계획서 3-2 에 있다. 이름 앞 밑줄이 붙은 것을 다른 파일이 부르면 밑줄을 떼도 되지만, 남의 작업 파일까지 고쳐야 하면 그대로 두고 결과에 적는다.
3. 함수 안 import 는 위로 올린다. import 가 돌면 층을 바로잡아 푼다. DB 를 읽는 글(SQL · query)은 규칙이 시키는 대로 `queries` 로 보낸다.
4. 나눈 함수마다 옛 함수를 통째로 불러 같은 값을 넣고 견주는 시험을 `tests/areas/naver/` 에 둔다. 답 · 저장한 것 · 밖으로 나간 일 · 오류까지 견준다. 갈래마다 자료가 하나는 있어야 한다. 견줌 틀 `tests/support/naver_twin.py` 가 있으면 그것을 쓴다.
5. 시험이 정말 잡는지 `tools/qa/wrong_copies.py` 로 본다(쓰는 법은 파일 맨 위). 돈 · 권한 · 저장 · 날짜부터. 살아남은 틀린 사본이 있으면 시험을 더한다.
6. 끝 확인: `clean_area.py` 의 제 파일 줄 0 · `same_code.py tools/qa/moves/naver/<작업>.json` 의 '다름'이 손본 함수뿐 · 제 시험과 관련된 옛 시험 초록 · `python -m ruff check <고친 파일>` · `python -c "import app; print('APP_OK')"` · `python -m pytest -q tests/domains/test_new_areas.py`.

## 돌려줄 것 (짧게)
고친 파일과 새 파일 목록 · 확인 명령과 결과 마지막 줄 원문 · 나눈 함수와 나눈 법 한 줄씩 · 못 한 것과 까닭 · 옛 결함으로 보이는 것 · 바탕에 모자란 것 · 정한 것과 까닭. 돌리지 않은 확인은 돌리지 않았다고 적는다.

## 허락을 묻는 명령은 쓰지 않는다 (전체 총괄이 보낸 말, 글자 그대로)
클라우드에는 답할 사람이 없다. 그러니 푸시는 `git push origin HEAD:refs/heads/clean/<제 가지> 2>&1 | tail -2` 꼴만 쓰고, 푸시 결과를 `> $폴더/기록` 처럼 변수가 든 자리에 남기지 않는다. `git checkout -- <파일>`, `git reset --hard`, `git add -f`, 강제 푸시, `psql` 로 DB 고치기도 허락을 물으니 쓰지 않는다. 방금 고친 파일을 되돌릴 때는 `git restore <파일>` 을 쓴다.
(일꾼은 커밋 · 푸시를 하지 않는다. 총괄이 한다.)

## 손님 이름과 주문번호는 지운다
옮겨 온 주석 · 설명글에 실제 손님 이름, 네이버 주문번호, 우리 주문번호(`#1234` 꼴)가 남아 있다. 저장소가 공개라 새 코드와 시험에는 하나도 남기지 않는다. 돌려주는 글에도 적지 않는다. 네이버 공개 토론 번호(client 설명글의 `#1170` · `#2823` 등 API 토론을 가리키는 것)는 남겨도 된다.

## 이미 있는 틀 (쓰는 법)
- 견줌 틀 `tests/support/naver_twin.py`(파일 맨 위에 쓰는 법). 본으로 삼을 시험은 `tests/areas/naver/test_order_values_same.py`(순수 함수)와 `tests/areas/naver/test_attach_candidates_same.py`(DB 자료를 난수로 심고 여러 부름을 `_all_of` 로 한 번에 묶는다. 부름마다 0.3초가 걸리니 꼭 묶는다).
- 옛 네이버 시험을 새 코드로 돌리기: `FOMS_NEW_AREAS=naver,naver_desk,naver_act,naver_dock FOMS_NEW_AREAS_PARTIAL=1 python -m pytest -q -n 2 $(grep -v '^#' tools/qa/test_lists/naver.txt)`. 끝에 '새 네이버 코드로 돌림' 줄이 보여야 한다. `naver_act.txt` · `naver_desk.txt` · `naver_dock.txt` 도 같다. 새 코드의 이름을 아주 바꿨을 때만 `tests/support/<스위치>_paths.py` 에 한 줄 적으라고 멈춘다. 옮긴 함수의 이름은 되도록 바꾸지 않는다(앞 밑줄도 그대로).
- `wrong_copies.py` 는 `tools/qa/profiles/<스위치>.py` 와 `test_lists/<스위치>.txt` 가 있어야 돈다. 프로필은 임시로 넣어 두었으니 고치지 않고 돌려줄 목록에도 넣지 않는다.
- 새 코드가 옛 네이버 모듈(`foms.services.integrations.naver_commerce.*` · `foms.web.admin.naver_*`)을 부르는 줄이 제 파일에 있으면 새 모듈로 바꾼다. 다른 구역의 옛 코드(`foms.services.orders` 들)는 그대로 부른다.
- `naver` 의 다른 파일을 함께 다듬는 일꾼이 있다. 제 파일이 아니면 읽기만 한다. 다른 파일의 이름이 필요하면 지금 있는 이름을 그대로 쓴다.
- 명령은 1분 안팎에 끝나게 나눠 돌리고, 서로 상관없는 확인은 한 번에 나란히 돌린다. 시험 전체를 자꾸 되풀이하지 말고 제 시험부터 본다. `wrong_copies.py` 는 `--jobs 2` 로 뒤에서 돌리고 그동안 다른 일을 한다. 아주 많으면(400곳 넘으면) 손으로 나눈 함수 줄부터 `--only` 로 고른다.

## 일을 잘게 나누기 (전체 총괄 지시)
- 한 번에 맡는 몫은 새 파일 대여섯 개, 합쳐서 800줄 안쪽이다. 폴더 둘을 통째로 맡지 않는다. 몫이 더 커 보이면 첫 몫만 끝내고 돌아온다.
- 파일 여러 개를 통째로 cat 하지 않는다. 검사 도구가 짚은 함수와 그 둘레만 읽고, 한 번에 나오는 글은 200줄 안쪽으로 줄인다.
- 창이 요약된 뒤에는 지시 글과 `.notes.md` 만 다시 읽고, 다음에 고칠 파일 하나만 읽는다.
- 함수 하나가 끝날 때마다 `.notes.md` 에 '끝난 것 · 다음 것'을 한 줄 적는다.
- 이미 깨끗한 함수는 읽지도 고치지도 않는다. 도구로 옮긴 그대로 두고 same_code 가 '같음'이라고 하면 끝이다.
- 시험이 도는 동안에는 자주 들여다보지 말고 끝났다는 알림을 기다린다.

## 앞 일꾼들이 겪고 알아낸 것
- 견줌 시험 본: `tests/areas/naver/shop.py`(집과 주문 심기) · `samples.py`(원본 · 연결 줄 · 주문 · `runner`) · `test_twin_j3.py`(저장하는 함수) · `test_twin_f1.py`(연결 줄 처리). 제 시험에 필요한 만큼만 읽는다.
- 이름 접두사는 새 파일이 아니라 옛 파일 이름이다(예 `fulfillment:dispatch_order`). `twin.swap(이름, 가짜)` 는 `with` 없이 부른다.
- `twin.same` 은 부를 때마다 난수를 처음부터 다시 쓴다. 한 시험에서 주문을 바꾸는 `twin.same` 을 두 번 부르면 영수증 번호가 겹쳐 양쪽이 똑같이 IntegrityError 로 '같음'이 된다. 경우마다 parametrize 하거나 한 `runner` 에 묶는다. 오류로 '같음'이 된 경우가 없는지 꼭 본다.
- 람다 안에서는 ORM 줄이 아니라 미리 뽑은 id 를 쓴다. 연결 줄 상태는 COLLECTED · LINKED · PENDING_REVIEW · FAILED, 관계는 NEW · ADDON · REPAY 뿐이다.
- 옛 시험 가운데 함수의 글(`inspect.getsource`)을 읽는 것이 있다. 함수를 나눈 뒤에는 `naver.txt` 와 `naver_act.txt` 두 목록을 모두 새 코드로 돌린다. 빨가면 시험을 고치지 말고 코드 모양을 맞춘다.
- 줄 읽기는 `queries/household_links.py`(`link_by_id` · `links_with_order_no`), 같은 집 모으기는 `service/household.py` 의 `links_of_house` 가 있다. 같은 코드를 또 쓰지 않는다.
- 틀린 사본은 손으로 나눈 함수의 줄만 `--only` 로 고르고 100곳 안팎(`--part 1/4` 따위)만 돌린다. 15분을 넘기지 않는다. `str()` · 빈 값 대비를 뺀 것처럼 뜻이 같은 사본은 까닭 한 줄로 넘기고, 막는 규칙 · 저장 · 금액이 살아남으면 시험을 더한다. 돌려주기 전에 제가 띄운 것은 끈다.
- 돌려주는 글은 30줄 안쪽으로 쓴다.

## 설정(system_settings) 은 core 의 문으로만 읽고 쓴다(총괄이 정함)
`SystemSetting` 을 바로 읽거나 만들던 자리는 `foms.core.settings` 로 바꾼다. 자세한 것은 `docs/guides/AREA_BASE_NAMES.md` 의 설정 절.
- `read_setting(db, 키)` 은 저장된 값이 dict 가 아니면 `TypeError` 를 낸다. 옛 코드가 다른 모양(목록 · 글자)도 받아 넘겼으면 `saved_setting(db, 키).value` 로 읽고 옛 코드와 같은 답을 낸다. 줄이 없으면 `.value` 는 None, `.version` 은 0 이다.
- `write_setting(db, 키, 값)` 에 `expected_version` 을 안 적으면 견주지 않고 저장한다(사람 없이 도는 일은 이것). 화면이 보낸 판 번호는 숫자로 바꿔 넘기고, 다르거나 None 이면 `SettingConflictError` 가 난다. 저장 뒤 flush 까지 한다.
- 옛 코드가 줄을 처음 만들 때 적던 `description` 은 읽는 곳이 없으니 버린다. 견줌 시험에서는 줄을 먼저 깔아 두고 견주고, 줄이 없을 때는 새 코드만 따로 본다(본보기 `tests/areas/naver/test_twin_s1.py` 의 `test_the_state_is_made_when_missing`).

## 달라진 함수마다 까닭과 시험을 적는다(끝 확인 도구가 이것을 본다)
표 옆 `tools/qa/moves/naver/R18-<작업>.by_hand.json` 에 적는다. 표 이름은 `ls tools/qa/moves/naver/` 에서 제 파일이 든 것을 고른다. 이미 있으면 내 줄만 더한다.
`{"옛 이름": {"why": "무엇을 어떻게 바꿨는지 한 줄", "test": "tests/areas/naver/test_twin_….py::시험 이름"}}`
옛 이름은 `파일:이름` 이 아니라 함수 이름만 적고, 같은 이름이 여럿일 때만 `파일:이름` 으로 적는다. 시험 이름은 정말 그 함수를 견주는 것이어야 한다.
`python -X utf8 tools/qa/moved_same.py naver --kind py 2>&1 | grep '^\[모자람\] R18-<작업>'` 에 제 함수가 하나도 안 나오면 된다('다름' · '없어짐' · '부르는 것이 다름'). 남의 함수 때문에 전체가 1 로 끝나는 것은 괜찮다.

## 가드가 막으면
가드는 묻지 않고 까닭을 말하며 거절한다. 거절 글에 적힌 다른 방법으로 이어 간다. 같은 일을 다른 도구나 스크립트로 돌아가서 하지 않는다.

## 07:35 에 더한 것
- 새 파일의 로거는 `logging.getLogger("<옛 모듈 이름>")` 이다. `__name__` 을 쓰지 않는다. 시험에서 옛 로그와 새 로그를 가를 때는 이름이 아니라 `record.filename` 으로 가른다.
- 회사 이름을 글자로 적지 않는다. `foms.core.company.current_company()` 의 `brand_keyword`(들어 있는지) · `default_orderer`(똑같은지)를 쓴다.
- `foms/areas/**` 에서 옛 네이버 모듈(`foms.services.integrations.naver_commerce`, `foms.web.admin.naver_ingest`)을 불러오지 않는다.

## 17시에 더한 것 (새 코드의 설명글)
- 손대는 함수의 설명글 · 주석에 옛 작업 번호(REV-00 · HB-S1 · T11 · P1-2 · AUDIT-GAP-01 같은 것)가 있으면 지운다. 까닭이 필요하면 쉬운 우리말로 다시 적는다. 영어 설명글과 '정본 · 등재 · 물질화' 같은 말도 쉬운 우리말로 고친다. 손대지 않는 함수는 그대로 둔다(마무리 때 한 번에 한다).
- 새 코드 · 시험 · 준비물 · 설명글의 사람 이름은 지어낸 이름(홍길동 · 김철수 · 이영희)만 쓴다. 저장소가 공개다.
- 견줌 시험(`test_twin_*`)과 옛 시험을 한 번에 섞어 새 코드로 돌리면 고치지 않은 코드에서도 빨갛다. 따로 돌린다(`wrong_copies.py --tests` 도 따로).

## 12-25 밤에 더한 것
- 다른 파일이 부르는 밑줄 이름은 마무리 때 총괄이 한 번에 뗀다. 지금은 옛 이름 그대로 두고, **새로 만드는 이름**만 다른 파일이 부르면 밑줄 없이 짓는다.
- 시험 이름과 설명글도 지금 하는 일만 쉬운 우리말로 적는다. 새 시험은 `static/dist` 가 없어도 통과해야 하고 500줄을 넘지 않는다.
- 출력을 `| tail` 로 줄이면 종료 코드가 `tail` 의 것이 된다. 파일로 받고 종료 코드를 먼저 읽는다.
