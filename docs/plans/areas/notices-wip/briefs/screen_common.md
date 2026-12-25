# 알림 구역 화면 옮기기 — 모두가 지킬 것

## 까닭
FOMS(가구 주문 관리 프로그램)를 새 폴더에 깨끗한 코드로 똑같이 복제하는 일이다. 사장님 말씀(글자 그대로): "최종목표 : 프로그램 전체를 완전한 클린코드로 복제(모든 기능, 동작 100% 확보) 후 운영 교체." · "가장 중요한 명제. 운영 서비스가 멈추면 안돼" · "많은 회사들이 사용 할 수 있게 설계 염두 해" · "새 클린 코드가 기존과 모든 면에서(화면, 기능 , 동작)같음을 확인 후 교체 맞지? 문제 발생 시 이전으로 복원도 가능?"
이제 화면(템플릿 · 스크립트 · CSS)을 새 자리 `templates/<스위치>/` · `frontend/<스위치>/` 로 옮긴다. **보이는 모양, 누른 결과, 보내는 요청, 저장하는 값, 화면 글자가 하나도 달라지면 안 된다.** 옛 결함도 그대로 옮기고 보고에만 적는다.

## 폴더
사본을 뜬다: `git clone --shared /home/user/FOMS /tmp/<작업>` 그 안에서 `npm ci --prefer-offline`. `clean/notices` 가지인지 본다. 명령마다 앞에 `. /tmp/foms-env.sh;` 를 붙인다. 그 폴더 안에서만 고치고 **커밋 · 푸시하지 않는다.** 총괄이 가져간다.

## 옮기는 차례
1. 표를 쓴다: `tools/qa/moves/notices/<표 이름>.json`. 꼴은 `docs/plans/areas/tool-templates.md` 의 '쓰는 법', `tools/qa/move_script.mjs` 와 `same_script.mjs` 맨 위. 함수로 감싼 옛 스크립트는 안쪽 변수까지 표에 적는다. 이름이 겹치면 `이름@줄`. 되도록 도구로 옮기고 필요한 곳만 손본다.
2. 템플릿 먼저(`python -X utf8 tools/qa/move_template.py <표> [--write]`), 스크립트(`node tools/qa/move_script.mjs <표> [--dry]`), CSS 마지막(`python -X utf8 tools/qa/move_css.py <표> [--write]`).
3. 견준다: `same_template.py <표>` · `node tools/qa/same_script.mjs <표>` · `same_css.py <표>`. 다름이 있어도 0 으로 끝나는 도구가 있으니 글을 읽는다. 손으로 고친 것은 표 옆 `<표 이름>.by_hand.json` 에 `{"결과 글 화살표 왼쪽 이름": {"why": "까닭", "test": "시험 파일::시험 이름"}}`.
4. `python -X utf8 tools/qa/clean_area.py <스위치>` 에서 네 파일 줄이 하나도 안 남게 한다(함수 50줄 · 갈래 10 · 파일 500줄, 인라인 스타일 · `onclick` · `!important` 금지. 꼭 필요한 `!important` 는 까닭을 적는다). `npm run check` · `npm run build` 도 통과한다.
5. 화면 시험을 `tests/frontend/<스위치>/*.test.ts` 에 만든다(vitest). 손으로 나눈 함수마다 옛 파일을 글자로 읽어 함께 돌려 같은 결과인지 견준다. 본보기 `tests/frontend/company_admin` · `tests/frontend/my_tasks`. 새 코드의 조건을 하나 뒤집어 시험이 빨개지는지 보고 되돌린다.

