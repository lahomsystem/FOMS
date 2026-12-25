"""체크 칸 · 메모 저장과 공유 보내기가 옛 함수와 같은지 본다.

똑같이 만든 주문 둘에 옛 view 와 새 view 를 하나씩 부르고 답 · 저장한 칸 · 기록 · 밖으로 나간 일을 견준다.
"""
from __future__ import annotations

import itertools
import json
import logging

import pytest
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from db import db_session
from foms.api import regional_share as old_share
from foms.api.orders import regional as old_status
from foms.areas.regional.routes import share as new_share
from foms.areas.regional.routes import status as new_status
from foms.services.auth.partner_scope import PARTNER_SOURCE_MARKER
from foms.services.notifications import push_sender
from foms.services.orders import regional_auto_share as ras
from foms.services.orders import share_bundle_send as bundle_send
from foms.web.auth import login_required, role_required
from models import Notification, Order, OrderEvent, OrderFieldChange, PartnerOrg, SecurityLog
from tests.support.session_login import login_new_user

_STAFF = role_required(["ADMIN", "MANAGER", "STAFF"])
#: endpoint → (옛 view, 새 view). 옛 저장 함수의 로그인 · 역할 검사는 옛 주소 파일이 씌운다.
VIEWS = {
    "orders.update_regional_status": (
        login_required(_STAFF(old_status.update_regional_status_response)), new_status.update_regional_status_response),
    "orders.update_regional_memo": (
        login_required(_STAFF(old_status.update_regional_memo_response)), new_status.update_regional_memo_response),
    "regional_share.regional_share_send": (old_share.regional_share_send, new_share.regional_share_send),
    "regional_share.regional_share_dismiss": (old_share.regional_share_dismiss, new_share.regional_share_dismiss),
}
STATUS_URL, MEMO_URL = "/api/update_regional_status", "/api/update_regional_memo"
CHECK, MEMO = "orders.update_regional_status", "orders.update_regional_memo"
SEND, DISMISS = "regional_share.regional_share_send", "regional_share.regional_share_dismiss"
FIELDS = ("measurement_completed", "regional_sales_order_upload", "regional_blueprint_sent", "regional_order_upload",
          "regional_cargo_sent", "regional_construction_info_sent")
#: 주문 번호는 다른 숫자(회차 · 길이 · 사용자)와 겹치지 않게 크게 준다.
_NUMBERS = itertools.count(700001)


def _order(**columns) -> int:
    values = {"id": next(_NUMBERS), "received_date": "2026-12-01", "customer_name": "시험손님", "phone": "010-0000-0000",
              "address": "부산 해운대구 1", "product": "붙박이장", "status": "RECEIVED", "is_regional": True,
              "is_erp_order": True, "structured_data": {}}
    order = Order(**{**values, **columns})
    db_session.add(order)
    db_session.commit()
    return order.id


def _partner() -> int:
    org = PartnerOrg(name="시험협력사")
    db_session.add(org)
    db_session.commit()
    return org.id


def _plain(value, names: dict):
    """새로 만든 번호(주문 · 묶음 · 영수증)를 나온 차례의 이름으로 바꾼다. 이어진 것끼리는 그대로 이어져 보인다."""
    if isinstance(value, dict):
        return {key: _plain(item, names) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item, names) for item in value]
    return names.get(value, value) if isinstance(value, (str, int)) and not isinstance(value, bool) else value


def _left_behind(order_id: int) -> dict:
    """그 주문에 남은 것: 저장한 칸 · 이벤트 · 바뀐 기록 · 감사 기록 · 알림."""
    db_session.expire_all()
    names: dict = {order_id: "주문", str(order_id): "주문"}
    order = db_session.get(Order, order_id)
    changes = db_session.query(OrderFieldChange).filter_by(order_id=order_id).order_by(OrderFieldChange.id).all()
    for number, change in enumerate(changes):
        names.setdefault(change.change_set_id, f"묶음{number}")
    logs = db_session.query(SecurityLog).filter_by(target_id=order_id).order_by(SecurityLog.id).all()
    for number, log in enumerate(logs):
        mark = (log.detail or {}).get("change_set")
        if mark:
            names.setdefault(mark, f"기록묶음{number}")
    events = db_session.query(OrderEvent).filter_by(order_id=order_id).order_by(OrderEvent.id).all()
    notes = db_session.query(Notification).filter_by(order_id=order_id).order_by(Notification.id).all()
    return {
        "order": [getattr(order, name) for name in (*FIELDS, "regional_memo", "mutation_version", "status")],
        "events": [(e.event_type, _plain(e.payload, names), e.created_by_user_id) for e in events],
        "changes": [(c.path, c.op, c.before_value, c.after_value, c.actor_user_id, names[c.change_set_id])
                    for c in changes],
        "logs": [(log.action, log.user_id, log.target_type, log.message.replace(str(order_id), "주문"),
                  _plain(log.detail, names)) for log in logs],
        "notes": [(n.notification_type, n.title, n.message.replace(str(order_id), "주문")) for n in notes],
    }


