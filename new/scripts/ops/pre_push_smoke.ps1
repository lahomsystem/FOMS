<#
.SYNOPSIS
  Fast local smoke checks before pushing to deploy/main (mirrors CI test job subset).

.DESCRIPTION
  Runs in an in-memory SQLite test env, in this order (docs/specs/2026-12-22-push-faster_SPEC.md):
  1. Rule tests (file and function length, AI_STATUS budget, import rules). About 10 seconds,
     no app import, no queue. Stops here when one fails. A push that changes only documents skips
     the rule tests about code, the app import and ruff (docs/specs/2026-12-23-push-faster-2_SPEC.md 3.3).
  2. App import, design SSOT lint, ruff (same command as CI). Stops here when one fails.
  3. pytest on the files that tools/harness/smoke_select.py picks for the changed files. When a file
     that reaches every screen changed (models.py, app.py, uv.lock ...), it picks
     all app tests. The list is computed each run, never curated by hand.
  Runs the old whole-suite commands only with -Full, -Visual, or when git or the picker fails.
  Does NOT run on git push automatically: tools/harness/deploy_push.py runs it, or run it by hand.

.PARAMETER Full
  No picking: whole suite + tests/visual + tests/harness, 8 workers each.
  Same as env FOMS_SMOKE_FULL=1. Use it when a picked run looks too thin for the change.

.PARAMETER Visual
  Local-only Playwright visual regression (tests/visual, win32 baselines).
  Requires `pip install playwright; playwright install chromium`. Skipped with a
  notice when playwright is missing. CI is unaffected (CI ignores tests/visual);
  baselines are platform-specific so do not regenerate linux baselines here.
  Combine with the default run or -Full. -Visual also turns off the picking (whole suite).

.PARAMETER Stage
  all (default) runs everything. deploy_push.py splits it: 'rules' = steps 1 and 2, before it
  takes its turn in the big-run queue; 'tests' = step 3 on, while it holds the turn.

.EXAMPLE
  powershell -NoProfile -File scripts/ops/pre_push_smoke.ps1

.EXAMPLE
  powershell -NoProfile -File scripts/ops/pre_push_smoke.ps1 -Full

.EXAMPLE
  powershell -NoProfile -File scripts/ops/pre_push_smoke.ps1 -Visual

.PARAMETER PerfGate
  Staging 성능 게이트(tools/perf/staging_perf_gate.py)를 마지막 스텝으로 실행.
  배포 후 검증 도구라 기본(무플래그)에는 안 낀다. deploy 배포 완료 후 검증 /
  production 승격 직전 필수. env FOMS_STAGING_USERNAME/PASSWORD 없으면 SKIP(실패 아님).

.EXAMPLE
  powershell -NoProfile -File scripts/ops/pre_push_smoke.ps1 -PerfGate

.NOTES
  Win11 / PowerShell 5.x. GitHub Actions still runs the full CI pipeline on push.
  See docs/guides/PRE_PUSH_SMOKE.md
#>

param(
    [switch]$Full,
    [switch]$Visual,
    [switch]$PerfGate,
    [ValidateSet('all', 'rules', 'tests')]
    [string]$Stage = 'all'
)
# Win11 cp949 console: force UTF-8 output so Korean text is not mangled.
$OutputEncoding = New-Object System.Text.UTF8Encoding $false
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false


$ErrorActionPreference = "Stop"

$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
Set-Location $root

$script:FailedSteps = New-Object 'System.Collections.Generic.List[string]'

function Write-StepHeader {
    param([string]$Message)
    Write-Host ""
    Write-Host "=== $Message ===" -ForegroundColor Cyan
}

function Write-StepOk {
    param([string]$Message)
    Write-Host "[OK] $Message" -ForegroundColor Green
}

function Write-StepSkip {
    param([string]$Message)
    Write-Host "[SKIP] $Message" -ForegroundColor Yellow
}

