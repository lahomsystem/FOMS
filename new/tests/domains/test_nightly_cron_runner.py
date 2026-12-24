"""야간 러너(``tools/cron/nightly.py``) 동작 계약.

cron startCommand 가 ``A && B && C`` 였을 때는 셸 없이 exec 되어 첫 명령만 돌았다. 러너는
단계를 **각각** 돌리고, 한 단계가 실패하거나 멈춰도 나머지를 돌며, 실패가 하나라도 있으면
exit 1 이다(docs/specs/2026-09-29-nightly-cron-single-runner-spec.md).
"""

from __future__ import annotations

import logging
import subprocess
import sys
import types
from datetime import datetime

import pytest

from tools.cron import nightly
from tools.cron.nightly import NIGHTLY_STEPS, NightlyStep, main


@pytest.fixture(autouse=True)
def _fake_side_channels(monkeypatch):
    """하트비트 · 스키마 확인 · Sentry 는 전부 가짜 — DB 도 바깥도 건드리지 않는다."""
    rec = types.SimpleNamespace(heartbeats=[], sentry=[], flushes=0, schema_ok=True, heartbeat_error=None)

    def _hb(phase, failed, step_count, duration, started_at=None):
        if rec.heartbeat_error:
            raise rec.heartbeat_error
        rec.heartbeats.append({"phase": phase, "failed_steps": list(failed), "step_count": step_count,
                               "duration_seconds": duration, "started_at": started_at})

    monkeypatch.setattr(nightly, "write_heartbeat", _hb)
    monkeypatch.setattr(nightly, "check_schema", lambda *a, **k: rec.schema_ok)
    monkeypatch.setattr(nightly, "report_sentry", lambda m: rec.sentry.append(m))
    monkeypatch.setattr(nightly, "flush_sentry", lambda: setattr(rec, "flushes", rec.flushes + 1))
    return rec


_REAL_CHECK_SCHEMA = nightly.check_schema
_REAL_WRITE_HEARTBEAT = nightly.write_heartbeat


class _FakeRunner:
    """Records each launched command and returns scripted outcomes per script name."""

    def __init__(self, outcomes: dict[str, object] | None = None) -> None:
        self.outcomes = outcomes or {}
        self.calls: list[tuple[list[str], dict]] = []

    def __call__(self, command, **kwargs):
        self.calls.append((list(command), kwargs))
        outcome = self.outcomes.get(command[1].replace("\\", "/").split("/")[-1], 0)
        if isinstance(outcome, BaseException):
            raise outcome
        return subprocess.CompletedProcess(command, outcome)


def _scripts(runner: _FakeRunner) -> list[str]:
    return [cmd[1].replace("\\", "/").split("/")[-1] for cmd, _ in runner.calls]


def test_all_steps_run_in_order_with_their_arguments_and_exit_zero() -> None:
    runner = _FakeRunner()
    assert main(runner=runner) == 0
    assert _scripts(runner) == [step.script.split("/")[-1] for step in NIGHTLY_STEPS]
    for (command, kwargs), step in zip(runner.calls, NIGHTLY_STEPS):
        assert command[0] == sys.executable
        assert command[2:] == list(step.args)
        assert kwargs["cwd"] == nightly.REPO_ROOT
        assert kwargs["timeout"] == nightly.STEP_TIMEOUT_SECONDS


def test_failing_first_step_does_not_stop_the_purges(caplog) -> None:
    """The old ``&&`` chain skipped the purges when cleanup failed; the runner must not."""
    runner = _FakeRunner({"cleanup_order_drafts.py": 1})
    with caplog.at_level(logging.INFO, logger="nightly"):
        assert main(runner=runner) == 1
    assert len(runner.calls) == len(NIGHTLY_STEPS)
    assert "failed=cleanup_order_drafts" in caplog.text


def test_timed_out_step_is_reported_and_the_rest_still_run(caplog) -> None:
    timeout = subprocess.TimeoutExpired(cmd="x", timeout=nightly.STEP_TIMEOUT_SECONDS)
    runner = _FakeRunner({"purge_order_mutation_receipts.py": timeout})
    with caplog.at_level(logging.INFO, logger="nightly"):
        assert main(runner=runner) == 1
    assert len(runner.calls) == len(NIGHTLY_STEPS)
    assert f"rc={nightly.TIMEOUT_EXIT_CODE}" in caplog.text
    assert "failed=purge_order_mutation_receipts" in caplog.text


def test_every_step_logs_one_summary_line(caplog) -> None:
    with caplog.at_level(logging.INFO, logger="nightly"):
        main(runner=_FakeRunner())
    summaries = [r.getMessage() for r in caplog.records if r.getMessage().startswith("[nightly] step=")]
    assert len(summaries) == len(NIGHTLY_STEPS)
    assert f"[nightly] done steps={len(NIGHTLY_STEPS)} failed=none" in caplog.text


def test_run_step_launches_a_real_child_and_returns_its_exit_code() -> None:
    """One real subprocess (no fake) so the launch path itself is exercised.

    The probe is the docstring-only package ``__init__`` — never a real cleanup step,
    which would touch whatever DATABASE_URL the test process has.
    """
    assert nightly.run_step(NightlyStep("probe", "tools/cron/__init__.py", ())) == 0
    missing = NightlyStep("missing", "tools/cron/does_not_exist.py", ())
    assert nightly.run_step(missing) != 0


