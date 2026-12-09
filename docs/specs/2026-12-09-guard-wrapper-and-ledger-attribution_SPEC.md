판정: 승인 — 2026-12-09 사장님 "①②③ 한꺼번에" · 못 읽은 명령 속 push = 한 번 묻기 · 고친 커밋 = 아무 것도 아님 · 운영 접속·되돌리기·폴더 만들기 같이 막기

# 푸시 안전장치 — 앞말 붙은 명령이 새는 구멍, 고쳐 쓴 커밋 · 실패한 커밋의 주인을 잘못 적는 문제 (2026-12-09)

- 범위: 하네스(코어). 순서는 설계 → 승인 → 구현. 사장님 결정(2026-12-09 "①②③ 한꺼번에")대로 셋을 한 번에 고친다.
- 앞선 같은 계열 설계: `docs/specs/2026-12-08-push-guard-rebase-ledger_SPEC.md`(F1~F4, 커밋 02c1e1b72). 이번 셋은 그 수정 뒤에 총괄이 넘긴 결함이다.
- 아래 재현은 전부 2026-12-09, 저장소 밖 임시 git 저장소에서 지금 코드(02c1e1b72)로 돌린 것이다. 진짜 push 는 한 번도 하지 않았고, 임시 저장소와 스크립트는 지웠다.
- 이 글에서 쓰는 말
  - 안전장치: Bash 도구로 명령을 치기 직전에 그 명령을 읽고 통과 · 묻기 · 막기를 정하는 훅(`.claude/hooks/guard_shell.py` → `tools/harness/guard_policy.py`).
  - 원장: 어느 세션이 어느 커밋을 만들었는지 적어 두는 파일(`docs/harness/runtime/session_commit_ledger.json`). `shas` 칸은 만든 커밋, `imported` 칸은 들여온 커밋이다.
  - 조각: 안전장치가 명령 한 줄을 `;` · `&&` · `||` · `|` · 줄바꿈에서 잘라 하나씩 읽는 토막.
  - 앞말: 진짜 명령 앞에 붙어 그 명령을 그대로 돌려 주는 말. `time` · `command` · `exec` 같은 것과 `if … then` · `for … do` 같은 셸 문법 낱말을 함께 이른다.
  - 그물: 앞말을 다 벗기고도 못 읽은 조각에 `git push` 가 따옴표 없이 들어 있으면 통과시키지 않는 마지막 장치(이번에 새로 만든다).
  - 돌린 세션: 그 명령을 실제로 친 세션.
  - 이어 적기: amend · rebase 로 커밋 번호(SHA)가 바뀌면 새 번호를 원장에 더 적는 일.

## 1. 일어난 일

### 1.1 ① 앞말이 붙으면 push 도 작업 폴더 만들기도 그냥 통과한다 [심각]

같은 명령 세 개(`git push origin HEAD:production` · `git push origin HEAD:deploy` · `git worktree add --detach /c/tmp/x HEAD`)를 여러 꼴로 싸서 안전장치에 넣었다. 임시 저장소에는 원장에 없는 커밋이 하나 있다(그래서 바른 답은 묻기 · 묻기 · 막기다).

| 꼴 | 운영 push | deploy push | 작업 폴더 만들기 |
| --- | --- | --- | --- |
| 이미 아는 11꼴 | 묻기 | 묻기 | 막기 |
| 새는 22꼴 | **통과** | **통과** | **통과** |

- 이미 아는 11꼴: 맨몸, 따옴표로 싼 `"git"`, `git -c …`, `env …`, `GIT_DIR=… …`, `true; …`, `false || …`, 줄바꿈 뒤, `bash -c "…"`, `( … )`, `timeout 60 …`. 전부 지금도 제대로 걸린다.
- 새는 22꼴(66번 모두 통과):
  - 앞에 붙는 명령: `time …`, `command …`, `exec …`, `nice -n 10 …`, `builtin command …`, `winpty …`, `stdbuf -oL …`, `cmd //c …`
  - 다시 읽혀 도는 것: `eval …`, `eval "…"`
  - 셸 문법: `! …`, `{ …; }`, `if true; then …; fi`, `if …; then echo ok; fi`, `for i in 1; do …; done`, `while true; do …; break; done`, `f() { …; }; f`
  - 뒤로 돌리기: `sleep 0 & …`, `echo hi & …`
  - 명령 안의 명령: `out=$(… 2>&1); echo "$out"`, `echo "$(… 2>&1 | tail -3)"`
  - 앞에 온 방향 바꾸기: `2>/dev/null …`
- 통과한다는 것은 push 에서는 "남의 커밋이 섞였는지" 확인과 "운영 push 는 사장님 허락"을 둘 다 건너뛴다는 뜻이고, 작업 폴더 만들기에서는 12-08 에 정한 "직접 만들기 막기"(F4)를 건너뛴다는 뜻이다.

