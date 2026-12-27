"""실측 현황에서 한 칸 고치기와 '다녀옴' 표시가 옛 함수와 같은지 본다.

똑같이 만든 주문 둘에 옛 view 와 새 view 를 하나씩 부르고 답 · 표에 남은 것 · 남긴 기록 · 비운 캐시를 견준다.
"""
from __future__ import annotations

import inspect
import itertools
import json
import logging
import re

import pytest
from sqlalchemy import event
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from db import db_session
from foms.api.measurement import routes as old_api
from foms.api.orders import measurement_visit as old_visit
from foms.areas.measure.routes import api as new_api
from foms.areas.measure.routes import visit as new_visit
from foms.areas.measure.service import field_update as new_save
from foms.areas.measure.service import visits as new_visits
from foms.services.common.dashboard_cache import DASHBOARD_FAMILY_MEASUREMENT
from foms.web.auth import login_required
from models import (
    DomainSideEffectOutbox,
    Order,
    OrderEvent,
    OrderFieldChange,
    OrderMutationReadResource,
    OrderMutationReceipt,
    SecurityLog,
    User,
)
from tests.domains.test_measure_same_as_old_rows import _stopped_clock  # noqa: F401  (시계를 멈춘다)
from tests.support.session_login import login_new_user

UPDATE, VISIT = "erp_measurement.api_erp_measurement_update", "orders.api_order_measurement_visit"
#: endpoint → (옛 view, 새 view). 옛 '다녀옴' 함수의 로그인 검사는 옛 주소 파일이 씌운다.
VIEWS = {
    UPDATE: (old_api.api_erp_measurement_update, new_api.api_erp_measurement_update),
    VISIT: (login_required(old_visit.measurement_visit_response), new_visit.measurement_visit_response),
}
URLS = {UPDATE: "/api/erp/measurement/update/{id}", VISIT: "/api/orders/{id}/measurement-visit"}
DAY = "2026-12-16"
ON, OFF = {"date": DAY, "done": True}, {"date": DAY, "done": False}
PHONE = {"field": "phone", "value": "010-0000-1111"}
SAVES = [(UPDATE, PHONE), (VISIT, ON)]
#: 주문 번호는 다른 숫자(사용자 · 판 번호)와 겹치지 않게 크게 준다.
_NUMBERS = itertools.count(700001)
#: 견줄 때는 주문 번호를 모두 이것으로 바꾼다.
SAME = "600000"
#: 부를 때마다 달라지는 머리글.
_CHANGING = ("date", "x-request-id", "x-foms-req-diag", "server-timing", "set-cookie")


def _sheet(**more) -> dict:
    return {
        "workflow": {"stage": "MEASURE"}, "schedule": {"measurement": {"date": DAY, "time": "오전"}},
        "parties": {"manager": {"name": "시험담당1", "phone": "010-0000-0001"}, "customer": {"name": "시험손님", "phone": "010-0000-0000"}},
        "site": {"address_full": "서울 시험로 1", "address_main": "서울 시험로 1", "address_detail": "101호"}, **more,
    }


def _order(**columns) -> int:
    values = {"id": next(_NUMBERS), "received_date": "2026-12-01", "customer_name": "시험손님", "phone": "010-0000-0000",
              "address": "서울 시험로 1", "product": "붙박이장", "status": "RECEIVED", "manager_name": "시험담당1", "measurement_date": DAY,
              "lat": 37.5, "lng": 127.0, "geocode_status": "success", "is_erp_order": True, "structured_data": _sheet()}
    order = Order(**{**values, **columns})
    db_session.add(order)
    db_session.commit()
    return order.id


_ORDER = {OrderMutationReadResource: OrderMutationReadResource.resulting_version}


def _event_ids(order_id: int) -> set[int]:
    return {event_id for event_id, in db_session.query(OrderEvent.id).filter_by(order_id=order_id)}


def _rows(model, *where) -> list[dict]:
    """표의 줄을 모든 칸으로 푼다. 부를 때마다 달라지는 줄 번호 · 영수증 번호 · DB 가 적는 시각은 뺀다."""
    skipped = ["id", "read_receipt_id", "order_event_id", "dedupe_key", "change_set_id", "timestamp"]
    if model is OrderMutationReceipt:
        skipped += ["created_at", "scope_hash"]  # 지문은 주문 번호로 만든다. 옛것과 새것을 섞어 보내는 시험이 따로 본다.
    names = [column.key for column in model.__mapper__.column_attrs if column.key not in skipped]
    return [{name: getattr(row, name) for name in names} for row in db_session.query(model).filter(*where).order_by(_ORDER.get(model, model.__mapper__.primary_key[0]))]


