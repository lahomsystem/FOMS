"""운영 점검: 손으로 다시 쓴 함수마다 옛 함수와 같은 자료를 넣어 답이 같은지 견준다."""
from __future__ import annotations

import datetime
import itertools
import json
import logging
from types import SimpleNamespace

import pytest
from flask import g, session
from werkzeug.security import generate_password_hash

import foms.api.foms_rum as old_rum
import foms.api.ops_drift as old_drift
import foms.api.ops_worker_heartbeat as old_heartbeat
import foms.areas.operations.routes.checks as new_checks
import foms.areas.operations.routes.rum as new_rum
import foms.areas.operations.service.backup as new_backup
import foms.areas.operations.service.rum_store as new_store
import foms.services.backup_status as old_backup
import foms.services.common.dashboard_cache as dashboard_cache
import foms.services.rum_aggregate as old_aggregate
import foms.web.admin.backup_status as old_backup_views
from db import db_session
from db import relax_statement_timeout as old_relax
from foms.areas.operations.queries.drift import relax_statement_timeout as new_relax
from foms.areas.operations.routes.checks import drift_audit, worker_heartbeats
from foms.areas.operations.service.rum_payload import validate_rum_payload
from foms.areas.operations.service.rum_report import build_rum_report, day_stats
from foms.areas.operations.service.worker_heartbeats import summarize_heartbeats
from foms.services.datetime_kst import now_utc_naive
from foms.services.sidefx_worker import WORKER_KINDS, ReadinessThresholds
from models import Order, SecurityLog, SideEffectWorkerHeartbeat, SystemSetting, User
from tests.support.fragver_fake_redis import FakeRedis

NAV = {"dns": 0, "conn": 120, "ttfb": 310, "resp": 40, "dcl": 900, "redir": 0}
SLOW = [{"h": "cdn.jsdelivr.net", "p": ".css", "d": 4800, "s": 120, "c": 0, "k": "link"}]
STUCK = {"html": "a", "body": "b", "hov": "hidden", "bov": "visible", "ov": ["div#x.y"], "under": "a.z", "y": 0,
         "max": 800, "dy": -300}
#: 칸마다 넣어 볼 값. 받아들이는 값과 거르는 값을 섞는다.
TRIES = {
    "metric": ["LCP", "INP", "LOAD", "SWAP", "STUCK", "lcp", "XXX", 7, None, ["LCP"]],
    "value": [0, 1234, 12.5, 120000, 120000.5, 120001, -1, True, "1", None, float("nan"), float("inf")],
    "path": [None, "/erp", "/", "", "//evil", "erp", "/a?b", "/a#b", "/a\nb", "/" + "a" * 499, "/" + "a" * 500, 5],
    "viewport": [None, "1920x1080", "0x1", "1x0", "1x10000", "10001x1", "1x10001", "1x2x3", "axb", "1", 5, "1" * 33],
    "mobile_v2": [None, True, False, 1, "yes"],
    "nav": [NAV, {**NAV, "dns": -1}, {**NAV, "more": 1}, {**NAV, "dns": True}, None, []],
    "slow": [SLOW, [], [{**SLOW[0], "p": "/static/a.js?v=1"}], [{**SLOW[0], "p": "/static/a.js"}], None, SLOW * 9],
    "stuck": [STUCK, {**STUCK, "y": "0"}, {**STUCK, "more": 1}, None, []],
    "extra": [1],
}


def payloads():
    """한 칸씩, 그리고 두 칸씩 바꿔 본 본문."""
    for metric in TRIES["metric"]:
        base = {"metric": metric, "value": 100, "path": "/erp"}
        yield base
        for one, two in itertools.combinations(TRIES, 2):
            for a, b in itertools.product(TRIES[one], TRIES[two]):
                yield {**base, one: a, two: b}
        yield {**base, "nav": NAV, "slow": SLOW}
        yield {**base, "nav": NAV, "slow": SLOW, "stuck": STUCK}
        yield {"value": 1}
    yield from (None, [], "글자", 3, {})


def test_every_measurement_is_judged_the_same(app):
    """받아들이는지, 까닭이 무엇인지, 기록할 값이 무엇인지가 모두 같다."""
    accepted = refused = 0
    with app.test_request_context("/api/foms/rum", method="POST"):
        for payload in payloads():
            old = old_rum._validate_rum_payload(payload)
            new = validate_rum_payload(payload, "/api/foms/rum")
            assert repr(new) == repr(old), payload
            accepted, refused = accepted + (old[1] is None), refused + (old[1] is not None)
    assert accepted > 500 and refused > 5000


