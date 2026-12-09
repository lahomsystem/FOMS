"""상담 AI 시험 — WORKER 가 다시 켜질 때 끊긴 시험 줄 풀기(2026-12-09 운영 54번 시험이 배포로 끊긴 일).

완료 기준:
- 켜질 때 함수는 줄 섬 · 도는 중 줄만 '멈춤'(까닭 ``worker_restart``)으로 바꾸고, 끝난 줄은 건드리지 않는다.
- 결과 줄이 없거나 줄이 비어 있어도 조용히 지나간다(없는 설정 행을 새로 만들지 않는다).
- 화면은 그 까닭이면 "서버가 다시 켜져서 끊겼습니다. 다시 돌려 주세요." 를 보이고, 다른 '멈춤'은 '응답 없이 중단됨' 그대로다.
- 감독자는 컨테이너 시작에서만(큐 소비자를 켜기 전에) 부르고, 실패해도 뜬다. 소비자 단독 재시작 길(``Supervisor.step``)에는 없다.
"""

from __future__ import annotations

import datetime
import inspect
import subprocess
import sys
from types import SimpleNamespace

from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.ai_staff import evals, evals_restart, evals_view
from foms.services.brain.scope import viewer_of
from models import SystemSetting, User
from tests.support.worker_jobs import SUPERVISOR_PATH, load_supervisor

BOOT = datetime.datetime(2026, 12, 9, 3, 0, 0)
HEARD = "2026-12-09T02:59:00"


def _run(run_id: int, status: str, **extra) -> dict:
    run = {"id": run_id, "status": status, "code": None, "started_at": HEARD, "heartbeat_at": HEARD,
           "finished_at": None, "model": None, "cost_usd": "0", "past": {}, "risk": {}, "failures": []}
    run.update(extra)
    return run


def _put_runs(runs: list) -> None:
    db_session.add(SystemSetting(setting_key=evals.RESULTS_KEY, setting_value={"runs": runs}))
    db_session.commit()


def _runs() -> list:
    row = db_session.get(SystemSetting, evals.RESULTS_KEY, populate_existing=True)
    return row.setting_value["runs"]


def test_boot_release_changes_only_queued_and_running_lines(app):
    done = _run(1, evals.DONE, finished_at="2026-12-08T10:00:00")
    stopped = _run(2, evals.STALE, code="released", finished_at="2026-12-08T11:00:00")
    _put_runs([done, stopped, _run(3, evals.RUNNING, past={"total": 3, "done": 1}), _run(4, evals.QUEUED)])
    assert evals_restart.release_for_restart(db_session, BOOT) == 2
    db_session.commit()
    runs = {run["id"]: run for run in _runs()}
    assert runs[1] == done and runs[2] == stopped  # 끝난 줄은 그대로(음성 대조군)
    for run_id in (3, 4):
        assert (runs[run_id]["status"], runs[run_id]["code"], runs[run_id]["finished_at"]) == (
            evals.STALE, evals.RESTART_CODE, "2026-12-09T03:00:00")
    assert runs[3]["past"] == {"total": 3, "done": 1}  # 지금까지 센 값은 남는다
    assert evals_restart.release_for_restart(db_session, BOOT) == 0  # 두 번째는 바꿀 것이 없다


def test_boot_release_passes_quietly_without_a_results_row_or_lines(app):
    assert evals_restart.release_for_restart(db_session, BOOT) == 0
    assert db_session.get(SystemSetting, evals.RESULTS_KEY) is None  # 없는 줄을 만들지 않는다
    db_session.add(SystemSetting(setting_key=evals.RESULTS_KEY, setting_value={}))
    db_session.commit()
    before = int(db_session.get(SystemSetting, evals.RESULTS_KEY).version or 0)
    assert evals_restart.release_for_restart(db_session, BOOT) == 0
    db_session.commit()
    row = db_session.get(SystemSetting, evals.RESULTS_KEY, populate_existing=True)
    assert row.setting_value == {} and int(row.version or 0) == before  # 바꾼 것이 없으면 쓰지 않는다


