판정: 승인 — 2026-12-08 사장님 "넷 다 만들기" · "막기"

# 푸시 안전장치 — 직접 만든 작업 폴더에서 올릴 때 헛되이 묻지 않게 (2026-12-08)

- 범위: 하네스(코어). 순서는 설계 → 승인 → 구현.
- 앞선 같은 계열 설계: `docs/specs/2026-11-02-push-guard-effective-repo_SPEC.md`. 그때 결정(`docs/harness/policy/DECISIONS.md` 2026-11-02 항목)이 "남는 위험"으로 적어 둔 줄 — "워크트리에서 rebase 하면 post-rewrite 훅이 워크트리 원장만 승계하므로, 메인 원장에는 옛 SHA 가 남는다" — 을 이번에 메운다.
- 이 글에서 쓰는 말
  - 원장: 어느 세션이 어느 커밋을 만들었는지 적어 두는 파일(`docs/harness/runtime/session_commit_ledger.json`). 작업 폴더마다 따로 있고 git 이 관리하지 않는다.
  - 메인: `C:/DEV/FOMS`. 훅은 언제나 이 폴더의 파일로 돈다.
  - 직접 만든 폴더: 도구(`session_worktree.py create`)를 거치지 않고 `git worktree add` 로 만든 작업 폴더.
  - 이어 적기: rebase 로 커밋 번호(SHA)가 바뀌면 새 번호를 같은 세션 몫으로 원장에 더 적는 일(코드에서는 "승계").

## 1. 일어난 일

세션 `dedba22a-6f72-44ce-b129-69797aec6c2d`, 2026-12-08(한국 시각). 출처는 그 세션 대화 기록과 `docs/harness/logs/SHELL_GUARD_LOG.md` 2112~2114줄이다.

| 시각 | 한 일 | 결과 |
| --- | --- | --- |
| 17:26 | 메인에서 커밋(f64048ee) 뒤 `git rebase origin/deploy` → 096af5e2 | 메인 원장에 둘 다 적힘 |
| 17:26~ | 메인에서 `pre_push_smoke` | 다른 세션의 일꾼 폴더(`.claude/worktrees/*`) 때문에 래칫 · 자산 핀 시험이 깨짐(총괄 보고 내용, 이 설계에서 다시 돌려 보지는 않았다) |
| 17:48 | `git worktree add --detach /c/tmp/foms-clean-wa HEAD` | 깨끗한 폴더가 생김. 원장 파일은 없음 |
| 17:49 | 그 폴더에서 smoke 뒤 `git push origin HEAD:deploy` | 안전장치가 "레저 없음(1커밋: 096af5e2)"으로 물음 → **69분 대기** |
| 19:10 | 그 폴더에서 `git rebase origin/deploy` → 79d86b84, 다시 smoke 뒤 push | "레저 없음(1커밋: 79d86b84)"으로 물음 → **42분 대기**. 그 사이 원격이 앞서가 push 는 실패 |
| 20:00 | `git rebase -q origin/deploy && git push origin HEAD:deploy` → cd97e41c | 또 "레저 없음(79d86b84)"으로 물음 → 4분쯤 뒤 올라감 |

- 기계가 일한 시간은 smoke 몇 번이 전부다. 1시간 55분쯤이 허락 창 앞에서 샜다.
- 지금 이 세션의 메인 원장에는 f64048ee · 096af5e2 · 6915aadf 만 있다. 실제로 올라간 79d86b84 · cd97e41c 는 없다.
- 같은 날 다른 세션(c94d1675…)도 직접 만든 폴더 `C:/tmp/foms-aslink-1208` 에서 같은 "레저 없음" 물음을 받았다(같은 로그 2106~2107줄). 한 번 난 사고가 아니다.
- `CLAUDE.md` 는 "동시 2+창 코드 편집이면 `python tools/harness/session_worktree.py create`"라고 하지만 이 세션은 쓰지 않았다. 다만 그 도구로 만들었어도 메인에서 이미 만든 커밋을 가져가면 비슷하게 물었을 것이다(3절 F1 의 넷째 줄).

## 2. 원인

커밋을 적을 때는 두 곳(커밋한 폴더 원장 + 메인 원장)에 적는데(`tools/harness/record_git_commit_ledger.py` 156~168줄), **읽을 때**와 **rebase 뒤 이어 적을 때**는 한 곳만 본다. 이 어긋남이 원인이다. 훅이 안 돈 것도, 세션 id 를 못 찾은 것도 아니다.

