# 올리기 줄 서기 + 가벼운 푸시 전 시험 — 설계서 (2026-12-09 승인 · 구현)

## 왜
여러 창이 같은 deploy 에 올린다. 지금은 한 번 올리는 데 이렇게 된다.
- 푸시 전 시험(smoke)이 약 5분 걸린다. 전체 시험을 돌린다.
- 그 사이 다른 창이 먼저 올리면 거절된다. 그러면 다시 받고 smoke 를 또 돌린다(5~10분).
- 올린 뒤 다른 창이 또 올리면 내 CI 가 취소된다. 그러면 다시 기다린다.

## 바꾸는 것 셋
1. **올리기 줄 서기**: 새 명령 `tools/harness/deploy_push.py` 를 만든다.
   - 시험은 각자 돌리고, "최신 받기 → 맞추기 → 올리기" 순간만 한 창씩 차례로 한다.
   - 잠금은 Windows 이름 붙은 뮤텍스다(`tests/_big_run_lock.py` 와 같은 방식). 창이 죽으면 바로 풀린다.
   - 120초를 기다려도 못 잡으면 알리고 그냥 진행한다. git 이 겹친 올림을 스스로 거절하니 안전하다.
   - 거절되면 두 번까지 알아서 다시 시도한다. 맞추다 부딪히면 멈추고 알린다(임의로 풀지 않음).
   - 남의 커밋이 섞였는지는 이 명령이 직접 검사한다. 훅을 건너뛰는 구멍을 막기 위해서다.
   - `push_own_session_commits.py` 도 같은 잠금을 쓴다.
2. **가벼운 smoke**:
   - 늘 도는 것: 앱 import · 디자인 lint · ruff(새로 넣음) · 하네스 시험 · 성능 시험 · 저장소 전체를 훑는 시험.
   - 그 밖에는 바뀐 파일 이름이 나오는 시험만 고른다(`tools/harness/smoke_select.py`).
   - 아래 경우에는 지금처럼 전체를 돈다.
     - 넓게 닿는 파일이 바뀌었을 때: models.py · app.py · conftest · foms/platform · migrations · requirements · Dockerfile · .github · smoke 자신.
     - 바뀐 파일이 60개를 넘거나, 고른 양이 전체의 60%를 넘을 때.
     - 어느 시험에도 이름이 안 나오는 소스가 있을 때.
     - 고르는 도구가 실패했을 때.
   - `-Full` 이나 `FOMS_SMOKE_FULL=1` 을 주면 언제든 예전과 같다.
3. **CI 취소 없애기**:
   - 시험 CI 셋(ci · harness-ci · postgres-lane)은 올림마다 끝까지 돈다. 묶음 이름에 커밋 번호를 넣는다.
   - perf-gate 는 스테이징 서버 하나를 재는 것이라 그대로 둔다. 대신 `ci_watch` 가 perf-gate 취소를 뒤 커밋의 결과로 갈아타 본다.

## 먼저 재는 것
- 최근 deploy CI 빨간불 30건을 대조해서, 가벼운 smoke 가 그 실패 시험을 골랐을지 확인한다.
- 결과: 커밋이 직접 낸 빨간불 16건은 모두 골라냈다.
- 결과: 놓친 4건은 날짜 · 흔들림 시험이었다(20% 아래라 규칙은 그대로 둠).
- 놓친 것이 20%를 넘으면 고르는 규칙부터 고친다.
- 09-22 에 고른 목록 방식이 빨간불 20건을 놓친 전례가 있어서다.

## 예상
- 지금: 깨끗하게 한 번 올리면 약 11분이다. 거절되면 20분 남짓이다.
- 바꾼 뒤: 약 7~8분이다. 창이 묶이는 시간은 2~3분이다. 거절돼서 smoke 를 다시 도는 일은 없어진다.

## 위험과 되돌리기
- CI 빨간불이 조금 늘 수 있다. 빨간불 한 번을 고쳐 다시 올리는 데 약 7분이다.
- CI 를 끝까지 돌리면 GitHub Actions 사용량이 늘어난다(올림마다 약 5분).
- 되돌리기
  - smoke: `FOMS_SMOKE_FULL=1` 이면 바로 예전 smoke 로 돌아간다.
  - 줄 서기: 날 `git push` 는 그대로 된다.
  - 전부: 커밋 revert 한 번이면 원래대로 돌아간다.

## 바꿀 파일
- 새로 만들 것
  - `tools/harness/push_lock.py` · `deploy_push.py` · `smoke_select.py`
  - 각각의 시험
- 고칠 것
  - `scripts/ops/pre_push_smoke.ps1` · `push_own_session_commits.py` · `ci_watch.py`
  - `tests/harness/test_test_run_speed.py`
  - CI 워크플로 셋
  - 문서: AGENTS.md · CLAUDE.md Git 절 · PRE_PUSH_SMOKE.md · LONG_TASK_PROMPTS.md · DECISIONS.md