**실제로 얼마나 샜는가.** 최근 14일 대화 기록에 남은 Bash 명령(서로 다른 것 55,620개)을 지금 규칙과 고친 규칙(시제품)으로 한 번씩 판정해 달라지는 것만 셌다. 읽기만 했다.

| 무엇 | 건수 | 어떤 꼴 |
| --- | --- | --- |
| 진짜 `git push` 가 안전장치를 건너뜀 | 105 | 대부분(92건)이 `…; then git push origin deploy`. 나머지는 `else` 뒤 · `do` 뒤 · PowerShell 문법 `if (...) { git push … }` |
| 운영 서버 접속(`railway ssh … -e production`)이 묻지 않고 나감 | 5 | `for … do` 안. 한 건은 운영 WORKER 에서 무언가를 실제로 적용하는 명령이었다 |
| `git checkout --ours -- "$f"` 가 묻지 않고 나감 | 4 | `for … do` 안 |
| 반복문으로 작업 폴더 직접 만들기 | 14 | `for n in …; do git worktree add -b work/$n c:/tmp/foms-w-$n origin/deploy …` |

- 위 105건은 "안전장치가 push 인 줄도 몰랐다"는 뜻이다. 그 가운데 남의 커밋이 실제로 섞여 올라간 것이 몇 건인지는 그때 원장 상태를 알 수 없어 세지 못했다.
- 시제품이 새로 **막은** 명령은 0건, 지우기(`rm`) 판정이 달라진 것도 0건, 시제품 오류 0건. 55,620개를 새 규칙으로 읽는 데 모두 40.5초(명령 하나에 1밀리초 안쪽)였다.
- 작업 폴더 14건은 이 측정에서는 판정이 그대로 통과로 나왔다(저장소가 어디인지 모르는 채 돌렸기 때문). 실제 훅은 저장소를 알고 있으니, 고치면 이 꼴은 막힌다(시제품 꼴 시험에서 확인).

### 1.2 ② 남이 고쳐 쓴 커밋이 원래 주인 것으로 적힌다 [보통]

세션 A 가 만든 커밋을 세션 B 가 고쳐 쓰는 장면을 임시 저장소에 진짜 post-rewrite 훅을 깔고 돌렸다.

| 장면 | 원장에 적힌 주인 | A 가 올릴 때 판정 | 내용이 같은가 |
| --- | --- | --- | --- |
| 가. B 가 A 의 커밋에 자기 파일을 넣어 amend | 새 번호가 A 의 `shas` 에. 그 뒤 커밋 기록 훅이 B 의 `shas` 에도 또 적음(둘 다의 것) | **통과**(B 의 파일이 묻지 않고 같이 올라감) | 다르다 |
| 나. B 가 rebase 하다 충돌을 다른 내용으로 풀었다 | 새 번호가 A 의 `shas` 에 | **통과** | 다르다 |
| 다. (대조) B 가 깨끗하게 rebase, 윗줄에서 두 줄 떨어진 곳이 바뀌어 있었다 | A 의 `shas` 에 | 통과(옳다) | 줄 주변 없이 견주면 같다. 주변 세 줄을 넣어 견주면 **다르게** 나온다 |

- 훅 안에서 본 것: 가 는 `amend` 와 `sess-B`, 나 는 `rebase` 와 `sess-B`. 곧 **훅은 무슨 명령이었는지도, 누가 돌렸는지도 알 수 있다.** 지금은 둘 다 읽지 않을 뿐이다.

### 1.3 ③ 실패한 커밋 명령이 남의 커밋을 내 것으로 적는다 [보통]

같은 폴더에서 다른 세션이 방금(5분 안) 커밋했고, 내 `git commit` 은 실패한 장면이다.

| 내 명령 | git 결과 | 원장 |
| --- | --- | --- |
| `git commit -m mine`(add 안 함) | 종료 코드 1, HEAD 그대로, 마지막 줄 `no changes added to commit (use "git add" and/or "git commit -a")` | **남의 커밋이 내 `shas` 에 적힘** |
| 같은 것에 `-q` | 같다(git 은 `-q` 여도 이 글을 찍는다) | 적힘 |
| `git commit -q -F msg.txt -- f2.txt; rm msg.txt`(우리가 늘 쓰는 꼴) | 같다 | 적힘 |
| 추적 안 되는 파일만 있을 때 | `nothing added to commit but untracked files present` | 적힘 |
| (대조) 없는 경로를 줌 | `error: pathspec …` | 안 적힘(옳다) |

## 2. 원인

### 2.1 ① — 조각을 자르는 곳과 앞말을 벗기는 곳이 아는 꼴이 너무 적다

`tools/harness/guard_policy.py` 기준이다.

