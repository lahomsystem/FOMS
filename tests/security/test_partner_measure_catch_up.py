"""협력사 주문의 영발이 빠지면 서버가 10분 뒤에 챙겨 보낸다.

설계서: docs/specs/2026-12-29-partner-measure-push-catch-up_SPEC.md. 채널톡 전송은 가짜로 바꿔 끼운다.
"""
from __future__ import annotations

import importlib.util
from datetime import datetime, timedelta
from pathlib import Path

import pytest
import requests
from urllib3.exceptions import MaxRetryError, NewConnectionError

import foms.api.channel.channel_integration as channel_integration
import foms.api.partner.channel_push as partner_push
from db import db_session, get_db
from foms.api.partner.channel_push import catch_up_measure_pushes
from foms.services.channel_client import may_have_been_sent
from foms.services.partners.channel_push import measure_catch_up_on
from models import ChannelDeliveryLog, Order, OrderEvent, User
from tests.security.partner_fixtures import _PAYLOAD, _client, world  # noqa: F401 — pytest fixture 재노출
from tests.security.test_partner_channel_push import (  # noqa: F401 — pytest fixture 재노출
    _attach,
    _order,
    _push,
    _sent_names,
    channel,
)

TEN_MINUTES = timedelta(minutes=10)
NOTHING = {"checked": 0, "sent": 0, "failed": 0}
LATER = ('영발이 아직 안 나갔습니다. 10분쯤 뒤에 그때까지 올라온 사진과 함께 자동으로 보냅니다.\n'
         '바로 보내려면 주문 화면에서 "영발 PUSH"를 눌러 주세요.')


@pytest.fixture(autouse=True)
def _switched_on(monkeypatch):
    monkeypatch.setenv("FOMS_PARTNER_MEASURE_CATCH_UP", "1")


def _entered_at(order_id: int) -> datetime:
    db_session.expire_all()
    return max(e.created_at for e in db_session.query(OrderEvent).filter(
        OrderEvent.order_id == order_id, OrderEvent.event_type.in_(("ORDER_CREATED", "MEASUREMENT_COMPLETED"))))


def _sweep(app, now: datetime, waits: dict | None = None) -> dict:
    """WORKER 의 루프처럼 요청 없이 앱만 열고 부른다."""
    with app.app_context():
        return catch_up_measure_pushes(get_db(), {} if waits is None else waits, now=now)


def _is_sent(order_id: int) -> bool:
    db_session.expire_all()
    return bool((db_session.get(Order, order_id).structured_data.get("channeltalk_push") or {}).get("pushed"))


def _fail_for(monkeypatch, *order_ids: int) -> list[int]:
    """이 주문들은 채널톡이 받아 주지 않는다. 보내려고 한 주문 번호를 차례대로 모은다."""
    tried: list[int] = []
    real = channel_integration.dispatch_order_event

    def _dispatch(event_type, data, raise_on_error=False):
        tried.append(data["order_id"])
        if data["order_id"] in order_ids:
            raise RuntimeError("채널톡이 답하지 않는다")
        return real(event_type, data, raise_on_error)

    monkeypatch.setattr(channel_integration, "dispatch_order_event", _dispatch)
    return tried


def test_missing_push_goes_out_once_ten_minutes_after_saving(app, world, channel):
    order_id = _order(app, world)
    _attach(order_id, "partner_measurement", "measurement", "site.jpg")
    entered = _entered_at(order_id)
    partner = _client(app, db_session.get(User, world["partner_a"]))
    preview = partner.get(f"/api/partner/orders/{order_id}/channel-push").get_json()["data"]["text"]

    assert _sweep(app, entered + TEN_MINUTES - timedelta(seconds=1)) == NOTHING and channel == []
    assert _sweep(app, entered + TEN_MINUTES) == {"checked": 1, "sent": 1, "failed": 0}

    [sent] = channel
    assert (sent["order_id"], sent["push_kind"], sent["is_retry"]) == (order_id, "measurement", False)
    assert sent["text"] == preview and _sent_names(sent) == {"site.jpg"}
    assert sent["pushed_by_name"] == "가나 직원 (협력사)"  # 저장할 때 화면이 보내는 것과 같은 이름
    assert _is_sent(order_id)
    assert _sweep(app, entered + TEN_MINUTES * 2) == NOTHING and len(channel) == 1


def test_push_goes_out_even_without_photos(app, world, channel):
    order_id = _order(app, world)
    assert _sweep(app, _entered_at(order_id) + TEN_MINUTES)["sent"] == 1
    assert channel[0]["files"] == [] and _is_sent(order_id)