#: 부를 때마다 달라지는 머리글(시간 · 요청 번호 · 영수증 번호).
_CHANGING = ("x-request-id", "x-foms-req-diag", "server-timing")


def _answer(response, order_id: int) -> tuple:
    text = response.get_data(as_text=True).replace(str(order_id), "주문")
    body = json.loads(text) if response.is_json else text
    if isinstance(body, dict) and body.get("mutation_receipt"):
        body["mutation_receipt"] = "영수증"
    if isinstance(body, dict) and isinstance(body.get("error"), dict):
        body["error"].pop("request_id", None)
    headers = {key: value.replace(str(order_id), "주문") for key, value in response.headers.items()
               if key.lower() not in _CHANGING and "receipt" not in key.lower() and key != "Set-Cookie"}
    return response.status_code, body, headers


@pytest.fixture
def both(client, monkeypatch):
    """옛 view 와 새 view 를 똑같은 새 주문에 하나씩 부르고, 같은지 본 뒤 옛 쪽 결과를 돌려준다."""

    def _run(endpoint, url, *steps, order=None, prepare=lambda order_id: None):
        results = []
        for view in VIEWS[endpoint]:
            monkeypatch.setitem(client.application.view_functions, endpoint, view)
            order_id = _order(**(order or {}))
            prepare(order_id)
            answers = []
            for body, headers in steps:
                send = {"order_id": order_id, **body} if isinstance(body, dict) else body
                response = client.post(url.format(id=order_id), json=send, headers=headers)
                answers.append(_answer(response, order_id))
            results.append((answers, _left_behind(order_id)))
        assert results[1] == results[0]
        return results[0]

    return _run


# ── 체크 칸 ────────────────────────────────────────────────────────────
@pytest.mark.parametrize("field", FIELDS)
def test_every_check_box_saves_the_same(client, both, field):
    login_new_user(client, "qa_save", "STAFF")
    on, off = {"field": field, "value": True}, {"field": field, "value": False}
    answers, left = both(CHECK, STATUS_URL, (on, {}), (on, {}), (off, {}))
    assert [status for status, *_ in answers] == [200, 200, 200]
    assert len(left["changes"]) == 2 and len(left["events"]) == 3 and len(left["logs"]) == 3


@pytest.mark.parametrize("value", [1, 0, 2.5, "true", " ON ", "1", "yes", "y", "no", "", None, [], {"a": 1}])
def test_check_box_values_are_read_the_same(client, both, value):
    login_new_user(client, "qa_save", "MANAGER")
    both(CHECK, STATUS_URL, ({"field": "regional_cargo_sent", "value": value}, {}), order={"regional_cargo_sent": True})


@pytest.mark.parametrize("body", [
    {}, {"field": "status", "value": True}, {"field": None}, {"field": "regional_cargo_sent", "order_id": 999999, "value": 1},
    {"field": "regional_cargo_sent", "order_id": None, "value": 1}, {"field": "regional_cargo_sent"}, [],
])
def test_check_box_turns_away_the_same(client, both, body):
    login_new_user(client, "qa_save", "STAFF")
    answers, left = both(CHECK, STATUS_URL, (body, {}))
    assert answers[0][0] in (400, 404) and not left["events"] and not left["logs"]


# ── 메모 ──────────────────────────────────────────────────────────────
@pytest.mark.parametrize(("before", "after"), [
    (None, "새 메모"), ("", "새 메모"), ("옛 메모", "새 메모"), ("옛 메모", ""), ("옛 메모", "   "), ("옛 메모", " 옛 메모 "),
    (None, "  "), ("가" * 300, "가" * 301), ("가" * 300, "나" * 3000), ("옛 메모", "옛 메모"), (None, ""),
], ids=["새로", "빈칸에", "바꿈", "지움", "빈칸으로", "앞뒤 빈칸", "없다가 빈칸", "뒤쪽만", "길게", "그대로", "없음"])
def test_memo_saves_the_same(client, both, before, after):
    login_new_user(client, "qa_save", "STAFF")
    answers, _left = both(MEMO, MEMO_URL, ({"memo": after}, {}), ({"memo": after}, {}), order={"regional_memo": before})
    assert [status for status, *_ in answers] == [200, 200]