function Write-StepFail {
    param([string]$Message)
    Write-Host "[FAIL] $Message" -ForegroundColor Red
}

function Invoke-SmokeStep {
    param(
        [string]$Name,
        [scriptblock]$Action
    )

    Write-StepHeader $Name
    try {
        & $Action
        Write-StepOk $Name
    } catch {
        $detail = $_.Exception.Message
        Write-StepFail "$Name — $detail"
        $script:FailedSteps.Add($Name)
    }
}

function Invoke-PythonCommand {
    param([string]$CommandLine)

    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = "python"
    $psi.Arguments = $CommandLine
    $psi.WorkingDirectory = $root
    $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.CreateNoWindow = $true

    $proc = [System.Diagnostics.Process]::Start($psi)
    # stderr 를 먼저 비동기 수집 — stdout ReadToEnd 중 stderr 버퍼 포화 데드락(고전 .NET 함정) 방지.
    $stderrTask = $proc.StandardError.ReadToEndAsync()
    $stdout = $proc.StandardOutput.ReadToEnd()
    $stderr = $stderrTask.Result
    $proc.WaitForExit()

    if ($stdout) { Write-Host $stdout }
    if ($stderr) { Write-Host $stderr -ForegroundColor DarkGray }

    if ($proc.ExitCode -ne 0) {
        throw "python $CommandLine (exit $($proc.ExitCode))"
    }
}

# 걸린 단계가 있으면 그 자리에서 끝낸다 — 뒤 단계를 기다릴 까닭이 없다.
function Exit-IfStepsFailed {
    if ($script:FailedSteps.Count -eq 0) { return }
    Write-Host ""
    Write-Host "=== PRE-PUSH SMOKE FAILED ===" -ForegroundColor Red
    Write-Host "Failed steps:"
    foreach ($step in $script:FailedSteps) {
        Write-Host "  - $step" -ForegroundColor Red
    }
    exit 1
}

Write-Host "FOMS pre-push smoke" -ForegroundColor Cyan
Write-Host "Root: $root"
$forceFull = ($Full -or $env:FOMS_SMOKE_FULL -eq '1')
Write-Host "Mode: $(if ($forceFull) { 'Full (whole suite + harness, no picking)' } else { 'Default (rule tests first, then picked tests)' })$(if ($Visual) { ' + Visual regression' })$(if ($PerfGate) { ' + Staging perf gate' })"

# Test env (matches .github/workflows/ci.yml test job)
$env:DATABASE_URL = "sqlite:///:memory:"
$env:SECRET_KEY = "ci-secret-key"
$env:FLASK_ENV = "testing"