### 2.1 읽는 쪽 — 첫 물음(69분). rebase 와 상관없다

- `tools/harness/guard_policy.py` 의 `_push_scope_root`(449~464줄)는 명령이 실제로 도는 폴더(`/c/tmp/foms-clean-wa`)를 저장소 루트로 넘긴다(11-02 설계 F1).
- `tools/harness/deploy_push_scope.py` 의 `_classify_once` 는 186줄에서 `session_shas(project_root, sid)` 로 **그 폴더의 원장만** 읽는다. 원장 위치는 `session_commit_ledger.ledger_path`(18~20줄)가 정하는 `<그 폴더>/docs/harness/runtime/session_commit_ledger.json` 이다.
- 직접 만든 폴더에는 그 파일이 없다. 그래서 이 세션 몫이 빈 것으로 나오고 187~197줄의 "레저 없음"으로 떨어진다.
- 096af5e2 는 메인 원장에 이 세션 것으로 적혀 있었다. 메인 원장을 봤다면 통과했다.
- 이름이 `foms-s-` 로 시작하는 폴더만 따로 다룬다(94~104줄, 158~174줄). 다른 이름의 폴더는 메인과 같은 규칙으로 판정하면서 원장만 빈 곳을 본다.

### 2.2 이어 적는 쪽 — 둘째 · 셋째 물음(42분 + 4분)

- post-rewrite 훅은 돌았다. 훅 파일 `.git/hooks/post-rewrite` 는 모든 작업 폴더가 같이 쓴다(`tools/harness/session_worktree.py` 152~160줄).
- 훅이 부르는 `tools/harness/record_rewrite_ledger.py` 는 `_project_root()`(32~39줄)로 **rebase 한 폴더**의 루트를 구하고 101줄에서 그 폴더 원장을 읽는다. 원장이 없으니 옛 SHA 의 주인을 못 찾고, 105~111줄에서 `[skip] … 전부 ledger 미보유` 한 줄만 남기고 끝낸다.
- 그 한 줄도 rebase 한 폴더 안에 남는다(77~85줄). 폴더를 지우면 같이 사라져서 흔적이 없었다.
- 메인 원장은 건드리지 않는다. 그래서 79d86b84 · cd97e41c 는 어느 원장에도 안 적혔다.
- 메인에서 한 rebase(f64048ee → 096af5e2)가 이어 적힌 까닭은 루트가 메인이라 메인 원장에서 주인을 찾았기 때문이다.
- 이 훅은 세션 id 를 쓰지 않는다. "옛 SHA 가 어느 세션 것으로 적혀 있나"로 주인을 정한다(42~57줄).

### 2.3 같이 찾은 구멍 — 들여온 커밋 (코드로만 확인, 재현은 안 했다)

- `_owning_session` 은 54줄에서 원장의 `shas`(만든 커밋) 칸만 본다. cherry-pick 으로 들여와 `imported` 칸에 적힌 커밋은 rebase 하면 이어 적히지 않는다. 메인에서도 같다.

### 2.4 재현 (임시 저장소, 실제 저장소는 읽기만)

`c:/tmp/foms-guard-repro-1208` 에 임시 저장소를 만들어 실제 `record_rewrite_ledger.py` · `deploy_push_scope.py` · `guard_policy.py` 를 불러 확인했다. 끝난 뒤 지웠다.

| 한 일 | 결과 |
| --- | --- |
| 메인에서 rebase | 메인 원장에 새 SHA 가 이어 적힘 |
| 직접 만든 폴더에서, rebase 하기 전에 push 판정 | 메인에서는 통과, 그 폴더에서는 "레저 없음"으로 물음 |
| 그 폴더에서 rebase | 훅이 돎(훅 안에서 본 루트 = 그 폴더). 그 폴더 기록에 `[skip]`, 메인 원장은 그대로 |
| rebase 뒤 push 판정 | "레저 없음"으로 물음. 메인 원장을 읽었다 쳐도 새 SHA 는 없음 |

2.1 만 고치면 둘째 물음이 "타 세션 커밋 포함"으로 이름만 바뀌어 남고, 2.2 만 고치면 첫 물음이 남는다. 둘 다 고쳐야 한다.

