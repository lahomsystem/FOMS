# 도면 구역을 이어서 할 때 쓸 메모

진행 글은 `drawing-progress.md` 다. 이 글에는 컴퓨터가 새로 켜지면 없어지는 것만 옮겨 적었다. 구역이 끝나면 지운다.

## 이어서 할 일의 세부

### 전달 취소 · 담당 지정(R19-h2)

1. `tests/areas/drawing_handoff/` 에 옛것과 견주는 시험을 쓴다. 본보기는 `tests/areas/drawing_confirm/` 의 `revision_sides.py` · `receipt_sides.py` 다. 새 코드만 남기는 기록 셋(마지막 전달 실행자 번호를 못 읽음 · 일괄 지정에서 한 건이 막힘 · 담당 지정 실패)은 거르고 견준다.
2. 틀린 사본을 돌린다.
3. `R19-m0.by_hand.json` 에 옛 함수의 까닭과 시험을 적는다. `api_order_cancel_transfer` · `api_orders_batch_assign_draftsman` · `api_order_assign_draftsman` · `assign_draftsman_from_payload` · `api_order_request_revision_check` · `api_ack_drawing_order_change` · `maybe_auto_assign_wizard_saver` 가 대상이다.
4. Postgres 줄 잠금 시험 둘(`tests/postgres/test_drawing_{route,send_edit}_row_lock_pg.py`)은 바꿔 끼우는 줄만 고쳤다. 돌려서 확인한다.

### 마법사 그림 · 문구(R19-w2 뒤 절반)

틀린 사본 130곳 가운데 45곳까지 돌렸다. 42곳을 잡았고, 놓친 셋은 `service/assets.py` 48줄 둘과 53줄 하나다. 결과가 같은 자리로 짐작하지만 확인하지 않았다. 남은 85곳을 돌린다.

### 그림 판(drawing_pen) 틀린 사본에서 놓친 자리

새 규칙 시험(커밋 5b0ea2ca4)이 들어가기 전에 돌린 결과다. 잡음 348 · 놓침 168. 새 시험으로 이 줄들만 `--tests tests/areas/drawing_pen` 으로 다시 돌리고, 그래도 놓친 것만 옛 시험으로 본다.

- `drawing_pen/service/final_pen_save.py` 136곳: 줄 34, 63, 68, 76, 77, 78, 81, 90, 92, 93, 96, 107, 108, 110, 111, 112, 117, 118, 146, 148, 149, 166, 167, 169, 175, 192, 194, 196, 204, 206, 207, 209, 217, 221, 237, 238, 242, 243, 244, 246, 261, 262, 263, 265, 279, 280, 281, 286, 288, 289, 290, 291, 293, 307, 308, 310, 324, 325, 329
- `drawing_pen/routes/final_pen.py` 32곳: 줄 50, 61, 63, 66, 83, 92, 95, 97, 105, 124, 126, 128, 130, 146, 147, 157, 158, 162

더할 시험: 커밋이 됐는지 알 수 없을 때 올린 파일을 지우지 않는 것, 413 답이 나오는 전체 길.

### 견주기에서 확인할 것

- `drawing_confirm` 의 Postgres API 갈래에서 `/erp/production/home` 전체와 조각 두 줄이 달랐다. 시공일이 같은 카드의 차례만 다르다. 옛것끼리 두 번 돌려도 달라지는지 본다.
- `drawing_confirm` 의 화면 세 갈래와 `drawing_handoff` 전체는 아직 돌리지 않았다.
- `drawing_as` · `drawing_fix` · `drawing_pen` 은 그 뒤 코드가 바뀌었으니 덩이를 끝낼 때 한 번 더 돌린다.

## 사본에서 주 폴더로 옮기는 법

사본에서 `git diff` 와 `git ls-files -o --exclude-standard`(node_modules 는 뺀다)를 파일에 담고, 주 폴더에서 `git apply --3way` 와 `tar` 로 푼다. `git reset -q` 로 올린 표시만 걷는다. 그다음 by_hand 를 합치고 `in_step.py` 장부를 맞춘다.