@pytest.mark.parametrize("body", [{"memo": 3}, {"memo": None}, {"memo": ["글"]}, {"memo": "글", "order_id": 999999}, {}])
def test_memo_turns_away_the_same(client, both, body):
    login_new_user(client, "qa_save", "STAFF")
    both(MEMO, MEMO_URL, (body, {}), order={"regional_memo": "옛 메모"})


# ── 체크 칸과 메모가 함께 쓰는 길 ─────────────────────────────────────────
SAVES = [(CHECK, STATUS_URL, {"field": "regional_order_upload", "value": True}), (MEMO, MEMO_URL, {"memo": "새 메모"})]


@pytest.mark.parametrize("headers", [
    {"If-Match": "1"}, {"If-Match": '"1"'}, {"If-Match": "99"}, {"If-Match": "글자"}, {"If-Match": "  "}])
@pytest.mark.parametrize(("endpoint", "url", "body"), SAVES)
def test_old_version_is_refused_the_same(client, both, endpoint, url, body, headers):
    login_new_user(client, "qa_save", "STAFF")
    answers, _left = both(endpoint, url, (body, headers))
    assert answers[0][0] == {"99": 409, "글자": 400}.get(headers["If-Match"], answers[0][0])


@pytest.mark.parametrize(("endpoint", "url", "body"), SAVES)
def test_same_request_twice_is_the_same(client, monkeypatch, endpoint, url, body):
    """같은 요청 이름으로 두 번 보내면 한 번만 저장하고, 다른 내용이면 거절한다."""
    login_new_user(client, "qa_save", "STAFF")
    other = {**body, **({"value": False} if "value" in body else {"memo": "길이가 다른 새 메모"})}
    results = []
    for number, view in enumerate(VIEWS[endpoint]):
        monkeypatch.setitem(client.application.view_functions, endpoint, view)
        order_id = _order()
        key = {"Idempotency-Key": f"qa-key-{number}"}
        answers = [_answer(client.post(url, json={"order_id": order_id, **sent}, headers=key), order_id)
                   for sent in (body, body, other)]
        results.append((answers, _left_behind(order_id)))
    assert results[1] == results[0]
    assert results[0][0][2][0] == 409


@pytest.mark.parametrize("columns", [
    {"is_regional": False, "is_self_measurement": True}, {"is_regional": False}, {"is_regional": True, "status": "DELETED"}])
@pytest.mark.parametrize(("endpoint", "url", "body"), SAVES)
def test_only_board_orders_are_saved_the_same(client, both, endpoint, url, body, columns):
    login_new_user(client, "qa_save", "STAFF")
    both(endpoint, url, (body, {}), order=columns)


@pytest.mark.parametrize("role", [None, "VIEWER", "PARTNER", "MANAGER", "ADMIN"])
@pytest.mark.parametrize(("endpoint", "url", "body"), SAVES)
def test_who_may_save_is_the_same(client, both, endpoint, url, body, role):
    if role:
        more = {"partner_org_id": _partner()} if role == "PARTNER" else {}
        login_new_user(client, "qa_save", role, None if more else "CS", **more)
    answers, left = both(endpoint, url, (body, {}))
    allowed = role in ("MANAGER", "ADMIN")
    assert (answers[0][0] == 200) is allowed and bool(left["events"]) is allowed


@pytest.mark.parametrize(("endpoint", "url", "body"), SAVES)
def test_viewer_is_refused_inside_the_view_the_same(app, endpoint, url, body):
    """바깥 역할 검사를 벗겨도 안쪽 정책이 막는다."""
    from flask import session

    user = login_new_user(app.test_client(), "qa_save", "VIEWER", returns="user")
    order_id, user_id = _order(), user.id
    answers = []
    for view in (getattr(old_status, f"{endpoint.partition('.')[2]}_response"),
                 VIEWS[endpoint][1].__wrapped__.__wrapped__):
        with app.test_request_context(url, method="POST", json={"order_id": order_id, **body}):
            session["user_id"] = user_id
            response, status = view()
            answers.append((status, response.get_json()))
    assert answers[0] == answers[1] and answers[0][0] == 403