- `_split_segments`(152~214줄)는 `;` · 줄바꿈 · `&&` · `||` · `|` 에서만 자른다. `&` 하나, `{` · `}` 는 경계가 아니다.
- `_reduce_wrappers`(908~941줄)가 벗기는 앞말은 `KEY=값` · `env` · `timeout` · `nohup` · `xargs` · `uv run` 같은 실행 도구뿐이다(`_SIMPLE_WRAPPERS` 는 81줄에 두 낱말). `time` · `command` · `exec` · `nice` · `builtin` · `eval` · `!` · `if` · `then` · `do` 는 없다.
- `_strip_shell_grouping`(844~860줄)은 조각의 맨 앞 · 맨 뒤 괄호만 벗긴다. 조각 가운데나 큰따옴표 안에 든 `$( … )` · 백틱은 보지 않는다.
- `_classify_segment`(983~1037줄)는 맨 앞 낱말이 `echo` · `grep` 같은 "글자만 다루는 명령"이면 996줄에서 조각을 통째로 통과시킨다. 그래서 `echo "$(git push …)"` 가 통과한다. git 갈래는 맨 앞 낱말이 `git` 일 때만 탄다(999줄).
- `out=$(git` 은 `KEY=값` 꼴로 읽혀(`_ENV_ASSIGN_RE`) 앞말로 버려지고, 남은 `push …` 는 git 명령이 아니게 된다.
- 결국 이 꼴들에서는 맨 앞 낱말이 `time` · `if` · `{` 같은 "모르는 명령"이 되고, 모르는 명령은 기본이 통과다.

### 2.2 ② — 훅이 "무슨 명령을 누가 돌렸는지" 읽지 않는다

`tools/harness/record_rewrite_ledger.py` 기준이다.

- `main`(133~141줄)은 `sys.argv` 를 보지 않는다. git 은 이 훅에 첫 인자로 `amend` 나 `rebase` 를 넘기고, 깔려 있는 훅 글(`tools/harness/session_worktree.py` 120~160줄)도 `"$@"` 로 그대로 넘기고 있다. 받는 쪽에서 버릴 뿐이다.
- `_carry_in_ledger`(74~92줄)는 "옛 번호의 주인이 누구냐"만 보고 새 번호를 같은 주인 같은 칸에 적는다. 돌린 세션이 누구인지, 내용이 바뀌었는지는 묻지 않는다.
- 돌린 세션은 알 수 있다. Bash 도구가 여는 셸에는 환경 변수 `CLAUDE_CODE_SESSION_ID` 가 있고(Claude Code 2.1.339 에서 확인), git 이 부르는 훅도 이 값을 물려받는다. 재현에서 훅이 `sess-B` 를 읽었다.
- 장면 가 에서 B 의 원장에도 적히는 것은 `record_git_commit_ledger.py` 의 `just_committed`(55~72줄)가 reflog 맨 윗줄이 `commit` 으로 시작하면(`commit (amend)` 포함) 내 커밋으로 치기 때문이다.

### 2.3 ③ — "방금 누가 커밋했다"를 "내가 커밋했다"로 읽는다

`tools/harness/record_git_commit_ledger.py` 기준이다.

- `record_head_commit`(111~169줄)의 판정은 "명령에 `commit` 이 있고, (출력이 성공 꼴이거나) (출력이 실패 꼴이 아니고 **5분 안에 HEAD 에 커밋이 생겼으면**)"이다.
- `_failed_output`(50~52줄)이 아는 실패 글은 `nothing to commit` · `clean working tree` · `error:` · `fatal:` 넷뿐이다. `no changes added to commit` 과 `nothing added to commit` 은 없다.
- `just_committed`(55~72줄)는 HEAD reflog 맨 윗줄이 5분 안의 커밋인지만 본다. 누가 만든 줄인지는 모른다. 그래서 실패한 내 명령 + 남의 5분 안 커밋 = 내 커밋이 된다.
- 훅(`.claude/hooks/record_commit_ledger.py`)은 도구 결과에서 `stdout` · `stderr` 같은 글 칸만 읽는다. 종료 코드는 읽지 않는다.

### 2.4 같이 찾은 것

- `find_push_segments`(`guard_policy.py` 1160~1183줄)는 맨 앞 낱말이 `git` 인 조각만 센다. `time` · `env` · `timeout` · `( )` · `KEY=` 로 싼 push 는 0개로 세어, push 뒤 "CI 초록까지 보라"는 안내가 안 뜬다. 코드를 읽어 안 것이고 따로 재현하지는 않았다. 같은 뿌리라 F1 에서 같이 고친다.
- 12-08 의 내용 견주기(`push_scope_content_match.py`)는 주변 세 줄을 넣어 견준다. 1.2 의 다 처럼 바로 옆 줄이 바뀐 깨끗한 rebase 에서는 "다르다"로 나와 한 번 더 물을 수 있다. 안전한 쪽으로 틀리는 것이라 이번에는 건드리지 않는다(8절).

## 3. 고칠 것

### F1 — 앞말 · 셸 문법 · 명령 안의 명령을 읽고, 그래도 못 읽으면 묻는다 (①)

두 겹으로 막는다. 먼저 읽을 수 있게 만들고(가~다), 그래도 못 읽은 것은 그물로 받는다(라).