## 장부를 맞추는 스크립트

`in_step.py` 의 출력을 파일에 담아 아래에 넘긴다. `in_step.py` 가 0 으로 끝날 때까지 되풀이한다.

```python
import re,subprocess,sys
S=sys.argv[1]
names=[]
for l in open(S,encoding='utf-8'):
    m=re.search(r'in_step\.py seen drawing "(.+?)"',l)
    if m: names.append(m[1])
names=list(dict.fromkeys(names))
print(len(names))
print(subprocess.run([sys.executable,'-X','utf8','tools/qa/in_step.py','seen','drawing',*names,'R19-x1','R19-x2'],capture_output=True,text=True).stdout[-300:])
```

## 서브에이전트에게 주는 공통 지시

## 도면 구역 일꾼 공통 지시

### 까닭과 사장님 말씀(글자 그대로)
"최종목표 : 프로그램 전체를 완전한 클린코드로 복제(모든 기능, 동작 100% 확보) 후 운영 교체." · "가장 중요한 명제. 운영 서비스가 멈추면 안돼" · "많은 회사들이 사용 할 수 있게 설계 염두 해" · "새 클린 코드가 기존과 모든 면에서(화면, 기능 , 동작)같음을 확인 후 교체 맞지? 문제 발생 시 이전으로 복원도 가능?"
옛 도면 코드를 `foms/areas/drawing_*` 로 도구가 옮겨 두었다(옮긴 표 `tools/qa/moves/drawing/R19-m0.json`). 옛 코드는 지금도 운영에서 돈다. 새 코드는 스위치가 꺼져 있다.

### 일할 곳
- 제 사본에서만 일한다: `git clone --shared -b clean/drawing /home/user/FOMS /tmp/<작업 이름>`. `/home/user/FOMS` 는 읽기만 한다. 다른 일꾼의 `/tmp/...` 도 건드리지 않는다.
- 명령마다 앞에 `. /tmp/foms-env.sh; export PYTHONUTF8=1;` 를 붙인다. `npm` 이 필요할 때만 사본에서 `npm ci --prefer-offline` 을 한 번 한다.
- 먼저 읽을 것: `docs/guides/AREA_MOVE_GUIDE.md` 1절의 '건드리지 않는 파일'과 3절, `docs/guides/AREA_BASE_NAMES.md`, `AGENTS.md` 의 코딩 규약, `docs/plans/areas/drawing-progress.md`, 계획서 `docs/plans/2026-12-25-r19-drawing-plan.md` 에서 제 작업이 나오는 자리, `docs/plans/areas/drawing-tasks.json` 의 제 작업. 끝난 구역의 본보기는 `foms/areas/{completion,my_tasks,settlement}` 와 `tests/areas/`.