@pytest.mark.parametrize(("endpoint", "url", "body"), SAVES)
def test_trouble_while_saving_is_undone_the_same(client, both, monkeypatch, caplog, endpoint, url, body):
    login_new_user(client, "qa_save", "STAFF")

    def _broken(*_args, **_kwargs):
        raise RuntimeError("시험")

    # 주문을 고치고 이벤트까지 더한 뒤에 터져야 되돌리는지 보인다.
    import foms.areas.regional.service.checklist as new_checklist
    import foms.areas.regional.service.memo as new_memo
    import foms.services.orders.regional_checklist as old_checklist

    for module in (old_checklist, new_checklist, old_status, new_memo):
        monkeypatch.setattr(module, "record_field_changes", _broken)
    with caplog.at_level(logging.ERROR):
        answers, left = both(endpoint, url, (body, {}))
    assert answers[0][0] == 500 and not left["events"] and not left["logs"]
    told = [r.getMessage() for r in caplog.records if r.getMessage().startswith("[REGIONAL]")]
    assert len(told) == 2 and told[0].partition("order=")[0] == told[1].partition("order=")[0]


# ── 공유 보내기 ─────────────────────────────────────────────────────────
@pytest.fixture
def sent(app, monkeypatch) -> list:
    """밖으로 나가는 일을 가짜로 막고 부른 차례를 적는다."""
    calls: list = []
    monkeypatch.setattr(push_sender, "enqueue_push_for_notification", lambda nid, db=None: calls.append("push"))
    monkeypatch.setattr(bundle_send, "record_failure_after_rollback",
                        lambda db, order_id, *, trigger, error: calls.append(("failure", trigger, error)))
    return calls


def _state(order_id: int, state: str | None, asked: bool) -> None:
    if asked:
        ras.record_ask(db_session, db_session.get(Order, order_id), "revision", 2, 2)
    if state:
        db_session.add(OrderEvent(order_id=order_id, event_type=ras.EVENT_SHARE,
                                  payload={"kind": "bundle", "status": state, "round_at": "2026-12-06T10:00:00"}))
        db_session.commit()


#: 발송 함수의 답: 보냄 · 실패 · 까닭 글이 있는 실패 · 보냈지만 기록 실패.
RESULTS = [
    {"ok": True, "status": "sent", "error": None, "event_id": 7},
    {"ok": False, "status": "failed", "error": "no_phone", "event_id": None},
    {"ok": False, "status": "failed", "error": "no_phone", "error_label": "시험 까닭"},
    {"ok": True, "status": "sent", "event_id": 7, "record_error": "db"},
]


@pytest.mark.parametrize("result", RESULTS)
@pytest.mark.parametrize("asked", [True, False])
@pytest.mark.parametrize("state", [None, "sent", "failed", "in_flight"])
def test_send_decides_and_sends_the_same(client, both, monkeypatch, sent, state, asked, result):
    user_id = login_new_user(client, "qa_save", "ADMIN")

    def _send(order_id, *, actor_user_id, trigger, session=None):
        sent.append(("send", actor_user_id, trigger, session is db_session, ras.has_open_ask(db_session, order_id)))
        return dict(result)

    monkeypatch.setattr(bundle_send, "send_bundle_alimtalk", _send)
    answers, _left = both(SEND, "/api/regional-share/{id}/send", ({}, {}),
                          prepare=lambda order_id: _state(order_id, state, asked))
    half = len(sent) // 2
    assert sent[:half] == sent[half:]
    went = [call for call in sent if call[0] == "send"]
    assert went == ([("send", user_id, "admin_ask", True, False)] * 2 if answers[0][0] != 409 else [])


def test_send_trouble_is_recorded_the_same(client, both, monkeypatch, sent):
    login_new_user(client, "qa_save", "ADMIN")

    def _send(*_args, **_kwargs):
        raise SQLAlchemyError("시험")

    monkeypatch.setattr(bundle_send, "send_bundle_alimtalk", _send)
    answers, _left = both(SEND, "/api/regional-share/{id}/send", ({}, {}),
                          prepare=lambda order_id: _state(order_id, None, True))
    assert answers[0][0] == 500
    assert [call for call in sent if call != "push"] == [("failure", "admin_ask", "send_exception")] * 2