- 가. 조각 더 잘게 자르기
  - `&` 하나를 경계로 본다. `&&` · `>&` · `&>` · `2>&1` · `|&` 는 지금처럼 둔다.
  - 따로 떨어진 `{` · `}` · `};` 를 경계로 본다. 함수 꼴 `f() { …; }` 도 이것으로 풀린다.
- 나. 명령 안의 명령 꺼내 읽기
  - `$( … )` · 백틱 · `<( … )` · `>( … )` 는 조각 어디에 있든, 큰따옴표 안에 있든 꺼내서 따로 판정한다. 맨 앞 낱말이 `echo` 여도 이 일을 먼저 한다.
  - 꺼내지 않는 것: 홑따옴표 안, 역슬래시로 막은 `\$(`, 셈 꼴 `$(( … ))`. 셸이 실제로 돌리지 않는 것들이다.
- 다. 앞말 벗기기
  - 셸 문법 낱말: `if` · `then` · `else` · `elif` · `do` · `while` · `until` · `!`
  - 앞에 붙는 명령: `time` · `command` · `exec` · `nice` · `builtin` · `winpty` · `stdbuf`(자기 옵션과 숫자 인자까지 건너뛴다). `command -v` · `command -V` 는 찾아보기일 뿐이라 벗기지 않는다.
  - 조각 맨 앞의 방향 바꾸기(`2>/dev/null` 같은 것)는 건너뛴다.
  - `eval` 은 뒤 인자를 이어 붙여 따옴표를 벗기고 다시 판정한다. `cmd /c` 는 `bash -c` 와 같은 식구로 다룬다.
  - 이렇게 벗기면 `cd 폴더 && if …; then git push …` 처럼 폴더를 옮긴 뒤의 판정도 지금 규칙 그대로 탄다.
- 라. 그물
  - 가~다를 다 하고도 맨 앞 낱말이 `git` 이 아니고 "글자만 다루는 명령"도 아닌 조각에서, 따옴표 없이 따로 선 `git` 낱말이 뒤쪽에 있고 그 하위 명령이 `push` 나 `worktree add` 이면 그 낱말부터 git 명령으로 다시 읽는다.
  - push 는 아무리 좋아도 **묻기**다(내 커밋뿐이어도 묻는다 — 무엇이 앞에 붙었는지 모르기 때문). `--dry-run` 은 통과, 보호 가지에 강제 push 는 지금처럼 막기.
  - `worktree add` 는 지금 예외(승격용 가지 · `.claude/worktrees/` 등)가 아니면 막기.
  - 따옴표 안은 그물이 열지 않는다. 따옴표 안을 여는 것은 아는 실행기(`bash -c` 식구 · `eval` · `cmd /c`)뿐이다.
- 마. `find_push_segments` 도 같은 벗기기를 거쳐 세게 한다(2.4).
- 바. 둘 곳: 새 모듈 `tools/harness/shell_shape.py`(이름은 제안). 조각 자르기 · 묶음 벗기기 · 앞말 벗기기(`_split_segments` · `_strip_shell_grouping` · `_skip_env_opts` · `_skip_timeout_opts` · `_reduce_wrappers` · `_shell_c_payload`)를 이리 옮기고 새 규칙을 여기에 짠다. `guard_policy.py`(1183줄, 크기 래칫 예외 목록)는 **줄어야** 한다. `guard_policy` 가 새 모듈을 부르는 한 방향만 두고(거꾸로 부르지 않게 `_tokenize` · `_strip_quotes` · `_command_name` · `_ENV_ASSIGN_RE` 같은 밑바닥 도우미도 새 모듈로), 시험이 옛 이름을 붙잡고 있으면 `guard_policy` 에서 다시 내보낸다.

같이 따라오는 것(숨기지 않고 적는다): 벗기기는 git 만이 아니라 모든 판정에 먹는다. 그래서 반복문 · 조건문 안의 `railway … production` · `git checkout --ours` · `git reset --hard` · `rm -rf` 에도 **지금 있는 규칙이 그대로** 걸리게 된다. 실측으로는 2주에 묻기 9건이 늘고(1.1 표의 5 + 4), 모두 원래 물었어야 할 것이었다.

### F2 — 고쳐 쓴 커밋은 "누가 돌렸나 · 내용이 같은가"를 보고 적는다 (②)

`record_rewrite_ledger.py` 가 첫 인자(`amend` / `rebase`)와 환경 변수 `CLAUDE_CODE_SESSION_ID`(돌린 세션)를 읽는다. 깔린 훅은 이미 인자를 넘기고 있어 다시 깔 필요가 없다.

