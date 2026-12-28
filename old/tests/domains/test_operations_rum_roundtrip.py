"""화면 속도 측정: 받은 값이 Redis 에 쌓여 보고에 나오기까지, 그리고 날마다 보는 점검 주소."""
from __future__ import annotations

import datetime

import pytest

from db import db_session
from foms.services.datetime_kst import now_utc_naive
from foms.services.sidefx_worker import WORKER_KINDS
from models import SideEffectWorkerHeartbeat
from tests.support import operations_paths as paths
from tests.support.fragver_fake_redis import FakeRedis
from tests.support.rate_limit_test_env import reset_limiter

RUM, REPORT, BEATS = "/api/foms/rum", "/api/foms/rum/report", "/api/foms/ops/worker-heartbeats"


@pytest.fixture
def redis(app, monkeypatch):
    fake = FakeRedis()
    monkeypatch.setattr(*paths.patch_target("redis_for_record"), lambda: fake)
    monkeypatch.setattr(*paths.patch_target("redis_for_report"), lambda: fake)
    reset_limiter(app)
    yield fake
    reset_limiter(app)


def test_measurement_reaches_the_report(client, auth_client, redis):
    """로그인하지 않은 화면이 보낸 값도 센다. 거른 값은 세지 않는다."""
    for value in (40, 40, 40, 4000):
        assert client.post(RUM, json={"metric": "LCP", "value": value, "path": "/erp"}).get_json() == {"success": True}
    for bad in ({"metric": "XXX", "value": 1}, {"metric": "LCP", "value": -1}, {"metric": "LCP", "value": 1, "path": "//evil"}):
        assert client.post(RUM, json=bad).status_code == 400
    today = paths.recent_kst_dates(1)[0]
    assert set(redis.hashes) == {f"foms:rum:v2:{today}:LCP"}

    answer = auth_client.get(f"{REPORT}?days=1")
    assert answer.status_code == 200
    data = answer.get_json()["data"]
    assert data["regressed"] is False
    assert str(data).count("'samples': 4") >= 1


def test_measurement_needs_no_csrf_token(app, redis):
    """화면을 떠나며 보내는 값이라 CSRF 토큰이 없다. 보고는 여전히 로그인해야 본다."""
    app.config["WTF_CSRF_ENABLED"] = True
    client = app.test_client()
    assert client.post(RUM, json={"metric": "LCP", "value": 1}).status_code == 200
    assert client.get(REPORT).status_code == 401


def test_report_without_redis_says_so(auth_client, monkeypatch):
    monkeypatch.setattr(*paths.patch_target("redis_for_report"), lambda: None)
    answer = auth_client.get(REPORT)
    assert (answer.status_code, answer.get_json()) == (503, {"success": False, "error": "redis_unavailable"})


def test_living_and_stopped_workers_are_told_apart(auth_client):
    alive, stopped = WORKER_KINDS[0], WORKER_KINDS[1]
    now = now_utc_naive()
    db_session.add_all([
        SideEffectWorkerHeartbeat(worker_kind=alive, last_heartbeat_at=now),
        SideEffectWorkerHeartbeat(worker_kind=stopped, last_heartbeat_at=now - datetime.timedelta(days=30)),
        SideEffectWorkerHeartbeat(worker_kind="처음 보는 일꾼", last_heartbeat_at=now),
    ])
    db_session.commit()
    data = auth_client.get(BEATS).get_json()["data"]
    broken = {failure["kind"] for failure in data["failures"] if failure["check"] == "heartbeat_fresh"}
    assert data["ready"] is False and stopped in broken and alive not in broken
    assert data["unknown_kinds"] == ["처음 보는 일꾼"]