def _observations():
    """심박의 나이 · 알려 온 간격 · 밤 작업의 상태를 바꿔 가며 만든 관측값."""
    ages = (None, 0, 29, 30, 31, 400, 100_000, 10**7)
    metas = (None, {}, {"phase": "running"}, {"phase": "done", "failed_steps": ["a", 3], "step_count": 4, "duration_seconds": 9})
    for age, meta, lag, dead in itertools.product(ages, metas, (None, 0, 59, 61, 10**6), (0, 3)):
        beats = {} if age is None else {
            kind: {"age_seconds": age, "oldest_lag_seconds": lag, "interval_seconds": None} for kind in WORKER_KINDS
        }
        if meta is not None:
            beats["NIGHTLY_CRON"] = {"age_seconds": age or 0, "interval_seconds": None, "metadata": meta}
        yield {"heartbeats": beats, "oldest_pending_lag": lag, "dead_count": dead}
    yield {}
    yield {"heartbeats": {"처음 보는 일꾼": {"age_seconds": 1}, WORKER_KINDS[0]: {"age_seconds": 700, "interval_seconds": 600}}}


def test_every_heartbeat_is_judged_the_same():
    answers = set()
    for observed in _observations():
        old = old_heartbeat.summarize_heartbeats(observed)
        assert summarize_heartbeats(observed) == old, observed
        answers.add(old["ready"])
    assert answers == {True, False}
    limits = ReadinessThresholds(max_dead=5)
    observed = {"heartbeats": {}, "dead_count": 5}
    assert summarize_heartbeats(observed, limits) == old_heartbeat.summarize_heartbeats(observed, limits)


def _filled_redis(shape: str) -> FakeRedis:
    """14일치 측정값. 모양에 따라 요즘 느려졌거나, 쓰는 사람이 줄었거나, 자료가 모자란다."""
    redis = FakeRedis()
    for ago, date in enumerate(old_aggregate.recent_kst_dates(14)):
        recent = ago in (1, 2)
        slow = recent and shape in ("slow", "fewer people")
        count = {"few": 12, "fewer people": 40 if recent else 200, "half a day": 200 if ago != 1 else 3}.get(shape, 60)
        for n in range(count):
            value = 4000 if slow and n % (2 if shape == "slow" else 10) == 0 else 40 * (n % 9)
            old_aggregate.record_metric("LOAD", value, redis_client=redis, date_str=date)
            old_aggregate.record_metric("INP", 7000 if n % 7 == 0 else 90, redis_client=redis, date_str=date)
    return redis


@pytest.mark.parametrize(("shape", "slower"), [
    ("steady", False), ("slow", True), ("fewer people", False), ("few", False), ("half a day", False), ("empty", False),
])
def test_speed_report_is_the_same(shape, slower):
    """느려졌는지의 판정 · 경고 글 · 날마다의 값이 모두 같다."""
    redis = FakeRedis() if shape == "empty" else _filled_redis(shape)
    for days in (-1, 1, 7, 8, 35):
        old = old_aggregate.build_rum_report(redis, days)
        assert build_rum_report(redis, days) == old
        assert old["regressed"] is slower
    assert bool(old["warnings"]) is (shape in ("slow", "fewer people"))
    date = old_aggregate.recent_kst_dates(2)[1]
    assert day_stats(redis, date, "LOAD") == old_aggregate.day_stats(redis, date, "LOAD")


def test_counting_a_measurement_leaves_the_same_values(monkeypatch):
    """Redis 의 이름 · 칸 · 수가 글자까지 같다. 없는 이름과 못 읽는 값은 똑같이 버린다."""
    old_redis, new_redis = FakeRedis(), FakeRedis()
    tries = itertools.product(("LCP", "INP", "LOAD", "SWAP", "STUCK", None, 3), (0, 49.9, 50, "77", 5000, 1e9, -1, None, "x", float("nan"), float("inf")))
    for metric, value in tries:
        for day in ("2026-01-02", None):
            old = old_aggregate.record_metric(metric, value, redis_client=old_redis, date_str=day)
            assert new_store.record_metric(metric, value, redis_client=new_redis, date_str=day) is old
    assert new_redis.hashes == old_redis.hashes
    assert "foms:rum:v2:2026-01-02:LCP" in new_redis.hashes
    assert new_store.build_rum_key("2026-01-02", "INP") == old_aggregate.build_rum_key("2026-01-02", "INP")

    def broken():
        raise RuntimeError("끊김")

    monkeypatch.setattr(dashboard_cache, "get_dashboard_redis", broken)
    monkeypatch.setattr(new_store, "get_dashboard_redis", broken)
    assert (old_aggregate.record_metric("LCP", 1), new_store.record_metric("LCP", 1)) == (False, False)