| 무슨 명령 | 경우 | 새 번호를 |
| --- | --- | --- |
| amend | 돌린 세션 = 옛 주인 | 지금처럼 같은 주인 같은 칸에 이어 적는다 |
| amend | 돌린 세션이 남이거나, 누군지 모른다 | **아무에게도 적지 않는다.** 기록에 한 줄 남긴다 |
| rebase | 옛 것과 새 것의 내용이 같다 | 누가 돌렸든 옛 주인에게 이어 적는다 |
| rebase | 내용이 달라졌고 돌린 세션 = 옛 주인 | 이어 적는다 |
| rebase | 내용이 달라졌고 돌린 세션이 남이거나 모른다 | **아무에게도 적지 않는다.** 기록에 한 줄 남긴다 |
| rebase 로 여럿을 하나로 합침 | 지금 규칙(모두 한 주인)에 더해 돌린 세션 = 그 주인 | 이어 적는다. 아니면 적지 않는다 |

- "아무에게도 적지 않는다"의 결과: 그 커밋은 누구 것도 아니게 되어, 누가 올리든 "타 세션 커밋 포함"으로 **한 번 묻는다.** 지금 있는 "내 것 + 남의 것을 합치면 거부" 규칙과 같은 생각이다.
- 내용 견주기는 `git diff-tree --stdin -p --no-ext-diff --no-color -U0` → `git patch-id --verbatim` 으로, 주인과 돌린 세션이 다른 짝만 한꺼번에 잰다. **주변 줄 없이(`-U0`)** 재야 한다(1.2 다). git 이 실패하거나 오래 걸리면 "달라졌다"로 친다(묻는 쪽).
- 인자가 없이 불리면(옛 꼴) rebase 규칙으로 다룬다.
- 커밋 기록 훅 쪽도 맞춘다: `git commit --amend` 로 생긴 커밋은, 고치기 전 커밋이 원장에서 돌린 세션 것일 때만 같은 칸에 적는다. 남의 것이거나 주인이 없으면 적지 않는다(1.2 가 에서 B 에게도 적히던 것을 막는다).
- 기록 줄에는 새 번호 · 옛 번호 · 돌린 세션 · 옛 주인 · 폴더를 적는다(지금 `[skip]` 줄을 적는 그 기록 파일).

### F3 — 명령이 돌기 전 HEAD 를 적어 두었다가, 그 뒤에 생긴 것만 적는다 (③)

- 돌기 전: 안전장치 훅(`guard_shell.py`)이 명령에 커밋을 만드는 git 명령이 있을 때만(`recorded_git_actions` 가 비지 않을 때) 그 명령이 돌 저장소의 HEAD 를 작은 파일에 적는다. 저장소는 커밋 기록 훅과 같은 방법(`git_command_dir` → `resolve_repo_root`)으로 찾는다. 파일은 메인의 `docs/harness/runtime/` 아래에 세션 · 저장소 · 명령마다 따로 두고(서로 덮어쓰지 않게), git 이 보지 않게 `.gitignore` 에 한 줄 넣는다. 오래된 것은 그때그때 치운다. 이 일이 실패해도 안전장치 판정은 달라지지 않는다.
- 돈 뒤: 커밋 기록 훅이 그 파일을 읽고 지운다. HEAD reflog 를 위에서부터 **적어 둔 HEAD 가 나올 때까지만** 내려가며, 그 사이에 생긴 줄만 적는다(`commit` · `commit (amend)` → F2 규칙, `cherry-pick` → `imported`, 나머지는 지금처럼). HEAD 가 그대로면 아무것도 적지 않는다.
- 이것이 `just_committed` · `fresh_action_shas` 의 "5분 안" 어림을 갈음한다. 덤으로, 한 명령에서 커밋을 여러 개 만들어도 다 적힌다.
- 적어 둔 것이 없을 때(훅이 못 적었거나 옛 세션): 지금 방식으로 돌되 실패 글에 `no changes added to commit` · `nothing added to commit` 을 더한다.

## 4. 막지 않을 예외

| 경우 | 왜 | 확인 |
| --- | --- | --- |
| `echo git push origin HEAD:production`, `grep -rn "git push origin production" docs/` | 글자일 뿐 돌지 않는다 | 통과 그대로 |
| `git commit -m "fix: git push origin production 가드"`, `gh pr create --title "git push 가드" --body "git worktree add 막기"` | 따옴표 안 글 | 통과 그대로 |
| 홑따옴표로 싼 `$(git push …)`, 역슬래시로 막은 `\$(git push …` | 셸이 돌리지 않는다 | 통과 그대로 |
| `git push --dry-run …`, `time git push --dry-run …` | 올리지 않는다 | 통과 |
| `command -v git` | 찾아보기 | 통과 |
| `if true; then echo ok; fi`, `for f in a b; do echo $f; done`, `awk` 의 `{print $1}`, `python x.py > out.txt 2>&1 &`, `git log … 2>&1` 뒤에 `head` 를 이은 것, `echo "$(git log -1 --format=%h)"` | 흔한 꼴. 더 잘게 잘라도 판정은 같아야 한다 | 통과 그대로 |
| 내 커밋만 실은 deploy push 를 `time` · `if … then` · `{ }` · `out=$( )` · PowerShell 문법 `if { }` 로 쌌을 때 | 앞말을 읽어 냈으니 맨몸일 때와 같게 | **통과**(헛물음 없음) |
| 다른 세션이 깨끗하게 rebase 해 내 커밋 번호만 바뀜 | 공유 폴더에서 날마다 있는 일 | 내 것으로 이어 적힘, 묻지 않음 |
| 내가 내 커밋을 amend, 내가 내 커밋을 rebase 하며 충돌을 풂 | 내 것 | 이어 적힘 |
| git 을 부르는 파이썬 도구(`push_own_session_commits.py` 등) | 명령 글에 git 낱말이 없다 | 그대로 |