def _left_behind(order_id: int, already: set[int]) -> dict:
    """그 주문에 남은 것: 주문의 모든 칸 · 이벤트 · 바뀐 기록 · 감사 기록 · 영수증 · 맡긴 뒷일. 주문을 만들 때 생긴 이벤트는 뺀다."""
    db_session.expire_all()
    receipts = [row.read_receipt_id for row in db_session.query(OrderMutationReadResource).filter_by(order_id=order_id).order_by(OrderMutationReadResource.resulting_version)]
    events = _event_ids(order_id) - already
    left = {
        "order": _rows(Order, Order.id == order_id),
        "events": _rows(OrderEvent, OrderEvent.id.in_(events)),
        "changes": _rows(OrderFieldChange, OrderFieldChange.order_id == order_id),
        "logs": _rows(SecurityLog, SecurityLog.target_id == order_id),
        "resources": _rows(OrderMutationReadResource, OrderMutationReadResource.order_id == order_id),
        "receipts": _rows(OrderMutationReceipt, OrderMutationReceipt.read_receipt_id.in_(receipts)),
        "later": _rows(DomainSideEffectOutbox, DomainSideEffectOutbox.order_event_id.in_(events)),
    }
    text = json.dumps(left, ensure_ascii=False, default=str).replace(str(order_id), SAME)
    for number, receipt in enumerate(receipts):
        text = text.replace(str(receipt), f"영수증{number}")
    return json.loads(text)


def _answer(response, order_id: int) -> tuple:
    text = response.get_data(as_text=True).replace(str(order_id), SAME)
    body = json.loads(text) if response.is_json else text
    for part in (body, body.get("data") if isinstance(body, dict) else None):
        if isinstance(part, dict) and part.get("mutation_receipt"):
            part["mutation_receipt"] = "영수증"
    if isinstance(body, dict) and isinstance(body.get("error"), dict):
        body["error"].pop("request_id", None)
    headers = {key: "영수증" if "receipt" in key.lower() else value.replace(str(order_id), SAME)
               for key, value in response.headers.items() if key.lower() not in _CHANGING}
    return response.status_code, body, headers


@pytest.fixture
def both(client, monkeypatch, caplog):
    """옛 view 와 새 view 를 똑같은 새 주문에 하나씩 부르고, 같은지 본 뒤 옛 쪽 결과를 돌려준다."""
    emptied: list = []
    for module in (old_visit, new_visits):
        real = module.invalidate_dashboard_families
        monkeypatch.setattr(module, "invalidate_dashboard_families", lambda *names, _real=real: emptied.append(names) or _real(*names))
    # 답은 나가고 잠근 주문만 풀리지 않는 잘못은 답으로는 안 보인다. 되돌린 횟수를 센다.
    undone: list = []
    count_undone = undone.append
    event.listen(Session, "after_rollback", count_undone)

    def _run(endpoint, *steps, order=None, to=None):
        results = []
        for number, view in enumerate(VIEWS[endpoint]):
            monkeypatch.setitem(client.application.view_functions, endpoint, view)
            order_id = _order(**(order or {}))
            already = _event_ids(order_id)
            emptied.clear()
            undone.clear()
            caplog.clear()
            answers = []
            for body, headers in steps:
                sent = {name: value.replace("열쇠", f"qa-{number}-key") for name, value in headers.items()}
                answers.append(_answer(client.post(URLS[endpoint].format(id=to or order_id), json=body, headers=sent), order_id))
            times_undone = len(undone)
            left = json.loads(json.dumps(_left_behind(order_id, already), ensure_ascii=False).replace(f"qa-{number}-key", "열쇠"))
            said = [(record.name.rpartition(".")[2] if record.exc_info is None else "", record.levelname,
                     re.sub(r"request_id=\w+", "request_id", record.getMessage().replace(str(order_id), SAME)),
                     bool(record.exc_info)) for record in caplog.records if record.levelno >= logging.WARNING]
            results.append((answers, left, said, list(emptied), times_undone))
        for part, before, after in zip(("답", "남은 것", "남긴 기록", "비운 캐시", "되돌린 횟수"), *results, strict=True):
            assert after == before, part
        return results[0][:4]

    yield _run
    event.remove(Session, "after_rollback", count_undone)


