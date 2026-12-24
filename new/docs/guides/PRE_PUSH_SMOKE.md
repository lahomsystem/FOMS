# 푸시 전 로컬 검증 (deploy/main)

`deploy` 또는 `main`에 **push하기 전**에 로컬에서 빠르게 돌리는 스모크 검증입니다. GitHub Actions 전체 CI를 대체하지 않습니다.

## 올리는 법과 가벼운 smoke (2026-12-22 — 아래 옛 설명보다 우선)

`deploy` 에는 `python tools/harness/deploy_push.py` 로 올린다. 순서: 최신 받기 → 맞추기 → 규칙 검사와 ruff → 큰 시험 차례 받기 → 그 사이 deploy 가 바뀌었으면 맞추고 규칙 검사 다시(부딪히면 여기서 멈춘다) → 고른 시험 → 잠금 안에서 다시 받기 · 맞추기 · 남의 세션 커밋 섞임 검사 · `git push origin HEAD:deploy`(거절되거나 연결이 끊기면 두 번까지 다시) → 차례 넘기기. 종료 코드는 0=올림 / 1=실패 / 2=맞추다 부딪힘 / 3=남의 커밋 섞임. 세션 id 는 환경 변수에서 자동으로 읽고(메인 체크아웃에서는 꼭 필요, 없으면 `--session-id`), `--skip-smoke`(시험 건너뜀) · `--dry-run`(push 만 모의) 이 있다. 줄 서기를 끄려면 `FOMS_PUSH_NO_LOCK=1`. 모든 화면에 닿는 파일을 고친 푸시는 큰 시험 차례를 받는 대신 GitHub 에서 먼저 통과시킨다(아래 "모든 화면에 닿는 파일을 고쳤을 때").

가벼운 smoke 는 이 순서로 돈다. 설계서 `docs/specs/2026-12-23-push-faster-2_SPEC.md`(앞선 것 `docs/specs/2026-12-22-push-faster_SPEC.md` · `docs/specs/2026-12-09-push-queue-lean-smoke_SPEC.md`), 결정 `docs/harness/policy/DECISIONS.md` 2026-12-22.

1. **규칙 검사** — 파일 · 함수 길이, 상태 문서 4,000자, 불러오기 규칙. 앱을 켜지 않아 15초쯤이면 끝나고, 걸리면 그 자리에서 멈춘다. 머리에 `# smoke-select: rule-first` 를 단 시험이 여기에 든다.
2. **앱 켜기 · 디자인 lint · ruff** — 하나라도 걸리면 시험으로 넘어가지 않고 멈춘다. 이 PC 에 깔린 ruff 가 `pyproject.toml` 의 판과 달라도 멈춘다. 문서만 고친 푸시는 앱 켜기와 ruff 를 건너뛴다.
3. **바뀐 파일에 닿는 시험** — `tools/harness/smoke_select.py` 가 고른다. 파일 이름이나 화면 주소가 나오는 시험을 먼저 찾고, 하나도 없으면 그 파일을 쓰는 소스를 따라 올라가 찾는다. 데이터베이스(PostgreSQL) 시험도 고른 것은 이 PC 의 시험용 서버에서 함께 돈다(`tools/harness/pg_test_server.py` 가 저절로 켠다. 끄려면 `FOMS_PG_LANE=off`). 성능 시험과 저장소 전체를 훑는 시험(훑는 도구를 불러 쓰는 것도)은 늘 돈다. 끝내 닿는 시험을 못 찾은 파일은 이름을 알려 준다.

**모든 화면에 닿는 파일을 고쳤을 때**(2026-12-24, 설계서 `docs/specs/2026-12-23-pc-github-tests_SPEC.md` 2.2)는 `deploy_push.py` 가 GitHub 에서 먼저 통과시킨 뒤 올린다. 따로 할 일은 없다.

