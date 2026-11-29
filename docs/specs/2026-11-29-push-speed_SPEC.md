판정: 승인(2026-11-29 사장님 질문 창 — 넷 모두)

# 푸시 시간 줄이기 (2026-11-29)

사장님 요청(글자 그대로): "푸쉬과정이 왜이렇게 매번 오래걸리는지 체크. 이전에도 몇번 점검수정했는데."
승인(질문 창, 글자 그대로 넷 모두): "운영 PR 시험도 조각 나누기, smoke에 하네스 시험 넣기, CI 조각 시간표 새로, 시험 일꾼 4 → 8".
앞선 고침: `2026-11-02-push-guard-effective-repo_SPEC.md`(승인 대기 · CI 3조각) · `2026-11-07-test-run-speed_SPEC.md`(줄 서기 · 문서 빠른 길).

## 1. 잰 것 (태블릿 생산 UI 세션, 11-28 밤 ~ 11-29 아침)

- 스테이징 올림 한 번(`safe_push.sh` — 리베이스 · 스캔 · smoke · push · CI 기다림)은 11.2 ~ 11.5분이었다. 그중 smoke 가 5.4 ~ 5.5분(전체 스위트 262초, -n 4)이고 CI 기다림이 5.2 ~ 5.4분이다. 문서만 바뀐 올림은 4.7분이었다(빠른 길 92초).
- CI 에서 가장 긴 것은 FOMS CI 다(5분 16초). 조각 셋의 `Run tests` 스텝이 2:35 · 3:36 · 4:14 로 고르지 않다. `tests/ci_shard_durations.json` 이 11-03 판이기 때문이다(그때 약 16k → 지금 22.8k 시험). 고정비는 조각마다 약 50초다(컨테이너 · 설치).
- 운영 PR 의 `test` 는 조각 없이 6분 40초였다(PR #936). CI-SHARD-01(`ci.yml` matrix · `tests/conftest.py` · 시간표 · 갱신 도구)이 deploy 에만 있고 production 에는 한 번도 올라가지 않았기 때문이다. pull_request 런은 머지 ref 의 `ci.yml`, 곧 production 쪽 파일을 쓴다.
- smoke 는 `tests/harness` 를 `-Full` 에서만 돌린다(옛 계측 118초). 그 틈으로 AI_STATUS 4,000자 예산(이 세션 `0e83627a`)과 500줄 래칫(다른 창 `62e8f0cc`)이 CI 에서야 깨졌다. 깨지면 고쳐서 올림을 한 번 더 해야 한다(+4.7분). 지금 하네스는 -n 4 로 52 ~ 59초다.
- 같은 전체 스위트가 -n 4 로 262초, -n 8 로 203초였다(남은 메모리 12GB, commit 여유 29GB — 문제없음). 겹침은 줄 서기(`tests/_big_run_lock.py`)가 막는다.
- 세션 쪽 낭비(규칙은 이미 있음): smoke 앞 전체 시험 두 번(각 5분) · 승격 가지 smoke + 하네스 두 번(7분) · `promote_completeness.py` 300초 시간 초과(이력 2222커밋). 한 변경이 운영까지 약 37분이었고 그중 약 17분이 이것이었다.

## 2. 고친 것

1. **smoke 에 하네스** — `scripts/ops/pre_push_smoke.ps1` 전체 길이 `tests/harness` 를 늘 돈다(문서 빠른 길은 문서를 읽는 하네스 시험을 이미 고른다). `-Full` 은 이제 문서 빠른 길을 끄는 뜻만 남는다.
2. **일꾼 8** — smoke 가 `PYTEST_XDIST_AUTO_NUM_WORKERS` 를 8 로 둔다(사용자 환경값 4 보다 앞선다). 메모리가 모자란 PC 는 `FOMS_SMOKE_WORKERS` 로 낮춘다.
3. **CI 조각 시간표 새로** — `tools/harness/refresh_ci_shard_durations.py` 로 `tests/ci_shard_durations.json` 을 다시 만든다(-n 4 `--durations=0` 한 번).
4. **운영 PR 도 조각** — CI-SHARD-01 파일을 운영 승격에 싣는다(`.github/workflows/ci.yml` · `tests/conftest.py` · `tests/ci_shard_durations.json` · `tools/harness/refresh_ci_shard_durations.py` · 그 계약 시험). deploy 와 production 의 차이가 조각 나누기뿐인지 diff 로 확인한 뒤 싣는다. 11-03 에 다른 창이 만든 것이라, 사장님 승인(넷째 항목)을 근거로 싣는다.

계약 시험: `tests/harness/test_test_run_speed.py::test_smoke_runs_harness_by_default_with_eight_workers`(옛 스크립트에서 실패).

## 3. 기대

- smoke: 5.5분 → 약 5분(전체 −60초, 하네스 +약 35초 — -n 8). 대신 하네스 때문에 CI 가 깨져 다시 올리는 4.7분이 사라진다.
- FOMS CI: 5분 16초 → 약 4분 20초(조각을 고르게 하면 가장 긴 조각이 약 3분 30초).
- 시간표 다시 만든 뒤 잰 것(11-29, 같은 1,605파일을 새 시간표 초로 셈): 옛 시간표 배정 368 · 358 · 375초 → 새 시간표 배정 357 · 372 · 372초. 로컬 초로는 옛 배정도 이미 고르다 — CI 의 2:35 · 3:36 · 4:14 차이는 시간표만으로 설명되지 않으니 올린 뒤 조각별 `Run tests` 를 다시 잰다.
- 올린 뒤 잰 것(11-29 deploy `4e26de4ea` FOMS CI, 조각별 pytest): 161.81 · 208.40 · 263.60초, 시험 6,531 · 6,837 · 10,340개. 기록 초가 같은 2 · 3번 조각이 55초 벌어졌다 — 시험 하나마다 CI 에서 약 0.0158초가 더 들고(`--durations` 에 안 잡힘), 3번 조각은 작은 시험이 1.5배 많았다. 그래서 `ci_shard_plan` 이 파일 무게를 "기록 초 + 시험 개수 × 0.06"(0.0158 ÷ 기록 1초당 CI 0.27초)으로 나누게 고쳤다. 개수는 수집 훅이 파일별로 세어 넘긴다. 새 나눔은 시험 7,981 · 7,622 · 8,106개, 예상 CI 221 · 225 · 225초(2 · 3번으로 맞춘 식; 셋 모두로 맞춘 식은 211 · 208 · 215초) — 가장 긴 조각 264초 → 약 215 ~ 225초. 1번 조각은 옛 실측(162초)이 식(200초)보다 빨라 실제로는 더 짧을 수 있다. 계약 시험 `test_test_count_adds_weight`.
- 운영 PR test: 6분 40초 → 약 4분 20초.
- 세션 쪽: smoke 앞 전체 시험 · 승격 가지 smoke 를 안 하면 한 변경에 약 17분이 준다(메모리 `project_push_slowness_guard_main_checkout` 11-29 줄).
