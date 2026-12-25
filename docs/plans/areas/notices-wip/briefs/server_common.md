# 알림 구역 서버 코드 손보기 — 모두가 지킬 것

## 까닭
FOMS(가구 주문 관리 프로그램)를 새 폴더에 깨끗한 코드로 똑같이 복제하는 일이다. 사장님 말씀(글자 그대로): "최종목표 : 프로그램 전체를 완전한 클린코드로 복제(모든 기능, 동작 100% 확보) 후 운영 교체." · "가장 중요한 명제. 운영 서비스가 멈추면 안돼" · "많은 회사들이 사용 할 수 있게 설계 염두 해" · "새 클린 코드가 기존과 모든 면에서(화면, 기능 , 동작)같음을 확인 후 교체 맞지? 문제 발생 시 이전으로 복원도 가능?"
서버 코드는 이미 `foms/areas/{notify,alerts,notice_board,alimtalk}` 로 글자 그대로 옮겨 두었다. 남은 일은 `tools/qa/clean_area.py` 가 짚는 곳만 고치는 것이다. **동작은 하나도 바뀌면 안 된다**: SQL 횟수 · 커밋 차례 · 답 글자 · 기록 글 · 대기열 열쇠까지.

## 폴더
네 사본을 뜬다: `git clone --shared /home/user/FOMS /tmp/<작업>` (작업 이름은 네 몫 글에 있다). 그 안에서만 고친다. `git checkout clean/notices` 상태인지 본다. 파이썬만 쓰면 `npm ci` 는 필요 없다. 명령마다 앞에 `. /tmp/foms-env.sh;` 를 붙인다. **커밋 · 푸시하지 않는다.** 총괄이 가져간다.