1. 규칙 검사 · 앱 켜기 · ruff 를 마치면 올릴 커밋을 임시 브랜치 `deploy-check/…` 에 올린다. GitHub 검사 셋(FOMS CI · Harness CI · FOMS PostgreSQL Lane)이 돈다.
2. 그동안 PC 는 GitHub 가 못 하는 시험(브라우저를 띄우는 것, 윈도우에서만 도는 것)만 돌린다. 큰 시험 차례는 이때만 쥔다. 어떤 시험인지는 `tools/harness/pc_only_tests.py` 가 시험 소스를 읽고 찾는다.
3. 셋이 모두 통과하면 다시 맞추고 올린다. 맞추느라 커밋이 바뀌었으면 규칙 검사와 마이그레이션 갈래 검사를 다시 한다.
4. 깨졌으면 앞 커밋의 결과와 견준다. 전부터 깨져 있던 것뿐이면 그렇게 알리고 올린다. 새로 깨진 것이 있거나 가릴 수 없으면 올리지 않는다.

임시 브랜치는 끝나면 저절로 지운다. 로그인이 풀렸거나, 2분이 지나도 검사가 시작되지 않거나, 15분을 넘기면 PC 에서 전부 돌린다. 늘 PC 에서 돌리려면 `FOMS_GITHUB_FIRST=off`, 한 번만 PC 에서 전부 돌리려면 `FOMS_SMOKE_FULL=1` 을 쓴다. `--dry-run` 이면 규칙 검사까지만 하고 어느 길로 갈지 알린다.

앱 시험을 전부 고르는 것은 모든 화면에 닿는 파일(models.py · app.py · db.py · run.py · pyproject.toml · uv.lock · pytest 설정 · tests/conftest.py · foms/platform 의 `__init__.py` · `app_factory.py` · `http.py`)이 바뀌었을 때뿐이다. 하네스를 고치면 그 파일과 관계있는 하네스 시험만 돈다. 하네스 시험 전부는 pyproject.toml · uv.lock · pytest 설정 · 공용 conftest 가 바뀌었을 때만 돈다. 시안 비교 도구 시험은 `tools/qa` 를 고쳤을 때만 돈다. 3분 넘게 걸릴 묶음은 하나가 깨지면 거기서 멈춘다(`--maxfail=1`). `-Full` 또는 `FOMS_SMOKE_FULL=1` 이면 언제든 옛 전체다. **전체 확인은 CI 가 한다.**

같은 PC 에서 큰 시험은 한 번에 하나만 돈다(`tests/_big_run_lock.py`). 온 차례대로 가고, 창에서 따로 돌린 시험은 기다리는 푸시에게 늘 비켜 준다. 고른 파일이 8개 이하면 줄을 서지 않는다. 푸시는 고른 시험을 돌 때부터 올릴 때까지 차례를 쥔다. 30분을 기다렸고 남은 메모리가 넉넉하면(고른 시험 8GB, 전체 13GB) 앞 시험과 함께 시작하고, 60분이 지나면 앞 시험이 멈춘 것으로 보고 시작한다. 시험은 창이 하는 일과 화면에 CPU 를 양보한다. 푸시 시험과 큰 시험은 보통보다 한 칸 아래 순위로, 손으로 돌린 작은 시험은 가장 낮은 순위로 돈다. 푸시에서 맨 먼저 도는 규칙 검사만 보통 순위다.

전체 시험은 손으로 시작하지 못한다(`tests/_whole_run_guard.py`). 시험 파일을 700개 넘게 부르거나 `tests/harness` 를 통째로 부르면 멈추고 대신 쓸 명령을 알려 준다. 푸시 전에 확인하고 싶으면 `python tools/harness/smoke_select.py --run` 을 쓴다 — 고친 파일(커밋 안 한 것 포함)에 닿는 시험만 돌린다. 꼭 전체를 돌려야 하면 앞에 `FOMS_RUN_ALL=1` 을 붙인다.

`deploy_push.py` 는 커밋한 변경만 보고 시험을 고른다. 손으로 돌린 smoke 는 커밋 안 한 것도 본다. 자기 커밋만 올리는 `push_own_session_commits.py` 도 올리기 전에 규칙 검사와 ruff 를 돌린다(30초쯤).

deploy CI 는 커밋마다 끝까지 돈다. perf-gate 가 취소되면 `ci_watch` 가 같은 가지 뒤 커밋의 perf-gate 로 대신 본다.

## UI 검증 정책 (모바일 ERP 활발 개발 단계)

**기본(푸시 전 필수):** PNG visual regression이 아니라 **구조 테스트**만 게이트로 사용합니다.

