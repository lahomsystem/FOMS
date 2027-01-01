"""연결 상태와 보낸 기록을 보는 주소가 옛 코드와 같은지 견준다."""

from __future__ import annotations

import datetime as dt
import itertools
import logging

import pytest
import time_machine

from foms.api.channel import channel_integration as old
from foms.areas.channel_push.routes import health as new
from tests.areas.channel_push.outside import open_outside, same_logs, seed_user
from tests.support.naver_twin import NOW

HEALTH = (old.api_channel_health, new.api_channel_health)
STATUS = (old.api_channel_admin_delivery_status, new.api_channel_admin_delivery_status)
QUEUE = "foms.services.jobs.queue:get_rq_runtime_status"
FLAGS = ["PUSH", "COMMAND", "WAM", "WEBHOOK", "INBOUND_CREATE", "WRITE_ACTION"]
NEEDED = ["CHANNEL_APP_SECRET", "CHANNEL_ID", "CHANNEL_SIGNING_KEY", "FOMS_BASE_URL"]
WORKING = {"state": "reachable", "worker_count": 1, "worker_count_known": True}


@pytest.fixture
def outside(app, monkeypatch, caplog):
    for name in [*(f"CHANNEL_{flag}_ENABLED" for flag in FLAGS), "CHANNEL_REPLAY_WINDOW_SECONDS"]:
        monkeypatch.delenv(name, raising=False)
    for name in NEEDED:
        monkeypatch.setenv(name, "made-up")
    caplog.set_level(logging.INFO)
    made = open_outside(app)
    made.twin.swap(QUEUE, lambda: dict(WORKING))
    return made


def _health(outside, user_id=None, **options):
    seen, _ = outside.same(HEALTH, request={"path": "/api/channel/health"}, user_id=user_id, **options)
    return seen.result


def _now_while_comparing() -> dt.datetime:
    """견주는 동안 코드가 읽는 지금. 윈도에서는 시각만 멈추고 시간대는 컴퓨터의 것이 남는다."""
    with time_machine.travel(NOW, tick=False):
        return dt.datetime.now()


def _seed_logs() -> None:
    from db import db_session
    from models import ChannelDeliveryLog, ChannelInboundEventLog

    now = _now_while_comparing()
    parent = None
    for number, (status, hours) in enumerate([("sent", 1), ("sent", 23), ("ignored_duplicate", 2), ("pending", 3), ("queue_unavailable", 90),
                                              ("queue_enqueue_failed", 24), ("sent", 25)]):
        log = ChannelDeliveryLog(event_key=f"e-{number}", source_type="order", source_id=number, target_type="group", target_id="room-1",
                                 status=status, retry_count=number, last_error="오류 글" if number == 3 else None,
                                 parent_delivery_id=parent, created_at=now - dt.timedelta(hours=hours))
        db_session.add(log)
        db_session.flush()
        parent = log.id if number == 1 else None
    for number, (status, hours) in enumerate([("completed", 1), ("parsed_and_enqueued", 2), ("received", 3), ("completed", 30)]):
        db_session.add(ChannelInboundEventLog(dedupe_key=f"d-{number}", payload_hash="h", status=status, received_at=now - dt.timedelta(hours=hours)))
    db_session.commit()


def test_켜고_끄는_기능_예순네_가지_조합의_답이_같다(outside, monkeypatch) -> None:
    boss, verdicts = seed_user("ADMIN"), set()
    for turned_on in itertools.product(["true", "false"], repeat=len(FLAGS)):
        for flag, value in zip(FLAGS, turned_on, strict=True):
            monkeypatch.setenv(f"CHANNEL_{flag}_ENABLED", value)
        answer = _health(outside, boss)
        verdicts.add((answer.status_code, answer.get_json()["readiness"], *answer.get_json()["flag_violations"]))
    assert verdicts == {(200, "ready"), (503, "fail", "INBOUND_CREATE_REQUIRES_WEBHOOK"), (503, "fail", "WRITE_ACTION_REQUIRES_COMMAND_OR_WAM"),
                        (503, "fail", "INBOUND_CREATE_REQUIRES_WEBHOOK", "WRITE_ACTION_REQUIRES_COMMAND_OR_WAM")}