## 고치는 법
- 기준: `python -X utf8 tools/qa/clean_area.py <스위치> > /tmp/<작업>.clean 2>&1; echo $?` 의 결과에서 네 파일 줄이 하나도 안 남는다. 출력을 `| tail` 로 줄이면 종료 코드를 잃으니 파일로 받는다.
- 이미 기준에 맞는 함수는 손대지 않는다. 길이(50줄) · 갈래(10) · 층 규칙에 걸린 함수만 나눈다. 파일은 500줄 아래.
- 바꿔 부를 이름은 `docs/guides/AREA_BASE_NAMES.md` 에서 `grep` 으로 찾는다. 자주 쓰는 것: `foms.core.settings`(환경변수 · 회사 설정), `foms.core.company`(회사 이름), `foms.core.db`(get_db · 새 세션 · 잠금), `foms.core.jobs`, `foms.core.auth`(log_access · role_required · login_required · TEAMS), `foms.core.files`, `foms.core.notify_people`(받을 사람 고르기), `foms.core.memo`(프로세스 기억). 바탕 함수가 옛것과 조금이라도 다르게 움직이면(예: 잠금 방식, 기본값, 읽는 때) 쓰지 말고 옛 코드를 그대로 두고 `# noqa: FOMS1 — 까닭` 을 단다.
- **알림 구역의 새 코드는 `foms.core.alimtalk` 와 `foms.core.notify` 를 부르지 않는다.** 그 문이 다시 이 구역을 불러 끝없이 돈다. 구역 안에서는 `foms.areas.notify...` 를 직접 부른다. 배지 비우기는 `foms.areas.notify.service.badge` 다.
- `consult_alert` · `regional_missing` 의 DB 잠금은 기다리는 잠금이다. `hold_lock` 으로 바꾸지 않는다.
- 빌릴 수밖에 없는 `foms.api` · `foms.web` 의 남의 함수는 `tools/qa/moves/<스위치>/borrowed.json` 에 `{"점 이름": "어느 구역이 옮기면 무엇으로 바꾸는지"}` 로 적는다.
- 함수 안 import: 돌고 도는 import 가 아니면 위로 올린다. 시험이 옛 모듈의 이름을 가짜로 바꾸는 자리면 `moved_in_place` 로 돌려 보고 정한다.
- noqa 꼴: `# noqa: BLE001 — 까닭`. 까닭은 왜 모든 오류를 삼켜야 하는지 우리말로 짧게.
- 설명글: 날짜 · 정한 사람 · 옛 작업 번호(REV-00 · T11 · 판정 # 꼴)와 영어 설명을 지우고, 지금 코드가 왜 그런지만 남긴다. 화면이나 알림에 나가는 글자와 기록 글자는 한 글자도 바꾸지 않는다.
- 다른 파일이 부르는 이름에 밑줄을 붙이지 않는다. 사람 이름은 홍길동 · 김철수 · 이영희만.
- 옛 결함이 보여도 고치지 않는다. 보고에 적는다. 보안 약점은 파일에 쓰지 않고 보고에만 적는다.

## 증명
1. 나눈 함수마다 옛 함수를 통째로 불러 견주는 시험을 `tests/domains/test_<스위치>_<무엇>_same.py` 에 만든다. 같은 값을 넣어 답 · 저장한 것 · 밖으로 나간 일(푸시 · 대기열 · 실시간)을 견준다. 500줄 아래, 시계는 멈추고, `static/dist` 없이도 통과한다. 옛 모듈과 새 모듈을 둘 다 부르는 시험이므로 가짜는 양쪽에 똑같이 끼운다.
2. `python -X utf8 tools/qa/same_code.py tools/qa/moves/notices/<표>.json > 파일; echo $?` 가 0 이 되게 한다. 네가 새로 쓴 함수는 표 옆 `<표 이름>.by_hand.json` 에 `{"옛 이름": {"why": "까닭", "test": "시험 파일::시험 이름"}}` 로 적는다. 이름은 결과 글의 화살표 왼쪽을 그대로 쓴다. 쓰는 법은 `tools/qa/same_code.py` 맨 위에 있다. 옛 파일에서 온 이름이 어느 표에 있는지는 `grep -l <새 파일> tools/qa/moves/notices/*.json`.
3. 주소가 없는 코드(notify · alimtalk service)는 있는 시험을 새 코드로 갈아 끼워 돌린다: `FOMS_MOVED_IN_PLACE=$(cat /tmp/briefs/worker_tables) python -m pytest -q -n 2 -p no:cacheprovider -p tests.support.moved_in_place <시험들>`. 시험은 `/tmp/briefs/tests_all` 가운데 네 옛 모듈을 부르는 것(`grep -l`)만 고른다. 빨강이 나오면 `/home/user/FOMS` 가 아니라 네 사본에서 옛 코드로도 돌려 본다. 있는 시험은 한 줄도 고치지 않는다.
4. 만든 시험이 정말 잡는지 본다: 새 코드의 조건 하나를 일부러 뒤집어 빨개지는지 확인하고 `git restore` 말고 손으로 되돌린다(그 파일에는 네 고침이 들어 있다).

## 하지 말 것
- `foms/core/**` · `frontend/shell/**` · `foms/platform/**` · `vite.config.mjs` · `package.json` · `tsconfig.json` · `tests/conftest.py` · `tools/qa/` 의 도구 · 옛 코드를 고치지 않는다. 필요한 것은 보고에 적는다.
- **가드가 막는 명령은 처음부터 쓰지 않는다.** 푸시할 곳을 변수로 적는 푸시, `git checkout -- <파일>`, `git checkout <커밋> -- <파일>`, `git reset --hard`, `git add -f`, 강제 푸시, `psql` 로 DB 고치기. 되돌릴 때는 `git restore <파일>`. 거절된 일을 다른 길로 돌아서 하지 않는다. 네가 띄운 프로그램만 멈춘다.
- 저장소는 공개다. 손님 · 직원 이름, 전화, 주소, 보안 약점을 코드 · 문서에 넣지 않는다. 스테이징 · 운영 서버에 접속하지 않는다.
- 서브에이전트를 더 부르지 않는다.
- 한글로 내보내는 글은 전부(대화 답 · 질문 창 · 화면 글 · 알림 · 문서) 한글을 가장 잘 쓰는 한국 원어민(한글 마스터)의 말로 쓴다. 한국 사람이 평소에 하는 말인지 소리 내어 읽어 보고, 번역 투 · 토막 난 말 · 만든 사람만 아는 낱말이 있으면 다시 쓴다. 한자 글자는 쓰지 않는다.

## 일하는 법
큰 파일을 통째로 읽지 말고 `grep -n` 으로 자리를 찾아 그 함수만 읽는다. 메모를 `/tmp/briefs/<작업>.memo` 에 남긴다. 창이 요약돼도 멈추지 말고 이 글 · 네 몫 글 · 메모를 다시 읽으며 끝까지 한다. 다른 일꾼 둘이 함께 도니 pytest 는 `-n 2` 까지만.

## 돌려줄 것(짧게)
바뀐 파일과 새 파일 목록, 나눈 함수마다 한 줄, 네 파일의 clean_area 남은 줄 수, same_code 종료 코드, 시험 결과 줄 원문, 남긴 noqa 와 까닭, 옛 결함 · 보안 약점, 총괄이 할 일.