- `tests/visual/test_p1_mockup_structure.py` — 템플릿/매크로/셀렉터·워크플로우 계약
- `tests/visual/test_p1_mockup_png_baseline.py` — mockup ↔ 앱 클래스 parity (PNG 없음)
- `tests/visual/test_p1_mockup_chrome_parity.py` — Chrome 구조 parity

`templates/` · `static/` 이 바뀐 푸시는 `tests/visual` 을 돌리므로(시안 비교 도구 시험만 빼고) 위 테스트가 모두 포함됩니다. **템플릿/CSS 변경 시 `-Visual`·win32 PNG 커밋은 필수가 아닙니다.**

PNG 회귀(`-Visual`, win32 baseline 갱신)는 UI 안정기(릴리스 고정)에만 **선택**으로 사용합니다.

## Visual regression (선택, SSOT 참고)

UI가 안정된 뒤 전체 PNG 회귀가 필요할 때만:

1. **CSS/JS/템플릿 구현**
2. **win32 baseline 재생성** — `--update-snapshots` → `tests/visual/baseline/win32/*.png`
3. **win32 PNG 커밋**
4. **`pre_push_smoke.ps1 -Visual`** (선택)
5. **CI linux SSOT (선택)** — `workflow_dispatch`용 `.github/workflows/visual-baseline-linux.yml`만 수동 실행

> **주의:** Windows에서 `baseline/linux/` PNG를 재생성·커밋하지 마세요. Linux baseline은 CI SSOT입니다.

### win32 baseline 갱신 명령 (Win11)

```powershell
cd "C:\Users\USER\OneDrive\Desktop\SY\program\lahomproject\FOMS"
$env:TEMP = "C:\tmp"
$env:TMP = "C:\tmp"
$env:DATABASE_URL = "sqlite:///tests/visual/visual_local.sqlite"
python -m pytest tests/visual --update-snapshots -q
git add tests/visual/baseline/win32/*.png
```

갱신 후 diff PNG를 눈으로 확인한 뒤 커밋합니다.

### stale 감지 (근본 수정)

| 검사 | 스크립트 | 의미 |
|------|----------|------|
| win32 vs CSS 소스(`-Visual` 일 때만 돈다) | `python scripts/ops/visual_baseline_stale.py --check-win32-vs-sources` | visual 소스(`static/css/`, `static/js/`, `templates/`) 최신 커밋이 win32 PNG 커밋보다 **새로우면** stale — CSS만 바꾸고 PNG를 안 갱신한 경우를 잡음 |
| linux vs win32 (CI seed) | `visual_erp_linux_stale.py` (지웠음, 2026-12-06 — git 기록에 남아 있음) | win32 ERP PNG를 커밋한 뒤 linux가 뒤처지면 CI seed 단계 실행 |
| pre-push 게이트 | `pre_push_smoke.ps1` (기본) | visual 경로 변경 시 **`test_p1_mockup_*` 구조 테스트**로 게이트 (PNG `-Visual` 필수 아님) |

## 언제 실행하나

- `deploy` / `main`으로 push 직전
- PR 머지 전 자신감 확인 (빠른 회귀 방지)
- CI에서 자주 깨지는 영역(배포 Dockerfile, import 계약, HTMX, visual asset) 변경 후
- **UI/CSS/레이아웃 변경 후**: 기본 실행만 (구조 테스트 `test_p1_mockup_*` 포함). PNG `-Visual`은 선택

## 명령 (Win11 / PowerShell 5.x)

저장소 루트에서:

```powershell
powershell -NoProfile -File scripts/ops/pre_push_smoke.ps1
```

PNG 전체 회귀가 필요할 때만 (선택):

```powershell
powershell -NoProfile -File scripts/ops/pre_push_smoke.ps1 -Visual
```

### 머지 직전 전체 pytest (느림)

```powershell
powershell -NoProfile -File scripts/ops/pre_push_smoke.ps1 -Full
```

기본 실행은 바뀐 파일에 닿는 시험만 돕니다. `-Full` 은 고르지 않고 전체 스위트 · `tests/visual` · `tests/harness` 를 모두 돌립니다.

### 로컬 visual regression (win32 baseline)

```powershell
powershell -NoProfile -File scripts/ops/pre_push_smoke.ps1 -Visual
```

`-Visual`은 Playwright 기반 `tests/visual` 전체(PNG regression 포함)를 로컬에서 실행합니다. 약 30초~수 분.

