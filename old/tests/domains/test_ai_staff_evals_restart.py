"""상담 AI 시험 — WORKER 가 다시 켜질 때 끊긴 시험 줄 가르기(설계서 2026-12-15-ai-eval-resume 2.3 · 2.6).

완료 기준:
- 켜질 때 함수는 풀 차례 목록(``plan``)이 있는 줄 섬 · 도는 중 줄을 '줄 섬' + 이어 푼 횟수 +1 로 되돌리고 다시 넣을 번호를 돌려준다.
- ``plan`` 이 없는 옛 줄 · 상한(세 번)을 넘긴 줄은 '멈춤'(까닭 ``worker_restart``)으로 바꾼다. 끝난 줄은 건드리지 않는다.
- 결과 줄이 없거나 줄이 비어 있어도 조용히 지나간다(없는 설정 행을 새로 만들지 않는다).
- 스크립트는 커밋한 뒤 줄마다 줄 일을 다시 넣고, 넣기에 실패한 줄만 푼다. 실패해도 예외를 내지 않는다.
- 화면 글 셋: 이어 푸는 중 · 이어 풀어 끝남 · 이어 풀지 못함. 다른 '멈춤'은 '응답 없이 중단됨' 그대로다.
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
from foms.services.ai_staff import evals, evals_band, evals_restart, evals_view  # 서버를 켤 때 도는 스크립트가 옛 모듈을 쓴다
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


PLAN = {"total": 3, "done": 1}


def _plan_run(run_id: int, status: str = evals.RUNNING, **extra) -> dict:
    fields = {"plan": {"order": ["1", "2", "3"]}, "resumes": 0, "resume_key": "k", **extra}
    return _run(run_id, status, **fields)


def test_sweep_resumes_planned_lines_and_stops_the_rest(app):
    done = _run(1, evals.DONE, finished_at="2026-12-08T10:00:00")
    stopped = _run(2, evals.STALE, code="released", finished_at="2026-12-08T11:00:00")
    _put_runs([done, stopped, _plan_run(3, past=PLAN), _plan_run(4, evals.QUEUED), _run(5, evals.RUNNING),
               _run(6, evals.QUEUED)])
    swept = evals_restart.sweep_for_restart(db_session, BOOT)
    db_session.commit()
    assert list(swept) == [(3, 1), (4, 1)] and swept.released == 2
    runs = {run["id"]: run for run in _runs()}
    assert runs[1] == done and runs[2] == stopped  # 끝난 줄은 그대로(음성 대조군)
    for run_id in (3, 4):
        assert (runs[run_id]["status"], runs[run_id]["resumes"], runs[run_id]["heartbeat_at"],
                runs[run_id]["finished_at"], runs[run_id]["code"]) == (evals.QUEUED, 1, "2026-12-09T03:00:00", None, None)
    assert runs[3]["past"] == PLAN and runs[3]["plan"] == {"order": ["1", "2", "3"]}  # 푼 값 · 차례는 남는다
    for run_id in (5, 6):  # plan 없는 옛 줄 — 줄 섬이어도 예전처럼 멈춤
        assert (runs[run_id]["status"], runs[run_id]["code"], runs[run_id]["finished_at"]) == (
            evals.STALE, evals.RESTART_CODE, "2026-12-09T03:00:00")
        assert "resumes" not in runs[run_id]


def test_sweep_twice_counts_each_restart_and_the_fourth_stops(app):
    _put_runs([_plan_run(1)])
    seen = []
    for _ in range(4):
        seen.append((list(evals_restart.sweep_for_restart(db_session, BOOT)), _runs()[0]["status"]))
        db_session.commit()
    assert seen[:3] == [([(1, 1)], evals.QUEUED), ([(1, 2)], evals.QUEUED), ([(1, 3)], evals.QUEUED)]
    assert seen[3] == ([], evals.STALE)  # 네 번째 재시작 — 상한(세 번)을 넘겼다
    last = _runs()[0]
    assert last["code"] == evals.RESTART_CODE and last["resumes"] == 3 and last["finished_at"] == "2026-12-09T03:00:00"


def test_sweep_passes_quietly_without_a_results_row_or_lines(app):
    swept = evals_restart.sweep_for_restart(db_session, BOOT)
    assert list(swept) == [] and swept.released == 0
    assert db_session.get(SystemSetting, evals.RESULTS_KEY) is None  # 없는 줄을 만들지 않는다
    db_session.add(SystemSetting(setting_key=evals.RESULTS_KEY, setting_value={}))
    db_session.commit()
    before = int(db_session.get(SystemSetting, evals.RESULTS_KEY).version or 0)
    assert list(evals_restart.sweep_for_restart(db_session, BOOT)) == []
    db_session.commit()
    row = db_session.get(SystemSetting, evals.RESULTS_KEY, populate_existing=True)
    assert row.setting_value == {} and int(row.version or 0) == before  # 바꾼 것이 없으면 쓰지 않는다


def test_the_boot_script_commits_then_enqueues_each_line(app, monkeypatch, capsys):
    from tools.ops import release_interrupted_evals as script

    calls = []
    monkeypatch.setattr(evals, "enqueue_run", lambda run_id, attempt=0: calls.append((run_id, attempt)) or True)
    _put_runs([_plan_run(1), _run(2, evals.RUNNING)])
    assert script.release(db_session) == (1, 1)
    assert calls == [(1, 1)]
    runs = {run["id"]: run for run in _runs()}
    assert runs[1]["status"] == evals.QUEUED and runs[2]["code"] == evals.RESTART_CODE
    assert script.main() == 0  # 두 번째 — 줄 섬 줄이 한 번 더 이어 풀린다
    assert "[release-evals] released=0 resumed=1" in capsys.readouterr().out
    assert calls[-1] == (1, 2)


def test_a_failed_enqueue_releases_only_that_line(app, monkeypatch):
    from tools.ops import release_interrupted_evals as script

    def flaky(run_id, attempt=0):
        if run_id == 1:
            raise RuntimeError("redis://user:secret@host")
        return run_id != 2

    monkeypatch.setattr(evals, "enqueue_run", flaky)
    _put_runs([_plan_run(1), _plan_run(2), _plan_run(3)])
    assert script.release(db_session) == (2, 1)
    runs = {run["id"]: run for run in _runs()}
    for run_id in (1, 2):
        assert (runs[run_id]["status"], runs[run_id]["code"]) == (evals.STALE, evals.RESTART_CODE)
        assert runs[run_id]["finished_at"] is not None
    assert (runs[3]["status"], runs[3]["code"]) == (evals.QUEUED, None)  # 넣은 줄은 그대로 이어 푼다


def test_a_failing_give_up_still_reports_the_committed_sweep(app, monkeypatch, capsys):
    from tools.ops import release_interrupted_evals as script

    def _boom(*_args):
        raise RuntimeError("postgresql://user:secret@host/db")

    monkeypatch.setattr(evals, "enqueue_run", lambda run_id, attempt=0: run_id != 2)
    monkeypatch.setattr(evals_restart, "give_up", _boom)
    _put_runs([_plan_run(1), _plan_run(2), _run(3, evals.RUNNING)])
    assert script.release(db_session) == (1, 1)  # 앞서 커밋한 셈은 그대로 알린다
    out = capsys.readouterr().out
    assert "[release-evals] give_up failed: RuntimeError" in out and "secret" not in out
    runs = {run["id"]: run for run in _runs()}
    assert runs[1]["status"] == evals.QUEUED and runs[3]["code"] == evals.RESTART_CODE


def test_give_up_skips_lines_already_claimed_by_a_consumer(app):
    _put_runs([_plan_run(1, evals.QUEUED, resumes=1), _plan_run(2, resumes=1), _plan_run(3, evals.QUEUED, resumes=2)])
    assert evals_restart.give_up(db_session, BOOT, [(1, 1), (2, 1), (3, 1), (9, 1)]) == 1
    db_session.commit()
    assert [run["status"] for run in _runs()] == [evals.STALE, evals.RUNNING, evals.QUEUED]  # 다른 번호 · 이미 도는 줄 그대로


def test_the_boot_script_never_raises(app, monkeypatch):
    from tools.ops import release_interrupted_evals as script

    def _boom(*_args):
        raise RuntimeError("postgresql://user:secret@host/db")

    monkeypatch.setattr(evals_restart, "sweep_for_restart", _boom)
    assert script.release(db_session) == (0, 0)  # 실패해도 예외를 내지 않는다


def test_screen_texts_for_resumed_runs(app):
    admin = User(username="rs_admin", password=generate_password_hash("pw"), role="ADMIN", name="합성 관리자",
                 is_active=True)
    db_session.add(admin)
    db_session.commit()
    _put_runs([_run(1, evals.RUNNING)])
    evals_restart.sweep_for_restart(db_session, BOOT)
    db_session.commit()
    now = datetime.datetime(2026, 12, 9, 3, 1, 0)
    last = evals_view.eval_view(db_session, viewer_of(admin), now=now, erp=False)["last"]
    assert last["status"] == evals.STALE and last["code"] == evals.RESTART_CODE
    assert last["status_label"] == "서버가 다시 켜져서 끊겼습니다. 다시 돌려 주세요." and last["reason"] is None
    # 이어 푸는 중 — 진행 글 끝에 덧붙는다(처음 도는 줄에는 없다)
    running = evals_view._last(_plan_run(2, past={"total": 3, "done": 1}, resumes=1), now, True)
    fresh = evals_view._last(_plan_run(3, past={"total": 3, "done": 1}), now, True)
    assert running["progress"].endswith(" · 끊긴 곳부터 이어 푸는 중")
    assert not fresh["progress"].endswith("이어 푸는 중")
    assert fresh["progress"] + " · 끊긴 곳부터 이어 푸는 중" == running["progress"]
    # 이어 풀어 끝남 · 이어 풀지 못함
    assert evals_view._last(_plan_run(4, evals.DONE, resumes=2), now, True)["status_label"] == "완료(끊긴 곳부터 이어 풂)"
    assert evals_view._last(_plan_run(5, evals.DONE), now, True)["status_label"] == evals_view.STATUS_LABELS[evals.DONE]
    changed = evals_view._last(_plan_run(6, evals.STALE, code="resume_changed", resumes=1), now, True)
    assert changed["status_label"] == "그사이 지식이나 설정이 바뀌어 이어 풀지 못했습니다. 다시 돌려 주세요."
    assert changed["reason"] is None
    # 음성 대조군 — 소식이 끊겨 풀린 줄은 옛 글 그대로
    other = evals_view._last(_run(7, evals.STALE, code="released"), now, True)
    assert other["status_label"] == "응답 없이 중단됨"
    silent = evals_view._last(_run(8, evals.RUNNING), now + datetime.timedelta(hours=1), True)
    assert silent["status_label"] == "응답 없이 중단됨"


def test_a_resumed_finished_run_is_a_baseline(app):
    base = {"status": evals.DONE, "set_key": "set-1", "judge": 2, "repeats": 3, "case_marks": {"1": 3, "2": 2}}
    resumed = {**base, "id": 61, "resumes": 2, "plan": {"order": ["1", "2"]}, "resume_key": "k"}
    plain = {**base, "id": 62}
    new = {**base, "id": 63}
    unfinished = {**base, "id": 64, "status": evals.STALE, "code": "resume_changed", "resumes": 1}
    assert [run["id"] for run in evals_band.baseline_of(new, [resumed, plain, unfinished, new])] == [61, 62]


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