# 규칙 검사 먼저(2026-12-22, 설계서 docs/specs/2026-12-22-push-faster_SPEC.md §2.1) — 머리에 `# smoke-select: rule-first` 를
# 단 시험이다. 열흘 동안의 푸시 실패 60번 가운데 32번이 이 검사였는데, 12-22 에는 평균 12분 뒤에야 알려 줬다.
# --noconftest 라 앱을 켜지 않고, 큰 시험 줄(tests/_big_run_lock.py)에도 서지 않는다.
$selectScript = Join-Path $root "tools\harness\smoke_select.py"
$ruleTests = @()
$docsOnly = $false
if (Test-Path $selectScript) {
    $prevErrorAction = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $ruleOut = @(& python tools/harness/smoke_select.py --rule-first)
    if ($LASTEXITCODE -eq 0) {
        $ruleTests = @($ruleOut | ForEach-Object { "$_".Trim() } | Where-Object { $_ -match '^tests/.+\.py$' })
        # 문서만 바뀐 푸시라고 고르기 도구가 알리면 앱 켜 보기와 ruff 를 건너뛴다(손으로 전체를 돌릴 때는 건너뛰지 않는다).
        $docsOnly = (-not $forceFull -and -not $Visual -and @($ruleOut | Where-Object { "$_".StartsWith("# docs-only") }).Count -gt 0)
    }
    $ErrorActionPreference = $prevErrorAction
}
if ($Stage -ne 'tests') {
if ($ruleTests.Count -gt 0) {
    Invoke-SmokeStep -Name "규칙 검사 먼저 ($($ruleTests.Count)개 파일: 파일 · 함수 길이, 상태 문서 글자 수, 불러오기 규칙)" -Action {
        Invoke-PythonCommand ("-m pytest -q -p no:playwright --noconftest -n 2 --dist loadfile " + ($ruleTests -join " "))
    }
    Exit-IfStepsFailed
} elseif ($Stage -eq 'rules') {
    # 시험 단계는 규칙 시험이 여기서 통과했다고 보고 뺀다. 여기서 못 돌았으면 멈춰야 아무도 안 돈 채 올라가지 않는다.
    Write-Host "규칙 검사 목록을 얻지 못해 멈춥니다. 잠시 뒤 다시 부르세요." -ForegroundColor Red
    exit 1
} else {
    Write-StepSkip "규칙 검사 목록을 못 얻었다 — 아래에서 다른 시험과 함께 돈다"
}

$visualStaleScript = Join-Path $root "scripts\ops\visual_baseline_stale.py"
$visualGateRequired = $false

if (Test-Path $visualStaleScript) {
    Write-StepHeader "Visual-affecting change gate (CSS/templates/static)"
    $prevErrorAction = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $sinceRef = ""
    $remoteDeploy = (& git rev-parse --verify origin/deploy 2>$null)
    if ($LASTEXITCODE -eq 0) {
        $sinceRef = "origin/deploy"
    }

    $listArgs = @("scripts/ops/visual_baseline_stale.py", "--list-visual-affecting-changes")
    if ($sinceRef) {
        $listArgs += @("--since-ref", $sinceRef)
    }
    & python @listArgs 2>&1 | ForEach-Object {
        Write-Host "  visual change: $_" -ForegroundColor Yellow
        $visualGateRequired = $true
    }
    if ($LASTEXITCODE -eq 1) {
        $visualGateRequired = $true
    } else {
        Write-StepOk "No pending visual-affecting path changes detected"
    }

    # win32 그림 기준이 낡았는지는 그림을 견주는 -Visual 에서만 본다(18초 걸린다. 2026-12-22 전에는 푸시마다 돌며 안내 글만 찍었다).
    if ($Visual) {
        & python scripts/ops/visual_baseline_stale.py --check-win32-vs-sources 2>&1 | ForEach-Object {
            Write-Host "  $_" -ForegroundColor Yellow
        }
        if ($LASTEXITCODE -eq 1) {
            Write-Host "[WARN] win32 baselines older than visual sources — -Visual must pass after --update-snapshots" -ForegroundColor Yellow
        } else {
            Write-StepOk "win32 baselines fresh vs visual sources"
        }
    }

    if ($visualGateRequired -and -not $Visual) {
        Write-StepSkip "Visual-affecting files changed — default gate uses test_p1_mockup_* structural tests (not PNG -Visual)"
        Write-Host "  Optional full PNG regression: powershell -NoProfile -File scripts/ops/pre_push_smoke.ps1 -Visual" -ForegroundColor DarkGray
    } elseif ($visualGateRequired -and $Visual) {
        Write-StepOk "Visual-affecting changes present; -Visual enabled"
    }
    $ErrorActionPreference = $prevErrorAction
} else {
    Write-StepSkip "scripts/ops/visual_baseline_stale.py not found"
}

if ($docsOnly) {
    Write-StepSkip "문서만 바뀌었다 — 앱 켜 보기와 ruff 는 건너뛴다"
} else {
    Invoke-SmokeStep -Name "APP import (APP_OK)" -Action {
        Invoke-PythonCommand '-c "import app; print(''APP_OK'')"'
    }
}

$ssotPath = Join-Path $root "tools\design\ssot_lint.py"
if (Test-Path $ssotPath) {
    Invoke-SmokeStep -Name "Design SSOT lint" -Action {
        Invoke-PythonCommand "tools/design/ssot_lint.py docs/design"
    }
} else {
    Write-StepSkip "tools/design/ssot_lint.py not found"
}

# ruff(2026-12-09) — CI(.github/workflows/ci.yml 의 "Run ruff" 스텝)와 같은 명령 · 같은 범위(`python -m ruff check .`, 설정 ruff.toml).
# 판은 pyproject.toml 에 고정돼 있다. 깔린 판이 다르면 CI 와 다른 답이 나오므로 여기서 멈춘다.
if (-not $docsOnly) {
    Invoke-SmokeStep -Name "ruff (안 쓰는 코드 · 없는 이름, CI 와 같은 명령)" -Action {
        try {
            Invoke-PythonCommand "-m ruff --version"
        } catch {
            throw "ruff 가 없다 — uv pip install --system --group dev"
        }
        $devList = Join-Path $root "pyproject.toml"
        if (Test-Path $devList) {
            $pin = Select-String -Path $devList -Pattern '"(ruff==([0-9.]+))"' | Select-Object -First 1
            $installed = "$(& python -m ruff --version)".Trim()
            if ($pin -and $installed -ne "ruff $($pin.Matches[0].Groups[2].Value)") {
                throw "깔린 판($installed)이 pyproject.toml($($pin.Matches[0].Groups[1].Value))와 다르다 — uv pip install --system --group dev"
            }
        }
        Invoke-PythonCommand "-m ruff check ."
    }
}

# 화면 코드(frontend/)의 타입 확인과 빌드. 고친 것이 없으면 바로 끝난다. 뒤의 브라우저 시험이 이 결과를 쓴다.
Invoke-SmokeStep -Name "화면 코드 빌드 (TypeScript · Vite)" -Action {
    Invoke-PythonCommand "tools/ops/build_frontend.py"
}

# 여기까지 하나라도 걸렸으면 큰 시험 줄을 서기 전에 멈춘다.
Exit-IfStepsFailed
if ($Stage -eq 'rules') {
    Write-Host "=== 규칙 검사 통과 — 고른 시험은 차례가 오면 돈다 ===" -ForegroundColor Green
    exit 0
}
}