- **선행조건**: `pip install playwright; python -m playwright install chromium`. 없으면 그림 비교 단계를 건너뛰고 `[SKIP]` 으로 알린다.
- **env**: `TEMP/TMP=C:\tmp`, `DATABASE_URL=sqlite:///tests/visual/visual_local.sqlite`(live-server fixture가 파일 DB 공유)를 스크립트가 자동 설정.
- **visual DB**: `tests/visual/visual_local.sqlite`는 **git에 커밋하지 않음**(로컬 전용). `-Visual` 실행 시 스크립트가 기존 파일을 삭제한 뒤 pytest `visual_live_server` fixture가 스키마를 재생성합니다.

### visual DB 오류 복구 (login 실패 / UNIQUE / no such table: users)

증상: Playwright가 `/login?next=...`에 머무름, `IntegrityError`, `no such table: users`.

```powershell
cd "C:\Users\USER\OneDrive\Desktop\SY\program\lahomproject\FOMS"
Remove-Item -Force "tests\visual\visual_local.sqlite*" -ErrorAction SilentlyContinue
$env:TEMP = "C:\tmp"; $env:TMP = "C:\tmp"
$env:DATABASE_URL = "sqlite:///tests/visual/visual_local.sqlite"
python -m pytest tests/visual -q
```

OneDrive 잠금이 있으면 `TEMP`를 `C:\tmp`로 두고, 그래도 실패하면 레포를 OneDrive 밖 경로로 clone하거나 동기화 일시 중지 후 재시도합니다.
- **플랫폼 baseline**: 로컬은 `tests/visual/baseline/win32/`. CI `test` job은 Playwright PNG 회귀 없이 `test_p1_mockup_*` 구조 테스트만 실행합니다. linux SSOT refresh는 `visual-baseline-linux.yml` 수동 워크플로만 사용합니다.

`-Full -Visual`처럼 조합 가능합니다.

## 무엇을 검사하나

| 단계 | 설명 |
|------|------|
| 규칙 검사 먼저 | 파일 · 함수 길이, 상태 문서 글자 수, 불러오기 규칙. 걸리면 여기서 멈춘다 |
| Visual 안내 | 화면 파일이 바뀌었는지 알려 준다. win32 그림이 낡았는지는 `-Visual` 일 때만 본다 |
| 환경 | `DATABASE_URL=sqlite:///:memory:`, `SECRET_KEY=ci-secret-key`, `FLASK_ENV=testing` |
| APP import | `python -c "import app; print('APP_OK')"` |
| Design SSOT | `tools/design/ssot_lint.py docs/design` (있을 때) |
| Pytest 고른 시험 | 바뀐 파일에 닿는 시험. 8개 파일이 넘으면 `-n auto --dist loadfile`(일꾼 8 — `FOMS_SMOKE_WORKERS` 로 낮춤) |
| Pytest 전체(`-Full`) | 전체 스위트, `tests/visual`(브라우저 픽스처 테스트는 conftest 가 skip 처리), `tests/harness` 를 차례로 |
| Visual regression (`-Visual`) | `tests/visual` Playwright PNG compare (win32 baseline) |

기본 실행 시간: 보통 푸시 **약 3분**, 문서만 고친 푸시 1분 안(2026-12-22 계측, 줄 선 시간 빼고). 모든 화면에 닿는 파일을 고치면 GitHub 를 먼저 거쳐 5~7분으로 어림한다(2026-12-24, 아직 재지 않음). GitHub 를 쓰지 못해 PC 에서 전부 돌리면 15분 안팎이다.

### 왜 타깃 목록이 없었나 (2026-09-22 — 2026-12-09 에 바뀐 결정은 위 절·DECISIONS.md)

예전 기본 게이트는 손으로 고른 33개 타깃(379 테스트)을 직렬로 130초 동안 돌렸습니다. 2026-09-22 계측에서 그 시점 CI red 20건이 **전부** 그 목록 밖 파일이었습니다 — 게이트가 느려서가 아니라 목록이 좁아서 못 잡은 것입니다. 같은 시간에 `-n auto --dist loadfile` 로 전체 10,204개를 볼 수 있으므로 목록을 없앴습니다. 손으로 유지하는 목록은 낡습니다(CI-VISUAL-01 은 등재 목록이 낡아 red 가 2주 반 살았습니다).