def test_brain_auto_lane_runs_nightly_and_weekly_only_on_monday() -> None:
    """회사 지식 저절로 넣기(12-08 사장님 결정): 밤마다 --apply, 주 1회 다시 확인은 월요일(한국)만. 운영 승인 표시도 붙어 있다."""
    steps = {step.name: step for step in NIGHTLY_STEPS}
    nightly_step, weekly_step = steps["brain_auto_lane"], steps["brain_auto_lane_weekly"]
    assert nightly_step.script == weekly_step.script == "scripts/maintenance/brain_auto_lane.py"
    assert nightly_step.args == ("--apply", "--i-have-owner-approval")
    assert weekly_step.args == ("--weekly", "--apply", "--only-weekday", "0", "--i-have-owner-approval")


def test_nightly_modules_import_without_the_flask_app() -> None:
    """밤 작업은 앱 없이 모듈을 부른다 — 새 프로세스에서 맨 먼저 불러도 고리(circular import)로 깨지지 않아야 한다.

    2026-12-14 운영: ``foms.platform`` 이 앱 공장을 바로 끌고 와 ``installer_pay_distances`` 가 밤마다
    ``ImportError: cannot import name 'ROLES'`` 로 멈췄고, 거리 표가 한 줄도 안 채워졌다.
    """
    for module in ("foms.services.installer_pay.distance", "foms.web.auth"):
        done = subprocess.run([sys.executable, "-c", f"import {module}"], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=120)
        assert done.returncode == 0, f"{module}: {done.stderr[-800:]}"


def test_failed_step_reports_sentry_once_and_names_it_in_final_heartbeat(_fake_side_channels) -> None:
    rec = _fake_side_channels
    assert main(runner=_FakeRunner({"purge_audit_logs.py": 3})) == 1
    assert len(rec.sentry) == 1 and "purge_audit_logs" in rec.sentry[0] and "rc=3" in rec.sentry[0]
    assert [h["phase"] for h in rec.heartbeats] == ["running", "done"]
    assert rec.heartbeats[-1]["failed_steps"] == ["purge_audit_logs"]
    assert rec.heartbeats[-1]["step_count"] == len(NIGHTLY_STEPS)
    assert rec.heartbeats[0]["duration_seconds"] is None
    assert rec.flushes == 1


def test_all_success_sends_no_sentry(_fake_side_channels) -> None:
    rec = _fake_side_channels
    assert main(runner=_FakeRunner()) == 0
    assert rec.sentry == []
    assert rec.heartbeats[-1]["failed_steps"] == []
    assert rec.flushes == 1


def test_heartbeat_write_failure_does_not_stop_steps(_fake_side_channels) -> None:
    rec = _fake_side_channels
    rec.heartbeat_error = RuntimeError("db down")
    runner = _FakeRunner()
    assert main(runner=runner) == 0
    assert len(runner.calls) == len(NIGHTLY_STEPS)
    assert len(rec.sentry) == 2  # 시작 · 끝 하트비트 쓰기 실패


def test_schema_behind_runs_no_step_and_fails(_fake_side_channels) -> None:
    rec = _fake_side_channels
    rec.schema_ok = False
    runner = _FakeRunner()
    assert main(runner=runner) == 1
    assert runner.calls == []
    assert rec.heartbeats[-1]["phase"] == "done"
    assert rec.heartbeats[-1]["failed_steps"] == ["schema_wait"]
    assert len(rec.sentry) == 1
    assert rec.flushes == 1


def test_running_heartbeat_carries_started_at_and_done_keeps_it(_fake_side_channels) -> None:
    """시작 시각(ISO UTC)을 running 에 싣고 done 에도 그대로 둔다 — 신선도를 시작 시각부터 재기 위해서."""
    rec = _fake_side_channels
    assert main(runner=_FakeRunner()) == 0
    first, last = rec.heartbeats[0], rec.heartbeats[-1]
    assert first["started_at"] and first["started_at"] == last["started_at"]
    parsed = datetime.fromisoformat(first["started_at"])
    assert parsed.tzinfo is not None and parsed.utcoffset().total_seconds() == 0


def test_schema_behind_done_heartbeat_keeps_started_at(_fake_side_channels) -> None:
    rec = _fake_side_channels
    rec.schema_ok = False
    assert main(runner=_FakeRunner()) == 1
    assert rec.heartbeats[0]["started_at"] == rec.heartbeats[-1]["started_at"] is not None


def test_write_heartbeat_puts_started_at_in_payload(monkeypatch) -> None:
    """실제 write_heartbeat 가 started_at 을 metadata 에 싣는다(DB 대신 upsert_heartbeat 가로채기)."""
    import db
    import foms.services.sidefx_worker as sw

    seen: dict = {}
    monkeypatch.setattr(db, "engine", object())
    monkeypatch.setattr(sw, "upsert_heartbeat", lambda engine, kind, metadata=None, **kw: seen.update(
        kind=kind, metadata=metadata))
    _REAL_WRITE_HEARTBEAT("done", [], 7, 120, started_at="2026-12-20T17:00:00+00:00")
    assert seen["kind"] == "NIGHTLY_CRON"
    assert seen["metadata"]["started_at"] == "2026-12-20T17:00:00+00:00"
    assert seen["metadata"]["phase"] == "done"


def test_check_schema_uses_exit_code_of_wait_for_schema() -> None:
    runner = _FakeRunner()
    assert _REAL_CHECK_SCHEMA(runner) is True
    cmd = runner.calls[0][0]
    assert cmd[1].replace("\\", "/").endswith("tools/ops/wait_for_schema.py") and "--timeout" in cmd
    assert _REAL_CHECK_SCHEMA(_FakeRunner({"wait_for_schema.py": 1})) is False
