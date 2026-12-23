"""PTC (Physical Tree Convergence) contract gates per
`docs/plans/2026-04-16-strict-final-canonical-tree-physical-tree-code-convergence-plan.md`.

Uses **committed** tree (``git ls-tree HEAD`` / ``git ls-files``) for root and ``data/`` policy.
See ``docs/specs/2026-04-07-repo-structure-governance_SPEC.md`` §2.6.1–2.6.2.
Runtime/common rationale: ``docs/context/PTC_RUNTIME_COMMON_INVENTORY.md``.

File name is ``test_*.py`` so ``pytest tests`` collects these gates (unlike ``foms_namespace_surface_tests.py``).
"""

from __future__ import annotations

import subprocess
from pathlib import Path

# Three levels below repo root: tests/contracts/runtime/
_REPO_ROOT = Path(__file__).resolve().parents[3]

# §2.6.1 Final root allowlist (exact set; dual-spec lock)
_PTC_ROOT_ALLOWLIST: frozenset[str] = frozenset(
    {
        ".claude",
        # 2026-11-30 걷어내기 3차: `.cursor` 는 훅 · 규칙 삭제와 스킬 이사로 추적 파일이 없어졌다.
        ".github",
        ".vscode",
        # 2026-12-10: 공장 태블릿 안드로이드 앱(펜 진단 · ERP 껍데기). 서버 이미지에는
        # .dockerignore 로 빠진다.
        "android",
        "data",
        "docs",
        "foms",
        # 2026-12-23: 화면 코드(TypeScript) 소스와 그 빌드 설정(package.json · tsconfig.json · vite.config.mjs …)
        "frontend",
        "migrations",
        "SCheduler",
        "scripts",
        "static",
        "templates",
        "tests",
        "tools",
        ".dockerignore",
        # 2026-09-07: 두 번째 개발자 부팅 경로(검토 보고서 ④ 지금 7번). 키 이름만 담고
        # 값은 없다 — README 3단계가 이 파일을 복사해 채우라고 지시한다.
        ".env.example",
        ".gcloudignore",
        ".gitattributes",
        ".gitignore",
        ".mcp.json",
        ".npmrc",
        ".python-version",
        "AGENTS.md",
        "alembic.ini",
        "app.py",
        "CLAUDE.md",
        "db.py",
        "Dockerfile",
        "models.py",
        "package-lock.json",
        "package.json",
        "Procfile",
        # CI-PYTEST-01: pytest 설정 SSOT (2026-08-26 신설)
        "pytest.ini",
        "predeploy.sh",
        "README.md",
        "railway.toml",
        "railway-worker.toml",
        "railway-cron.toml",
        "railway-domain-sidefx.toml",
        "requirements.txt",
        # 코드 정리 1단계(2026-12-06): 개발 도구 목록과 ruff 설정
        "requirements-dev.txt",
        "ruff.toml",
        "run.py",
        "start.sh",
        "tsconfig.json",
        "vite.config.mjs",
        "wdcalculator_db.py",
        "wdcalculator_models.py",
    }
)

# §4.5.1 static/js/runtime/
_PTC_RUNTIME_JS_ALLOWLIST: frozenset[str] = frozenset(
    {
        "blueprint-viewer-global.js",
        "column-resizer.js",
        "common_utils.js",
        "erp-mobile-shell.js",
        "erp-shell.js",
        "foms-pointer-hint-boot.js",
        # STALE-TAB-01: 열어 둔 탭이 새 배포를 알아채면 한가할 때 한 번 새로 읽는다(layout_scripts.html, 로그인 문서).
        "foms-release-watch.js",
        "foms-screen-hint-boot.js",
        "foms-shell-mode-boot.js",
        "foms-theme-boot.js",
        "foms-viewport-hint-boot.js",
        # 폰에서 뺀 넓은 창 표면을 창이 992 이상이 되면 다시 받는다(표식 wide_surface_omitted_marker.html 옆에서만 실림).
        "foms-wide-surface-recover.js",
        "layout-head-init.js",
        "layout-scripts-chat.js",
        "layout-scripts-core.js",
        # 출고 · 실측 · 지방 상차 [이미지 저장]이 함께 쓴다(태블릿 기존 앱은 서버에 잠깐 맡겼다 받는다).
        "save-image.js",
        "script.js",
        "upload-progress.js",
    }
)