## 5. 위험과 대조 시험

| 위험 | 막는 법 | 대조 시험 |
| --- | --- | --- |
| 글자뿐인 명령을 잘못 묻는다(09-09 점검 때 겪은 일) | 그물은 따옴표 밖에 따로 선 `git` 낱말만 본다. 따옴표 안은 아는 실행기만 연다 | 4절 위 여섯 줄 전부 판정 그대로. 실측에서 그물까지 내려간 실제 명령은 2주에 **0건** |
| 내 push 에 헛물음이 는다 | 아는 앞말은 벗겨서 원래 규칙으로 판정. 그물(늘 묻기)은 모르는 앞말에만 | 4절 일곱째 줄 다섯 꼴이 통과 |
| 조각을 잘게 잘라 다른 규칙(`rm` · `railway` · `reset`)의 판정이 흔들린다 | 벗긴 뒤에는 지금 규칙을 그대로 탄다 | 기존 `tests/harness` 의 guard 시험 전부 초록. 2주 실측에서 달라진 114건이 모두 "원래 물었어야 할 것" |
| 훅이 느려진다 | 글만 읽는다(새 git 호출 없음) | 55,620개 40.5초 |
| 환경 변수가 없어진다(Claude Code 가 바뀜) | 돌린 세션을 모르면 "남"으로 친다(묻는 쪽). 내 amend 는 커밋 기록 훅이 대화 쪽 세션 id 로 따로 적는다. 모를 때마다 기록에 한 줄 | 변수 없이 돌린 amend · 충돌 rebase → 아무에게도 안 적힘, 깨끗한 rebase → 옛 주인 |
| 깨끗한 rebase 를 "내용이 달라졌다"로 잘못 본다 | `-U0` 로 잰다 | 1.2 다(두 줄 옆이 바뀐 경우)에서 이어 적힘 |
| 남이 고친 내 커밋을 못 올린다 | 못 올리는 것이 아니라 한 번 묻는다. 허락하면 올라간다 | 1.2 가 · 나 에서 A 도 B 도 묻기 |
| 내 명령이 도는 몇 초 사이에 남이 같은 폴더에서 커밋 | 남는다(5분이 몇 초로 줄 뿐). 8절 | 없음 — 한계로 적는다 |
| 같은 세션이 같은 명령을 같은 폴더에서 동시에 침(일꾼 둘) | 드물다. 적어 둔 HEAD 가 뒤의 것으로 덮여도 "그 뒤에 생긴 것만" 규칙은 지켜진다 | 없음 — 한계로 적는다 |

확인하지 못한 것

- 일꾼(서브에이전트)이 친 명령의 훅 입력에 어느 세션 id 가 실리는지 직접 보지는 못했다. 간접 증거는 둘이다 — 일꾼 셸의 환경 변수는 부모 세션 id 였고, 최근 10일 사이 고쳐진 원장의 세션 25개가 모두 맨 위 대화 기록의 이름과 같았다.
- PostToolUse 입력에 종료 코드가 실리는지, 명령이 실패해도 그 훅이 불리는지. F3 는 어느 쪽이어도 되게 짰다.
- `CLAUDE_CODE_SESSION_ID` 가 문서에 적힌 약속인지. 지금 판(2.1.339)에 있다는 것만 확인했다.
- `GIT_DIR=…` · `GIT_WORK_TREE=…` 을 앞에 붙이면 범위 판정이 다른 저장소를 보고 돌 수 있다는 의심. 코드만 읽었고 재현하지 않았다.
- 1.1 의 105건 가운데 남의 커밋이 실제로 같이 올라간 건수.

## 6. 바꿀 파일