def test_old_and_new_views_are_really_different_code(client, monkeypatch):
    """``__module__`` 은 둘 다 옛 이름이라 믿을 수 없다. 함수가 적힌 파일과, 안쪽 함수가 불린 횟수를 본다."""
    login_new_user(client, "qa_save", "ADMIN")
    for endpoint, module, inside, body in ((UPDATE, new_api, "save_field", PHONE), (VISIT, new_visit, "mark_visit", ON)):
        called = []
        real = getattr(module, inside)
        monkeypatch.setattr(module, inside, lambda *a, _real=real, _called=called: _called.append(1) or _real(*a))
        for view, times in zip(VIEWS[endpoint], (0, 1), strict=True):
            assert ("/foms/areas/measure/routes/" in inspect.unwrap(view).__code__.co_filename.replace("\\", "/")) is bool(times)
            monkeypatch.setitem(client.application.view_functions, endpoint, view)
            assert client.post(URLS[endpoint].format(id=_order()), json=body).status_code == 200
            assert len(called) == times


# ---------------------------------------------------------------- 한 칸 고치기

@pytest.mark.parametrize("value", [
    "시험담당2", " 시험담당2 , 시험담당3,시험담당2 ", "", None, 7, {"name": " 시험담당2 "}, {"id": 1}, "{'name': '시험담당2'}", ["시험담당2"], "시험담당1",
])
def test_manager_saves_the_same(client, both, value):
    login_new_user(client, "qa_save", "STAFF")
    answers, left, *_ = both(UPDATE, ({"field": "manager", "value": value}, {}))
    assert answers[0][0] == 200 and [log["detail"]["field"] for log in left["logs"] if log["action"] == "MEASUREMENT_UPDATED"] == ["manager"]


@pytest.mark.parametrize("sheet", [None, {}, {"parties": {}}, {"parties": {"manager": "시험담당1", "customer": {}}}, {"parties": {"manager": None}}])
@pytest.mark.parametrize("field", ["manager", "phone", "address"])
def test_sheets_with_missing_parts_save_the_same(client, both, field, sheet):
    login_new_user(client, "qa_save", "STAFF")
    answers, *_ = both(UPDATE, ({"field": field, "value": "새 값"}, {}), order={"structured_data": sheet})
    assert answers[0][0] in (200, 400)


@pytest.mark.parametrize(("field", "value"), [
    ("phone", " 010-0000-2222 "), ("phone", ""), ("phone", 1012), ("phone", {"name": "010-0000-3333"}), ("phone", "010-0000-0000"),
    ("phone", "{'name': '010-0000-5555'}"), ("address", "{'name': '서울 시험로 3'}"),
    ("address", " 부산 시험로 2 "), ("address", ""), ("address", "서울 시험로 1"), ("address", None),
])
def test_phone_and_address_save_the_same(client, both, field, value):
    login_new_user(client, "qa_save", "MANAGER")
    answers, left, *_ = both(UPDATE, ({"field": field, "value": value}, {}))
    assert answers[0][0] == 200
    # 주소를 고치면 지도 자리를 다시 찾는 일을 맡긴다.
    assert len(left["later"]) == (field == "address") and (left["order"][0]["lat"] is None) is (field == "address")


@pytest.mark.parametrize("body", [
    {}, {"value": "글"}, {"field": ""}, {"field": "status", "value": "글"}, {"field": 3}, {"field": "phone"}, None, [], "글",
])
def test_field_turns_away_the_same(client, both, body):
    login_new_user(client, "qa_save", "STAFF")
    answers, left, *_ = both(UPDATE, (body, {}))
    # 값이 없으면 빈칸으로 저장한다. "글" 처럼 묶음이 아닌 것은 옛것도 새것도 500 이다.
    assert (answers[0][0] == 200) is (body == {"field": "phone"}) is bool(left["events"])


@pytest.mark.parametrize("body", ["글", ["phone"], {"field": ["phone"]}, {"field": {"phone": 1}}])
def test_field_with_an_odd_shape_breaks_the_same(app, client, both, body):
    app.config["PROPAGATE_EXCEPTIONS"] = False
    login_new_user(client, "qa_save", "STAFF")
    answers, left, *_ = both(UPDATE, (body, {}))
    assert answers[0][0] == 500 and not left["events"]


