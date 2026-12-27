"""관리자 실행 주소(지금 모으기 · 지난 주문 다시 훑기 · 앱 만료일)가 옛 코드와 똑같이 일하는지 견준다."""

from __future__ import annotations

import datetime

import pytest

from db import db_session
from models import SecurityLog, SystemSetting, User

RUNTIME = "foms.services.jobs.queue:get_rq_runtime_status"

#: 대기열 상태. (get_rq_runtime_status 의 답, 대기열에 넣을 수 있는지, 기다리는 상태 번호)
QUEUES = {
    "일하는 워커 둘": ({"state": "reachable", "worker_count": 2, "worker_count_known": True}, True, 200),
    "워커 0대": ({"state": "reachable", "worker_count": 0, "worker_count_known": True}, True, 503),
    "워커를 못 셈": ({"state": "reachable", "worker_count": 0, "worker_count_known": False}, True, 200),
    "대기열에 안 닿음": ({"state": "unreachable"}, False, 503),
    "상태는 못 읽고 넣기는 됨": ({}, True, 200),
    "넣기 실패": ({"state": "reachable", "worker_count": 1}, False, 503),
}


@pytest.fixture
def boss(app) -> int:
    user = User(username="twin_w1", password="x", role="ADMIN", name="홍길동")
    db_session.add(user)
    db_session.commit()
    return user.id


def _post(path: str, **body) -> dict:
    return {"path": f"/admin/naver-ingest/{path}", "method": "POST", **body}


def _logged(seen) -> bool:
    return bool(seen.db.get(SecurityLog.__tablename__))


@pytest.mark.parametrize("case", QUEUES)
def test_지금_모으기가_같다(twin, boss, case) -> None:
    status, queue_on, expected = QUEUES[case]
    twin.swap(RUNTIME, lambda: dict(status))
    twin.queue_on = queue_on
    seen = twin.same("naver_ingest:naver_ingest_run_now", request=_post("run", json={}), user_id=boss)
    assert seen.result.status_code == expected and _logged(seen)


@pytest.mark.parametrize("case", QUEUES)
def test_지난_주문_다시_훑기가_같다(twin, boss, case) -> None:
    status, queue_on, expected = QUEUES[case]
    twin.swap(RUNTIME, lambda: dict(status))
    twin.queue_on = queue_on
    day = twin.now.date() - datetime.timedelta(days=3)
    ask = _post("backfill", json={"from": day.isoformat(), "to": day.isoformat()})
    seen = twin.same("naver_ingest:naver_ingest_backfill", request=ask, user_id=boss)
    assert seen.result.status_code == expected and _logged(seen)


@pytest.mark.parametrize("body", [
    {"data": {"from": "2026-09-01", "to": "2026-09-02"}},
    {"data": {"from": " 2026-09-01T09:00 ", "to": "2026-09-02 12:00"}},
    {"json": ["2026-09-01"]},
    {"json": {"from": "2026-09-05", "to": "2026-09-01"}},
    {"json": {"from": "2026-09-01"}},
    {},
])
def test_다시_훑을_구간을_읽는_법이_같다(twin, boss, body) -> None:
    twin.swap(RUNTIME, lambda: dict(QUEUES["일하는 워커 둘"][0]))
    seen = twin.same("naver_ingest:naver_ingest_backfill", request=_post("backfill", **body), user_id=boss)
    assert seen.result.status_code in (200, 400)


@pytest.mark.parametrize(("days", "expected"), [
    (-365 * 5 - 1, 400), (-365 * 5, 200), (0, 200), (90, 200), (365 * 5, 200), (365 * 5 + 1, 400),
])
@pytest.mark.parametrize("kind", ["json", "data"])
def test_앱_만료일_저장이_같다(twin, boss, days, expected, kind) -> None:
    day = twin.now.date() + datetime.timedelta(days=days)
    ask = _post("app-expiry", **{kind: {"expires_on": f" {day.isoformat()} "}})
    seen = twin.same("naver_ingest:naver_ingest_set_app_expiry", request=ask, user_id=boss)
    assert seen.result.status_code == expected and _logged(seen) == (expected == 200)


@pytest.mark.parametrize("body", [{"json": {}}, {"json": {"expires_on": "언젠가"}}, {"data": {"expires_on": ""}}, {}])
def test_못_읽는_만료일을_거절하는_답이_같다(twin, boss, body) -> None:
    seen = twin.same("naver_ingest:naver_ingest_set_app_expiry", request=_post("app-expiry", **body), user_id=boss)
    assert seen.result.status_code == 400 and not seen.db


@pytest.mark.parametrize("rev", ["7", 7, None])
def test_넣기_전_다시_훑기_지문이_같다(twin, boss, rev) -> None:
    db_session.add(SystemSetting(setting_key="naver_backfill_state", setting_value={"rev": rev}))
    db_session.commit()
    twin.swap(RUNTIME, lambda: dict(QUEUES["일하는 워커 둘"][0]))
    ask = _post("backfill", json={"from": "2026-09-01", "to": "2026-09-02"})
    seen = twin.same("naver_ingest:naver_ingest_backfill", request=ask, user_id=boss)
    assert seen.result.json["data"]["rev"] == str(rev or "")