def test_time_limit_is_lifted_the_same():
    """PostgreSQL 에만 시간 제한을 푸는 명령을 보내고, 다른 DB 에는 아무것도 보내지 않는다."""
    def sent(relax, dialect):
        commands = []
        bind = SimpleNamespace(dialect=SimpleNamespace(name=dialect))
        relax(SimpleNamespace(get_bind=lambda: bind, execute=lambda command: commands.append(str(command))))
        return commands

    for relax in (old_relax, new_relax):
        assert sent(relax, "postgresql") == ["SET LOCAL statement_timeout = 0"]
        assert sent(relax, "sqlite") == []


def test_measurements_expire_after_35_days():
    calls = []

    class Watched(FakeRedis):
        def pipeline(self, *args, **kwargs):
            pipe = super().pipeline(*args, **kwargs)
            real = pipe.expire
            pipe.expire = lambda key, seconds: (calls.append((key, seconds)), real(key, seconds))[1]
            return pipe

    old_aggregate.record_metric("LCP", 1, redis_client=Watched(), date_str="2026-01-02")
    new_store.record_metric("LCP", 1, redis_client=Watched(), date_str="2026-01-02")
    assert calls == [("foms:rum:v2:2026-01-02:LCP", 35 * 24 * 3600)] * 2


NOW = datetime.datetime(2026, 1, 10, 12, 0)


@pytest.mark.parametrize("heartbeat", [
    None, {}, {"key": "a"}, {"received_at": 5, "finished_at": None}, {"received_at": "엉터리"},
    {"received_at": "2026-01-10T11:00:00"}, {"received_at": "", "finished_at": "2026-01-10T11:00:00Z"},
    {"received_at": "2026-01-10T20:00:00+09:00"}, {"received_at": "2026-01-09T06:00:00"},
    {"received_at": "2026-01-09T05:59:59"}, {"received_at": "2026-01-01T00:00:00", "finished_at": "2026-01-10T11:00:00Z"},
    {"received_at": "2026-01-11T00:00:00"},
])
def test_backup_is_judged_the_same(heartbeat):
    assert new_backup.evaluate_backup_status(heartbeat, now=NOW) == old_backup.evaluate_backup_status(heartbeat, now=NOW)


@pytest.mark.parametrize("stored", ["없음", {}, {"key": "a"}, [1], "글자"])
def test_stored_heartbeat_leads_to_the_same_judgement(app, stored):
    """저장된 값이 비었거나 모양이 틀렸을 때도 상황판의 판정이 같다."""
    if stored != "없음":
        db_session.add(SystemSetting(setting_key=old_backup.HEARTBEAT_SETTING_KEY, setting_value=stored))
        db_session.commit()
    old, new = old_backup.load_heartbeat(db_session), new_backup.load_heartbeat(db_session)
    assert new == (old or None)
    assert new_backup.evaluate_backup_status(new, now=NOW) == old_backup.evaluate_backup_status(old, now=NOW)


@pytest.fixture
def people(app):
    """관리자와 영업 직원의 번호."""
    users = [User(username=f"ops_{role}", password=generate_password_hash("pw"), role=role, name="점검") for role in ("ADMIN", "STAFF")]
    db_session.add_all(users)
    db_session.commit()
    return {"admin": users[0].id, "staff": users[1].id, None: None}


def call(app, view, user_id, **request):
    """주소를 거치지 않고 view 를 바로 불러 (상태 코드, 답) 을 준다."""
    with app.test_request_context(**request):
        g.current_user = db_session.get(User, user_id) if user_id else None
        if user_id:
            session["user_id"] = user_id
        answer = app.make_response(view())
        body = answer.get_json(silent=True)
        return answer.status_code, body if body is not None else answer.get_data(as_text=True)


@pytest.mark.parametrize("who", ["admin", "staff", None])
def test_daily_checks_answer_the_same(app, people, monkeypatch, who):
    """어긋난 주문과 멈춘 워커가 섞여 있어도, 누가 불러도 답이 같다. 걸린 시간은 잴 때마다 0.25초씩 가는 시계로 견준다."""
    for module in (old_drift, old_heartbeat, new_checks):
        ticks = itertools.count()
        monkeypatch.setattr(module, "time", SimpleNamespace(perf_counter=lambda ticks=ticks: next(ticks) * 0.25))
    for n, stage in enumerate(("MEASURE", "DRAWING", "MEASURE")):
        db_session.add(Order(
            received_date="2026-01-02", customer_name="점검 고객", phone="010-0000-0000", address="서울", product="장",
            status="MEASURE", is_erp_order=True, erp_stage_code=stage, as_axis_status="COMPLETED" if n else None,
            structured_data={"workflow": {"stage": "MEASURE"}, "payment": {"deposit": 1000 * n}},
        ))
    old_time = now_utc_naive() - datetime.timedelta(days=3)
    db_session.add_all([
        SideEffectWorkerHeartbeat(worker_kind=WORKER_KINDS[0], last_heartbeat_at=old_time),
        SideEffectWorkerHeartbeat(worker_kind="처음 보는 일꾼", last_heartbeat_at=old_time),
    ])
    db_session.commit()
    drift = call(app, old_drift.drift_audit, people[who])
    assert call(app, drift_audit, people[who]) == drift
    beats = call(app, old_heartbeat.worker_heartbeats, people[who])
    new_beats = call(app, worker_heartbeats, people[who])
    assert drift[0] == beats[0] == {"admin": 200, "staff": 403, None: 401}[who]
    if who == "admin":
        assert drift[1]["data"]["drift_total"] > 0
        assert drift[1]["data"]["elapsed_ms"] == beats[1]["data"]["elapsed_ms"] == 250
        assert beats[1]["data"]["unknown_kinds"] == ["처음 보는 일꾼"]
        for _status, body in (beats, new_beats):
            body["data"]["kinds"][WORKER_KINDS[0]].pop("age_seconds")
            for failure in body["data"]["failures"]:
                failure.pop("detail", None)
    assert new_beats == beats