### 지킬 것
- **동작을 바꾸지 않는다.** 답 · 글 · 저장 값 · 키 차례 · 알림 · 기록 · 커밋하는 때가 모두 옛것과 같아야 한다. 옛 결함이 보여도 고치지 말고 보고에 적는다. 걸린 함수만 나누고, 나머지는 도구가 옮긴 글자 그대로 둔다.
- 옛 코드 · `foms/core/**` · `foms/platform/**` · `frontend/shell/**` · `tests/conftest.py` · `vite.config.mjs` · `package.json` · `tsconfig.json` · `tools/qa/` 의 도구는 고치지 않는다. 필요한 것은 보고에 적는다.
- 구역 코드 규칙: 함수 50줄 이하 · 갈래 10 이하 · 깊이 3 이하 · 파일 500줄 이하 · docstring 과 타입 힌트 · SQL 은 `queries` 에만 · `flask` 는 `routes` 에서만 · 다른 구역은 `service` 만 부르기 · `company_id` 와 `os.environ` 직접 읽기 금지(`foms.core.settings` 의 `env_text`/`env_bool`. 옛 코드와 뜻이 같은지 확인한다) · 회사 이름은 글자로 적지 않는다. 설명글에 날짜 · 사람 · '사장님' 을 적지 않고 까닭만 남긴다. 예외는 `# noqa: 규칙 — 까닭`. 기준은 `python -X utf8 tools/qa/clean_area.py <스위치>` 가 말한다. 검사를 피하려고 이름을 숨기거나 우회하지 않는다.
- `logger` 는 파일마다 `logging.getLogger(__name__)` 로 둔다. 예외를 넓게 잡는 자리에는 `logger.warning(..., exc_info=True)` 가 있어야 한다. `log_access` · `get_user_by_id` · `get_storage` 는 `foms.core` 의 문이 있으면 그것을 쓴다. 옮길 표의 `keep_calling` 에 적을 줄은 보고한다(표는 총괄이 고친다).
- 주인이 다른 구역의 함수는 옛 자리에서 빌리고 `tools/qa/moves/<스위치>/borrowed.json` 에 까닭과 함께 적는다. 본보기: `git show origin/clean/order:tools/qa/moves/order_changes/borrowed.json`.
- 나눈 함수마다 옛 함수와 같은 값을 넣어 답 · 저장한 것 · 바깥으로 나간 일을 견주는 시험을 `tests/areas/<스위치>/test_same_*.py` 에 쓴다. 본보기: `git show origin/clean/order:tests/areas/order_rules/test_same_r1.py`. 그 자리에서 코드를 일부러 틀리게 바꿔 시험이 빨개지는지 `tools/qa/wrong_copies.py` 로 본다(권한 · 저장 · 날짜부터).
- 시험을 느슨하게 고치거나 빼지 않는다. 자료는 지어낸 것만 쓴다(주문 이름은 `CLAUDE-TEST-` 로 시작). 저장소는 누구나 본다. 손님 · 직원 정보와 보안 약점은 파일에 적지 않고, 약점은 보고에만 적는다. 스테이징 · 운영 서버에 접속하지 않는다.
- 컴퓨터는 CPU 넷이고 일꾼 셋이 함께 쓴다. 시험은 필요한 것만 골라 돌리고, 2분이 넘을 명령은 뒤에서 돌린다. 내가 띄운 프로그램만 멈춘다.
- 커밋 · 푸시하지 않는다. 총괄이 읽고 옮긴다. 다른 일꾼을 부르지 않는다.
- **가드가 허락을 묻는 명령은 쓰지 않는다. 클라우드에는 답할 사람이 없어 그 자리에서 멈춘다.** 푸시할 곳을 변수로 적거나 결과를 `> $폴더/기록` 처럼 변수가 든 자리에 남기는 푸시, `git checkout -- <파일>`, `git checkout <커밋> -- <파일>`, `git reset --hard`, `git add -f`, 강제 푸시, `psql` 로 DB 고치기가 그렇다. 방금 고친 파일을 되돌릴 때는 `git restore <파일>` 을 쓴다. 폴더 · 커밋 · 가지 이름은 글자 그대로 적는다.
- 한글로 내보내는 글은 전부 한글을 가장 잘 쓰는 한국 원어민(한글 마스터)의 말로 쓴다. 한국 사람이 평소에 하는 말인지 소리 내어 읽어 보고, 번역 투 · 토막 난 말 · 만든 사람만 아는 낱말이 있으면 다시 쓴다.
- 창이 요약돼도 멈추지 말고 이 글과 제 메모(`/tmp/<작업 이름>-memo.md`)를 다시 읽으며 끝까지 한다.