def _already_sent(app, world, order_id):
    assert _push(_client(app, db_session.get(User, world["partner_a"])), order_id, "measurement").status_code == 200


def _set(**values):
    def change(_app, _world, order_id):
        order = db_session.get(Order, order_id)
        for name, value in values.items():
            setattr(order, name, value)
        db_session.commit()
    return change


@pytest.mark.parametrize("change", [
    pytest.param(_already_sent, id="이미 보냈다"),
    pytest.param(_set(deleted_at=datetime(2026, 12, 29)), id="지운 주문"),
    pytest.param(_set(status="CANCELLED"), id="취소한 주문"),
    pytest.param(_set(partner_org_id=None), id="우리 주문"),
])
def test_orders_that_must_not_be_pushed(app, world, channel, change):
    """견줄 주문은 나가고, 바꾼 주문만 나가지 않는다."""
    changed, control = _order(app, world), _order(app, world)
    change(app, world, changed)
    before = len(channel)
    assert _sweep(app, _entered_at(control) + TEN_MINUTES) == {"checked": 1, "sent": 1, "failed": 0}
    assert [data["order_id"] for data in channel[before:]] == [control]


def test_old_orders_are_left_alone(app, world, channel):
    """들어온 지 하루가 넘은 주문은 보내지 않는다. 단계가 나중에 바뀌어도 마찬가지다."""
    order_id = _order(app, world)
    entered = _entered_at(order_id)
    order = db_session.get(Order, order_id)
    order.erp_stage_updated_at = entered + timedelta(days=2)
    db_session.commit()
    assert _sweep(app, entered + timedelta(days=1, seconds=1)) == NOTHING
    assert _sweep(app, entered + timedelta(days=2) + TEN_MINUTES) == NOTHING
    assert channel == []


def test_order_waiting_for_measurement_is_caught_only_after_drawing_is_requested(app, world, channel, monkeypatch):
    order_id = _order(app, world, measured_done=False)
    assert _sweep(app, _entered_at(order_id) + TEN_MINUTES) == NOTHING  # 실측 예정

    tried = _fail_for(monkeypatch, order_id)
    partner = _client(app, db_session.get(User, world["partner_a"]))
    answer = partner.post(f"/api/partner/orders/{order_id}/request-drawing").get_json()
    assert answer["data"]["push_note"] == LATER and tried == [order_id] and not _is_sent(order_id)


def test_order_that_asked_for_drawing_later_is_sent(app, world, channel, monkeypatch):
    order_id = _order(app, world, measured_done=False)
    with monkeypatch.context() as broken:
        _fail_for(broken, order_id)
        partner = _client(app, db_session.get(User, world["partner_a"]))
        assert partner.post(f"/api/partner/orders/{order_id}/request-drawing").status_code == 200
    created = db_session.query(OrderEvent).filter_by(order_id=order_id, event_type="ORDER_CREATED").one()
    asked = db_session.query(OrderEvent).filter_by(order_id=order_id, event_type="MEASUREMENT_COMPLETED").one()
    created.created_at -= timedelta(days=5)  # 저장은 닷새 전, 도면 요청은 지금
    asked.created_at = asked_at = created.created_at + timedelta(days=5)
    db_session.commit()

    assert _sweep(app, asked_at + TEN_MINUTES) == {"checked": 1, "sent": 1, "failed": 0}
    assert channel[-1]["is_retry"] is False and _is_sent(order_id)


def test_failed_push_is_tried_again_after_longer_and_longer_waits(app, world, channel, monkeypatch):
    order_id = _order(app, world)
    entered = _entered_at(order_id)
    tried = _fail_for(monkeypatch, order_id)
    waits: dict = {}
    for minute in range(9, 90):
        _sweep(app, entered + timedelta(minutes=minute), waits)
    assert len(tried) == 4 and waits[order_id][0] == 4  # 10분 · 20분 · 40분 · 80분
    assert waits[order_id][1] == entered + timedelta(minutes=160)

    assert _sweep(app, entered + timedelta(minutes=159), waits) == {"checked": 1, "sent": 0, "failed": 0}
    assert not _is_sent(order_id)


def test_one_failure_does_not_stop_the_next_order(app, world, channel, monkeypatch):
    broken, fine = _order(app, world), _order(app, world)
    now = _entered_at(fine) + TEN_MINUTES
    waits: dict = {}
    tried = _fail_for(monkeypatch, broken)
    assert _sweep(app, now, waits) == {"checked": 2, "sent": 1, "failed": 1}
    assert tried == [broken, fine] and _is_sent(fine) and not _is_sent(broken)
    assert list(waits) == [broken]