@pytest.mark.parametrize("value", ["TRUE", "true ", " ", "", "1", "True"])
def test_켜기_값의_빈칸과_대소문자를_똑같이_읽는다(outside, monkeypatch, value) -> None:
    monkeypatch.setenv("CHANNEL_WAM_ENABLED", value)
    assert _health(outside, seed_user("MANAGER")).get_json()["flags"]["wam"] is (value.lower() == "true")


@pytest.mark.parametrize("value", [None, "", " "])
@pytest.mark.parametrize("flags", [(), ("COMMAND",), ("WEBHOOK",), ("INBOUND_CREATE", "COMMAND")])
@pytest.mark.parametrize("name", NEEDED)
def test_있어야_하는_값이_빠졌을_때가_같다(outside, monkeypatch, name, flags, value) -> None:
    if value is None:
        monkeypatch.delenv(name)
    else:
        monkeypatch.setenv(name, value)
    for flag in flags:
        monkeypatch.setenv(f"CHANNEL_{flag}_ENABLED", "true")
    assert _health(outside, seed_user("ADMIN")).get_json()["environment"][name] is (value == " ")


@pytest.mark.parametrize("flag", ["PUSH", "WEBHOOK", "COMMAND"])
@pytest.mark.parametrize(("queue", "readiness"), [
    (WORKING, "ready"), ({"state": "disabled", "worker_count": 0, "worker_count_known": True}, "fail"), ({"state": "disabled", "worker_count": 0}, "fail"),
    ({"state": "reachable", "worker_count": 0, "worker_count_known": False}, "degraded")])
def test_워커가_없거나_세지_못했을_때가_같다(outside, monkeypatch, flag, queue, readiness) -> None:
    monkeypatch.setenv(f"CHANNEL_{flag}_ENABLED", "true")
    outside.twin.swap(QUEUE, lambda: dict(queue))
    assert _health(outside, seed_user("ADMIN")).get_json()["readiness"] == ("ready" if flag == "COMMAND" else readiness)


@pytest.mark.parametrize(("known", "readiness"), [(True, "degraded"), (False, "degraded")])
def test_옛_방식으로만_나간_것이_있으면_똑같이_알린다(outside, monkeypatch, known, readiness) -> None:
    monkeypatch.setenv("CHANNEL_PUSH_ENABLED", "true")
    outside.twin.swap(QUEUE, lambda: {**WORKING, "worker_count_known": known})
    for home in ("foms.services.channel_delivery", "foms.areas.channel_push.queries.delivery"):
        outside.twin.swap(f"{home}:check_legacy_only_success_after_cutover", lambda _db: 1)
    body = _health(outside, seed_user("ADMIN")).get_json()
    assert body["readiness"] == readiness and body["legacy_only_success_after_cutover"] == 1


@pytest.mark.parametrize("queue", [lambda: {}, lambda: {"state": "reachable", "worker_count": None}, lambda: 1 / 0])
def test_살피다가_오류가_나면_똑같이_503_이다(outside, monkeypatch, caplog, queue) -> None:
    monkeypatch.setenv("CHANNEL_PUSH_ENABLED", "true")
    outside.twin.swap(QUEUE, queue)
    answer = _health(outside, seed_user("ADMIN"))
    assert answer.status_code == 503 and answer.get_json()["flag_violations"] == ["CHANNEL_HEALTH_CHECK_FAILED"] and "error" in answer.get_json()
    assert len(same_logs(caplog)) == 1