- 나눈 함수마다 `tools/qa/moves/drawing/R19-m0.by_hand.json` 에 넣을 줄(`옛 파일:옛 이름` · why · test)을 보고에 적는다. 본보기는 그 파일에 이미 있는 줄과 `tests/areas/drawing_pen/test_same_save.py` 다.
- 시험이 바꿔 끼우는 옛 자리와 새 자리는 `docs/plans/areas/drawing-test-paths.tsv` 에 있다. 이름을 옮기면 보고에 적는다.
- 큰 파일을 통째로 읽지 않는다. `grep -n` 으로 자리를 찾아 그 함수만 읽는다. 시험이 2분을 넘으면 서로 독립인 묶음으로 나눠 함께 돌린다.

### 돌려줄 것(짧게)
바뀐 파일 목록 · 돌린 확인과 결과 원문 · 끝 기준 가운데 못 한 것과 까닭 · 총괄이 표나 허용 목록에 넣을 줄 · 옛 결함 · 보안 약점.

### 넘어진 자리(새로 더한 것)
- 다른 파일이 부르는 이름에는 밑줄을 붙이지 않는다. 새로 나누는 함수는 처음부터 밑줄 없이 짓는다. 도구가 옮겨 온 밑줄 이름은 총괄이 나중에 한꺼번에 바꾸니 그대로 둔다.
- 옛 작업 번호(REV-00 · T11 · P1-2 꼴), 영어 설명, '정본 · 등재 · 물질화 · SSOT' 같은 말은 손대는 파일의 설명글에서 지우거나 쉬운 말로 바꾼다. 기록에 찍히는 글과 화면 글은 옛것과 글자까지 같게 둔다. 시험 속 사람 이름은 홍길동 · 김철수 · 이영희만 쓴다.
- 화면 코드: `addEventListener` 에 `signal` 을 넘기지 않고 `removeEventListener` 로 뗀다. 서버가 준 까닭은 `frontend/shell/api.ts` 의 `reasonText` 로 감싼다. 시험은 진짜 시계에 기대지 않고 `tests/frontend/support/turn.ts` 의 `nextTurn()` 이나 가짜 시계를 쓴다. 셸이 갈아 끼우는 화면의 CSS 는 본문 템플릿에서만 싣고 규칙마다 뿌리 클래스를 붙인다.
- 새 시험은 `static/dist` 가 없어도 통과해야 한다. 시험을 돕는 파일도 500줄을 넘기지 않는다.
- 출력을 `| tail` 로 줄이면 종료 코드가 `tail` 의 것이 된다. 파일로 받고 종료 코드를 먼저 본다.
- 이미 기준에 맞는 함수는 손대지 않는다. 요약된 뒤에는 이 글 · 제 메모 · 고치던 파일 하나만 다시 읽는다.
- **묶음이 다시 도는 것.** `entries.json` 의 `screens` 묶음은 셸이 화면을 갈아 끼울 때마다 처음부터 다시 돌고 모듈 맨 위 값(저장 줄 세우기 · 받아 둔 설정 · 타이머 · 되돌리기 시간)이 새로 생긴다. `shared` 묶음은 문서마다 한 번만 돈다. 옛 스크립트가 `window.__…_BOUND` 나 `data-foms-run-once` 로 문서에 한 번만 묶었으면 그 값은 첫 실행 것이 계속 살아 있다. 그런 스크립트는 `shared` 로 만들거나, 값이 이어져야 하는 것을 `hub` 에 둔다. "저장이 끝나기 전에 다른 화면으로 갔다가 돌아와 같은 칸을 고치기", "되돌리기 띠가 떠 있을 때 화면 옮기기"를 옛것과 견준다. 다시 도는 것을 시험할 때는 `vi.resetModules()` 뒤에 시작 파일을 다시 불러온다. 시작 함수만 다시 부르면 진짜와 다르다.
- **문서 `body` 에 붙는 창 · 서랍 · 메모**는 화면을 갈아 끼워도 남는다. 옛 화면에서 남았으면 새 화면에서도 남고 단추가 눌려야 한다. 듣기는 창 자신에 묶거나 창이 닫힐 때 뗀다. 적던 글이 든 창을 떠날 때 지우지 않는다.