| 파일 | 무엇을 |
| --- | --- |
| `tools/harness/shell_shape.py` (새 파일, 이름은 제안) | F1 가~라. `guard_policy.py` 에서 옮겨 온 자르기 · 벗기기 + 새 규칙. 500줄 · 함수 100줄 안 |
| `tools/harness/guard_policy.py` | 옮긴 만큼 줄이고 새 모듈을 부른다. `find_push_segments`(F1 마). **1183줄보다 늘지 않게** |
| `tools/harness/worktree_add_policy.py` | 손대지 않는다(판정은 그대로, 불리는 길만 넓어진다) |
| `tools/harness/record_rewrite_ledger.py` | F2(인자 · 돌린 세션 읽기, 표의 규칙, `-U0` 견주기, 기록 줄) |
| `tools/harness/record_git_commit_ledger.py` | F3(적어 둔 HEAD 부터 읽기, 실패 글 둘), F2 의 amend 줄 |
| `tools/harness/pre_command_head.py` (새 파일, 이름은 제안) | F3 의 적기 · 읽기 · 치우기 |
| `.claude/hooks/guard_shell.py`, `.claude/hooks/record_commit_ledger.py` | F3 를 부르는 몇 줄 |
| `tools/harness/session_commit_ledger.py` | 필요하면 작은 읽기 도우미만 |
| `.gitignore` | F3 파일 한 줄(런타임 파일은 이름마다 따로 적혀 있다, 97~117줄) |
| `tests/harness/` 새 시험 셋 | 7절 |
| `docs/harness/policy/DECISIONS.md`, `AGENTS.md` §브랜치·푸시 | 결정 한 항목, "남이 고친 커밋은 한 번 묻는다" 한 줄 |

- 훅은 메인 폴더의 파일로 돈다. deploy 에 올린 뒤 메인을 `origin/deploy` 로 맞춰야 실제로 먹는다.

## 7. 시험 목록

임시 git 저장소로 돈다. 진짜 push 는 하지 않는다.

1. F1 — 꼴 표: 1.1 의 세 명령 × 37꼴(이미 아는 것 10 + 새는 22 + `time -p` · 백틱 · 모르는 앞말 `sudo -E` · PowerShell 문법 `if { }` · `cd 폴더 &&` 뒤의 `if then`) → 운영 push 묻기 · deploy push 묻기 · 작업 폴더 만들기 막기. 고치기 전에 먼저 짜서 빨갛게 뜨는지 본다.
2. F1 — 대조: 4절 위 여섯 줄의 명령 15개가 고치기 전과 판정이 같다.
3. F1 — 내 커밋만 있는 deploy push 를 `time` · `if then` · `{ }` · `out=$( )` · PowerShell `if { }` 로 싼 것 → 통과. `sudo -E` 로 싼 것 → 묻기(그물).
4. F1 — 그물: `--dry-run` 은 통과, 보호 가지 강제 push 는 막기, 작업 폴더 만들기의 지금 예외(승격용 가지 등)는 통과.
5. F1 — 반복문 안 `railway ssh … -e production` 과 `git checkout --ours` → 묻기. `find_push_segments` 가 `time` · `env` · `( )` 로 싼 push 를 1개로 센다.
6. F1 — 래칫: `guard_policy.py` 줄 수가 1183 이하, 새 모듈 500줄 안, 함수 100줄 안(기존 래칫 시험 초록).
7. F2 — amend: 내가 내 것 → 이어 적힘. B 가 A 것 → 어느 원장에도 없음 + 기록 한 줄, A 의 push 도 B 의 push 도 묻기. 변수 없음 → 안 적힘. 커밋 기록 훅 길에서도 B 에게 안 적힘.
8. F2 — rebase: B 가 깨끗하게(두 줄 옆이 바뀐 대조 포함) → A 에게 이어 적히고 A 의 push 통과. B 가 충돌을 다르게 풂 → 안 적힘. A 가 스스로 충돌을 풂 → 이어 적힘. `imported` 는 `imported` 로. 합치기는 F2 표대로.
9. F2 — 인자 없이 불림 → rebase 규칙. git 실패 → 안 적힘.
10. F3 — 실패한 커밋 네 꼴(1.3 표 위 네 줄) → 아무것도 안 적힘. 대조: 성공한 커밋은 적힘.
11. F3 — 한 명령에서 커밋 둘 → 둘 다 적힘. cherry-pick → `imported`. 적어 둔 HEAD 보다 앞선 남의 커밋은 안 적힘.
12. F3 — 적어 둔 것이 없음 → 지금 방식 + 새 실패 글 둘. 적기가 실패해도 안전장치 판정은 같다. 파일이 `git status` 에 안 보인다. 오래된 파일은 치워진다.
13. 실측 — 고친 뒤 메인을 맞추고, 실제 일 한 건을 `…; then git push origin deploy` 꼴로 올려 `SHELL_GUARD_LOG.md` 에 그 push 가 판정된 줄이 남는지(내 것뿐이면 통과로) 본다.

## 8. 하지 않을 것

- **일부러 숨기는 것까지는 막지 않는다.** 이번 수정이 겨냥하는 것은 "늘 쓰는 꼴이 모르는 새 빠져나가는 것"이다. 아래는 그대로 남는다.
  - 모르는 실행기가 따옴표 안 글을 돌리는 것: `ssh` · `watch` · `python -c` · `node -e` · `find -exec sh -c`
  - 변수로 돌려 부르기(`G=git; $G push`), 낱말 쪼개기(`g\it`), 셸 별명 · git 별명
  - git 을 부르는 스크립트 파일(`.sh` · `.ps1` · `.py`)
  - PowerShell 도구로 친 명령(안전장치는 Bash 도구에만 걸려 있다 — 12-08 설계 8절과 같다)