## 3. 고칠 것

F1 · F2 가 원인을 메우는 수정이고, 이 둘만으로 12-08 의 물음 세 번은 모두 없어진다. F3((나))은 그래도 새는 경우를 받는 안전망, F4((가))는 직접 만들기를 도구로 돌리는 안내다.

### F1. 읽는 쪽 — 이 세션 몫은 명령이 도는 폴더 원장과 메인 원장을 같이 본다

- `classify_deploy_scope` 에 "더 볼 원장 루트"를 받는 인자를 더하고, `guard_policy` 가 훅 루트(`_ctx_project_root`)를 넘긴다. 커밋 훅이 `main_root` 로 적는 바로 그 곳이라, 적는 곳과 읽는 곳이 맞는다.
- 이 세션 몫 = 두 원장에서 **같은 세션 id** 로 적힌 `shas` + `imported`.
- 세션 id 로만 읽는다. 메인 원장에 적힌 다른 세션의 커밋은 여전히 남의 것이고 지금처럼 묻는다.
- `foms-s-*` 폴더: 지금 규칙(그 폴더 원장의 모든 세션 `shas`)을 먼저 보고, 거기 없는 커밋만 위 "이 세션 몫"으로 한 번 더 본다. 지금은 그 폴더에서 커밋을 하나라도 만들면, 이 세션이 cherry-pick 으로 가져온 자기 커밋이 "ledger 밖 커밋"으로 걸린다. 메인에서는 이미 들여온 커밋을 이 세션 몫으로 친다.
- 어느 원장에도 이 세션 기록이 없으면 지금처럼 "레저 없음"으로 묻는다.

### F2. 이어 적는 쪽 — 옛 SHA 가 적힌 원장마다 새 SHA 를 이어 적는다

- 볼 원장: 이 저장소에 딸린 모든 작업 폴더(`git worktree list --porcelain`)의 원장. 파일이 없는 폴더는 건너뛰고 새로 만들지 않는다.
  - 메인만 더 보지 않고 전부 보는 까닭: Claude 창을 메인이 아닌 폴더에서 연 세션은 "메인 몫" 기록이 그 폴더에 쌓인다.
- 원장마다 지금 규칙을 그대로 쓴다. 한 새 SHA 로 합쳐진 옛 SHA 들이 그 원장에서 전부 한 세션 것일 때만 그 세션에 이어 적는다. 남의 것이 섞인 squash 는 지금처럼 거부한다.
- `imported` 칸도 주인으로 본다. 옛 SHA 가 전부 `shas` 면 `shas` 에, 하나라도 `imported` 면 `imported` 에 적는다(남의 내용이 섞인 커밋이 "만든 커밋"으로 올라서지 않게).
- 어느 원장에서도 주인을 못 찾으면 `[skip]` 을 **메인** 기록 파일에 rebase 한 폴더 경로 · 시각과 함께 남긴다. 폴더를 지워도 흔적이 남는다.
- 훅 파일 자체는 그대로다(부르는 스크립트 경로가 같다). 다시 깔 필요가 없다.

### F3. (나) 그래도 빠진 커밋은 내용으로 한 번 더 본다 — 안전망

F2 는 "적는 순간"에 기대는 장치라 훅 파일이 없거나 python 이 죽으면 또 샌다. 적는 쪽 구멍은 11-02 · 11-03 · 12-02 · 12-08 네 번째다. 그래서 읽는 순간에 한 번 더 받는다.

- 언제: F1 을 거치고도 이 세션 몫이 아닌 커밋이 남았을 때만. 그냥 통과할 푸시에는 시간이 더 들지 않는다.
- 남은 커밋마다 이 세션 원장 커밋(두 원장의 `shas` · `imported`) 가운데 "짝"을 찾는다. 아래를 **전부** 채워야 짝이다.
  1. 부모가 하나다(병합 커밋은 안 된다).
  2. 글쓴 시각(`%at`)과 글쓴이 메일이 같다. rebase · cherry-pick 은 이 둘을 바꾸지 않는다.
  3. `git patch-id --verbatim` 값이 같고 비어 있지 않다.
  4. 짝이 될 원장 커밋이 아직 원격 deploy 에 없다(`git merge-base --is-ancestor <원장 커밋> origin/deploy` 가 거짓).
  5. 원장 커밋 하나는 커밋 하나만 보증한다.
  6. (검토 뒤 추가) 짝 후보와 내용이 같은 커밋(글쓴 시각 · 메일 · patch-id 같음)이 이미 `origin/deploy` 에 있으면 그 후보는 뺀다. 올린 뒤 남이 되돌렸다가 다시 넣은 사본을 옛 SHA 가 보증하던 구멍을 막는다. 짝을 찾은 새 SHA 는 원래 칸과 상관없이 `imported` 칸에 적어 승격 판정을 바꾸지 않는다.