# 시험 고르기(설계서 docs/specs/2026-12-22-push-faster_SPEC.md §2.2, 처음 만든 것은 2026-12-09).
# tools/harness/smoke_select.py 가 바뀐 파일(origin/deploy 이후 + 커밋 안 한 것)에 닿는 시험만 고른다. 모든 화면에 닿는 파일
# (models.py · app.py · 설치 목록 · foms/platform …)이 바뀌었으면 앱 시험을 전부 고른다. 고르는 규칙은 그 파일 머리에 있다.
# 출력 규약: exit 0 + `#` 아닌 줄 = 시험 파일 경로 / exit 1 + `FULL: <이유>` = 고르지 못했다(git · 도구 고장).
# -Full · FOMS_SMOKE_FULL=1 · -Visual 이면 고르지 않고 옛 전체 길을 그대로 돈다. 푸시 뒤 CI 는 여전히 전체를 돈다.
# `# --maxfail=1` 로 시작하는 줄은 "오래 도는 묶음이니 하나 깨지면 거기서 멈추라"는 뜻이다. 전체 길은 늘 그렇게 돈다.
$pickedTests = @()
$stopAtFirst = ""
$fullReason = ""
if ($forceFull) {
    $fullReason = if ($Full) { "-Full" } else { "FOMS_SMOKE_FULL=1" }
} elseif ($Visual) {
    $fullReason = "-Visual"
} elseif (-not (Test-Path $selectScript)) {
    $fullReason = "tools/harness/smoke_select.py 없음"
} else {
    $prevErrorAction = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    # stdout 만 받는다 — stderr(파이썬 경고 · 오류 글)는 목록에 섞이지 않고 화면에 그대로 보인다.
    $selectOut = @(& python tools/harness/smoke_select.py --since-ref origin/deploy)
    $selectExit = $LASTEXITCODE
    $ErrorActionPreference = $prevErrorAction
    $selectLines = @($selectOut | ForEach-Object { "$_".Trim() } | Where-Object { $_ })
    if ($selectExit -eq 0) {
        # 시험 경로 꼴(tests/....py)인 줄만 시험이다. `#` 줄은 설명이라 출력만 한다.
        $pickedTests = @($selectLines | Where-Object { $_ -match '^tests/.+\.py$' })
        $selectLines | Where-Object { $_.StartsWith("#") } | ForEach-Object { Write-Host "  $_" -ForegroundColor DarkGray }
        if (@($selectLines | Where-Object { $_.StartsWith("# --maxfail=1") }).Count -gt 0) { $stopAtFirst = " --maxfail=1" }
        if ($pickedTests.Count -eq 0) { $fullReason = "smoke_select 가 시험을 하나도 안 골랐다" }
    } else {
        $fullLine = $selectLines | Where-Object { $_.StartsWith("FULL:") } | Select-Object -First 1
        $fullReason = if ($fullLine) { $fullLine.Substring(5).Trim() } else { "smoke_select 실패(exit $selectExit): " + (($selectLines | Select-Object -First 2) -join " / ") }
    }
}
if ($fullReason) {
    Write-Host "  [시험 고르기] 전체로 돈다 — $fullReason" -ForegroundColor Yellow
} else {
    $pickedTests = @($pickedTests | Where-Object { $ruleTests -notcontains $_ })  # 규칙 시험은 위에서 이미 통과했다
    Write-Host "  [시험 고르기] 고른 시험 $($pickedTests.Count)개 파일만 돈다(전체는 푸시 뒤 CI 가 돈다)" -ForegroundColor Cyan
}