def test_the_boot_script_commits_and_never_raises(app, monkeypatch):
    from tools.ops import release_interrupted_evals as script

    _put_runs([_run(1, evals.RUNNING)])
    assert script.release(db_session) == 1
    assert _runs()[0]["code"] == evals.RESTART_CODE

    def _boom(*_args):
        raise RuntimeError("postgresql://user:secret@host/db")

    monkeypatch.setattr(evals_restart, "release_for_restart", _boom)
    assert script.release(db_session) == 0  # 실패해도 예외를 내지 않는다


def test_screen_says_the_server_restarted_for_that_code_only(app, capsys):
    admin = User(username="rs_admin", password=generate_password_hash("pw"), role="ADMIN", name="합성 관리자",
                 is_active=True)
    db_session.add(admin)
    db_session.commit()
    _put_runs([_run(1, evals.RUNNING)])
    evals_restart.release_for_restart(db_session, BOOT)
    db_session.commit()
    now = datetime.datetime(2026, 12, 9, 3, 1, 0)
    last = evals_view.eval_view(db_session, viewer_of(admin), now=now, erp=False)["last"]
    assert last["status"] == evals.STALE and last["code"] == evals.RESTART_CODE
    assert last["status_label"] == "서버가 다시 켜져서 끊겼습니다. 다시 돌려 주세요." and last["reason"] is None
    # 음성 대조군 — 소식이 끊겨 풀린 줄은 옛 글 그대로
    other = evals_view._last(_run(2, evals.STALE, code="released"), now, True)
    assert other["status_label"] == "응답 없이 중단됨"
    silent = evals_view._last(_run(3, evals.RUNNING), now + datetime.timedelta(hours=1), True)
    assert silent["status_label"] == "응답 없이 중단됨"


def test_supervisor_releases_once_at_container_start_before_the_consumers(monkeypatch):
    mod = load_supervisor()
    order = []
    monkeypatch.setattr(mod.signal, "signal", lambda *a: None)
    monkeypatch.setattr(mod, "release_interrupted_evals", lambda *a, **k: order.append("release"))
    monkeypatch.setattr(mod.Supervisor, "__init__", lambda self, *a, **k: order.append("supervisor"))
    monkeypatch.setattr(mod.Supervisor, "run", lambda self: 0)
    assert mod.main([]) == 0
    assert order == ["release", "supervisor"]  # 큐 소비자는 Supervisor.run 이 켠다 — 그보다 앞
    for name in ("step", "_start", "_launch_main", "shutdown", "run"):
        assert "release_interrupted_evals" not in inspect.getsource(getattr(mod.Supervisor, name)), (
            "소비자 단독 재시작 길에서 부르면 도는 시험을 끊는다")
    assert inspect.getsource(mod.main).count("release_interrupted_evals()") == 1


def test_supervisor_release_runs_the_script_and_survives_failures():
    mod = load_supervisor()
    seen = {}

    def ok(argv, **kwargs):
        seen.update(argv=argv, **kwargs)
        return SimpleNamespace(returncode=0)

    assert mod.release_interrupted_evals("py", ok) is True
    assert seen["argv"] == ["py", "tools/ops/release_interrupted_evals.py"] and seen["timeout"] == 30
    assert (SUPERVISOR_PATH.parent / "release_interrupted_evals.py").is_file()

    def late(argv, **kwargs):
        raise subprocess.TimeoutExpired(argv, kwargs["timeout"])

    def missing(argv, **kwargs):
        raise FileNotFoundError(argv[0])

    assert mod.release_interrupted_evals("py", late) is False
    assert mod.release_interrupted_evals("py", missing) is False
    assert mod.release_interrupted_evals(sys.executable, lambda *a, **k: SimpleNamespace(returncode=1)) is False