- 짝을 찾으면 이 세션 몫으로 치고, 새 SHA 를 짝이 적혀 있던 원장 · 칸에 이어 적고, 메인 기록 파일에 "내용이 같아 인정: 새 SHA ← 옛 SHA, 폴더" 한 줄을 남긴다. 이 줄이 생겼다는 것은 F2 가 어디선가 안 돌았다는 뜻이라, 다음 구멍을 찾는 단서가 된다.
- 한도: 남은 커밋 20개까지, 원장 커밋은 최근 200개까지, 통틀어 10초. 넘거나 git 이 실패하면 지금처럼 묻는다(닫힌 쪽으로 실패).
- 쓰는 곳은 푸시 안전장치 하나뿐이다. `session_worktree.py sync` 와 승격 도구의 판정은 바꾸지 않는다.
- 7월 설계(`docs/plans/2026-07-27-session-worktree-isolation-phase1.md` v2.2)가 버린 "patch-id 회계"와는 다르다. 그때는 `sync` 안에서 커밋 **개수**를 맞추는 방식이라 자기 커밋이 줄면 남의 커밋이 그 자리를 차지할 수 있었다. 여기서는 커밋 하나하나를 내용 + 글쓴 시각으로 짝지으므로 빈자리를 남의 커밋이 채울 수 없다.

### F4. (가) 직접 `git worktree add` 는 막고 도구로 안내한다

- `guard_policy._classify_git`(556~577줄)에 `worktree` 갈래를 더하고, 판정은 새 모듈에 둔다(`guard_policy.py` 는 이미 큰 파일 목록에 있다).
- FOMS 저장소 안에서 `git worktree add …` 를 치면 **막는다(deny)**. 묻지(ask) 않는다. 물으면 사람이 올 때까지 서 있고, 막으면 안내를 읽고 바로 다른 길로 간다.
- 안내 글: "작업 폴더는 직접 만들지 않습니다. `python tools/harness/session_worktree.py create --name <이름>` 으로 만드세요(정리와 개발 서버 보호가 같이 붙습니다). 운영 승격용 폴더는 `promote_own_to_production.py` 가 알아서 만듭니다."
- 막는 까닭(F1~F3 뒤에도 남는 것)
  - 개발 서버 · alembic 의 DB 보호는 폴더 이름이 `foms-s-` 로 시작할 때만 걸린다(`run.py` 152~161줄, `session_worktree.py` 207~210줄 주석).
  - `session_worktree.py cleanup` · `list` 가 그런 폴더를 못 본다. 지금도 `c:/tmp/foms-promo-*` · `foms-w-*` 같은 폴더가 정리되지 않고 남아 있다.
- 깨끗한 폴더에서 smoke 를 돌리고 싶을 때(12-08 의 경우)의 길: `session_worktree.py create` → 그 폴더에서 자기 커밋을 `git cherry-pick` → smoke → `git push origin HEAD:deploy`. F1 이 들어가면 이 길에서 묻지 않는다.

## 4. 막지 않을 예외

| 경우 | 왜 안 막히나 | 확인 |
| --- | --- | --- |
| `session_worktree.py create` | 도구가 python 안에서 git 을 부른다(246줄). 안전장치는 Bash 명령 글자만 본다 | 코드 확인 |
| `promote_own_to_production.py` | 같은 까닭(306줄 근처, `-B promote/own-*`) | 코드 확인 |
| `push_own_session_commits.py` | 같은 까닭(94줄 근처) | 코드 확인 |
| 일꾼 isolation 폴더(`.claude/worktrees/agent-*`) | Claude Code 가 스스로 만든다. Bash 를 거치지 않는 것으로 안다 | **확인 못 함** — 구현 때 isolation 일꾼을 하나 띄워 `SHELL_GUARD_LOG.md` 에 줄이 안 생기는지 본다 |
| 손으로 하는 승격 폴더 | 새 가지 이름이 `promote/` 로 시작하면(`-b` · `-B promote/…`) 통과시킨다. deploy 에 올리는 폴더가 아니다 | 새 규칙 |
| FOMS 가 아닌 저장소 | 명령이 도는 저장소의 origin 이 FOMS 와 다르거나 알 수 없으면 통과시킨다. F4 는 안내이지 안전장치가 아니라서 열린 쪽으로 실패한다 | 새 규칙 |
| `git worktree list · remove · prune · unlock` | `add` 만 본다 | 새 규칙 |

