"""워커 컨테이너의 모든 루프가 생존 신호를 남기는지 못박는다 (OPS-HEARTBEAT-01, F-5·F-6).

배경 루프가 죽어도 **아무도 죽음을 알리지 않았다** — 2026-02 워커 offline, 2026-08-31 SIDEFX
미배포를 두 번 다 사용자가 화면에서 먼저 발견했다. 2026-09-29 부터 감독자
(``tools/ops/worker_supervisor.py``)가 다시 띄우지만, 즉사 반복·정지는 하트비트로만 보인다.

여기서 지키는 계약:

* 감독자가 띄우는 모든 ``--loop`` 러너(배선 정본 ``worker_jobs``)는 등록부 상수로 자기 kind 를 선언한다.
  새 루프를 하트비트 없이 배선하면 이 테스트가 빨강이 된다(F-9 이 정확히 이 드리프트였다).
* 큐 소비 본체는 하트비트를 남기는 러너로 뜬다(맨 rq worker 는 자기 생존을 안 남겼다).
* 스윕이 터진 tick 도 하트비트를 남긴다 — "죽었다" 와 "이번 스윕만 실패" 가 갈려야 한다.
* 하트비트 실패는 본 작업을 막지 않되 조용히 사라지지도 않는다(경고 1건).
* 하트비트 metadata 에 고객 정보를 싣지 않는다.
"""
from __future__ import annotations

import argparse
import datetime
import importlib.util
import logging
import pathlib
import re

import pytest
from sqlalchemy import select

from db import engine
from foms.services import loop_heartbeat
from foms.services import sidefx_worker
from foms.services.sidefx_worker import WORKER_KIND_SPECS
from models import SideEffectWorkerHeartbeat

_REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
_START_SH = _REPO_ROOT / "start.sh"
_RQ_RUNNER = _REPO_ROOT / "tools" / "ops" / "run_rq_worker.py"

#: metadata 에 허용된 키. 이름·전화·주소 같은 고객 축이 새로 들어오면 red.
_ALLOWED_METADATA_KEYS = {
    # deadline_alerts = 도면 마감 알림 줄 수(설계서 2026-11-22 §9-8 — 받는 사람 이름 · 주문 번호 없음).
    "run_notification_escalation": {"interval_seconds", "outcome", "checked", "escalated",
                                    "operator_escalated", "pushed", "deadline_alerts", "regional_missing_alerts"},
    "run_naver_order_sync": {"interval_seconds", "outcome", "changed", "candidates",
                             "created", "pending_review"},
    "run_naver_settle_sync": {"interval_seconds", "ran", "status", "calls", "rows"},
    # CS 감시 루프 — 집계 수 · 마지막 정상 바퀴 시각 · WORKER env 하루 상한(관리 화면 천장)뿐(상담 id · 손님 글 없음).
    "run_cs_loop": {"interval_seconds", "outcome", "ingested", "reconciled", "needs_reply", "alerts",
                    "report_sent", "last_success_at", "daily_cap_usd"},
    # CS 빠른 길(C10-1) — 30초 사이 차례 수 · 넣은 글 · 집은 상담 · 두뇌 수 합과 마지막 결과 코드뿐.
    "run_cs_realtime": {"interval_seconds", "outcome", "ticks", "ingested", "picked", "brain_calls"},
    # CS 그림 미리 읽기(17.11 (b)) — 30초 사이 차례 수 · 읽은 묶음 · 실패 수와 마지막 결과 코드뿐.
    "run_cs_image_read": {"interval_seconds", "outcome", "ticks", "read", "failed"},
}


class _StopLoop(Exception):
    """테스트가 무한 루프를 끊는 신호(``time.sleep`` 자리에서 던진다)."""