# 게이트 범위: 손으로 적은 목록을 쓰지 않는다(2026-09-22 에는 전체 스위트로, 2026-12-09 부터는 도구가 매번 새로 고른 것으로).
#
# 손으로 고른 목록은 반드시 낡는다 — 이 저장소가 이미 세 번 당했다(CI-VISUAL-01 등재 목록이
# 낡아 red 가 2주 반 살았고, as_timeline 호출부 명단이 4커밋 연속 red 를 냈고,
# CI-PROMOTE-01 base 필터 구멍으로 운영 사고 3건이 났다).
#
# 2026-09-22 계측(12코어): 33타깃 직렬 130초로 379개를 보던 게이트가, `-n auto --dist loadfile`
# 로는 104초에 10,204개를 본다. 같은 시간에 27배를 보는 셈이다. 그리고 그 시점의 CI red 20건은
# **전부** 타깃 배열 밖 파일이었다 — 목록이 좁아서 못 잡은 것이지, 게이트가 느려서가 아니었다.
#
# 분할이 loadfile 인 이유는 CI-XDIST-01 과 같다: 같은 파일의 테스트를 한 워커에 머물게 해
# 모듈 스코프 fixture 가 워커 경계에서 갈리지 않게 한다.
# 큰 시험 줄 서기(2026-11-07) — pytest 가 컴퓨터 전체에서 큰 실행을 하나씩 돌린다(tests/_big_run_lock.py).
# 푸시 시험은 창에서 따로 돌린 시험보다 먼저 간다(2026-12-22, FOMS_PYTEST_PUSH_RUN). 고른 파일이 8개 이하면 일꾼을 나누지 않는다 —
# 한 프로세스로 도는 시험은 줄을 서지 않는다(문서만 고친 푸시가 여기에 든다).
# 이 스크립트는 pytest 출력을 끝날 때 한꺼번에 보이므로, 기다릴 수 있다는 것을 미리 알린다.
# 일꾼 수(2026-11-29 계측, 설계서 docs/specs/2026-11-29-push-speed_SPEC.md): 12코어 · 32GB 에서 전체 스위트가
# -n 4 = 262초, -n 8 = 203초(남은 메모리 12GB 로 문제없음). 겹침은 위 줄 서기가 막으므로 smoke 는 8개로 돈다 —
# 사용자 환경값 PYTEST_XDIST_AUTO_NUM_WORKERS(4)보다 앞선다. 메모리가 모자란 PC 는 FOMS_SMOKE_WORKERS 로 낮춘다.
$smokeWorkers = if ($env:FOMS_SMOKE_WORKERS) { $env:FOMS_SMOKE_WORKERS } else { "8" }
$env:PYTEST_XDIST_AUTO_NUM_WORKERS = $smokeWorkers
$splitWork = ($fullReason -or $pickedTests.Count -gt 8)
if ($fullReason -or $pickedTests.Count -gt 0) {
    Write-Host "  pytest $(if ($splitWork) { "일꾼 $smokeWorkers 개(-n auto)" } else { '한 프로세스 — 줄을 서지 않는다' })" -ForegroundColor DarkGray
}
$bigRunInfo = Join-Path $env:TEMP "foms_pytest_big_run.json"
if ($splitWork -and $env:FOMS_PYTEST_NO_LOCK -ne '1' -and (Test-Path $bigRunInfo)) {
    try {
        $holder = Get-Content $bigRunInfo -Raw -Encoding UTF8 | ConvertFrom-Json
        if (Get-Process -Id $holder.pid -ErrorAction SilentlyContinue) {
            Write-Host "  [줄 서기] 다른 창의 큰 시험이 도는 중(PID $($holder.pid) · $($holder.cwd) · $($holder.started) 시작) — 끝나면 이어서 시작합니다." -ForegroundColor Yellow
        }
    } catch {}
}