def test_trouble_before_sending_leaves_no_failure(client, both, monkeypatch, sent):
    """보내기를 시작하기 전에 난 DB 오류는 '보내지 못함' 으로 적지 않는다."""
    login_new_user(client, "qa_save", "ADMIN")

    def _broken(*_args, **_kwargs):
        raise SQLAlchemyError("시험")

    monkeypatch.setattr(ras, "latest_bundle_state", _broken)
    answers, _left = both(SEND, "/api/regional-share/{id}/send", ({}, {}))
    assert answers[0][0] == 500
    assert [call for call in sent if call != "push"] == []


@pytest.mark.parametrize("asked", [True, False])
def test_dismiss_is_the_same(client, both, sent, asked):
    login_new_user(client, "qa_save", "ADMIN")
    answers, _left = both(DISMISS, "/api/regional-share/{id}/dismiss", ({}, {}), ({}, {}),
                          prepare=lambda order_id: _state(order_id, None, asked))
    assert answers[0][1]["data"] == {"closed": asked}


def test_dismiss_trouble_is_the_same(client, both, monkeypatch, sent):
    login_new_user(client, "qa_save", "ADMIN")

    def _broken(*_args, **_kwargs):
        raise SQLAlchemyError("시험")

    monkeypatch.setattr(ras, "close_ask", _broken)
    assert both(DISMISS, "/api/regional-share/{id}/dismiss", ({}, {}))[0][0][0] == 500


WAITING = {"structured_data": {"drawing_transfer_history": [
    {"action": "TRANSFER", "transferred_at": "2026-12-06T10:00:00"},
    {"action": "REQUEST_REVISION", "transferred_at": "2026-12-06T11:00:00"}]}}


@pytest.mark.parametrize("columns", [{"is_regional": False}, {"structured_data": {"source": PARTNER_SOURCE_MARKER}}, WAITING])
@pytest.mark.parametrize(("endpoint", "tail"), [(SEND, "send"), (DISMISS, "dismiss")])
@pytest.mark.parametrize("role", [None, "STAFF", "MANAGER", "ADMIN"])
def test_share_turns_away_the_same(client, both, monkeypatch, sent, endpoint, tail, columns, role):
    monkeypatch.setattr(bundle_send, "send_bundle_alimtalk", lambda *a, **k: pytest.fail("보내면 안 된다"))
    if role:
        login_new_user(client, "qa_save", role)
    answers, _left = both(endpoint, f"/api/regional-share/{{id}}/{tail}", ({}, {}), order=columns)
    assert role == "ADMIN" or answers[0][0] in (302, 401, 403)


@pytest.mark.parametrize(("endpoint", "tail"), [(SEND, "send"), (DISMISS, "dismiss")])
def test_share_of_no_order_is_the_same(client, both, sent, endpoint, tail):
    login_new_user(client, "qa_save", "ADMIN")
    assert both(endpoint, f"/api/regional-share/999999/{tail}", ({}, {}))[0][0][0] == 404


# ── 저장을 마치고 되돌리는 차례 ─────────────────────────────────────────────
@pytest.fixture
def steps(monkeypatch) -> list:
    """DB 에 저장을 마친 일과 되돌린 일을 일어난 차례로 적는다.

    시험은 화면과 같은 세션으로 읽어서, 마치지 않은 저장도 남은 것처럼 보인다. 그래서 부른 차례를 따로 본다.
    """
    calls: list = []
    for name in ("commit", "rollback"):
        real = getattr(Session, name)

        def _told(self, _real=real, _name=name):
            calls.append(_name)
            return _real(self)

        monkeypatch.setattr(Session, name, _told)
    return calls


@pytest.fixture
def same_steps(client, monkeypatch, steps):
    """옛 view 와 새 view 가 저장을 마치고 되돌린 차례가 같은지 보고 그 차례와 답 번호를 돌려준다."""

    def _run(endpoint, url, body, *, headers=None, order=None, prepare=lambda order_id: None):
        results = []
        for number, view in enumerate(VIEWS[endpoint]):
            monkeypatch.setitem(client.application.view_functions, endpoint, view)
            order_id = _order(**(order or {}))
            prepare(order_id)
            steps.clear()
            sent_headers = {key: value.format(number=number) for key, value in (headers or {}).items()}
            response = client.post(url.format(id=order_id), json={"order_id": order_id, **body}, headers=sent_headers)
            results.append((response.status_code, list(steps)))
        assert results[1] == results[0]
        return results[0]

    return _run


