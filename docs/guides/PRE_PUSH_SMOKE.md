# 푸시 전 로컬 검증 (deploy/main)

`deploy` 또는 `main`에 **push하기 전**에 로컬에서 빠르게 돌리는 스모크 검증입니다. GitHub Actions 전체 CI를 대체하지 않습니다.

## 올리는 법과 가벼운 smoke (2026-12-09 — 아래 옛 설명보다 우선)

`deploy` 에는 `python tools/harness/deploy_push.py` 로 올린다. 순서: 최신 받기 → 맞추기 → 가벼운 smoke → 잠금 안에서 다시 받기 · 맞추기 · 남의 세션 커밋 섞임 검사 · `git push origin HEAD:deploy`(거절되면 두 번까지 다시). 종료 코드는 0=올림 / 1=실패 / 2=맞추다 부딪힘 / 3=남의 커밋 섞임. 세션 id 는 환경 변수에서 자동으로 읽고(메인 체크아웃에서는 꼭 필요, 없으면 `--session-id`), `--skip-smoke`(시험 건너뜀) · `--dry-run`(push 만 모의) 이 있다. 줄 서기를 끄려면 `FOMS_PUSH_NO_LOCK=1`.

가벼운 smoke 는 바뀐 파일로 시험을 고른다(`tools/harness/smoke_select.py`). 늘 도는 것은 앱 import · 디자인 lint · **ruff(새로 들어감)** · 하네스 시험 · 성능 시험 · 저장소 전체를 훑는 시험이고, 그 밖에는 바뀐 파일 이름이 나오는 시험만 돈다. 넓게 닿는 파일(models.py · app.py · conftest · foms/platform · migrations · requirements · Dockerfile · .github · smoke 자신)이 바뀌었거나, 어느 시험에도 이름이 안 나오는 소스가 있거나, 고른 양이 너무 크거나, 고르는 도구가 실패하면 전체로 돈다. `-Full` 또는 `FOMS_SMOKE_FULL=1` 이면 언제든 옛 전체다. **전체 확인은 CI 가 한다.** 설계서 `docs/specs/2026-12-09-push-queue-lean-smoke_SPEC.md`, 결정 `docs/harness/policy/DECISIONS.md` 2026-12-09.

deploy CI 는 커밋마다 끝까지 돈다. perf-gate 가 취소되면 `ci_watch` 가 같은 가지 뒤 커밋의 perf-gate 로 대신 본다.

## UI 검증 정책 (모바일 ERP 활발 개발 단계)

**기본(푸시 전 필수):** PNG visual regression이 아니라 **구조 테스트**만 게이트로 사용합니다.

- `tests/visual/test_p1_mockup_structure.py` — 템플릿/매크로/셀렉터·워크플로우 계약
- `tests/visual/test_p1_mockup_png_baseline.py` — mockup ↔ 앱 클래스 parity (PNG 없음)
- `tests/visual/test_p1_mockup_chrome_parity.py` — Chrome 구조 parity

`pre_push_smoke.ps1` 기본 실행이 `tests/visual` 을 통째로 돌리므로 위 테스트가 모두 포함됩니다. **템플릿/CSS 변경 시 `-Visual`·win32 PNG 커밋은 필수가 아닙니다.**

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
| win32 vs CSS 소스 | `python scripts/ops/visual_baseline_stale.py --check-win32-vs-sources` | visual 소스(`static/css/`, `static/js/`, `templates/`) 최신 커밋이 win32 PNG 커밋보다 **새로우면** stale — CSS만 바꾸고 PNG를 안 갱신한 경우를 잡음 |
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

기본 실행이 이미 `tests/visual` 제외 전체 pytest 와 `tests/harness` 를 돕니다. `-Full` 은 `docs/**/*.md` 만 바뀐 푸시의 빠른 길을 끄고 전체를 돌게 할 뿐입니다(2026-11-29).

### 로컬 visual regression (win32 baseline)

```powershell
powershell -NoProfile -File scripts/ops/pre_push_smoke.ps1 -Visual
```

`-Visual`은 Playwright 기반 `tests/visual` 전체(PNG regression 포함)를 로컬에서 실행합니다. 약 30초~수 분.

- **선행조건**: `pip install playwright; python -m playwright install chromium`. 미설치 시 visual **FAIL**(silent skip 없음 — CSS 변경 게이트와 함께 사용 시).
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
| Visual 게이트 | visual 경로 변경 감지 + win32 stale vs CSS 소스 → `-Visual` 필수 |
| 환경 | `DATABASE_URL=sqlite:///:memory:`, `SECRET_KEY=ci-secret-key`, `FLASK_ENV=testing` |
| APP import | `python -c "import app; print('APP_OK')"` |
| Design SSOT | `tools/design/ssot_lint.py docs/design` (있을 때) |
| Pytest 전체 스위트 | `tests/harness` 만 빼고 전부, `-n auto --dist loadfile`(일꾼 8 — `FOMS_SMOKE_WORKERS` 로 낮춤, 2026-11-29) |
| Pytest UI 구조 | `tests/visual` 전체. 브라우저 픽스처 테스트는 conftest 가 skip 처리 |
| Pytest 하네스 | `tests/harness` — 2026-11-29 부터 기본으로 돈다(약 50초) |
| Visual regression (`-Visual`) | `tests/visual` Playwright PNG compare (win32 baseline) |

기본 실행 목표 시간: **약 2–3분**(2026-09-22 계측, 12코어 기준 전체 스위트 104초 + UI 구조 20초).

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