$env:FOMS_PYTEST_PUSH_RUN = "1"
if (-not $fullReason -and $pickedTests.Count -eq 0) {
    Write-StepSkip "더 돌릴 시험이 없다 — 닿는 시험은 위 규칙 검사가 전부다"
} elseif (-not $fullReason) {
    # 목록은 파일로 넘긴다 — 앱 시험 전부(2천 개 남짓)면 11만 자라 명령 줄(32,767자)에 안 들어간다.
    $pickedList = Join-Path $env:TEMP "foms_smoke_tests_$PID.txt"
    [System.IO.File]::WriteAllLines($pickedList, [string[]]$pickedTests)
    Invoke-SmokeStep -Name "[LEAN] 고른 시험 $($pickedTests.Count)개 파일만 (smoke_select)" -Action {
        Invoke-PythonCommand "tools/harness/pytest_from_list.py `"$pickedList`" -q -p no:playwright$(if ($splitWork) { ' -n auto --dist loadfile' })$stopAtFirst"
    }
    Remove-Item $pickedList -ErrorAction SilentlyContinue
} else {
    Invoke-SmokeStep -Name "Pytest 전체 스위트 (visual·harness 제외, -n auto)" -Action {
        Invoke-PythonCommand "-m pytest -q --ignore=tests/visual --ignore=tests/harness -p no:playwright -n auto --dist loadfile --maxfail=1"
    }
    Exit-IfStepsFailed

    # tests/visual 은 목록 없이 통째로 돌린다. 브라우저 픽스처(page/browser/context)를 쓰는
    # 테스트는 tests/visual/conftest.py 의 pytest_collection_modifyitems 가 skip 으로 떨어뜨린다
    # — 예전처럼 "브라우저 없이 도는 파일" 목록을 손으로 유지하지 않는다.
    Invoke-SmokeStep -Name "Pytest UI 구조 (tests/visual, 브라우저 테스트는 skip)" -Action {
        Invoke-PythonCommand "-m pytest -q tests/visual -p no:playwright -n auto --dist loadfile --maxfail=1"
    }
    Exit-IfStepsFailed

    # tests/harness 도 돈다(2026-11-29). 이 전체 길은 -Full · FOMS_SMOKE_FULL=1 · -Visual 이거나
    # smoke_select 가 고르지 못한(FULL — git · 도구 고장) 경우다.
    Invoke-SmokeStep -Name "Pytest 하네스 (tests/harness)" -Action {
        Invoke-PythonCommand "-m pytest -q tests/harness -p no:playwright -n auto --dist loadfile --maxfail=1"
    }
}
# 이 창에서 뒤이어 따로 돌리는 시험까지 푸시로 대접받지 않게 지운다.
Remove-Item Env:FOMS_PYTEST_PUSH_RUN -ErrorAction SilentlyContinue

if ($Visual) {
    # Local-only Playwright visual regression. CI ignores tests/visual and uses
    # linux baselines, so this never gates CI; it catches local win32 drift.
    & python -c "import playwright" 2>$null
    $playwrightOk = ($LASTEXITCODE -eq 0)

    if (-not $playwrightOk) {
        Write-StepSkip "Visual regression — playwright not installed (optional; structural tests already ran)"
    } else {
        if (-not (Test-Path "C:\tmp")) {
            New-Item -ItemType Directory -Path "C:\tmp" -Force | Out-Null
        }
        Invoke-SmokeStep -Name "Visual regression (tests/visual, win32 baselines, local only)" -Action {
            # File-backed SQLite so the Playwright live-server fixture shares state.
            $env:TEMP = "C:\tmp"
            $env:TMP = "C:\tmp"
            $env:DATABASE_URL = "sqlite:///tests/visual/visual_local.sqlite"
            # Drop committed/stale DB before pytest (OneDrive locks; conftest also resets).
            $visualDb = Join-Path $root "tests\visual\visual_local.sqlite"
            Remove-Item -Force $visualDb -ErrorAction SilentlyContinue
            Get-ChildItem -Path (Join-Path $root "tests\visual") -Filter "visual_local.sqlite*" -ErrorAction SilentlyContinue |
                Remove-Item -Force -ErrorAction SilentlyContinue
            Invoke-PythonCommand "-m pytest tests/visual -q"
        }
    }
}

# Staging perf gate — 배포 후 검증 도구라 pre-push 기본에는 안 낀다(-PerfGate 로만 실행).
# 사용 시점: deploy 푸쉬·배포 완료 후 검증 / production 승격 직전 필수.
# env 크리덴셜(FOMS_STAGING_USERNAME/PASSWORD) 없으면 게이트가 exit 2 → SKIP 표기(실패 아님).
if ($PerfGate) {
    Write-StepHeader "Staging perf gate (deploy 후 검증 / 승격 전 필수)"
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = "python"
    $psi.Arguments = "tools/perf/staging_perf_gate.py"
    $psi.WorkingDirectory = $root
    $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.CreateNoWindow = $true
    $proc = [System.Diagnostics.Process]::Start($psi)
    # stderr 를 먼저 비동기 수집 — stdout ReadToEnd 중 stderr 버퍼 포화 데드락(고전 .NET 함정) 방지.
    $stderrTask = $proc.StandardError.ReadToEndAsync()
    $stdout = $proc.StandardOutput.ReadToEnd()
    $stderr = $stderrTask.Result
    $proc.WaitForExit()
    if ($stdout) { Write-Host $stdout }
    if ($stderr) { Write-Host $stderr -ForegroundColor DarkGray }
    if ($proc.ExitCode -eq 2) {
        Write-StepSkip "Staging perf gate — 크리덴셜 부재/로그인 실패로 스킵(실패 아님)"
    } elseif ($proc.ExitCode -ne 0) {
        Write-StepFail "Staging perf gate — 예산 초과(exit $($proc.ExitCode)) → 승격 차단"
        $script:FailedSteps.Add("Staging perf gate")
    } else {
        Write-StepOk "Staging perf gate"
    }
}

Exit-IfStepsFailed
Write-Host ""
Write-Host "=== PRE-PUSH SMOKE PASSED ===" -ForegroundColor Green
exit 0