@pytest.mark.parametrize("who", ["admin", "staff", None])
@pytest.mark.parametrize("query", ["", "?days=1", "?days=35", "?days=36", "?days=0", "?days=칠", "?days="])
def test_speed_report_address_answers_the_same(app, people, monkeypatch, who, query):
    redis = _filled_redis("slow")
    for found in (redis, None):
        monkeypatch.setattr(dashboard_cache, "get_dashboard_redis", lambda found=found: found)
        monkeypatch.setattr(new_rum, "get_dashboard_redis", lambda found=found: found)
        path = f"/api/foms/rum/report{query}"
        assert call(app, new_rum.rum_report, people[who], path=path) == call(app, old_rum.rum_report, people[who], path=path)


@pytest.mark.parametrize("body", [
    '{"metric": "LCP", "value": 120}', '{"metric": "LCP", "value": 120, "path": "/한글"}', '{"metric": "XXX"}', "깨진 글", "",
])
def test_measurement_address_answers_and_writes_the_same(app, monkeypatch, caplog, body):
    """답뿐 아니라 로그 한 줄과 쌓인 값도 같다."""
    seen = []
    for view in (old_rum.ingest_rum_event, new_rum.ingest_rum_event):
        redis = FakeRedis()
        monkeypatch.setattr(dashboard_cache, "get_dashboard_redis", lambda redis=redis: redis)
        monkeypatch.setattr(new_store, "get_dashboard_redis", lambda redis=redis: redis)
        caplog.clear()
        with caplog.at_level(logging.INFO, logger="foms.rum"):
            answer = call(app, view, None, path="/api/foms/rum", method="POST", data=body, content_type="application/json")
        seen.append((answer, [r.getMessage() for r in caplog.records if r.name == "foms.rum"], redis.hashes))
    assert seen[0] == seen[1]
    assert bool(seen[0][2]) is (seen[0][0][0] == 200)


@pytest.mark.parametrize("sent", [
    {"finished_at": "2026-01-10T11:00:00Z", "key": "db/a.age", "size_bytes": 5, "sha256": "a" * 64, "toc_entries": 9, "모르는 칸": 1},
    {"key": ""}, {}, [1], "글자",
])
@pytest.mark.parametrize("signed", [True, False])
def test_heartbeat_address_answers_and_stores_the_same(app, monkeypatch, sent, signed):
    """답 · 설정 줄 · 보안 기록이 모두 같다."""
    from foms.areas.operations.routes.backup import backup_heartbeat

    monkeypatch.setenv("FOMS_BACKUP_HEARTBEAT_SECRET", "test-only")
    monkeypatch.setattr(old_backup, "now_utc_naive", lambda: NOW)
    raw = json.dumps(sent).encode()
    seen = []
    for view in (old_backup_views.backup_heartbeat, backup_heartbeat):
        db_session.query(SystemSetting).delete()
        db_session.query(SecurityLog).delete()
        db_session.commit()
        signature = _sign(raw) if signed else "0" * 64
        answer = call(app, view, None, path="/api/ops/backup-heartbeat", method="POST", data=raw,
                      content_type="application/json", headers={old_backup.SIGNATURE_HEADER: signature})
        rows = [(r.setting_key, r.setting_value, r.description) for r in db_session.query(SystemSetting)]
        logs = [(r.user_id, r.action, r.target_type, r.target_id, r.message, r.detail) for r in db_session.query(SecurityLog)]
        seen.append((answer, rows, logs))
    assert seen[0] == seen[1]
    assert len(seen[0][1]) == len(seen[0][2]) == int(signed and isinstance(sent, dict))


def _sign(raw: bytes) -> str:
    import hashlib
    import hmac

    return hmac.new(b"test-only", raw, hashlib.sha256).hexdigest()
