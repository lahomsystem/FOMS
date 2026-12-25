"""TEMPLATE-WARM-01: 부팅 선컴파일 계약.

Jinja 컴파일은 프로세스마다 첫 렌더 1회다 — 그 값을 사람이 기다리는 자리에서 부팅으로
옮긴다. 여기서 지키는 것 넷: 실제로 캐시에 들어가는가, 목록이 실재하는 템플릿인가,
없는 이름이 부팅을 깨지 않는가, 예산이 실제로 자르는가.
"""

import os
from pathlib import Path

import app as app_module
from foms.platform import area_switch
from foms.services.common.template_warm import (
    WARM_TEMPLATES,
    names_to_warm,
    warm_templates,
)

from tests.support import board_paths, history_paths

_REPO_ROOT = Path(__file__).resolve().parents[2]
#: 앱이 뜰 때 데우는 줄.
_CALL = "warm_templates(app, names_to_warm(area_switch.in_use(app)))"


def test_warm_templates_compiles_and_caches() -> None:
    """데운 템플릿은 Jinja 캐시에 들어가고, 두 번째 조회는 사실상 0이다."""
    flask_app = app_module.app
    env = flask_app.jinja_env
    env.cache.clear()  # type: ignore[union-attr]

    warmed = warm_templates(flask_app, ["admin/naver_workbench.html"])

    assert [name for name, _ in warmed] == ["admin/naver_workbench.html"]
    # 캐시에 실제로 있는지 — 없으면 워밍이 아무 일도 안 한 것이다.
    import time

    t0 = time.perf_counter()
    env.get_template("admin/naver_workbench.html")
    second_ms = (time.perf_counter() - t0) * 1000.0
    assert second_ms < 5.0, f"두 번째 조회가 {second_ms:.1f}ms — 캐시가 안 먹었다"


def test_warm_list_names_exist_on_disk() -> None:
    """목록이 옛 경로를 들고 있으면 워밍이 조용히 아무것도 안 한다."""
    missing = [
        name for name in WARM_TEMPLATES
        if not (_REPO_ROOT / "templates" / name).is_file()
    ]
    assert not missing, f"templates/ 에 없는 워밍 대상: {missing}"


def test_switched_on_areas_come_first() -> None:
    """켜 둔 구역의 템플릿은 이름을 적지 않아도 데운다. 켠 구역이 없으면 옛 목록 그대로다."""
    names = names_to_warm(["completion"])
    assert {"completion/page.html", "completion/body.html"} <= set(names[:-len(WARM_TEMPLATES)])
    assert all(name.startswith("completion/") for name in names[:-len(WARM_TEMPLATES)])
    assert len(warm_templates(app_module.app, names[:-len(WARM_TEMPLATES)])) == len(names) - len(WARM_TEMPLATES)
    assert names_to_warm([]) == list(WARM_TEMPLATES)


def test_missing_template_does_not_raise() -> None:
    """워밍 실패는 무해해야 한다 — 못 데워도 첫 렌더가 그때 컴파일한다."""
    warmed = warm_templates(app_module.app, ["does/not/exist.html"])
    assert warmed == []


def test_budget_stops_after_the_first_entry() -> None:
    """예산 0 이면 첫 항목만 시도하고 나머지는 건너뛴다(부팅을 붙잡지 않는다)."""
    warmed = warm_templates(
        app_module.app,
        ["admin/naver_workbench.html", "admin/partials/naver_workbench_pane.html"],
        budget_ms=0.0,
    )
    assert len(warmed) == 1


def test_factory_warms_only_on_deployed() -> None:
    """배선이 사라지거나 dev 까지 데우면 red — 부팅 지연을 dev 에 떠넘기지 않는다."""
    source = (_REPO_ROOT / "foms/platform/app_factory.py").read_text(encoding="utf-8")
    assert _CALL in source, "app_factory 의 워밍 호출이 사라졌다"
    gate = source.split(_CALL)[0]
    tail = gate.rstrip().splitlines()[-1]
    assert "is_production or is_railway" in tail, (
        f"워밍이 배포 게이트 밖에 있다 — 직전 줄: {tail!r}")


def test_worker_children_skip_warm_via_env() -> None:
    """WORKER 자식은 HTML 을 그리지 않는다 — 감독자가 심은 env 로 워밍을 건너뛴다.

    자식 6개가 각자 워밍까지 하느라 재배포 때 rq 준비가 p50 20초 걸렸다(2026-10-01 실측).
    감독자는 앱을 import 하지 않아 env 이름을 글자로 들고 있다 — 두 글자가 갈라지면 조용히 무효.
    """
    from foms.services.common.template_warm import SKIP_ENV, warm_skipped
    from tools.ops import worker_supervisor

    assert worker_supervisor.TEMPLATE_WARM_SKIP_ENV == SKIP_ENV
    assert warm_skipped({SKIP_ENV: "1"}) is True
    assert warm_skipped({}) is False
    assert warm_skipped({SKIP_ENV: "0"}) is False

    factory = (_REPO_ROOT / "foms/platform/app_factory.py").read_text(encoding="utf-8")
    gate = factory.split(_CALL)[0].rstrip().splitlines()[-1]
    assert "not warm_skipped()" in gate, f"워밍 게이트에 건너뛰기 판정이 없다 — {gate!r}"

    supervisor_src = (_REPO_ROOT / "tools/ops/worker_supervisor.py").read_text(encoding="utf-8")
    assert "os.environ.setdefault(TEMPLATE_WARM_SKIP_ENV" in supervisor_src


def test_warm_list_covers_erp_tab_bodies() -> None:
    """ERP 9탭 본문 파셜이 목록에서 빠지면 탭 첫 방문자가 컴파일을 다시 치른다.

    예전 목록은 9탭 트리 컴파일 1,536ms 중 125ms 만 덮었다(2026-10-01 전체 성능 검사).
    """
    tab_bodies = {
        board_paths.GRID_TEMPLATE,
        "measurement/partials/dashboard_main.html",
        "drawing/partials/workbench_dashboard_body.html",
        # 생산 칸 본문(옛 보드 dashboard_body)은 2026-11-27 지웠다 — 새 첫 화면 본문은 실측 뒤에 더한다.
        "shipment/partials/dashboard_main.html",
        "cs/partials/as_dashboard_body.html",
        history_paths.BODY_TEMPLATE,
    }
    turned_on = [area for area in os.environ.get(area_switch.LOCAL_ENV, "").split(",") if area]
    names = names_to_warm(turned_on)
    missing = sorted(tab_bodies - set(names))
    assert not missing, f"워밍 목록에 없는 9탭 본문: {missing}"
    assert len(set(names)) == len(names), "워밍 목록에 중복이 있다"