- 같이 고칠 글: `promote_own_to_production.py` 257줄의 안내("… `git worktree add c:/tmp/foms-promote origin/deploy`")를 `session_worktree.py create` 로 바꾼다. 그대로 두면 도구가 막힐 명령을 권한다.

## 5. 위험과 대조 시험

| 위험 | 막는 법 | 대조 시험(통과하면 안 되는 쪽) |
| --- | --- | --- |
| F1: 메인 원장을 읽다가 남의 커밋을 내 것으로 침 | 세션 id 가 같은 줄만 읽는다 | 메인 원장에 **다른 세션 id** 로 적힌 커밋을 직접 만든 폴더에서 올림 → 묻는다 |
| F2: 원장을 여럿 보다가 남의 rebase 를 내 것으로 이어 적음 | 원장마다 "옛 SHA 가 전부 한 세션 것"일 때만 | 내 커밋 + 남의 커밋 squash → 어느 원장에도 안 적힘. 원장에 없는 커밋 rebase → 안 적히고 `[skip]` 이 메인 기록에 남음 |
| F3: 남이 같은 줄을 따로 고친 커밋(내용만 같음) | 글쓴 시각까지 같아야 짝 | 같은 내용 · 다른 시각 커밋 → 묻는다(임시 저장소에서 patch-id 는 같고 시각은 다름을 확인) |
| F3: 공백만 다른 커밋(파이썬 들여쓰기는 뜻이 바뀐다) | `--verbatim` 을 쓴다. `--stable` 은 공백을 무시한다 | 공백만 다른 커밋 → 묻는다(임시 저장소에서 `--stable` 은 같음, `--verbatim` 은 다름을 확인) |
| F3: 충돌을 풀다 내용이 달라진 커밋 · 남의 것이 섞인 squash | patch-id 가 달라 짝이 안 된다 | 내용이 달라진 커밋 → 묻는다 |
| F3: 빈 커밋 · 병합 커밋 | 빈 값은 짝이 아니다, 부모 둘 이상은 안 본다 | 빈 커밋 → 묻는다(빈 값 확인). 병합 커밋 → 묻는다(**임시 저장소에서 병합 커밋 값은 확인 못 함**) |
| F3: 내 커밋이 이미 올라갔는데, 남이 그것을 되돌린 뒤 다시 넣은 사본 | 짝이 될 원장 커밋이 원격 deploy 에 이미 있으면 보증 못 한다 | 그런 사본 → 묻는다 |
| F3: 한 원장 커밋으로 여러 커밋을 통과시킴 | 하나가 하나만 보증 | 같은 내용 커밋 둘 → 둘째는 묻는다 |
| F3: 남이 **내 커밋을 그대로 옮겨 놓은** 사본(내용 · 시각 같음) | 막지 않는다 — **남는 위험**. 올라가는 내용은 이 세션이 만든 그대로다 | 시험으로 "통과한다"를 못 박아 둔다(뜻하지 않게 바뀌면 알게) |
| F3: 훅이 git 을 더 불러 느려짐 | 물을 뻔한 푸시에서만 돌고 10초 한도 | 그냥 통과하는 푸시에서 patch-id 를 부르지 않는다 |
| F3: 옛 git 이 `--verbatim` 을 모름 | 실패하면 묻는다 | git 실패 흉내 → 묻는다(로컬 git 2.49 에서는 됨) |
| F4: 막았더니 승격 · 임시 저장소 일이 멈춤 | 4절 예외 | 4절 줄마다 "통과" 시험 |
| F4: python 안에서 git 을 불러 비켜 감 | 못 막는다. F4 는 안내이고, 안전은 F1~F3 이 맡는다 | 없음(알고 두는 한계) |
| 원장 파일을 여러 세션이 동시에 고쳐 한 줄이 덮임 | 지금도 있는 위험이고 이번에 넓히지 않는다(쓰기는 임시 파일 뒤 바꿔치기) | 없음 |