## 중요

- 이 스크립트는 **git push 시 자동 실행되지 않습니다.** 수동 실행입니다.
- Push 후 **GitHub Actions**가 전체 CI(visual regression 포함)를 계속 실행합니다.
- AI 에이전트에게 push마다 전체 테스트 suite 실행을 요청하지 마세요. **로컬에서 이 스크립트를 실행**하고, 실패 시에만 에이전트에게 수정을 요청하세요 (토큰·시간 절약).

## push 후: CI 감시·복구 게이트 (push 완료의 정의)

push 직후에는 **CI green 확인까지가 한 작업 단위**이나, 확인은 **논블로킹**입니다(블로킹 완주 대기 금지). 아래를 백그라운드로 실행하거나 `--quick`으로 즉시 상태만 확인하고 작업을 계속합니다.

```powershell
# 백그라운드 감시(완주까지 자체 재폴링)
python tools/harness/ci_watch.py
# 또는 단발 상태 조회(폴링 없이 즉시 종료 — 논블로킹 루프용)
python tools/harness/ci_watch.py --quick
```

- GitHub 검사 셋을 먼저 통과한 커밋이 그대로 `deploy` 에 올라갔으면 셋을 다시 기다리지 않습니다. 성능 검사(perf-gate)와 스테이징 반영만 확인합니다. 명령은 `deploy_push.py` 가 끝에 알려 줍니다.
- 기본 대상은 **현재 HEAD · `deploy`** 브랜치입니다. production 승격 후에는 `python tools/harness/ci_watch.py HEAD production`.
- 종료 코드(기본 `--until-final`): **0**=전부 green / **1**=코드 실패(로그 분석 → 근본 수정 → `pre_push_smoke` → 재푸시) / **2**=자동 재실행 발동(내부 재폴링해 0·1로 수렴) / **3**=gh CLI 미설치·미인증(설치·`gh auth login` 후 재시도).
- **`--quick`(단발 조회)**: 폴링 없이 현재 상태만 1회 조회하고 즉시 종료합니다. **0**=green / **1**=코드 실패 / **3**=gh 불가 / **4**=진행 중(pending 워크플로명·경과 초 출력; perf-gate 자동 재실행을 트리거한 경우도 4, 재실행 중복은 `.ci_watch_rerun_state.json`으로 방지). 반응속도 개선으로 고정 초기 대기(구 30s)를 제거하고 즉시 조회합니다.
- 자동 복구: perf-gate **배포 대기 타임아웃**(healthz commit==SHA 확인 후 재실행), **TTFB/render tail flaky**(1회 재실행). **bytes 초과**는 데이터 가변 탭 가능성 때문에 예산 보정값을 *제안*만 하고 자동 상향하지 않습니다.
- **승격 후 RQ 실패 잡 확인**: `python tools/ops/rq_failed_jobs.py` (0=실패 잡 없음 / 1=실패 잡 존재 → 원인 수정 후 `--requeue <job_name> --apply` / 2=Redis 도달 실패 / 3=`REDIS_URL` 미설정). RQ는 실패 job을 자동 재시도하지 않고 `FailedJobRegistry`에 1년 쌓아두므로 썸네일·지오코딩·채널톡 인바운드·푸시 누락이 조용히 묻힙니다.
- Claude Code는 `PostToolUse:Bash` 훅(`post_push_watch.py`)이 논블로킹 안내를 주입합니다(Cursor 쪽 훅은 2026-11-30 에 없앴습니다). 로직 SSOT는 `tools/harness/ci_watch.py`이고 `scripts/ops/ci_watch_recover.sh`는 thin wrapper입니다.

## 실패 시

1. 스크립트 출력의 `[FAIL]` 단계 확인
2. win32 stale → 위 SSOT 워크플로 1–4단계 (`--update-snapshots`, PNG 커밋, `-Visual`)
3. 해당 pytest만 단독 실행: `python -m pytest -v tests/...`
4. 수정 후 스크립트 재실행 → exit 0 확인 후 push

## 관련

- CI 정의: `.github/workflows/ci.yml`
- Linux baseline runbook: `docs/runbooks/visual-regression-baselines.md`
- stale 정책 구현: `scripts/ops/visual_baseline_stale.py`
- 에이전트 요약: `AGENTS.md` § 푸시 전 로컬 검증
