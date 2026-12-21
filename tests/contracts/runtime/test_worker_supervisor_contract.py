"""WORKER 컨테이너 감독 구조 계약 (2026-09-08 · 2026-09-10 운영 사고 근본 수정).

2026-09-08: 큐 소비 러너(``tools/ops/run_rq_worker.py``)가 ``exec`` 로 PID 1 을 잡고 있어, 운행 중
Redis 재시작에 rq 가 스스로 끝나자 컨테이너째 멈췄다(Railway ON_FAILURE 는 정상 종료를 실패로
안 본다). 발주확인 6건이 큐에 11분 넘게 갇혔다. → 셸 감시 루프.

2026-09-10: 그 감시 루프는 rq **하나만** 지켰다. ``&`` 로 한 번 띄운 네이버 정산 루프가 매일
05:31 에 죽고 다음 배포까지 멈춰 있었다. → 모든 배경 작업을 파이썬 감독자
(``tools/ops/worker_supervisor.py``)가 PID 1 로 지킨다(설계서
``docs/specs/2026-09-29-worker-loop-supervisor-spec.md``).

이 계약은 그 구조가 조용히 원복되지 않게 못 박는다. 감독자의 실제 동작(재시작·대기·신호)은
``test_worker_supervisor_process.py`` 가 실행으로 확인한다.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from tests.support.worker_jobs import jobs, load_supervisor, worker_branch_of_start_sh

_REPO_ROOT = Path(__file__).resolve().parents[3]
_WORKER_TOML = _REPO_ROOT / "railway-worker.toml"
_PROCFILE = _REPO_ROOT / "Procfile"
SUPERVISOR_SOURCE = _REPO_ROOT / "tools" / "ops" / "worker_supervisor.py"


def _code_lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith("#")]


def test_worker_branch_waits_for_redis_then_hands_pid_one_to_the_supervisor() -> None:
    lines = _code_lines(worker_branch_of_start_sh())
    assert lines[0].startswith("python tools/ops/wait_for_redis.py"), lines
    assert lines[-1] == "exec python tools/ops/worker_supervisor.py", (
        "PID 1 은 감독자가 잡아야 한다 — 큐 소비자나 루프를 exec 하면 그 종료 = 컨테이너 종료다"
    )


def test_nothing_in_the_worker_branch_is_started_unsupervised() -> None:
    """``&`` 로 띄운 프로세스는 감독자 밖이다 — 2026-09-10 사고의 모양."""
    for line in _code_lines(worker_branch_of_start_sh()):
        assert not re.search(r"&\s*$", line), f"감독자 밖에서 뜬다: {line}"
        assert not (line.startswith("exec ") and "worker_supervisor.py" not in line), line
    assert re.search(r"&\s*$", "python scripts/maintenance/run_x.py --loop &")  # negative control


def test_queue_consumer_is_supervised_with_a_redis_wait_before_every_start() -> None:
    rq = [job for job in jobs() if job.name == "rq_worker"]
    assert len(rq) == 1, "큐 소비자는 켜짐 조건 없이 항상 감독 대상이다"
    job = rq[0]
    assert job.argv[1:] == ("tools/ops/run_rq_worker.py", "--url", "", "--queues", "default"), (
        "rq CLI 를 직접 부르면 RQ_WORKER 하트비트가 사라져 감시 표가 다시 눈을 잃는다"
    )
    assert job.pre_argv is not None and "tools/ops/wait_for_redis.py" in job.pre_argv, (
        "재기동 전에 Redis PING 을 다시 기다려야 한다 — 안 그러면 즉사 루프가 된다"
    )


def test_backoff_doubles_to_sixty_and_resets_after_a_healthy_run() -> None:
    mod = load_supervisor()
    assert mod.next_backoff(5, 1) == 10
    assert mod.next_backoff(40, 1) == 60, "상한이 없으면 무한히 늘어난다"
    assert mod.next_backoff(60, 1) == 60
    assert mod.next_backoff(60, 61) == 5, "오래 살다 죽었으면 일시 장애 — 되돌린다"


def test_supervisor_installs_term_and_int_handlers(monkeypatch, tmp_path) -> None:
    """Railway 정지·재배포(SIGTERM)는 자식에 넘겨 진행 중 잡을 정상 종료시켜야 한다."""
    mod = load_supervisor()
    installed = {}
    monkeypatch.setattr(mod.signal, "signal", lambda sig, handler: installed.setdefault(sig, handler))
    monkeypatch.setattr(mod.Supervisor, "run", lambda self: 0)
    monkeypatch.setattr(mod.sys, "argv", ["worker_supervisor.py"])
    monkeypatch.delenv(mod.RQ_READY_FILE_ENV, raising=False)  # main() 이 심는 경로가 다른 시험으로 새지 않게
    monkeypatch.setenv(mod.ALIVE_DIR_ENV, str(tmp_path))  # main() 이 심는 폴더도 시험 폴더로 묶는다
    assert mod.main([]) == 0
    assert mod.signal.SIGTERM in installed and mod.signal.SIGINT in installed


def test_no_deploy_entrypoint_bypasses_start_sh() -> None:
    """rq 를 직접 부르는 시작 명령이 남아 있으면 그 경로만 감독 없이 뜬다."""
    for path in (_WORKER_TOML, _PROCFILE):
        for line in _code_lines(path.read_text(encoding="utf-8")):
            assert "rq worker" not in line, (
                f"{path.name} 이 rq 를 직접 띄운다 — start.sh 를 거쳐야 감독자가 붙는다"
            )


# --------------------------------------------------------------------------- #
# 매달린 자식(설계서 docs/specs/2026-12-21-railway-risk-three-bundles_SPEC.md 3.5 ③)
# 죽지 않고 멈춘 자식은 재시작 규칙에 안 걸린다 — "살아 있음" 파일이 묵은 것으로 찾는다.
# --------------------------------------------------------------------------- #

_WALL0 = 1_000_000.0


class _StallProc:
    """``terminate`` 를 무시할 수 있는 가짜 자식(매달린 프로세스는 TERM 에 안 끝나기도 한다)."""

    _next_pid = 500

    def __init__(self, obey_term: bool) -> None:
        _StallProc._next_pid += 1
        self.pid = _StallProc._next_pid
        self.returncode = None
        self.obey_term = obey_term
        self.terminated = 0
        self.killed = False

    def poll(self):
        return self.returncode

    def terminate(self):
        self.terminated += 1
        if self.obey_term:
            self.returncode = -15

    def kill(self):
        self.killed = True
        self.returncode = -9


class _StallHarness:
    def __init__(self, obey_term: bool = False) -> None:
        self.now = 0.0
        self.spawned: list = []
        self.logs: list = []
        self.alerts: list = []
        self.obey_term = obey_term

    def clock(self) -> float:
        return self.now

    def wall(self) -> float:
        return _WALL0 + self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds

    def spawn(self, argv):
        proc = _StallProc(self.obey_term)
        self.spawned.append(proc)
        return proc


def _stall_supervisor(mod, h, alive_dir, action, budget=180.0):
    job = mod.Job("cs_loop", ("python", "scripts/maintenance/run_cs_loop.py", "--loop"))
    return mod.Supervisor([job], spawn=h.spawn, clock=h.clock, sleep=h.sleep, log=h.logs.append,
                          reap_orphans=False, stop_grace=10, stall_action=action, alive_dir=str(alive_dir),
                          wall_clock=h.wall, stall_budget=lambda kind, interval: budget,
                          alert=h.alerts.append)


def _touch(alive_dir, pid: int, wall: float, kind: str = "CS_LOOP") -> None:
    path = alive_dir / f"{pid}.{kind}"
    path.write_text("", encoding="ascii")
    os.utime(path, (wall, wall))


def _run(sup, h, seconds: float) -> None:
    end = h.now + seconds
    while h.now < end:
        sup.step()
        h.sleep(0.5)


def _stalled_child(mod, h, tmp_path, action):
    """자식이 뜨고 1초 뒤 한 번 쓰고 멈춘 뒤, 기준(max(180 x 2, 600) = 600초)을 넘길 때까지 돌린다."""
    sup = _stall_supervisor(mod, h, tmp_path, action)
    sup.step()
    first = h.spawned[0]
    _touch(tmp_path, first.pid, h.wall() + 1)
    _run(sup, h, 700)
    return sup, first


def test_stalled_child_in_log_mode_is_reported_once_and_left_running(tmp_path) -> None:
    mod = load_supervisor()
    h = _StallHarness()
    sup, first = _stalled_child(mod, h, tmp_path, "log")
    assert first.terminated == 0 and not first.killed, "log 는 기록만 한다 — 죽이면 첫 한 주 약속을 어긴다"
    assert len(h.alerts) == 1 and "cs_loop" in h.alerts[0] and "CS_LOOP" in h.alerts[0]
    assert any("stalled" in line and "log only" in line for line in h.logs)
    _run(sup, h, 300)
    assert len(h.alerts) == 1, "같은 자식에 알림이 30초마다 반복됐다"
    assert len(h.spawned) == 1


def test_fresh_alive_file_is_not_a_stall(tmp_path) -> None:
    """음성 대조군 — 파일이 계속 새로우면 아무 일도 없다."""
    mod = load_supervisor()
    h = _StallHarness()
    sup = _stall_supervisor(mod, h, tmp_path, "kill")
    sup.step()
    pid = h.spawned[0].pid
    for _ in range(14):
        _touch(tmp_path, pid, h.wall())
        _run(sup, h, 60)
    assert h.alerts == [] and h.spawned[0].terminated == 0


def test_stalled_child_in_kill_mode_gets_term_then_kill_then_a_restart(tmp_path) -> None:
    mod = load_supervisor()
    h = _StallHarness(obey_term=False)
    sup = _stall_supervisor(mod, h, tmp_path, "kill")
    sup.step()
    first = h.spawned[0]
    _touch(tmp_path, first.pid, h.wall() + 1)
    while first.terminated == 0 and h.now < 1000:
        sup.step()
        h.sleep(0.5)
    assert first.terminated == 1 and 600 < h.now <= 640, "기준(600초)을 넘긴 뒤 첫 훑기에서 TERM"
    _run(sup, h, 5)
    assert not first.killed, "정지 기한(10초) 전에는 KILL 하지 않는다"
    _run(sup, h, 30)  # 정지 기한 10초 + 재시작 대기 5초
    assert first.killed, "TERM 에 안 끝나면 기한 뒤 KILL"
    assert first.terminated == 1, "기한 안에 TERM 을 거듭 보내지 않는다"
    assert len(h.spawned) == 2, "끝난 뒤에는 기존 규칙대로 다시 띄운다"
    assert not list(tmp_path.glob(f"{first.pid}.*")), "끝난 자식의 파일이 남았다"
    assert len(h.alerts) == 1


def test_stalled_child_that_obeys_term_is_restarted_without_kill(tmp_path) -> None:
    mod = load_supervisor()
    h = _StallHarness(obey_term=True)
    sup, first = _stalled_child(mod, h, tmp_path, "kill")
    _run(sup, h, 30)
    assert first.terminated == 1 and not first.killed
    assert len(h.spawned) == 2


def test_just_started_child_is_not_judged(tmp_path) -> None:
    """막 뜬 자식 — 이 자식이 뜬 뒤 쓴 파일이 없으면 보지 않는다(같은 pid 를 물려받은 옛 파일 무시)."""
    mod = load_supervisor()
    h = _StallHarness()
    sup = _stall_supervisor(mod, h, tmp_path, "kill")
    h.now = 5000.0
    sup.step()
    child = h.spawned[0]
    _touch(tmp_path, child.pid, _WALL0)  # 자식이 뜨기 5000초 전 파일
    _run(sup, h, 120)
    assert child.terminated == 0 and h.alerts == []


def test_child_that_never_wrote_an_alive_file_is_left_alone(tmp_path) -> None:
    """하트비트를 DB 로 직접 쓰는 루프(파일 없음)를 매달렸다고 잡으면 헛잡힘이다."""
    mod = load_supervisor()
    h = _StallHarness()
    sup = _stall_supervisor(mod, h, tmp_path, "kill")
    _run(sup, h, 3000)
    assert h.spawned[0].terminated == 0 and h.alerts == []


def test_off_mode_ignores_a_stalled_child(tmp_path) -> None:
    mod = load_supervisor()
    h = _StallHarness()
    _sup, first = _stalled_child(mod, h, tmp_path, "off")
    assert first.terminated == 0 and h.alerts == []
    assert not any("stalled" in line for line in h.logs)


def test_stall_limit_is_twice_the_budget_with_a_600s_floor(tmp_path) -> None:
    """예산 900초면 기준은 1800초 — 1200초 묵은 것은 아직 멈춤이 아니다."""
    mod = load_supervisor()
    h = _StallHarness()
    sup = _stall_supervisor(mod, h, tmp_path, "log", budget=900.0)
    sup.step()
    _touch(tmp_path, h.spawned[0].pid, h.wall() + 1)
    _run(sup, h, 1300)
    assert h.alerts == []
    _run(sup, h, 600)
    assert len(h.alerts) == 1


def test_stall_action_defaults_to_log() -> None:
    mod = load_supervisor()
    assert mod.stall_action_from_env({}) == "log", "첫 한 주는 기록만(사장님 답 2026-12-21)"
    assert mod.stall_action_from_env({mod.STALL_ACTION_ENV: "KILL"}) == "kill"
    assert mod.stall_action_from_env({mod.STALL_ACTION_ENV: "off"}) == "off"
    assert mod.stall_action_from_env({mod.STALL_ACTION_ENV: "terminate"}) == "log", "모르는 값으로 kill 이 켜지면 안 된다"


def test_stall_budget_reads_the_registry_and_falls_back_to_600(monkeypatch) -> None:
    mod = load_supervisor()
    assert mod.registry_stall_budget("CS_LOOP", None) == 2700.0, "등록부 신선도 예산을 그대로 쓴다"
    assert mod.registry_stall_budget("RQ_WORKER", 405) == 1215.0, "신고 간격 x 3 규칙도 DB 감시와 같다"
    assert mod.registry_stall_budget("NO_SUCH_KIND", None) == 600.0
    monkeypatch.setattr(mod, "_REGISTRY_BUDGET", False)  # import 실패를 흉내
    assert mod.registry_stall_budget("CS_LOOP", None) == 600.0


def test_alive_dir_env_name_matches_loop_heartbeat() -> None:
    """감독자는 앱을 import 하지 않아 같은 글자를 따로 적는다 — 갈리면 감시가 조용히 꺼진다."""
    from foms.services import loop_heartbeat

    assert load_supervisor().ALIVE_DIR_ENV == loop_heartbeat.ALIVE_DIR_ENV


def test_supervisor_module_does_not_import_the_app_at_load() -> None:
    """PID 1 은 DB 를 열지 않는다 — 등록부 import 는 함수 안에서, 파일이 바닥보다 묵었을 때만 한다."""
    text = SUPERVISOR_SOURCE.read_text(encoding="utf-8")
    top_imports = [line for line in text.splitlines() if line.startswith(("import ", "from "))]
    assert not [line for line in top_imports if "foms" in line or "models" in line or "sqlalchemy" in line]
    assert "create_engine" not in text and "make_engine_from_env" not in text