def test_error_while_writing_the_text_does_not_stop_the_next_order(app, world, channel, monkeypatch):
    broken, fine = _order(app, world), _order(app, world)
    module, name = (partner_push, "build_partner_push_text")
    real = getattr(module, name)

    def _text(order, prefix=""):
        if order.id == broken:
            raise ValueError("글을 만들 수 없는 주문")
        return real(order, prefix)

    monkeypatch.setattr(module, name, _text)
    assert _sweep(app, _entered_at(fine) + TEN_MINUTES) == {"checked": 2, "sent": 1, "failed": 1}
    assert _is_sent(fine) and not _is_sent(broken)


def test_wait_is_forgotten_once_the_partner_sends_it(app, world, channel, monkeypatch):
    order_id = _order(app, world)
    entered = _entered_at(order_id)
    waits: dict = {}
    with monkeypatch.context() as broken:
        _fail_for(broken, order_id)
        assert _sweep(app, entered + TEN_MINUTES, waits)["failed"] == 1 and order_id in waits
    _already_sent(app, world, order_id)
    assert _sweep(app, entered + TEN_MINUTES * 2, waits) == NOTHING and waits == {}
    assert len(channel) == 1


def _failed_note(app, world, order_id: int) -> str:
    partner = _client(app, db_session.get(User, world["partner_a"]))
    return partner.get(f"/api/partner/orders/{order_id}/channel-push").get_json()["data"]["failed_note"]


def _broken_record(monkeypatch, channel):
    """글은 방에 들어갔는데 이력을 적다 실패한다."""
    monkeypatch.setattr(channel_integration, "_record_push_metadata", lambda *_a, **_k: (_ for _ in ()).throw(RuntimeError("저장 실패")))


def _no_answer(monkeypatch, channel):
    """글을 보냈는데 채널톡의 답을 못 받는다."""
    def dispatch(event_type, data, raise_on_error=False):
        channel.append(data)
        raise requests.ReadTimeout("10초 안에 답이 없다")
    monkeypatch.setattr(channel_integration, "dispatch_order_event", dispatch)


@pytest.mark.parametrize("break_it", [_broken_record, _no_answer])
@pytest.mark.parametrize("by_screen", [True, False])
def test_push_that_may_have_arrived_is_never_sent_again(app, world, channel, monkeypatch, break_it, by_screen):
    order_id = _order(app, world)
    entered = _entered_at(order_id)
    waits: dict = {}
    break_it(monkeypatch, channel)
    if by_screen:
        answer = _push(_client(app, db_session.get(User, world["partner_a"])), order_id, "measurement")
        assert answer.status_code == 502 and "확인하지 못했습니다" in answer.get_json()["error"]
    for minute in range(10, 24 * 60, 10):
        _sweep(app, entered + timedelta(minutes=minute), waits)
    assert len(channel) == 1 and not _is_sent(order_id)
    assert _failed_note(app, world, order_id).startswith("영발이 나갔는지 확인하지 못했습니다.")


def test_push_cut_off_while_sending_is_not_sent_again(app, world, channel):
    """보내다 서버가 꺼지면 "보내는 중" 줄만 남는다."""
    order_id = _order(app, world)
    db_session.add(ChannelDeliveryLog(event_key="x", source_type="partner_measure_push", source_id=order_id,
                                      target_type="group", target_id="measurement", status="sending"))
    db_session.commit()
    assert _sweep(app, _entered_at(order_id) + TEN_MINUTES) == NOTHING and channel == []


def test_later_failure_does_not_hide_that_the_first_push_may_have_arrived(app, world, channel, monkeypatch):
    order_id = _order(app, world)
    partner = _client(app, db_session.get(User, world["partner_a"]))
    with monkeypatch.context() as cut:
        _no_answer(cut, channel)
        assert _push(partner, order_id, "measurement").status_code == 502
    with monkeypatch.context() as refused:
        _fail_for(refused, order_id)
        assert _push(partner, order_id, "measurement").status_code == 502
    assert _sweep(app, _entered_at(order_id) + TEN_MINUTES) == NOTHING and len(channel) == 1
    assert _push(partner, order_id, "measurement").status_code == 200  # 사람이 확인하고 누르면 나간다
    assert _is_sent(order_id)


def test_failed_note_tells_what_really_happened(app, world, channel, monkeypatch):
    order_id = _order(app, world)
    assert _failed_note(app, world, order_id) == LATER
    monkeypatch.setenv("FOMS_PARTNER_MEASURE_CATCH_UP", "0")
    assert _failed_note(app, world, order_id).startswith("영발이 나가지 않았습니다.")  # 서버가 챙기지 않는 곳
    monkeypatch.setenv("FOMS_PARTNER_MEASURE_CATCH_UP", "1")
    with monkeypatch.context() as long:
        module, name = (partner_push, "build_partner_push_text")
        long.setattr(module, name, lambda *_a: "가" * 4001)
        assert _failed_note(app, world, order_id).startswith("영발이 나가지 않았습니다.")
    _already_sent(app, world, order_id)
    assert _failed_note(app, world, order_id).startswith("영발은 이미 나갔습니다.")