@pytest.mark.parametrize("columns", [
    {"status": "DELETED"}, {"is_erp_order": False}, {"is_erp_order": False, "structured_data": {}}, {"status": "COMPLETED"}])
@pytest.mark.parametrize(("endpoint", "body"), SAVES)
def test_which_orders_are_saved_is_the_same(client, both, endpoint, body, columns):
    login_new_user(client, "qa_save", "STAFF")
    answers, *_ = both(endpoint, (body, {}), order=columns)
    if endpoint == UPDATE:
        assert answers[0][0] == {"DELETED": 404, "COMPLETED": 200}.get(columns.get("status"), 400)


# ---------------------------------------------------------------- '다녀옴' 표시

BROKEN_MARKS = ({"measurement_visits": None}, {"measurement_visits": []}, {"measurement_visits": {DAY: "글"}}, {"measurement_visits": {DAY: {}}},
                {"measurement_visits": {f"2026-{month:02}-{day:02}": {"at": "", "by_name": "시험"} for month in range(1, 12) for day in range(1, 29)}})


@pytest.mark.parametrize("sheet", [None, {}, [], {"measurement_visits": {DAY: {"at": "2026-12-16T09:00:00+09:00", "by_user_id": 1, "by_name": "먼저"}}}, *BROKEN_MARKS])
def test_visit_marks_the_same(client, both, sheet):
    login_new_user(client, "qa_save", "STAFF")
    order = {"structured_data": sheet if not isinstance(sheet, dict) else {**_sheet(), **sheet}}
    answers, _left, _said, emptied = both(VISIT, *[(body, {}) for body in (OFF, ON, ON, OFF, OFF)], order=order)
    assert [status for status, *_ in answers] == [200] * 5
    changed = [body["data"]["changed"] for _status, body, _headers in answers]
    assert changed[2:] == [False, True, False]
    assert emptied == [(DASHBOARD_FAMILY_MEASUREMENT,)] * sum(changed)


def test_visit_by_someone_without_a_name_is_the_same(client, both):
    """이름 칸이 빈 사람이 표시하면 로그인 아이디를 적는다."""
    user_id = login_new_user(client, "qa_save", "STAFF")
    db_session.query(User).filter_by(id=user_id).update({"name": ""})
    db_session.commit()
    answers, *_ = both(VISIT, (ON, {}))
    assert answers[0][1]["data"]["by_name"] == "qa_save"


@pytest.mark.parametrize("body", [
    {}, {"date": DAY}, {"done": True}, {"date": DAY, "done": 1}, {"date": DAY, "done": "true"}, {"date": DAY, "done": None}, {"date": "2026-02-30", "done": True},
    {"date": "2026-1-2", "done": True}, {"date": 20261216, "done": True}, {"date": f" {DAY} ", "done": True}, {"date": f"{DAY}T09:00", "done": True}, None, [], "글",
])
def test_visit_turns_away_the_same(client, both, body):
    login_new_user(client, "qa_save", "STAFF")
    answers, left, *_ = both(VISIT, (body, {}))
    assert answers[0][0] in (200, 400) and bool(left["events"]) is (answers[0][0] == 200)


def test_someone_else_was_faster_the_same(client, both, monkeypatch):
    """잠그기 전에는 바뀔 것으로 보였는데 잠그고 보니 이미 그 상태인 때."""
    login_new_user(client, "qa_save", "STAFF")
    for module in (old_visit, new_visits):
        monkeypatch.setattr(module, "is_visit_marked", lambda _sheet, _day: False)
    answers, left, _said, emptied = both(VISIT, (ON, {}), (ON, {}))
    assert [body["data"]["changed"] for _status, body, _headers in answers] == [True, False]
    assert len(left["events"]) == 1 == len(emptied) and left["order"][0]["mutation_version"] == 2