## 지킬 것
- `entries.json` 칸: `shared` 는 문서마다 한 번 도는 스크립트(`<script type="module">`), `screens` 는 화면 조각에 들어 있어 다시 도는 스크립트(`<script defer>`, `frontend/shell/start.ts` 의 `startScreen` 으로 시작), `styles` 는 CSS. 내보내는 이름은 폴더 이름(밑줄은 붙임표)으로 시작한다. 이름은 네 몫 글에 정해 두었다.
- 바탕에 있는 것을 쓴다: `frontend/shell/{api,send,html,dates,zoom,screen,live,shared-scripts}.ts`, `bridges/*`. 이름은 `docs/guides/AREA_BASE_NAMES.md` 에서 `grep`. 바탕 함수가 요청 머리글 · 오류 글 · 차례를 조금이라도 다르게 하면 쓰지 말고 옛 코드를 그대로 옮긴다. 다른 구역의 `frontend/` 코드를 부르지 않는다.
- 다른 스크립트가 쓰는 전역 이름(`window.…`) · 신호 이름 · 브라우저에 담는 열쇠 · `data-*` · `id` 는 글자 그대로 남긴다. 옛 스크립트와 새 조각, 새 스크립트와 옛 조각이 섞여도(배포 순간에 열어 둔 탭) 움직여야 한다. 옛 스크립트가 이미 도는 문서에서 한 번 누른 것이 두 번 돌지 않게 옛 파일이 쓰던 '한 번만' 표시를 그대로 쓴다.
- 새것과 옛것은 하나만 싣는다. 싣는 자리에 갈림 줄을 직접 넣는다: `{% if area_is_new('<스위치>') %}새것{% else %}옛 줄 그대로{% endif %}`. 옛 줄은 한 글자도 바꾸거나 옮기지 않는다. 틀 템플릿(`layout_*.html`)에도 이 줄만은 넣어도 된다. 싣는 순서(머리 / 본문 / defer 차례)는 옛것과 같게 한다. 넣은 파일과 줄을 보고한다.
- 셸이 갈아 끼우는 화면의 `dist/*.css` 는 본문 템플릿에서만 싣고 규칙에 구역의 뿌리 클래스를 붙인다. 모든 화면에 늘 실리는 CSS 는 옛 자리(머리) 그대로 싣는다.
- `addEventListener` 에 `signal` 금지. 크롬 80 · 사파리 14 에 없는 함수(`replaceChildren` · `structuredClone` 들) 금지. 움직임을 준 규칙의 `!important` 를 떼면 `prefers-reduced-motion` 공용 규칙에 지는지 본다.
- 서버가 준 까닭을 보여 줄 때는 `reasonText(answer.error)`. 단, 옛 화면이 보이던 글과 같아야 한다.
- 화면 시험은 진짜 시계에 기대지 않는다(`tests/frontend/support/turn.ts` 의 `nextTurn()` · 가짜 시계). 옛 파일을 글자로 읽으면 `.replace(/\r\n/g, '\n')`. 시험은 `static/dist` 없이도 통과한다.
- 옮긴 글에서 날짜 · 정한 사람 · 옛 작업 번호 · 영어 설명을 지우고 지금 코드가 왜 그런지만 남긴다. 화면 글자는 안 바꾼다. 다른 파일이 부르는 이름에 밑줄 금지. 사람 이름은 홍길동 · 김철수 · 이영희만.
- 있는 시험은 고치지 않는다.

## 화면 견주기
`python -X utf8 tools/qa/same_styles.py --old . --new . --new-env FOMS_NEW_AREAS=<스위치> --new-env FOMS_NEW_AREAS_PARTIAL=1 --must-run foms/areas/<스위치> --data alerts --urls <주소 목록> --sizes pc > 파일 2>&1; echo $?` 를 pc · tablet · phone 으로 한 번씩(크기마다 따로). 결과는 끝나야 파일에 나온다. 주소 목록은 `tools/qa/urls/<스위치>_screens.txt` 에 있다. 네 화면 줄만 골라 스크래치 파일(`/tmp/<작업>.urls`)로 만들어 쓰면 빠르다. `주소 >> 누를 것 >> 또 누를 것` 꼴로 줄을 더해도 된다(그것도 스크래치 파일에). '누르지 못함' 은 견준 것이 아니다. '선반에 없는 바깥 파일입니다' 가 나오면 그 판은 믿지 않는다. 다른 것 0 이 끝난 기준이다.

## 하지 말 것
- `foms/core/**` · `frontend/shell/**` · `foms/platform/**` · `vite.config.mjs` · `package.json` · `tsconfig.json` · `tests/conftest.py` · `tools/qa/` 의 도구 · 옛 코드를 고치지 않는다(갈림 줄만 예외). 필요한 것은 보고에 적는다.
- **가드가 막는 명령은 처음부터 쓰지 않는다.** 푸시할 곳을 변수로 적는 푸시, `git checkout -- <파일>`, `git checkout <커밋> -- <파일>`, `git reset --hard`, `git add -f`, 강제 푸시, `psql` 로 DB 고치기. 되돌릴 때는 `git restore <파일>`. 거절된 일을 다른 길로 돌아서 하지 않는다. 네가 띄운 프로그램만 멈춘다.
- 저장소는 공개다. 손님 · 직원 이름, 전화, 주소, 보안 약점을 코드 · 문서에 넣지 않는다. 스테이징 · 운영 서버에 접속하지 않는다.
- 서브에이전트를 더 부르지 않는다.
- 한글로 내보내는 글은 전부(대화 답 · 질문 창 · 화면 글 · 알림 · 문서) 한글을 가장 잘 쓰는 한국 원어민(한글 마스터)의 말로 쓴다. 한국 사람이 평소에 하는 말인지 소리 내어 읽어 보고, 번역 투 · 토막 난 말 · 만든 사람만 아는 낱말이 있으면 다시 쓴다. 한자 글자는 쓰지 않는다.

## 일하는 법
큰 파일을 통째로 읽지 말고 `grep -n` 으로 자리를 찾아 그 함수만 읽는다. 메모를 `/tmp/briefs/<작업>.memo` 에 남긴다. 창이 요약돼도 멈추지 말고 이 글 · 네 몫 글 · 메모를 다시 읽으며 끝까지 한다. 제가 띄운 견주기가 끝날 때까지 기다렸다가 답한다. 다른 일꾼 둘이 함께 도니 견주기는 한 번에 하나만 띄운다.

## 돌려줄 것(짧게)
바뀐 파일과 새 파일 목록, 넣은 갈림 줄의 파일과 줄, 네 파일의 clean_area 남은 줄 수, 견주는 도구 셋의 결과 줄 원문, 화면 견주기 결과(크기마다), 시험 결과 줄 원문, 손으로 고친 것과 까닭, 옛 결함 · 보안 약점, 총괄이 할 일.
