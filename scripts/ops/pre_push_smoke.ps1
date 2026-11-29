<#
.SYNOPSIS
  Fast local smoke checks before pushing to deploy/main (mirrors CI test job subset).

.DESCRIPTION
  Target runtime: ~2-3 minutes. Sets in-memory SQLite test env and runs import,
  harness verify, design SSOT lint, inventory regeneration, the FULL pytest
  suite and tests/harness in parallel (8 workers). There is no curated target list —
  curated lists go stale. Does NOT run on git push automatically — run manually.

.PARAMETER Full
  Skips the docs-only fast path. tests/harness now runs in the default run too
  (2026-11-29 — CI red from AI_STATUS budget and file-size ratchets slipped past).

.PARAMETER Visual
  Local-only Playwright visual regression (tests/visual, win32 baselines).
  Requires `pip install playwright; playwright install chromium`. Skipped with a
  notice when playwright is missing. CI is unaffected (CI ignores tests/visual);
  baselines are platform-specific so do not regenerate linux baselines here.
  Combine with the default run or -Full.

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
    [switch]$PerfGate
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

Write-Host "FOMS pre-push smoke" -ForegroundColor Cyan
Write-Host "Root: $root"
Write-Host "Mode: $(if ($Full) { 'Full (+harness)' } else { 'Default (full suite, no harness)' })$(if ($Visual) { ' + Visual regression' })$(if ($PerfGate) { ' + Staging perf gate' })"