@pytest.mark.parametrize(("endpoint", "url", "body"), SAVES)
def test_saving_is_finished_and_undone_in_the_same_order(client, same_steps, endpoint, url, body):
    login_new_user(client, "qa_save", "STAFF")
    status, done = same_steps(endpoint, url, body)
    assert status == 200 and "commit" in done
    status, undone = same_steps(endpoint, url, body, headers={"If-Match": "99"})
    assert status == 409 and undone[0] == "rollback"


@pytest.mark.parametrize(("endpoint", "url", "body"), SAVES)
def test_trouble_is_undone_in_the_same_order(client, same_steps, monkeypatch, endpoint, url, body):
    login_new_user(client, "qa_save", "STAFF")

    def _broken(*_args, **_kwargs):
        raise RuntimeError("시험")

    for module in (old_status, new_status):
        monkeypatch.setattr(module, "execute_order_mutation", _broken)
    status, undone = same_steps(endpoint, url, body)
    assert status == 500 and undone[0] == "rollback"


@pytest.mark.parametrize(("state", "asked", "columns"), [
    (None, False, {}), ("in_flight", True, {}), ("failed", False, {}), (None, True, {}),
    (None, True, {"is_regional": False}), (None, True, {"structured_data": {"source": PARTNER_SOURCE_MARKER}}),
    (None, True, WAITING)])
@pytest.mark.parametrize("trouble", ["", "answer", "database"])
def test_send_is_finished_and_undone_in_the_same_order(
        client, same_steps, monkeypatch, sent, state, asked, columns, trouble):
    login_new_user(client, "qa_save", "ADMIN")

    def _send(*_args, **_kwargs):
        if trouble == "database":
            raise SQLAlchemyError("시험")
        return RESULTS[1] if trouble else RESULTS[0]

    monkeypatch.setattr(bundle_send, "send_bundle_alimtalk", _send)
    same_steps(SEND, "/api/regional-share/{id}/send", {}, order=columns,
               prepare=lambda order_id: _state(order_id, state, asked))


def test_dismiss_trouble_is_undone_in_the_same_order(client, same_steps, monkeypatch, sent):
    login_new_user(client, "qa_save", "ADMIN")

    def _broken(*_args, **_kwargs):
        raise SQLAlchemyError("시험")

    monkeypatch.setattr(ras, "close_ask", _broken)
    status, undone = same_steps(DISMISS, "/api/regional-share/{id}/dismiss", {})
    assert status == 500 and undone[0] == "rollback"


@pytest.mark.parametrize(("endpoint", "url", "body"), SAVES)
def test_what_is_handed_to_the_saver_is_the_same(client, monkeypatch, endpoint, url, body):
    """저장 함수에 넘기는 요청 이름(앞뒤 빈칸을 뗀 것)과, 바뀌었다고 알릴 화면 이름을 본다."""
    login_new_user(client, "qa_save", "STAFF")
    results = []
    for module, view in zip((old_status, new_status), VIEWS[endpoint], strict=True):
        real, handed = module.execute_order_mutation, []

        def _spy(db, *, mutation, _real=real, _handed=handed, _name=module.__name__, **more):
            _key = more["idempotency_key"]

            def _mutation(sess, orders):
                told = mutation(sess, orders)
                _handed.append([name.replace(str(orders[0].id), "주문") for name in told[orders[0].id]])
                return told

            _handed.append((_key and _key.replace(_name, "옛것이나 새것"), more["policy_id"], more["actor_user_id"]))
            return _real(db, mutation=_mutation, **more)

        monkeypatch.setattr(module, "execute_order_mutation", _spy)
        monkeypatch.setitem(client.application.view_functions, endpoint, view)
        for key in (f"  qa-key-{module.__name__}  ", "   "):  # 같은 이름을 두 번 쓰면 두 번째는 저장하지 않는다
            client.post(url, json={"order_id": _order(), **body}, headers={"Idempotency-Key": key})
        results.append(handed)
    assert results[1] == results[0]
    assert results[0][0][0] == "qa-key-옛것이나 새것" and results[0][2][0] is None
    assert results[0][1] == ["ORDER_DETAIL:주문", "ORDERS_INDEX"]


def test_new_views_take_the_place_of_the_old_addresses(app):
    """새 view 를 다는 이름이 옛 주소의 이름과 한 글자도 다르지 않다."""
    taken = {**new_status.NEW_VIEWS, **new_share.NEW_VIEWS}
    assert taken == {endpoint: new for endpoint, (_old, new) in VIEWS.items()}
    assert set(taken) <= set(app.view_functions)