# §4.5.2 foms/services/common/
_PTC_FOMS_SERVICES_COMMON_ALLOWLIST: frozenset[str] = frozenset(
    {
        "__init__.py",
        "address_ai_ops_loader.py",
        "address_converter.py",
        "address_query.py",
        "address_region.py",
        "business_calendar.py",
        "dashboard_cache.py",
        "ept_b7_profile.py",
        "erp_mine_filter.py",
        "partner_order_filter.py",
        "erp_navigation_contract.py",
        "erp_shell_http.py",
        # HB-S2a: 프래그먼트 버전 키 + 그림자 관측(렌더 전 304 의 선행 검증)
        "fragment_revalidation.py",
        "geocode_config.py",
        "html_whitespace.py",
        # PERF P3-6: jsonb 투영 공용 조각(네이버 처리 목록·정산 모집단이 같이 쓴다)
        "jsonb_projection.py",
        "map_generator.py",
        # 2026-12-20: 팀 · 사람별 보이는 메뉴 판정(설계서 2026-12-20-team-menu-choice)
        "menu_choice.py",
        # HB-S1: 테이블 단위 쓰기 버전 카운터(세션 훅 신호원, 읽는 쪽은 S2)
        "table_version_counter.py",
        # TEMPLATE-WARM-01: 부팅 때 무거운 Jinja 템플릿 선컴파일(배포 직후 첫 방문자 몫)
        "template_warm.py",
        # REQ-DIAG-01: 모든 요청 공통 구간 계측(느린 요청 로그·HTML 진단 헤더)
        "request_phase_profile.py",
        # STALE-TAB-01: 탭에 알리는 지금 릴리스(머리글 X-Foms-Release · /api/foms/release · 문서 data-foms-release)
        "release_watch.py",
    }
)

# FR20 — page-first vs API-first authoritative README.md (§2.2.3 / §2.6.3)
_PTC_FR20_PAGE_FIRST: frozenset[str] = frozenset(
    {
        "orders",
        "measurement",
        "shipment",
        "drawing",
        "production",
        "construction",
        "cs",
        "wdcalculator",
        "admin",
        "auth",
    }
)
_PTC_FR20_API_FIRST: frozenset[str] = frozenset({"channel", "files", "notifications"})


def _git_repo_root() -> Path:
    r = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=_REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return Path(r.stdout.strip()).resolve()