def _load(path: pathlib.Path):
    """스크립트를 파일 경로로 읽어 온다(``scripts/``·``tools/`` 는 패키지가 아니다)."""
    spec = importlib.util.spec_from_file_location(f"{path.stem}_ut", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _loop_runners_in_start_sh() -> list:
    """WORKER 감독자가 ``--loop`` 로 띄울 수 있는 러너 파일 이름들(정렬).

    배선의 정본은 2026-09-29 부터 ``tools/ops/worker_supervisor.py`` 의 ``worker_jobs`` 다
    (예전 ``start.sh`` 의 ``&`` 줄). 켜짐 조건을 모두 켠 목록을 모집단으로 쓴다.
    """
    from tests.support.worker_jobs import loop_runner_names

    return loop_runner_names()


def _heartbeat_rows(kind: str) -> list:
    """해당 kind 의 하트비트 행(러너가 자기 세션으로 커밋하므로 엔진에서 직접 읽는다)."""
    table = SideEffectWorkerHeartbeat.__table__
    with engine.connect() as conn:
        return list(conn.execute(
            select(table.c.last_heartbeat_at, table.c.metadata_json)
            .where(table.c.worker_kind == kind)
        ))


# --------------------------------------------------------------------------- #
# 1. 배선 계약 — start.sh 가 띄우는 것 전부가 감시 대상이다
# --------------------------------------------------------------------------- #
def test_start_sh_actually_launches_loops():
    """이 파일의 다른 계약이 빈 목록 위에서 공회전하지 않는지부터 본다."""
    runners = _loop_runners_in_start_sh()
    assert len(runners) >= 5, runners


@pytest.mark.parametrize("runner_name", _loop_runners_in_start_sh())
def test_every_start_sh_loop_declares_a_registered_kind(runner_name):
    """하트비트를 안 남기는 루프를 배선하면 여기서 걸린다(F-9 의 드리프트 형태)."""
    source = (_REPO_ROOT / "scripts" / "maintenance" / f"{runner_name}.py").read_text(
        encoding="utf-8")
    match = re.search(r"^HEARTBEAT_WORKER_KIND = (WORKER_KIND_[A-Z_]+)$", source, re.M)
    assert match, f"{runner_name} 이 등록부 상수로 kind 를 선언하지 않는다"
    kind = getattr(sidefx_worker, match.group(1))
    assert kind in WORKER_KIND_SPECS, f"{kind} 가 판정 등록부에 없다 — 아무도 안 읽는다"


def test_queue_consumer_runs_through_the_heartbeat_runner():
    """맨 rq worker 는 자기 생존을 FOMS 표에 안 남긴다 — 러너를 거쳐야 한다.

    2026-09-08 이후 러너는 ``exec`` 가 아니라 감시 루프 안에서 백그라운드로 뜬다
    (PID 1 은 루프가 잡는다 — ``test_worker_supervisor_contract.py``). 여기서 지키는 것은
    그대로다: 큐 소비자는 **반드시 러너를 거친다**.
    """
    from tests.support.worker_jobs import jobs

    rq = [job for job in jobs() if "tools/ops/run_rq_worker.py" in job.argv]
    assert len(rq) == 1, "큐 소비자는 감독자가 러너로 띄운다"
    text = _START_SH.read_text(encoding="utf-8")
    code_lines = [ln.strip() for ln in text.splitlines() if not ln.strip().startswith("#")]
    assert not any("rq worker" in ln for ln in code_lines), (
        "맨 rq CLI 로 돌아가면 RQ_WORKER 하트비트가 사라진다"
    )


def test_rq_runner_drops_inherited_db_connections_in_the_child(monkeypatch):
    """fork 자식이 부모의 DB 연결을 물려받아 같이 쓰면 TLS 가 깨진다(2026-09-08 운영 결함).

    부모는 하트비트 때문에 DB 연결을 풀에 살려 두고, rq 는 잡마다 ``fork`` 한다.
    자식이 그 소켓을 그대로 쓰면 60초 뒤 부모의 다음 하트비트와 레코드가 섞여
    ``SSL error: decryption failed or bad record mac`` → 잡이 통째로 실패한다.
    실측: 정산 동기화 run 28·29 가 두 번 다 정확히 60초에 죽었다.

    rq 의 진짜 ``main_work_horse`` 는 잡을 돌리고 ``os._exit`` 한다 — 대역으로 끊는다.
    """
    runner = _load(_RQ_RUNNER)
    calls = []

    class _Engine:
        def dispose(self, close=True):
            calls.append(("dispose", close))

    monkeypatch.setattr(runner, "engine", _Engine())
    monkeypatch.setattr(runner.Worker, "main_work_horse",
                        lambda self, *a, **k: calls.append(("super", a)), raising=False)

    worker = runner.HeartbeatWorker.__new__(runner.HeartbeatWorker)
    worker._last_db_heartbeat_at = "부모에게서 물려받은 표식"
    runner.HeartbeatWorker.main_work_horse(worker, "job", "queue")

    assert calls == [("dispose", False), ("super", ("job", "queue"))], (
        "자식은 super() 로 넘어가기 전에 engine.dispose(close=False) 를 해야 한다 — "
        f"close=True 면 소켓의 진짜 주인인 부모 연결까지 끊는다. 실제 호출: {calls}"
    )
    assert worker._last_db_heartbeat_at is None, "자식이 부모의 하트비트 표식을 물려받았다"


def test_rq_runner_kind_is_registered():
    """큐 소비 본체의 kind 도 등록부에 있어야 판정된다."""
    runner = _load(_RQ_RUNNER)
    assert runner.HEARTBEAT_WORKER_KIND in WORKER_KIND_SPECS


# --------------------------------------------------------------------------- #
# 2. 공통 헬퍼 — 실패해도 본 작업을 막지 않되 삼키지도 않는다
# --------------------------------------------------------------------------- #
def test_helper_reports_success(app):
    """정상 경로: True 를 돌려주고 행이 생긴다."""
    kind = "DELIVERY"
    assert loop_heartbeat.emit_heartbeat(engine, kind, metadata={"n": 1}) is True
    rows = _heartbeat_rows(kind)
    assert len(rows) == 1 and rows[0].metadata_json == {"n": 1}


def test_helper_swallows_failure_but_leaves_a_warning_and_a_sentry_event(monkeypatch, caplog):
    """음성 대조군 — 예외를 올리지 않되 경고 1건 + Sentry 이벤트를 남긴다."""
    def _boom(*args, **kwargs):
        raise RuntimeError("side_effect_worker_heartbeats is unreachable")

    captured = []
    # 모듈 최상단 import 라 loop_heartbeat 쪽 이름을 갈아야 한다(지연 import 는 계층
    # 래칫이 금지한다 — tests/contracts/runtime/test_layer_dependency_ratchet.py).
    monkeypatch.setattr(loop_heartbeat, "upsert_heartbeat", _boom)
    monkeypatch.setattr(loop_heartbeat, "capture_exception",
                        lambda *a, **k: captured.append(True))
    logger = logging.getLogger("loop_heartbeat_ut")

    with caplog.at_level(logging.WARNING, logger="loop_heartbeat_ut"):
        result = loop_heartbeat.emit_heartbeat(engine, "DELIVERY", logger=logger)

    assert result is False
    records = [r for r in caplog.records if r.name == "loop_heartbeat_ut"]
    assert len(records) == 1, "하트비트 실패가 조용히 사라졌다"
    assert "heartbeat" in records[0].getMessage()
    assert captured == [True], "Sentry 로 안 갔다"


def test_helper_touches_the_alive_file_even_when_the_db_write_fails(monkeypatch, tmp_path):
    """감독자의 멈춤 감시(설계서 2026-12-21 3.5 ③) — DB 가 멎어도 "프로세스는 돈다" 는 보여야 한다."""
    def _boom(*args, **kwargs):
        raise RuntimeError("db down")

    monkeypatch.setattr(loop_heartbeat, "upsert_heartbeat", _boom)
    monkeypatch.setattr(loop_heartbeat, "capture_exception", lambda *a, **k: None)
    monkeypatch.setenv(loop_heartbeat.ALIVE_DIR_ENV, str(tmp_path))

    assert loop_heartbeat.emit_heartbeat(engine, "CS_LOOP", metadata={"interval_seconds": 900}) is False
    alive = pathlib.Path(loop_heartbeat.alive_file_path(str(tmp_path), "CS_LOOP"))
    assert alive.exists(), "DB 쓰기 실패에 '살아 있음' 파일까지 안 남았다"
    assert alive.read_text(encoding="ascii") == "900", "감독자가 신고 간격으로 예산을 잡는다"


def test_helper_writes_no_alive_file_without_the_supervisor_env(monkeypatch, tmp_path):
    """음성 대조군 — 감독자 밖(web · 시험 · cron)에서는 아무 파일도 만들지 않는다."""
    monkeypatch.setattr(loop_heartbeat, "upsert_heartbeat", lambda *a, **k: None)
    monkeypatch.delenv(loop_heartbeat.ALIVE_DIR_ENV, raising=False)
    monkeypatch.chdir(tmp_path)

    assert loop_heartbeat.emit_heartbeat(engine, "CS_LOOP") is True
    assert loop_heartbeat.touch_alive_file("CS_LOOP") is False
    assert list(tmp_path.iterdir()) == []


# --------------------------------------------------------------------------- #
# 3. 루프 3종 — 스윕이 터진 tick 도 하트비트를 남긴다
# --------------------------------------------------------------------------- #
def _drive_one_tick(runner, monkeypatch, call):
    """러너의 진짜 ``_run_loop`` 를 1 tick 만 돌린다(``time.sleep`` 자리에서 끊는다)."""
    def _sleep(_seconds):
        raise _StopLoop

    monkeypatch.setattr(runner.time, "sleep", _sleep)
    with pytest.raises(_StopLoop):
        call()


def test_escalation_loop_beats_even_when_the_sweep_explodes(app, monkeypatch):
    """스윕이 터져도 루프는 살아 있고, 그 사실이 하트비트에 남는다."""
    runner = _load(_REPO_ROOT / "scripts" / "maintenance" / "run_notification_escalation.py")
    kind = runner.HEARTBEAT_WORKER_KIND
    assert _heartbeat_rows(kind) == []

    def _boom(_dry_run):
        raise RuntimeError("escalation exploded")

    monkeypatch.setattr(runner, "_sweep_once", _boom)
    _drive_one_tick(runner, monkeypatch, lambda: runner._run_loop(60, False, True))

    rows = _heartbeat_rows(kind)
    assert len(rows) == 1
    assert rows[0].metadata_json["outcome"] == "sweep_failed"


def test_order_sync_loop_beats_even_when_the_sweep_explodes(app, monkeypatch):
    """수집이 조용히 멎는 것이 최악이라 실패 tick 도 신호를 남긴다."""
    runner = _load(_REPO_ROOT / "scripts" / "maintenance" / "run_naver_order_sync.py")
    kind = runner.HEARTBEAT_WORKER_KIND
    assert _heartbeat_rows(kind) == []

    def _boom(_dry_run):
        raise RuntimeError("ingest exploded")

    monkeypatch.setattr(runner, "_sweep_once", _boom)
    _drive_one_tick(runner, monkeypatch, lambda: runner._run_loop(300, False, True))

    rows = _heartbeat_rows(kind)
    assert len(rows) == 1
    assert rows[0].metadata_json["outcome"] == "sweep_failed"


def test_settle_sync_loop_beats_outside_its_window(app, monkeypatch):
    """창 밖 tick 도 남긴다 — 안 그러면 하루 대부분이 '죽은 것' 처럼 보인다."""
    runner = _load(_REPO_ROOT / "scripts" / "maintenance" / "run_naver_settle_sync.py")
    kind = runner.HEARTBEAT_WORKER_KIND
    assert _heartbeat_rows(kind) == []

    monkeypatch.setattr(runner, "should_run", lambda *a, **k: False)
    args = argparse.Namespace(at="05:30", window=10, tick=5, dry_run=False, json=True,
                              backfill_from=None, loop=True)
    _drive_one_tick(runner, monkeypatch, lambda: runner._run_loop(args))

    rows = _heartbeat_rows(kind)
    assert len(rows) == 1
    assert rows[0].metadata_json["ran"] is False


def _settle_result_like_production() -> dict:
    """운영 run 38(2026-09-10 05:30 KST)이 돌려준 모양 그대로 — ``calls``·``rows`` 는 **dict** 다.

    ``run_settle_sync`` 의 ``_finish`` 는 ``_SyncContext.stats`` 를 그대로 싣고, 그 초기값은
    ``{"calls": {}, "rows": {}, ...}`` (endpoint 별·table 별 카운터)이다. 이 모양으로 러너를
    돌려야 2026-09-10 사고(성공 tick 직후 ``int(dict)`` TypeError 로 루프 사망)가 재현된다 —
    정수를 넣은 가짜 결과는 그 사고를 못 본다.
    """
    return {
        "ok": True, "status": "OK", "run_id": 38, "dry_run": False, "error": None,
        "scope": {"from": "2026-08-11", "to": "2026-09-24"},
        "stats": {
            "calls": {"settle/case": 45, "settle/daily": 3, "settle/commission-details": 45},
            "rows": {"naver_settle_daily": 40, "naver_settle_case": 12},
            "retro_changes": [], "partitions": 3,
        },
    }


def _settle_args() -> argparse.Namespace:
    """``run_naver_settle_sync --loop`` 인자(창 안 판정은 ``should_run`` 패치로 정한다)."""
    return argparse.Namespace(at="05:30", window=10, tick=5, dry_run=False, json=True,
                              backfill_from=None, loop=True)


def test_settle_sync_loop_survives_a_successful_run_tick(app, monkeypatch):
    """창 안 **성공** tick 뒤에도 루프가 살아 있고 하트비트가 남는다 (2026-09-10 사고).

    운영에서 매일 05:30 정기 실행(61초, OK)이 끝난 그 tick 에 ``_heartbeat_metadata`` 가
    ``int(dict)`` 로 터져 루프 프로세스가 죽었다 — 그 줄은 ``_run_loop`` 의 ``try`` 밖이었고
    ``start.sh`` 백그라운드 루프엔 감독자가 없어, 하트비트는 실행 직전 tick 에 멈춘 채 다음
    WORKER 재배포까지 STALE 이었다(일일 점검 이틀 연속 red).
    """
    runner = _load(_REPO_ROOT / "scripts" / "maintenance" / "run_naver_settle_sync.py")
    kind = runner.HEARTBEAT_WORKER_KIND
    assert _heartbeat_rows(kind) == []

    monkeypatch.setattr(runner, "should_run", lambda *a, **k: True)
    monkeypatch.setattr(runner, "_sync_once",
                        lambda _dry_run, _backfill_from: _settle_result_like_production())
    _drive_one_tick(runner, monkeypatch, lambda: runner._run_loop(_settle_args()))

    rows = _heartbeat_rows(kind)
    assert len(rows) == 1, "성공 tick 이 하트비트를 못 남겼다 — 루프가 죽는 자리다"
    meta = rows[0].metadata_json
    assert meta["ran"] is True and meta["status"] == "OK", meta
    assert meta["calls"] == 93 and meta["rows"] == 52, meta


def test_settle_sync_loop_beats_even_when_metadata_building_explodes(app, monkeypatch):
    """metadata 조립 결함이 다시 생겨도 루프는 살고 하트비트는 남는다 — 경고 + Sentry 1건.

    조립은 생존 신호의 곁가지다. 그것이 터져서 신호 자체가 끊기면 "죽었다" 와 구분이 안 된다.
    """
    runner = _load(_REPO_ROOT / "scripts" / "maintenance" / "run_naver_settle_sync.py")
    kind = runner.HEARTBEAT_WORKER_KIND
    assert _heartbeat_rows(kind) == []

    captured: list = []
    monkeypatch.setattr(runner, "capture_exception", lambda *a, **k: captured.append(1))

    def _boom(**_kw):
        raise TypeError("metadata exploded")

    monkeypatch.setattr(runner, "_heartbeat_metadata", _boom)
    monkeypatch.setattr(runner, "should_run", lambda *a, **k: True)
    monkeypatch.setattr(runner, "_sync_once",
                        lambda _dry_run, _backfill_from: _settle_result_like_production())
    _drive_one_tick(runner, monkeypatch, lambda: runner._run_loop(_settle_args()))

    rows = _heartbeat_rows(kind)
    assert len(rows) == 1, "조립이 터졌다고 하트비트까지 사라졌다"
    meta = rows[0].metadata_json
    assert meta["ran"] is True and meta["interval_seconds"] == 5, meta
    assert set(meta) == _ALLOWED_METADATA_KEYS["run_naver_settle_sync"], meta
    assert captured == [1], "조립 실패가 Sentry 에 안 남는다"


def test_loops_declare_their_real_tick_interval(app, monkeypatch):
    """신고 값이 실제 간격과 갈리면 판정 예산이 틀린다 — 루프가 받은 값을 그대로 싣는다.

    수집 루프는 구간마다 다른 값을 신고한다: 스윕 **앞**에서는 받은 간격(1800)으로 예산을
    넓히고, 스윕이 끝나면 낮잠 길이(60)를 신고해 좁힌다. 둘 다 하드코딩이 아니라 루프가
    받은 값에서 나와야 한다.
    """
    runner = _load(_REPO_ROOT / "scripts" / "maintenance" / "run_naver_order_sync.py")
    kind = runner.HEARTBEAT_WORKER_KIND
    assert _heartbeat_rows(kind) == []

    declared: list = []
    real_emit = runner.emit_heartbeat

    def _emit(engine, worker_kind, *, metadata=None, logger=None, **kw):
        declared.append(int((metadata or {}).get("interval_seconds") or 0))
        return real_emit(engine, worker_kind, metadata=metadata, logger=logger, **kw)

    monkeypatch.setattr(runner, "emit_heartbeat", _emit)
    monkeypatch.setattr(runner, "_sweep_once", lambda _dry: {"changed": 0})
    _drive_one_tick(runner, monkeypatch, lambda: runner._run_loop(1800, False, True))

    rows = _heartbeat_rows(kind)
    assert len(rows) == 1
    assert declared[0] == 1800, f"스윕 앞 신고={declared[0]} — 받은 간격을 안 싣는다"
    assert rows[0].metadata_json["interval_seconds"] == runner.HEARTBEAT_TICK_SECONDS, (
        "스윕 뒤 신고가 낮잠 길이가 아니다 — 자는 구간 예산이 되넓어진다")


def test_rq_worker_declares_its_dequeue_cadence():
    """rq 는 놀 때 ``worker_ttl - 15`` 주기로만 heartbeat 를 부른다 — 그 값을 신고한다."""
    runner = _load(_RQ_RUNNER)

    class _Probe(runner.HeartbeatWorkerMixin):
        dequeue_timeout = 405

        def queue_names(self):
            return ["default"]

    assert _Probe().db_heartbeat_metadata()["interval_seconds"] == 405


@pytest.mark.parametrize("runner_name", sorted(_ALLOWED_METADATA_KEYS))
def test_heartbeat_metadata_never_carries_customer_information(runner_name):
    """metadata 는 운영 감시용 집계 수치만 싣는다(이름·전화·주소 금지)."""
    runner = _load(_REPO_ROOT / "scripts" / "maintenance" / f"{runner_name}.py")
    if runner_name == "run_naver_settle_sync":
        # calls·rows 는 실제 반환 모양(dict)으로 — 정수 가짜는 2026-09-10 사고를 못 봤다.
        payload = runner._heartbeat_metadata(ran_now=True, result={
            "status": "OK",
            "stats": {"calls": {"settle/case": 3}, "rows": {"naver_settle_case": 9}},
            "customer_name": "홍길동", "phone": "010-0000-0000"})
    else:
        payload = runner._heartbeat_metadata({
            "checked": 1, "escalated": 1, "operator_escalated": 0, "delivery": {"pushed": 2},
            "changed": 1, "candidates": 2, "created": 1, "pending_review": 0,
            "customer_name": "홍길동", "phone": "010-0000-0000"})
    assert set(payload) == _ALLOWED_METADATA_KEYS[runner_name]


# --------------------------------------------------------------------------- #
# 4. 큐 소비 본체 — rq 하트비트 자리에서 같이 뛴다
# --------------------------------------------------------------------------- #
def _mixin_probe(runner):
    """Redis 없이 mixin 만 시험하기 위한 최소 객체."""
    calls = []

    class _Probe(runner.HeartbeatWorkerMixin):
        db_heartbeat_interval = 60

        def db_heartbeat_metadata(self):
            return {"queues": "default", "successful": 0, "failed": 0, "state": "idle"}

    return _Probe(), calls


def test_rq_heartbeat_is_throttled_between_ticks(monkeypatch):
    """바쁜 워커는 잡마다 heartbeat 를 부른다 — DB 는 간격을 두고만 때린다."""
    runner = _load(_RQ_RUNNER)
    probe, calls = _mixin_probe(runner)

    def _fake_emit(*args, **kwargs):
        calls.append(kwargs.get("metadata"))
        return True

    monkeypatch.setattr(runner, "emit_heartbeat", _fake_emit)
    t0 = datetime.datetime(2026, 9, 8, 0, 0, 0)

    assert probe.maybe_emit_db_heartbeat(t0) is True
    assert probe.maybe_emit_db_heartbeat(t0 + datetime.timedelta(seconds=59)) is False
    assert probe.maybe_emit_db_heartbeat(t0 + datetime.timedelta(seconds=61)) is True
    assert len(calls) == 2


def test_rq_heartbeat_retries_after_a_failed_write(monkeypatch):
    """기록에 실패한 tick 은 조임 시계를 전진시키지 않는다 — 다음 tick 이 다시 시도한다."""
    runner = _load(_RQ_RUNNER)
    probe, _ = _mixin_probe(runner)
    monkeypatch.setattr(runner, "emit_heartbeat", lambda *a, **k: False)
    t0 = datetime.datetime(2026, 9, 8, 0, 0, 0)

    assert probe.maybe_emit_db_heartbeat(t0) is False
    assert probe._last_db_heartbeat_at is None

    monkeypatch.setattr(runner, "emit_heartbeat", lambda *a, **k: True)
    assert probe.maybe_emit_db_heartbeat(t0 + datetime.timedelta(seconds=1)) is True


def test_rq_worker_class_wraps_rq_heartbeat():
    """mixin 이 rq Worker 앞에 서야 ``heartbeat()`` 가 우리 것을 먼저 탄다."""
    runner = _load(_RQ_RUNNER)
    order = runner.HeartbeatWorker.__mro__
    assert order.index(runner.HeartbeatWorkerMixin) < order.index(runner.Worker)


def test_nightly_cron_kind_is_registered_with_a_25_hour_budget():
    """밤 작업 종류가 등록부에 있고, 예산은 25시간 · 간격 신고 없음 · cron 표시."""
    spec = WORKER_KIND_SPECS[sidefx_worker.WORKER_KIND_NIGHTLY_CRON]
    assert sidefx_worker.WORKER_KIND_NIGHTLY_CRON == "NIGHTLY_CRON"
    assert spec.max_heartbeat_age == 90000
    assert spec.service == sidefx_worker.SERVICE_CRON
    assert spec.scan_lag_limit is None and spec.outbox_scoped is False


def test_every_registered_kind_names_its_service():
    """새 종류를 등록하며 "어느 서비스 것인가" 를 안 달면 빨개진다 — 정지 감시 목록이 이 표시에서 나온다."""
    for kind, spec in WORKER_KIND_SPECS.items():
        assert spec.service in sidefx_worker.SERVICES, (
            f"{kind} 에 service 표시(worker/sidefx/cron)가 없다 — 정지 감시가 못 본다")
    assert set(sidefx_worker.kinds_for_service("sidefx")) == set(sidefx_worker.WORKER_KINDS)