## 6. 바꿀 파일

| 파일 | 무엇을 |
| --- | --- |
| `tools/harness/deploy_push_scope.py` | F1(더 볼 원장 루트, `foms-s-*` 둘째 확인), F3 부르기 |
| `tools/harness/guard_policy.py` | F1(훅 루트 넘기기), F4(`worktree` 갈래 — 몇 줄만) |
| `tools/harness/record_rewrite_ledger.py` | F2(모든 작업 폴더 원장, `imported`, 메인 기록) |
| `tools/harness/session_commit_ledger.py` | F2 · F3 가 쓸 작은 읽기 도우미(칸을 가려 주인 찾기) |
| `tools/harness/push_scope_content_match.py` (새 파일) | F3 짝 찾기 |
| `tools/harness/worktree_add_policy.py` (새 파일) | F4 판정과 안내 글 |
| `tools/harness/promote_own_to_production.py` | 257줄 안내 글 |
| `AGENTS.md` §브랜치·푸시 82~85줄, `CLAUDE.md` 한 줄 | "작업 폴더는 도구로만", "직접 만든 폴더 · rebase 뒤에도 묻지 않는다" |
| `docs/harness/policy/DECISIONS.md` | 결정 한 항목(7월 "선택 표준, 강제 아님"에서 달라지는 점 포함) |

- 훅은 메인 폴더의 파일로 돈다. deploy 에 올린 뒤 메인을 `origin/deploy` 로 맞춰야 실제로 먹는다(11-02 설계 F5 와 같다).
- 새 함수는 함수 길이 래칫 안에서 짠다.

## 7. 시험 목록

임시 git 저장소로 돈다(기존 `tests/harness/test_guard_push_effective_repo.py` 의 준비물과 같은 방식). 실제 저장소로 진짜 push 를 해 보지 않는다.

1. F1 — 메인에서 만든 커밋을 `git worktree add --detach` 폴더에서 올림 → 통과. 대조: 남의 세션 커밋이 하나 끼면 "타 세션 커밋 포함"으로 묻는다.
2. F1 — `foms-s-*` 폴더에 그 폴더에서 만든 커밋 하나 + 이 세션이 들여온 커밋 하나 → 통과. 대조: 어느 원장에도 없는 커밋 → 묻는다(기존 `test_session_worktree_unledgered_is_foreign` 이 그대로 초록).
3. F1 — 어느 원장에도 이 세션 기록이 없음 → "레저 없음"으로 묻는다(그대로).
4. F2 — 진짜 훅을 깐 임시 저장소: 메인 커밋 → 직접 만든 폴더에서 rebase → 메인 원장에 새 SHA. 이어서 push 판정 → 통과(12-08 그대로 되짚기).
5. F2 — 원장에 없는 커밋 rebase → 어디에도 안 적히고, 메인 기록에 폴더 경로가 든 `[skip]`. 원장 파일이 없던 폴더에 파일이 새로 생기지 않는다.
6. F2 — `imported` 커밋 rebase → `imported` 로 이어 적힘(`shas` 에는 없음). 내 것 + 들여온 것 squash → `imported`. 내 것 + 남의 것 squash → 거부.
7. F3 — 훅 없는 임시 저장소에서 rebase → push 통과, 원장에 새 SHA 가 채워지고 기록 한 줄. 대조는 5절 표의 F3 줄 전부.
8. F3 — 그냥 통과하는 푸시에서는 patch-id 를 부르지 않는다. git 실패 · 시간 초과면 묻는다.
9. F4 — `git worktree add --detach /c/tmp/x HEAD`, `cd <폴더> && git worktree add …`, `git -C <메인> worktree add …` → 막고, 안내 글에 `session_worktree.py create` 가 있다. 대조는 4절 표 줄 전부 + `echo "git worktree add"` 같은 글자뿐인 명령 → 통과.
10. 실측 — 고친 뒤 메인을 맞추고, 직접 만든 폴더 흉내는 내지 않는다. `session_worktree.py create` 로 만든 폴더에서 실제 일 한 건을 올려 `SHELL_GUARD_LOG.md` 에 그 시각 ask 줄이 없는지 본다.

