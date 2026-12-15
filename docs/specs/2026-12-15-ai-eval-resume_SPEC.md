# AI 시험 — WORKER 가 다시 켜져도 끊긴 곳부터 이어 풀기

- 날짜: 2026-12-15
- 사장님 결정: 질문 창 "둘 다 하기" — 오늘 밤 시험은 그대로 돌리고, 이어 풀기는 설계서부터.
- 앞선 설계서: `2026-12-14-ai-eval-noise-fixes_SPEC.md`
- 작업 카드: `docs/harness/runtime/tasks/w-1212-d1c98f5f`

## 1. 왜

AI 시험은 운영 WORKER 의 RQ 줄 일로 돌고, 한 번에 20분 넘게 걸린다. 다른 창이 운영에 올릴 때마다 Railway 가 WORKER 를 다시 켜고, 켜질 때 `release_for_restart` 가 도는 시험을 '멈춘 채 끝남'으로 푼다. 12-15 하루에만 67번(3/41)과 68번(27/41)이 이렇게 끊겼고, 거기까지 쓴 돈은 버려졌다. 시험 효과를 재려면 같은 조건의 끝난 시험이 여러 번 있어야 하는데, 낮에는 그 조건을 맞출 수 없다.

## 2. 무엇을 바꾸나 (DB 마이그레이션 없음)

결과 줄(`ai_staff_eval_results.runs[]` JSON)에 칸 셋을 더한다.

- `plan`: `{"past": [차례 번호...], "risk": [...]}` — 처음 묶음을 만들 때 첫 `update_run` 에 같이 적는다. 이어 풀 때는 묶음을 다시 만들지 않고 이 목록에서 `past.done` · `risk.done` 뒤만 푼다.
- `resumes`: 이어 푼 횟수(0부터). 상한 `MAX_RESUMES = 3`.
- `resume_key`: 같은 조건인지 가리는 열쇠. 판정 판(`JUDGE_VERSION`), 모델, setup 일곱 칸(`knowledge_versions` · `eval_cases_enabled` · `general_rule_answer_mode` · `repeats` · `set_key` · `excluded` · 관리 칸 판)에 더해, `foms/services/cs_agent/*.py` · `foms/services/ai_staff/evals*.py` 소스 해시를 넣는다.

### 2.1 집계 되살리기

`Tally.fields()` 가 차례마다 결과 줄에 통째로 적는 칸(`past` · `risk` · `codes` · `failures` · `handoffs` · `handoff_kinds` · `handoff_cases` · `onto_cases` · `photo_cases` · `case_turns` · `steady` · `case_marks`)을 같은 이름에서 되살린다. 쓴 돈은 `cost_usd` 에서 되살린다.

### 2.2 커밋 경계

채점 줄(`marks.record`)과 집계는 한 커밋에 들어가므로, 끊긴 문제는 채점 줄도 집계도 없고 처음부터 다시 푼다. 구멍 하나를 막는다: `_loop` 가 `update_run` 이 거짓(줄이 풀림)이어도 커밋해서 채점 줄만 남는 곳을 `rollback` 으로 바꾼다(`_finish` 도 같게). 이어 풀 때 남은 번호의 채점 줄이 있으면 지운다(사장님이 채점한 줄은 남긴다).

### 2.3 다시 켜질 때

`evals_restart.py` 에 `sweep_for_restart` 를 둔다.

- '줄 섬' 줄과 `plan` 이 있는 '도는 중' 줄 가운데 `resumes < 3` 이면 '줄 섬'으로 되돌리고 `resumes+1`.
- 나머지(`plan` 없는 옛 줄, 상한을 넘긴 줄)는 지금처럼 '멈춘 채 끝남' + `worker_restart`.
- `tools/ops/release_interrupted_evals.py` 가 커밋한 뒤 줄 일을 다시 넣는다. 줄 일 번호는 `ai_staff_eval_{id}_r{n}`(n=0 은 지금 이름). 넣기에 실패하면 그 줄만 '멈춘 채 끝남'.

두 번 돌지 않게 하는 겹: `claim_run` 은 '줄 섬'일 때만 잡는다. `update_run(..., attempt=n)` 은 줄의 `resumes` 와 다르면 거짓 — 옛 컨테이너가 잠깐 살아 있어도 덮어쓰지 못한다. 채점 표의 (시험, 차례) 유일 제약.

### 2.4 같은 조건이 아니면 이어 풀지 않는다

