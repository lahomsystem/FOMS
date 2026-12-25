"""매일 자동 완료 밤 단계 — DB 없는 순수 계약 (설계서 docs/specs/2026-11-23-daily-backlog-auto-complete_SPEC.md)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

from tools.cron.nightly import NIGHTLY_STEPS

_ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "auto_complete_past_construction_pure", _ROOT / "tools/cron/auto_complete_past_construction.py")
auto = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(auto)


def test_actor_env_must_be_a_positive_id() -> None:
    assert auto.actor_from_env({}) is None
    assert auto.actor_from_env({auto.ACTOR_ENV: ""}) is None
    assert auto.actor_from_env({auto.ACTOR_ENV: "abc"}) is None
    assert auto.actor_from_env({auto.ACTOR_ENV: "0"}) is None
    assert auto.actor_from_env({auto.ACTOR_ENV: " 57 "}) == 57


def test_grace_days_env_defaults_to_seven() -> None:
    assert auto.grace_days({}) == 7
    assert auto.grace_days({auto.GRACE_ENV: "abc"}) == 7
    assert auto.grace_days({auto.GRACE_ENV: "61"}) == 7
    assert auto.grace_days({auto.GRACE_ENV: " 3 "}) == 3
    assert auto.grace_days({auto.GRACE_ENV: "0"}) == 0


def test_advance_step_runs_right_before_auto_complete() -> None:
    from tools.cron import auto_advance_production as adv

    scripts = [s.script for s in NIGHTLY_STEPS]
    assert scripts[-3:-1] == ["tools/cron/auto_advance_production.py", "tools/cron/auto_complete_past_construction.py"]
    assert adv.switch_on({}) is False and adv.switch_on({adv.SWITCH_ENV: "1"}) is True
    assert adv.days_ahead({}) == 0 and adv.days_ahead({adv.DAYS_ENV: "15"}) == 0 and adv.days_ahead({adv.DAYS_ENV: "3"}) == 3


def test_batch_name_is_per_day() -> None:
    assert auto.batch_name("2026-11-24") == "auto-2026-11-24"


def test_auto_complete_is_the_last_step_that_changes_orders() -> None:
    last, compare = NIGHTLY_STEPS[-2:]
    assert compare.script == "tools/cron/compare_areas.py"  # 읽기만 한다
    assert last.script == "tools/cron/auto_complete_past_construction.py"
    assert last.args == ("--apply",)


def test_core_completed_workflow_carries_batch() -> None:
    from datetime import datetime

    wf = auto.apply_one.__globals__["completed_workflow"]({"stage": "DRAWING"}, now=datetime(2026, 11, 24),
                                                           batch="auto-2026-11-24")
    assert wf["stage"] == "COMPLETED" and wf["stage_override"]["batch"] == "auto-2026-11-24"


def test_advance_cron_imports_from_cold_process() -> None:
    """밤 cron 은 앱 없이 새 프로세스로 돈다 — 시험 환경처럼 앱이 미리 읽힌 상태가 아니다.

    12-09 운영에서 auto_advance 를 처음 부르자 foms.web.auth 순환 import 로 죽었다.
    전이 명령 PRODUCTION_COMPLETE 도 API 모듈을 읽어야 등록되는데, 앱이 없으면 빠져서 죽었다.
    빈 프로세스에서 run() 이 import 를 넘어 세션 사용까지 가는지(세션 None → AttributeError),
    그 뒤 명령이 등록돼 있는지 본다.
    """
    import subprocess
    import sys

    root = Path(__file__).resolve().parents[2]
    code = (
        "from tools.cron.auto_advance_production import run\n"
        "from foms.services.orders.order_transition_service import get_command\n"
        "try:\n"
        "    run(None, apply=False, environ={})\n"
        "except AttributeError:\n"
        "    print('REACHED_SESSION')\n"
        "get_command('PRODUCTION_COMPLETE')\n"
        "print('COMMAND_OK')\n"
    )
    proc = subprocess.run([sys.executable, "-c", code], cwd=root, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=120)
    assert "REACHED_SESSION" in proc.stdout, proc.stderr[-2000:]
    assert "COMMAND_OK" in proc.stdout, proc.stderr[-2000:]