def test_change_made_just_before_the_lock_is_kept_the_same(client, both, monkeypatch):
    """처음 읽은 뒤 남이 고친 것을 낡은 값으로 덮지 않는다."""
    login_new_user(client, "qa_save", "STAFF")
    for module in (old_visit, new_visits):
        real = module.execute_order_mutation

        def _late(db, _real=real, **more):
            sheet = {**_sheet(), "calls": [{"memo": "다른 창에서 저장"}]}
            db.connection().execute(Order.__table__.update().where(Order.id == more["order_ids"][0]).values(structured_data=sheet))
            return _real(db, **more)

        monkeypatch.setattr(module, "execute_order_mutation", _late)
    _answers, left, *_ = both(VISIT, (ON, {}))
    kept = left["order"][0]["structured_data"]
    assert kept["calls"] == [{"memo": "다른 창에서 저장"}] and DAY in kept["measurement_visits"]


def test_cache_that_cannot_be_emptied_does_not_stop_the_save(client, both, monkeypatch):
    login_new_user(client, "qa_save", "STAFF")

    def _broken(*_names):
        raise RuntimeError("시험")

    for module in (old_visit, new_visits):
        monkeypatch.setattr(module, "invalidate_dashboard_families", _broken)
    answers, left, said, _emptied = both(VISIT, (ON, {}))
    assert answers[0][0] == 200 and left["events"]
    assert ("", "WARNING", "[ORDERS] measurement-visit 캐시 무효화 실패", True) in said


# ---------------------------------------------------------------- 둘이 함께 쓰는 길

@pytest.mark.parametrize("role", [None, "VIEWER", "STAFF 시공", "STAFF", "MANAGER", "ADMIN"])
@pytest.mark.parametrize(("endpoint", "body"), SAVES)
def test_who_may_save_is_the_same(client, both, endpoint, body, role):
    if role:
        login_new_user(client, "qa_save", role.split()[0], "CONSTRUCTION" if "시공" in role else "CS")
    answers, left, *_ = both(endpoint, (body, {}))
    allowed = role in ("STAFF", "MANAGER", "ADMIN")
    assert (answers[0][0] == 200) is allowed and bool(left["events"]) is allowed


@pytest.mark.parametrize(("endpoint", "body"), SAVES)
def test_missing_order_is_the_same(client, both, endpoint, body):
    login_new_user(client, "qa_save", "STAFF")
    answers, *_ = both(endpoint, (body, {}), to=999999)
    assert answers[0][0] == 404


@pytest.mark.parametrize("version", ["1", '"1"', " 1 ", "99", "글자", "X1X", "1.5", "  ", '""'])
@pytest.mark.parametrize(("endpoint", "body"), [*SAVES, (VISIT, OFF)])
def test_old_version_is_refused_the_same(client, both, endpoint, body, version):
    login_new_user(client, "qa_save", "STAFF")
    # 머리글에는 한글을 못 싣는다.
    answers, *_ = both(endpoint, (body, {"If-Match": version.replace("글자", "abc")}))
    assert answers[0][0] == {"99": 409, "글자": 400, "X1X": 400, "1.5": 400}.get(version, 200)


@pytest.mark.parametrize(("endpoint", "body", "other"), [(UPDATE, PHONE, {**PHONE, "value": "010-0000-4444"}), (VISIT, ON, OFF)])
def test_same_key_twice_is_the_same(client, both, endpoint, body, other):
    """같은 열쇠로 다시 보내면 한 번만 저장하고, 같은 열쇠로 다른 내용을 보내면 거절한다. 빈 열쇠는 없는 것이다."""
    login_new_user(client, "qa_save", "STAFF")
    key, second, blank = {"Idempotency-Key": " 열쇠 "}, {"Idempotency-Key": "열쇠-2"}, {"Idempotency-Key": "  "}
    answers, left, *_ = both(endpoint, (body, key), (other, key), (other, second), (body, key), (body, blank))
    assert [status for status, *_ in answers] == [200, 409, 200, 200, 200]
    assert len(left["events"]) == 3
    if endpoint == VISIT:
        assert answers[3][1]["data"]["done"] is False and answers[3][1]["data"]["changed"] is True  # 보낸 값이 아니라 지금 상태다.