## 8. 하지 않을 것

- 진짜 남의 커밋이 섞인 푸시는 지금처럼 묻는다. 묻는 것을 통과나 막기로 바꾸지 않는다.
- `sync` 와 승격 도구의 "만든 커밋(`shas`)만 본다" 규칙은 그대로 둔다.
- 원장 파일 잠금, 옛 기록 정리, 이미 남아 있는 직접 만든 폴더 치우기는 하지 않는다.
- **사고의 첫 단추는 따로 고친다**: 메인에서 smoke 가 `.claude/worktrees/*` 때문에 깨진 것. 파일 크기 래칫이 건너뛰는 폴더는 `.git` · `__pycache__` · `node_modules` · `.venv` · `venv` 뿐이고(`tests/harness/file_size_baseline.json`), 그 목록은 시험이 못 박고 있다. 이것이 고쳐지면 깨끗한 폴더를 따로 만들 까닭부터 없어진다. 어느 시험이 어떻게 깨졌는지는 이 설계에서 다시 보지 않았다.
- **사람이 없을 때 묻는 창 앞에서 서 있는 문제**도 따로다. 이번 수정은 묻지 않아도 될 푸시를 묻지 않게 할 뿐이다.
- 안전장치는 Bash 도구에만 걸려 있다(`.claude/settings.json` 의 PreToolUse 가 `Bash` 하나). PowerShell 도구로 친 명령은 push 든 `worktree add` 든 보지 않는다. 이번에 넓히지 않는다.
- 안전장치는 명령이 돌기 **전** 상태로 판정한다. `git rebase … && git push …` 한 줄이면 rebase 전 커밋으로 본다(12-08 셋째 물음이 79d86b84 로 찍힌 까닭). 이 순서는 바꾸지 않는다. F2 · F3 가 있으면 어느 쪽 SHA 든 이 세션 몫으로 읽힌다.

## 9. 일 나누기

| 순서 | 무엇 | 누가 · 노력 | 파일 | 다 됐다는 기준 |
| --- | --- | --- | --- | --- |
| 1 | F1 + F2 | fixer · high | `deploy_push_scope.py`, `guard_policy.py`, `record_rewrite_ledger.py`, `session_commit_ledger.py`, 시험 2개 | 7절 1~6 초록, 기존 `tests/harness` 의 guard · ledger · worktree 시험 초록 |
| 2 | F3 | fixer · high | `push_scope_content_match.py`, `deploy_push_scope.py`, 시험 1개 | 7절 7~8 초록(대조 전부 포함) |
| 3 | F4 + 글 | fixer · medium | `worktree_add_policy.py`, `guard_policy.py`, `promote_own_to_production.py`, `AGENTS.md`, `CLAUDE.md`, `DECISIONS.md`, 시험 1개 | 7절 9 초록, 문서 시험 초록 |
| 4 | 검토 | reviewer · high | 위 전부 | "남의 커밋이 내 것으로 통과하는 길"을 하나라도 찾으면 되돌린다. 5절 대조가 빠짐없이 시험에 있는지 센다 |

- 1 과 3 은 `guard_policy.py` 를 같이 건드린다. 차례로 하거나 3 이 1 뒤에 붙는다. 2 는 1 뒤에 한다.
- 먼저 해 볼 작은 시험: 7절 4번(12-08 되짚기)을 고치기 전에 먼저 짜서 빨갛게 뜨는지 본다.

## 10. 사장님께 여쭐 것

1. 작업 폴더를 직접 만드는 것을 **막아도** 될까요? 7월에는 "도구로 만들기를 권하지만 꼭은 아니다"로 정했습니다. 권하는 답: 막기(승격용과 다른 저장소는 예외).
2. 번호는 바뀌었지만 내용과 글쓴 시각이 똑같은 커밋을 "이 세션이 만든 것"으로 쳐도 될까요? 남는 위험은 하나입니다 — 다른 세션이 제 커밋을 그대로 옮겨 놓은 사본도 묻지 않고 같이 올라갑니다. 권하는 답: 친다.
3. 사람이 자리에 없을 때 허락 창이 뜨면 지금은 올 때까지 서 있습니다. 이것은 이번 범위 밖인데, 다음 일로 잡을까요?