$visualStaleScript = Join-Path $root "scripts\ops\visual_baseline_stale.py"
$visualGateRequired = $false
$win32BaselineStale = $false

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

    & python scripts/ops/visual_baseline_stale.py --check-win32-vs-sources 2>&1 | ForEach-Object {
        Write-Host "  $_" -ForegroundColor Yellow
    }
    if ($LASTEXITCODE -eq 1) {
        $win32BaselineStale = $true
        if (-not $Visual) {
            Write-StepSkip "win32 baseline stale vs CSS/templates — PNG gate skipped (structural tests only; see PRE_PUSH_SMOKE.md)"
        } else {
            Write-Host "[WARN] win32 baselines older than visual sources — -Visual must pass after --update-snapshots" -ForegroundColor Yellow
        }
    } else {
        Write-StepOk "win32 baselines fresh vs visual sources"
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

# Test env (matches .github/workflows/ci.yml test job)
$env:DATABASE_URL = "sqlite:///:memory:"
$env:SECRET_KEY = "ci-secret-key"
$env:FLASK_ENV = "testing"

Invoke-SmokeStep -Name "APP import (APP_OK)" -Action {
    Invoke-PythonCommand '-c "import app; print(''APP_OK'')"'
}

$verifyPath = Join-Path $root "tools\harness\verify_result.py"
if (Test-Path $verifyPath) {
    Invoke-SmokeStep -Name "Harness verify_result.py" -Action {
        Invoke-PythonCommand "tools/harness/verify_result.py --json"
    }
} else {
    Write-StepSkip "tools/harness/verify_result.py not found"
}

$ssotPath = Join-Path $root "tools\design\ssot_lint.py"
if (Test-Path $ssotPath) {
    Invoke-SmokeStep -Name "Design SSOT lint" -Action {
        Invoke-PythonCommand "tools/design/ssot_lint.py docs/design"
    }
} else {
    Write-StepSkip "tools/design/ssot_lint.py not found"
}

# 문서만 바뀐 푸시의 빠른 길(2026-11-07, docs/specs/2026-11-07-test-run-speed_SPEC.md §2.2).
# docs/**/*.md 만 바뀌었으면 전체 스위트 대신 docs 를 읽는 시험 파일만 돈다(목록은 도구가 매번 찾는다).
# -Full · -Visual 이면 쓰지 않는다. 푸시 뒤 CI 는 여전히 전체를 돈다.
$docsOnlyTests = @()
$docsOnlyScript = Join-Path $root "tools\harness\smoke_docs_only.py"
if (-not $Full -and -not $Visual -and (Test-Path $docsOnlyScript)) {
    $prevErrorAction = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $docsOnlyOut = & python tools/harness/smoke_docs_only.py --since-ref origin/deploy 2>$null
    if ($LASTEXITCODE -eq 0 -and $docsOnlyOut) {
        $docsOnlyTests = @($docsOnlyOut | Where-Object { $_ })
    }
    $ErrorActionPreference = $prevErrorAction
}

# 인벤토리 자동 재생성 — 사람이 재생성 명령 5개를 기억할 필요를 없앤다.
# 생성물이 낡으면 계약 테스트가 red 를 내는데(test_inventory_matches_fresh_scan 등),
# 2026-09 CI red 의 반복 원인이었다. 탐지는 아래 전체 스위트가 하고, 여기서는 먼저 고쳐 둔다.
# 줄번호만 밀린 무의미한 변화는 도구가 되돌리므로 커밋이 더러워지지 않는다(도구 docstring 참조).
$refreshPath = Join-Path $root "tools/harness/refresh_inventories.py"
if ($docsOnlyTests.Count -gt 0) {
    Write-StepSkip "문서만 바뀜 — 인벤토리 재생성 건너뜀(코드에서 만드는 파일이라 바뀔 것이 없다)"
} elseif (Test-Path $refreshPath) {
    Write-StepHeader "인벤토리 자동 재생성 (docs/harness/*.json)"
    & python tools/harness/refresh_inventories.py 2>&1 | ForEach-Object { Write-Host "  $_" }
} else {
    Write-StepSkip "tools/harness/refresh_inventories.py not found"
}

# 게이트 범위: 타깃 배열을 없애고 전체 스위트를 돌린다.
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
# 큰 시험 줄 서기(2026-11-07, §2.1) — pytest 가 컴퓨터 전체에서 큰 실행을 하나씩 돌린다(tests/_big_run_lock.py).
# 이 스크립트는 pytest 출력을 끝날 때 한꺼번에 보이므로, 기다릴 수 있다는 것을 미리 알린다.
# 일꾼 수(2026-11-29 계측, 설계서 docs/specs/2026-11-29-push-speed_SPEC.md): 12코어 · 32GB 에서 전체 스위트가
# -n 4 = 262초, -n 8 = 203초(남은 메모리 12GB 로 문제없음). 겹침은 위 줄 서기가 막으므로 smoke 는 8개로 돈다 —
# 사용자 환경값 PYTEST_XDIST_AUTO_NUM_WORKERS(4)보다 앞선다. 메모리가 모자란 PC 는 FOMS_SMOKE_WORKERS 로 낮춘다.
$smokeWorkers = if ($env:FOMS_SMOKE_WORKERS) { $env:FOMS_SMOKE_WORKERS } else { "8" }
$env:PYTEST_XDIST_AUTO_NUM_WORKERS = $smokeWorkers
Write-Host "  pytest 일꾼 $smokeWorkers 개(-n auto)" -ForegroundColor DarkGray
$bigRunInfo = Join-Path $env:TEMP "foms_pytest_big_run.json"
if (Test-Path $bigRunInfo) {
    try {
        $holder = Get-Content $bigRunInfo -Raw -Encoding UTF8 | ConvertFrom-Json
        if (Get-Process -Id $holder.pid -ErrorAction SilentlyContinue) {
            Write-Host "  [줄 서기] 다른 창의 큰 시험이 도는 중(PID $($holder.pid) · $($holder.cwd) · $($holder.started) 시작) — 끝나면 이어서 시작합니다." -ForegroundColor Yellow
        }
    } catch {}
}

if ($docsOnlyTests.Count -gt 0) {
    Invoke-SmokeStep -Name "[FAST] 문서만 바뀜 — 문서를 읽는 시험 $($docsOnlyTests.Count)개 파일만" -Action {
        Invoke-PythonCommand ("-m pytest -q -p no:playwright -n auto --dist loadfile " + ($docsOnlyTests -join " "))
    }
} else {
    Invoke-SmokeStep -Name "Pytest 전체 스위트 (visual·harness 제외, -n auto)" -Action {
        Invoke-PythonCommand "-m pytest -q --ignore=tests/visual --ignore=tests/harness -p no:playwright -n auto --dist loadfile"
    }

    # tests/visual 은 목록 없이 통째로 돌린다. 브라우저 픽스처(page/browser/context)를 쓰는
    # 테스트는 tests/visual/conftest.py 의 pytest_collection_modifyitems 가 skip 으로 떨어뜨린다
    # — 예전처럼 "브라우저 없이 도는 파일" 목록을 손으로 유지하지 않는다.
    Invoke-SmokeStep -Name "Pytest UI 구조 (tests/visual, 브라우저 테스트는 skip)" -Action {
        Invoke-PythonCommand "-m pytest -q tests/visual -p no:playwright -n auto --dist loadfile"
    }

    # tests/harness 도 기본으로 돈다(2026-11-29 — 예전엔 118초라 -Full 에만 있었다. 지금 약 50초).
    # 빠진 동안 AI_STATUS 4,000자 예산 · 500줄 래칫이 CI 에서야 깨져 올림을 한 번 더 했다(설계서 §2).
    # 문서만 바뀐 빠른 길은 문서를 읽는 하네스 시험을 이미 고른다(smoke_docs_only.py).
    Invoke-SmokeStep -Name "Pytest 하네스 (tests/harness)" -Action {
        Invoke-PythonCommand "-m pytest -q tests/harness -p no:playwright -n auto --dist loadfile"
    }
}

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

Write-Host ""
if ($script:FailedSteps.Count -gt 0) {
    Write-Host "=== PRE-PUSH SMOKE FAILED ===" -ForegroundColor Red
    Write-Host "Failed steps:"
    foreach ($step in $script:FailedSteps) {
        Write-Host "  - $step" -ForegroundColor Red
    }
    exit 1
}

Write-Host "=== PRE-PUSH SMOKE PASSED ===" -ForegroundColor Green
exit 0