@pytest.mark.parametrize(("endpoint", "body"), SAVES)
def test_fingerprints_in_the_receipt_are_the_same(client, monkeypatch, endpoint, body):
    """지문이 다르면 스위치를 켠 순간 같은 열쇠로 다시 온 저장이 거절된다. 옛것으로 저장하고 새것으로 다시 보낸다."""
    login_new_user(client, "qa_save", "STAFF")
    for number, views in enumerate((VIEWS[endpoint], VIEWS[endpoint][::-1])):
        order_id = _order()
        already = _event_ids(order_id)
        receipts = []
        for view in views:
            # '다녀옴'은 이미 그 상태면 열쇠를 보기 전에 끝난다. 표시를 지워 두 번째도 열쇠까지 가게 한다.
            db_session.query(Order).filter_by(id=order_id).update({"structured_data": _sheet()})
            db_session.commit()
            monkeypatch.setitem(client.application.view_functions, endpoint, view)
            response = client.post(URLS[endpoint].format(id=order_id), json=body, headers={"Idempotency-Key": f"qa-cross-{number}"})
            assert response.status_code == 200
            receipts.append((response.get_json().get("data") or response.get_json())["mutation_receipt"])
        assert receipts[0] == receipts[1]
        db_session.expire_all()
        assert len(_event_ids(order_id) - already) == 1


@pytest.mark.parametrize("place", ["execute_order_mutation", "sync_erp_flat_columns", "log_access", "enqueue_order_address_geocode"])
def test_field_trouble_while_saving_is_undone_the_same(client, both, monkeypatch, place):
    login_new_user(client, "qa_save", "STAFF")

    def _broken(*_args, **_kwargs):
        raise RuntimeError("시험 오류")

    for module in (old_api, new_save):
        monkeypatch.setattr(module, place, _broken)
    answers, left, said, _emptied = both(UPDATE, ({"field": "address", "value": "부산 시험로 9"}, {}))
    # 앱이 500 의 글을 늘 같은 글로 바꾼다. 이 주소가 받았다는 것은 아래 기록으로 안다.
    assert answers[0][0] == 500
    assert not left["events"] and left["order"][0]["address"] == "서울 시험로 1"
    assert ("", "ERROR", "[ERP_MEASUREMENT] 업데이트 오류: 시험 오류", True) in said


@pytest.mark.parametrize(("place", "caught"), [("expire", False), ("commit", True), ("expire_all", False), ("flush", True)])
@pytest.mark.parametrize("endpoint", [UPDATE, VISIT])
def test_lost_database_is_answered_the_same(app, client, monkeypatch, caplog, endpoint, place, caught):
    """DB 가 끊긴 자리마다 누가 답하는지. 저장하다 끊긴 것만 이 주소가 받고, 앞뒤로 읽다 끊긴 것은 앱이 받는다."""
    app.config["PROPAGATE_EXCEPTIONS"] = False
    login_new_user(client, "qa_save", "STAFF")
    first, then = (PHONE, {**PHONE, "value": "010-0000-5555"}) if endpoint == UPDATE else (ON, OFF)
    original = getattr(Session, place)
    results = []
    for number, view in enumerate(VIEWS[endpoint]):
        monkeypatch.setitem(client.application.view_functions, endpoint, view)
        order_id = _order()
        already = _event_ids(order_id)
        url, key = URLS[endpoint].format(id=order_id), {"Idempotency-Key": f"qa-lost-{number}"}
        assert client.post(url, json=first, headers=key).status_code == 200
        assert client.post(url, json=then).status_code == 200
        seen = []

        def _fail(*args, _seen=seen, **kwargs):
            _seen.append(1)
            if len(_seen) > 1:  # 처음 한 번만 끊는다.
                return original(*args, **kwargs)
            raise OperationalError("SELECT 1", {}, Exception("끊김"))

        caplog.clear()
        with monkeypatch.context() as patched:
            patched.setattr(Session, place, _fail)
            # flush 는 새로 저장할 때만 지난다. 나머지는 같은 열쇠로 다시 보내야 모두 지난다.
            response = client.post(url, json=first, headers=None if place == "flush" else key)
        said = [(record.levelname, record.getMessage().replace(str(order_id), SAME)) for record in caplog.records if record.levelno >= logging.ERROR]
        results.append((bool(seen), _answer(response, order_id), [line for line in said if "저장 오류" in line[1] or "업데이트 오류" in line[1]], len(said), _left_behind(order_id, already)))
    for before, after in zip(*results, strict=True):
        if isinstance(before, dict):
            for receipt in (*before["receipts"], *after["receipts"]):
                receipt.pop("idempotency_key")
        assert after == before
    if endpoint == VISIT:
        assert results[0][0] and results[0][1][0] == 500 and bool(results[0][2]) is caught