def test_push_sent_by_someone_else_just_before_the_slot_is_taken_is_not_repeated(app, world, channel, monkeypatch):
    order_id = _order(app, world)

    def claim(db, claimed_id, _kind):
        doc = dict(db.query(Order.structured_data).filter(Order.id == claimed_id).scalar())
        doc["channeltalk_push"] = {"pushed": True}
        db.query(Order).filter(Order.id == claimed_id).update({"structured_data": doc}, synchronize_session=False)
        return True

    monkeypatch.setattr(channel_integration, "_try_claim_push_slot", claim)
    assert _push(_client(app, db_session.get(User, world["partner_a"])), order_id, "measurement").status_code == 400
    assert channel == []


def _http_error(status: int) -> requests.HTTPError:
    response = requests.Response()
    response.status_code = status
    return requests.HTTPError("x", response=response, request=_request(True))


def _request(with_token: bool) -> requests.PreparedRequest:
    return requests.Request("PUT", "https://channel.example", headers={"x-access-token": "t"} if with_token else {}).prepare()


@pytest.mark.parametrize(("error", "maybe"), [
    (RuntimeError("채널톡이 거절"), False),
    (requests.ConnectTimeout("x", request=_request(True)), False),
    (requests.ReadTimeout("x", request=_request(True)), True),
    (requests.ReadTimeout("x", request=_request(False)), False),  # 토큰을 받다가
    (requests.ConnectionError("Connection aborted", request=_request(True)), True),
    (requests.ConnectionError(MaxRetryError(None, "/", NewConnectionError(None, "이름을 못 찾음")), request=_request(True)), False),
    (_http_error(400), False),
    (_http_error(502), True),
])
def test_which_channel_errors_may_have_delivered(error, maybe):
    assert may_have_been_sent(error) is maybe


@pytest.mark.parametrize(("project", "switch", "is_on"), [
    ("FOMS-PRODUCTION", None, True),
    ("FOMS-PRODUCTION", "0", False),  # 급히 끌 때
    ("FOMS-DEV", None, False),  # 스테이징도 방 번호가 진짜 직원 방이다
    ("FOMS-DEV", "1", True),
    ("", None, False),
])
def test_only_production_sends_by_itself(monkeypatch, project, switch, is_on):
    for name in ("FOMS_ENV", "RAILWAY_ENVIRONMENT", "RAILWAY_PROJECT_NAME", "FOMS_PARTNER_MEASURE_CATCH_UP"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("RAILWAY_ENVIRONMENT", "production")  # 스테이징도 Railway 환경 이름은 production 이다
    if project:
        monkeypatch.setenv("RAILWAY_PROJECT_NAME", project)
    if switch is not None:
        monkeypatch.setenv("FOMS_PARTNER_MEASURE_CATCH_UP", switch)
    assert measure_catch_up_on() is is_on
    if not is_on:
        assert catch_up_measure_pushes(None, {}) == NOTHING  # 꺼져 있으면 DB 도 읽지 않는다


@pytest.fixture
def runner():
    path = Path(__file__).resolve().parents[2] / "scripts" / "maintenance" / "run_notification_escalation.py"
    spec = importlib.util.spec_from_file_location("escalation_runner_for_catch_up", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_minute_loop_sends_missing_pushes(app, world, channel, runner):
    order_id = _order(app, world)
    event = db_session.query(OrderEvent).filter_by(order_id=order_id, event_type="ORDER_CREATED").one()
    event.created_at -= TEN_MINUTES
    db_session.commit()
    with app.app_context():
        assert runner._sweep_once(True).get("partner_measure_catch_up") is None and channel == []  # 해 보기만 할 때는 안 보낸다
        assert runner._sweep_once(False)["partner_measure_catch_up"] == {"checked": 1, "sent": 1, "failed": 0}
    assert [data["order_id"] for data in channel] == [order_id]


def test_minute_loop_survives_a_broken_catch_up(app, runner, monkeypatch):
    def boom(_db, _waits):
        raise RuntimeError("catch-up boom")

    monkeypatch.setattr(runner, "catch_up_measure_pushes", boom)
    with app.app_context():
        result = runner._sweep_once(False)
    assert result["partner_measure_catch_up"] == {"error": "sweep_failed"}
    assert "error" not in result["partner_statement_reminder"]