- `GIT_DIR=` 을 앞에 붙였을 때 범위 판정이 보는 저장소(의심만 있다), 커밋 기록 훅이 저장소를 찾는 `git_command_dir`(468~492줄, `KEY=값` 만 건너뜀)는 이번에 넓히지 않는다. 다음 일감 후보다.
- 12-08 내용 견주기(`push_scope_content_match.py`)의 주변 줄 문제(2.4)는 두고 본다.
- 원장 파일 잠금, 옛 기록 정리, 이미 잘못 적힌 줄 바로잡기는 하지 않는다.
- 진짜 남의 커밋이 섞인 push 는 지금처럼 묻는다. 묻는 것을 통과로도 막기로도 바꾸지 않는다.
- 새 패키지(셸 문법을 통째로 읽는 도구)는 들이지 않는다.

## 9. 일 나누기

| 순서 | 무엇 | 누가 · 노력 | 파일 | 다 됐다는 기준 |
| --- | --- | --- | --- | --- |
| 1 | F1 | fixer · high | `shell_shape.py`(새), `guard_policy.py`, 새 시험 1개(꼴 표), 기존 `test_guard_policy.py` · `test_worktree_add_policy.py` 는 필요할 때만 | 7절 1~6 초록, 기존 guard 시험 초록, `guard_policy.py` 1183줄 이하 |
| 2 | F3 | fixer · high | `pre_command_head.py`(새), `guard_shell.py`, 훅 `record_commit_ledger.py`, `record_git_commit_ledger.py`, `.gitignore`, 새 시험 1개 | 7절 10~12 초록, 기존 ledger 시험 초록 |
| 3 | F2 | fixer · high | `record_rewrite_ledger.py`, `record_git_commit_ledger.py`(amend 줄), `session_commit_ledger.py`(필요하면), 새 시험 1개 | 7절 7~9 초록, 기존 `test_record_rewrite_ledger_worktrees.py` · `test_push_guard_rebase_ledger.py` 초록 |
| 4 | 글 | fixer · medium(3 에 붙여도 된다) | `DECISIONS.md`, `AGENTS.md` | 문서 시험 초록 |
| 5 | 검토 | reviewer · high | 위 전부 | "안전장치를 비켜 가는 꼴"과 "남의 커밋이 내 것으로 통과하는 길"을 하나라도 찾으면 되돌린다. 4 · 5절 대조가 빠짐없이 시험에 있는지 센다 |

- 1 과 2 는 겹치는 파일이 없어 같이 돌려도 된다(1 은 `git_command_dir` · `recorded_git_actions` 를 옮기지 않는다). 3 은 2 뒤에 한다(`record_git_commit_ledger.py` 를 같이 건드린다).
- 먼저 해 볼 작은 시험 둘: ① 7절 1번 꼴 표를 고치기 전에 짜서 66칸이 빨갛게 뜨는지 본다. ② 훅 안에서 환경 변수의 세션 id 와 훅 입력의 세션 id 를 한 번 찍어 같은지 본다(메인 창 한 번, 일꾼 한 번).
- 전체 시험은 올리기 직전 smoke 한 번뿐이다. 그 전에는 바뀐 파일에 닿는 `tests/harness` 시험만 돈다.

## 10. 사장님께 여쭐 것

1. 안전장치가 끝내 못 읽은 명령 안에 "올리기(git push)"가 들어 있으면, 그냥 보내지 않고 **한 번 여쭤 봐도** 될까요? 지난 2주 기록으로 재 보니 이렇게 물을 일은 한 번도 없었습니다. 낯선 꼴이 새로 나올 때만 묻습니다. 권하는 답: 묻기.
2. 다른 창이 제 커밋을 고쳐 써서 내용이 달라지면, 그 커밋을 "누구 것도 아닌 것"으로 두고 **올릴 때 한 번 여쭙게** 할까요? 지금은 원래 주인 것으로 적혀서 남이 넣은 내용이 묻지 않고 같이 올라갑니다. 번호만 바뀌고 내용이 같으면 지금처럼 묻지 않습니다. 권하는 답: 그렇게 한다.
3. 같은 구멍을 막으면 "만약 ~면" · "하나씩 되풀이" 꼴 안에 든 **운영 서버 접속**과 **파일 되돌리기**도 같이 여쭙게 됩니다. 지난 2주로 치면 아홉 번입니다. 같이 막을까요? 권하는 답: 같이 막기.
4. 창 하나가 작업 폴더 여러 개를 되풀이 명령으로 직접 만들던 것(2주에 14번)도 이제 막힙니다. 12-08 에 "막기"로 정하신 그대로이고, 도구(`session_worktree.py create`)로 만들면 됩니다. 이대로 둘까요? 권하는 답: 이대로(막기).