이어 푸는 줄 일은 `_loop` 머리에서 `resume_key` 를 지금 값과 견준다. 하나라도 다르면 집계를 건드리지 않고 '멈춘 채 끝남' + `resume_changed` 로 끝낸다. 지식 · 설정 · 두뇌 코드가 바뀐 배포 뒤의 점수가 섞이지 않게 하려는 것이다.

### 2.5 돈과 시간

돈 상한은 시험 한 번 전체에 건다(되살린 `cost_usd` 에서 이어 센다). 끊긴 문제 하나 몫은 결과 줄에 안 잡힐 수 있다(평가 돈 줄에는 잡힌다). 시간 상한(50분)은 RQ 한 시간 상한이 줄 일마다 걸리므로 이어 풀 때마다 새로 센다.

### 2.6 화면 글 (`evals_view._last`)

- 도는 중: 진행 글 끝에 " · 끊긴 곳부터 이어 푸는 중"
- 끝남: "완료(끊긴 곳부터 이어 풂)"
- 이어 풀지 못함: "그사이 지식이나 설정이 바뀌어 이어 풀지 못했습니다. 다시 돌려 주세요."

이어 풀어 끝낸 시험은 보통 끝난 시험과 똑같이 흔들림 폭 기준선에 든다(`evals_band.baseline_of` 는 손대지 않고 시험으로 못박는다).

## 3. 파일

- 새 `foms/services/ai_staff/evals_resume.py`: `begin` · `restore` · `remaining` · `changed` · `plan_of` · `MAX_RESUMES` · `RESUME_CHANGED`.
- `evals_run.py`(487줄, 상한 500): `_loop` 머리를 `begin` 호출로, attempt 넘기기. 순증 몇 줄.
- `evals.py`: `update_run` · `enqueue_run` 에 attempt.
- `evals_restart.py` · `tools/ops/release_interrupted_evals.py` · `evals_view.py`.
- 새 시험 `tests/domains/test_ai_staff_evals_resume.py`, 고침 `test_ai_staff_evals_restart.py`.

## 4. 시험

- 가짜 클라이언트가 k+1번째 문제 도중에 죽음을 흉내 낸다 → sweep → 이어 풀기. 끝난 결과 줄이 안 끊긴 시험과 같다(시각 · `resumes` 빼고, 돈은 1e-6 안). 앞 k문제는 모델을 다시 부르지 않고 채점 줄은 문제마다 하나.
- 지식 판 · 되풀이 수 · 뺀 문제 · 판정 판 · 소스 해시가 바뀌면 `resume_changed`, 집계 그대로.
- 네 번째 재시작은 '멈춘 채 끝남' + `worker_restart`.
- sweep 을 두 번 불러도 · 줄 일이 둘이어도 한 번만 돈다. 옛 attempt 의 `update_run` 은 거짓이고 채점 줄을 남기지 않는다.
- 넣기 실패 · `plan` 없는 옛 줄은 '멈춘 채 끝남'.
- 화면 글 세 개.

## 5. 위험과 올리는 순서

- 이 기능을 처음 운영에 올릴 때 도는 시험이 없어야 한다(옛 코드에는 attempt 검사가 없다). `plan` 없는 줄은 옛 방식대로 풀리지만, 올리기 전에 한 번 확인한다.
- 시작 스크립트 시간 상한 30초 안에 넣기가 끝나지 않으면 그 줄은 15분 뒤 지금처럼 풀린다.
- 큐 소비자만 혼자 다시 켜지는 경우(메모리 부족 등)는 이번 범위 밖이다.
- 확인 못 한 것: RQ 2.12 가 같은 줄 일 번호를 다시 넣을 때의 동작(번호를 따로 줘서 피한다), Railway 가 옛 · 새 컨테이너를 겹쳐 띄우는지(겹친다고 보고 attempt 검사를 넣는다).
- 검토에서 나온 남은 것(고치지 않고 적어 둠): 옛 컨테이너가 꺼지기 전에 새 `_rN` 일을 먼저 집어 가면, 그 줄은 이어 풀리지 못하고 15분 뒤 지금처럼 풀린다(자료가 망가지지는 않는다). 이어 풀 때마다 끊긴 문제 한 건의 돈은 다시 든다. `cases_of` 는 고른 조건을 다시 따지지 않고, 지식 연결 내용은 같은 조건 열쇠에 들어가지 않는다.
- 넣기에 실패한 줄을 푸는 `give_up` 이 또 실패하면, 앞서 커밋한 셈은 그대로 알리고 그 줄은 15분 뒤 풀린다.