@pytest.mark.parametrize(("value", "error"), [("60", None), (" 60 ", None), ("", "ValueError"), ("한 시간", "ValueError")])
def test_되풀이를_막는_시간을_똑같이_읽는다(outside, monkeypatch, value, error) -> None:
    monkeypatch.setenv("CHANNEL_REPLAY_WINDOW_SECONDS", value)
    answer = _health(outside, seed_user("ADMIN"), error=error)
    assert error or answer.get_json()["security"]["replay_window_seconds"] == 60


@pytest.mark.parametrize(("role", "sees_all"), [(None, False), ("STAFF", False), ("MANAGER", True), ("ADMIN", True)])
def test_로그인하지_않은_사람과_직원에게는_준비됐는지만_준다(outside, role, sees_all) -> None:
    answer = _health(outside, seed_user(role) if role else None)
    assert (set(answer.get_json()) == {"readiness"}) is not sees_all
    assert answer.headers["Cache-Control"] == ("private, no-store" if sees_all else "no-store") and answer.headers["Vary"] == "Cookie"


@pytest.mark.parametrize("seeded", [True, False])
def test_센_수가_같다(outside, seeded) -> None:
    if seeded:
        _seed_logs()
    body = _health(outside, seed_user("ADMIN")).get_json()
    assert body["queue"]["backlog_count"] == (3 if seeded else 0)
    assert body["metrics"] == {
        "total_count_24h": 5 if seeded else 0, "sent_count_24h": 2 if seeded else 0, "delivery_success_rate": 40.0 if seeded else 100.0,
        "duplicate_rate": 20.0 if seeded else 0.0, "resend_rate": 20.0 if seeded else 0.0, "inbound_total_24h": 3 if seeded else 0,
        "parse_success_rate": 66.67 if seeded else 100.0}


def test_하루에_한_건뿐이어도_센_수가_같다(outside) -> None:
    from db import db_session
    from models import ChannelDeliveryLog, ChannelInboundEventLog

    now = _now_while_comparing() - dt.timedelta(hours=1)
    db_session.add(ChannelDeliveryLog(event_key="e", source_type="order", source_id=1, target_type="group", target_id="room-1",
                                      status="pending", created_at=now))
    db_session.add(ChannelInboundEventLog(dedupe_key="d", payload_hash="h", status="received", received_at=now))
    db_session.commit()
    metrics = _health(outside, seed_user("ADMIN")).get_json()["metrics"]
    assert (metrics["delivery_success_rate"], metrics["parse_success_rate"]) == (0.0, 0.0)


@pytest.mark.parametrize(("limit", "count"), [(None, 7), ("2", 2), ("0", 0), ("abc", 7), ("-1", 7)])
def test_보낸_기록을_새것부터_같은_수만큼_준다(outside, limit, count) -> None:
    _seed_logs()
    request = {"path": "/api/channel/admin/delivery-status", "query_string": {"limit": limit} if limit else {}}
    body = outside.same(STATUS, request=request, user_id=seed_user("ADMIN"))[0].result.get_json()
    ids = [log["id"] for log in body["recent_logs"]]
    assert len(ids) == count and ids == sorted(ids, reverse=True) and body["backlog_count"] == 3


def test_기록을_읽다가_실패하면_똑같이_500_이고_직원은_볼_수_없다(outside, caplog) -> None:
    def broken(_db):
        raise RuntimeError("세지 못함")

    for home in ("foms.services.channel_delivery", "foms.areas.channel_push.queries.delivery"):
        outside.twin.swap(f"{home}:get_queue_backlog", broken)
    request = {"path": "/api/channel/admin/delivery-status"}
    answer = outside.same(STATUS, request=request, user_id=seed_user("ADMIN"))[0].result
    assert answer.status_code == 500 and answer.get_json() == {
        "success": False, "message": "채널톡 발송 현황을 불러오지 못했습니다. 잠시 뒤 다시 해 주세요."}
    assert len(same_logs(caplog)) == 1
    assert outside.same(STATUS, request=request, user_id=seed_user("STAFF"))[0].result.status_code == 302