def _git_ls_tree_root_names(repo_root: Path) -> set[str]:
    """Tracked top-level names at HEAD (committed tree)."""
    r = subprocess.run(
        ["git", "ls-tree", "--name-only", "HEAD"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=True,
    )
    return {line.strip() for line in r.stdout.splitlines() if line.strip()}


def _git_ls_files_under(repo_root: Path, prefix: str) -> list[str]:
    r = subprocess.run(
        ["git", "ls-files", "--", prefix],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=True,
    )
    return [line.strip() for line in r.stdout.splitlines() if line.strip()]


def test_ptc_committed_root_allowlist_exact() -> None:
    """Committed root entries must match §2.6.1 exact allowlist (no extras, no omissions)."""
    root = _git_repo_root()
    actual = _git_ls_tree_root_names(root)
    assert actual == _PTC_ROOT_ALLOWLIST, (
        "committed root allowlist drift (see 2026-04-07 §2.6.1):\n"
        f"  only_in_repo={sorted(actual - _PTC_ROOT_ALLOWLIST)}\n"
        f"  missing_from_repo={sorted(_PTC_ROOT_ALLOWLIST - actual)}"
    )


def test_ptc_static_js_runtime_inventory_exact() -> None:
    """``static/js/runtime/`` must contain exactly §4.5.1 files."""
    js_dir = _REPO_ROOT / "static" / "js" / "runtime"
    assert js_dir.is_dir(), f"missing {js_dir.relative_to(_REPO_ROOT)}"
    actual = {p.name for p in js_dir.iterdir() if p.is_file()}
    assert actual == _PTC_RUNTIME_JS_ALLOWLIST, (
        "static/js/runtime/ inventory drift (PTC §4.5.1):\n"
        f"  expected={sorted(_PTC_RUNTIME_JS_ALLOWLIST)}\n"
        f"  actual={sorted(actual)}"
    )


def test_ptc_foms_services_common_inventory_exact() -> None:
    """``foms/services/common/`` must contain exactly §4.5.2 files."""
    pkg = _REPO_ROOT / "foms" / "services" / "common"
    assert pkg.is_dir(), f"missing {pkg.relative_to(_REPO_ROOT)}"
    actual = {p.name for p in pkg.iterdir() if p.is_file()}
    assert actual == _PTC_FOMS_SERVICES_COMMON_ALLOWLIST, (
        "foms/services/common/ inventory drift (PTC §4.5.2):\n"
        f"  expected={sorted(_PTC_FOMS_SERVICES_COMMON_ALLOWLIST)}\n"
        f"  actual={sorted(actual)}"
    )


def test_ptc_tracked_data_forbids_runtime_output_paths() -> None:
    """Tracked ``data/`` must not include dumps/localdb trees or ``*.db`` (§2.6.2; PTC §4.3)."""
    root = _git_repo_root()
    tracked = _git_ls_files_under(root, "data/")
    bad: list[str] = []
    for rel in tracked:
        rp = rel.replace("\\", "/")
        if rp.startswith("data/dumps/") or rp.startswith("data/localdb/"):
            bad.append(rel)
        if rp.endswith(".db"):
            bad.append(rel)
    assert not bad, "tracked data/ must not include runtime output paths:\n" + "\n".join(bad)


def test_ptc_fr20_readme_authoritative_one_per_context() -> None:
    """Each FR20 context has exactly one authoritative README (§2.2.3 / §2.6.3)."""
    missing: list[str] = []
    for ctx in sorted(_PTC_FR20_PAGE_FIRST):
        p = _REPO_ROOT / "foms" / "web" / ctx / "README.md"
        if not p.is_file():
            missing.append(str(p.relative_to(_REPO_ROOT)))
    for ctx in sorted(_PTC_FR20_API_FIRST):
        p = _REPO_ROOT / "foms" / "api" / ctx / "README.md"
        if not p.is_file():
            missing.append(str(p.relative_to(_REPO_ROOT)))
    assert not missing, "FR20 authoritative README.md missing:\n" + "\n".join(missing)


def test_ptc_fr20_readme_no_extra_static_js_wdcalculator() -> None:
    """``static/js/wdcalculator/README.md`` must be absent (FAG-B1 uniqueness gate).

    FR20 authoritative home for wdcalculator is ``foms/web/wdcalculator/README.md``.
    The static-JS chunk map was relocated to ``docs/context/wdcalculator-static-js-chunk-map.md``.
    Any README inside ``static/js/wdcalculator/`` would create a duplicate FR20 home.
    """
    forbidden = _REPO_ROOT / "static" / "js" / "wdcalculator" / "README.md"
    assert not forbidden.exists(), (
        "Duplicate FR20 README found: static/js/wdcalculator/README.md must be absent. "
        "Chunk map technical doc belongs in docs/context/wdcalculator-static-js-chunk-map.md "
        "(FAG-B1 §3.3 uniqueness lock)."
    )


def test_ptc_fr20_chunk_map_doc_present() -> None:
    """``docs/context/wdcalculator-static-js-chunk-map.md`` must exist (FAG-B1 relocation gate).

    The chunk map was relocated from ``static/js/wdcalculator/README.md``.
    """
    chunk_map = _REPO_ROOT / "docs" / "context" / "wdcalculator-static-js-chunk-map.md"
    assert chunk_map.is_file(), (
        "Missing docs/context/wdcalculator-static-js-chunk-map.md — "
        "chunk map must be present after FAG-B1 relocation."
    )
