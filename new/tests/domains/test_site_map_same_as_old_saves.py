"""주소 고치기와 좌표 찾기 맡기기가 옛 함수와 같은지 본다.

주소는 똑같이 만든 주문 둘에, 좌표는 처음으로 되돌린 같은 주문에 옛 view 와 새 view 를 부르고 답과 저장된 것을 견준다.
"""
from __future__ import annotations

import copy
import datetime
import hashlib
import itertools
import json
import re
from types import SimpleNamespace

import pytest
from sqlalchemy.orm import Session

from db import db_session
from foms.api.measurement import map as old_measure
from foms.areas.site_map.service import geocode_queue, map_page
from foms.services.common import map_generator
from foms.services.jobs.tasks import geocode_order_address
from foms.services.orders import revision
from models import DomainSideEffectOutbox, Order, OrderEvent, OrderFieldChange, OrderMutationReadResource, OrderMutationReceipt, SecurityLog, User
from tests.domains.test_site_map_same_as_old import (  # noqa: F401 — 멈춘 시계도 그대로 쓴다
    ENDPOINTS, VIEWS, _listed, _stopped_clock, answer, plant)
from tests.support.session_login import login_user
from tools.qa.fixtures import site_map as sample

UPDATE = "erp_map.api_update_order_address"
#: 주문 번호는 다른 숫자(회차 · 사용자)와 겹치지 않게 크게 준다.
_NUMBERS = itertools.count(700001)
SPOT = ("lat", "lng", "geocode_status", "geocoded_at", "address_hash")
NEW_PLACE = {"address": "서울 새길 2"}


@pytest.fixture
def users(client, monkeypatch) -> dict[str, int]:
    return plant(client.application, monkeypatch)


@pytest.fixture
def steps_taken(monkeypatch) -> list[str]:
    """DB 에 저장 · 되돌리기 · 닫기 · 다시 읽기를 시킨 차례."""
    calls: list[str] = []
    for name in ("commit", "rollback", "close", "expire_all"):
        def noted(self, *args, _name=name, _real=getattr(Session, name), **kwargs):
            calls.append(_name)
            return _real(self, *args, **kwargs)
        monkeypatch.setattr(Session, name, noted)
    return calls


# ── 주소 고치기 ────────────────────────────────────────────────────────
def _order() -> int:
    number = next(_NUMBERS)
    db_session.add(Order(
        id=number, received_date="2026-12-01", customer_name="시험손님", phone="010-0000-0000", address="부산 옛길 1", product="붙박이장",
        status="MEASURE", is_erp_order=True, manager_name=sample.SALES, lat=35.1, lng=129.1, geocode_status="success",
        geocoded_at=datetime.datetime(2026, 12, 1), address_hash="옛것",
        structured_data={"site": {"address_full": "부산 옛길 1", "address_detail": "101호"}, "workflow": {"stage": "MEASURE"},
                         "parties": {"manager": {"name": sample.SALES}, "customer": {"name": "시험손님"}}}))
    db_session.commit()
    return number


def _named(value, names: dict):
    """새로 만든 번호를 나온 차례의 이름으로 바꾼다. 글 속의 번호도 바꾼다. 때는 글로 적는다."""
    if isinstance(value, dict):
        return {_named(key, names): _named(item, names) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_named(item, names) for item in value]
    if isinstance(value, (bool, float)) or value is None:
        return value
    text = str(value)
    for made, name in names.items():
        text = text.replace(str(made), name)
    return value if text == str(value) else text


def _left_behind(order_id: int, names: dict) -> dict:
    """그 주문에 남은 것: 저장한 칸 · 이벤트 · 바뀐 기록 · 감사 기록 · 뒤에서 할 일."""
    db_session.expire_all()
    order = db_session.get(Order, order_id)
    events, changes = (db_session.query(kind).filter_by(order_id=order_id).order_by(kind.id).all()
                       for kind in (OrderEvent, OrderFieldChange))
    logs = db_session.query(SecurityLog).filter_by(target_id=order_id).order_by(SecurityLog.id).all()
    for change in changes:
        names.setdefault(change.change_set_id, f"묶음{len(names)}")
    jobs = db_session.query(DomainSideEffectOutbox).filter(
        DomainSideEffectOutbox.order_event_id.in_([event.id for event in events])).order_by(DomainSideEffectOutbox.id).all()
    slips = db_session.query(OrderMutationReadResource, OrderMutationReceipt).join(
        OrderMutationReceipt, OrderMutationReceipt.read_receipt_id == OrderMutationReadResource.read_receipt_id).filter(
        OrderMutationReadResource.order_id == order_id).order_by(OrderMutationReceipt.id).all()
    names[hashlib.sha256(f"ERP_EDIT:{order_id}".encode()).hexdigest()] = "범위"
    return _named({
        "slips": [(part.changed_cache_families_json, slip.policy_id, slip.scope_hash, slip.request_hash) for part, slip in slips],
        "order": [getattr(order, name) for name in ("address", "structured_data", "mutation_version", *SPOT)],
        "events": [(e.event_type, e.payload, e.created_by_user_id) for e in events],
        "changes": [(c.path, c.op, c.before_value, c.after_value, c.actor_user_id, c.change_set_id) for c in changes],
        "logs": [(log.action, log.user_id, log.target_type, log.message, log.detail) for log in logs],
        "jobs": [(job.effect_type, job.payload, job.source_generation, job.status, str(job.available_at)) for job in jobs],
    }, names)


@pytest.fixture
def save(client, monkeypatch, users, steps_taken):
    """옛 view 와 새 view 를 똑같은 새 주문에 하나씩 부르고, 같은지 본 뒤 옛 쪽 결과를 돌려준다."""

    def _save(who, *steps, url=None):
        results = []
        for turn, view in enumerate(VIEWS[UPDATE]):
            monkeypatch.setitem(client.application.view_functions, UPDATE, view)
            order_id, answers = _order(), []
            names: dict = {str(order_id): "주문"}
            if who:
                login_user(client, db_session.get(User, users[who]))
            for body, headers in steps:
                sent = {key: f"{value}-{turn}" if key == "Idempotency-Key" else value for key, value in headers.items()}
                steps_taken.clear()
                status, text, heads = answer(client.post((url or "/api/orders/{}/update_address").format(order_id), json=body, headers=sent))
                receipt = json.loads(text).get("mutation_receipt") if text.startswith("{") else None
                if receipt:
                    names.setdefault(receipt, f"영수증{len(names)}")
                answers.append((status, *_named([text, heads, steps_taken], names)))
            results.append((answers, _left_behind(order_id, names)))
        assert results[1] == results[0]
        return [status for status, *_ in results[0][0]], results[0][1]

    return _save


@pytest.mark.parametrize("who", [None, "admin", *sample.LOGINS])
def test_every_account_is_let_in_the_same(save, who):
    statuses, left = save(who, (NEW_PLACE, {}))
    assert statuses[0] in (200, 302, 401, 403, 404)
    assert (left["order"][0] == NEW_PLACE["address"]) == (statuses[0] == 200)
    if who == "admin":
        assert statuses == [200] and left["jobs"] and left["logs"] and left["order"][3:6] == [None, None, "pending"]


@pytest.mark.parametrize("body", [
    {"address": "  서울 새길 2  "}, {"address": "   "}, {"address": ""}, {"address": None}, {}, [], {"address": 3}, {"address": ["글"]},
    {"address": "부산 옛길 1"}, {"address": "서울 \"새길\" 2"}])
def test_addresses_are_read_the_same(save, body):
    save("admin", (body, {}), (body, {}))


def test_missing_order_is_refused_the_same(save):
    assert save("admin", (NEW_PLACE, {}), url="/api/orders/999999/update_address")[0] == [404]
    assert save("admin", ({}, {}), (NEW_PLACE, {"If-Match": "글자"}), url="/api/orders/999999/update_address")[0] == [400, 404]


@pytest.mark.parametrize(("mark", "status"), [
    ("1", 200), ('"1"', 200), (' "1" ', 200), ("0", 409), ("99", 409), ("글자".encode().decode("latin-1"), 400), ("  ", 200), ('""', 200)])
def test_seen_version_is_checked_the_same(save, mark, status):
    statuses, left = save("admin", (NEW_PLACE, {"If-Match": mark}))
    assert statuses == [status] and bool(left["logs"]) == (status == 200)


def test_repeated_save_is_remembered_the_same(save):
    key, other = {"Idempotency-Key": "두번".encode().decode("latin-1")}, {"address": "서울 다른길 3"}
    statuses, left = save("admin", (NEW_PLACE, key), (NEW_PLACE, key), (other, key), (other, {}), (NEW_PLACE, {"Idempotency-Key": " "}))
    assert statuses[:3] == [200, 200, 409] and len(left["jobs"]) >= 3


@pytest.mark.parametrize("place", ["execute_order_mutation", "log_access"])
@pytest.mark.parametrize("error", [
    RuntimeError("시험 고장"), revision.RevisionError("시험 거절"), revision.OrderNotFoundError("없는 주문")], ids=lambda error: type(error).__name__)
def test_broken_save_is_undone_the_same(save, monkeypatch, caplog, place, error):
    def broken(*_args, **_kwargs):
        raise error

    for module in ("foms.api.erp_map", "foms.areas.site_map.routes.address"):
        monkeypatch.setattr(f"{module}.{place}", broken)
    statuses, left = save("admin", (NEW_PLACE, {}))
    assert statuses[0] >= 400 and left["order"][0] == "부산 옛길 1" and not left["jobs"] and not left["events"]
    notes = [(note.getMessage().split("=")[0], bool(note.exc_info)) for note in caplog.records if "update_address" in note.getMessage()]
    assert notes == [("update_address error for order_id", True)] * (2 if isinstance(error, RuntimeError) and statuses == [500] else 0)


# ── 좌표 찾기 맡기기 ─────────────────────────────────────────────────────
def _spots() -> dict[int, tuple]:
    db_session.expire_all()
    return {order.id: tuple(getattr(order, name) for name in SPOT) for order in db_session.query(Order).order_by(Order.id)}


def _put_back(spots: dict[int, tuple]) -> None:
    for order in db_session.query(Order):
        for name, value in zip(SPOT, spots[order.id], strict=True):
            setattr(order, name, value)
    db_session.commit()


#: 대기열이 주문을 받는지: 늘 받음 · 늘 안 받음 · 짝수만 받음.
QUEUES = {"받음": lambda number: True, "안 받음": lambda number: False, "섞음": lambda number: number % 2 == 0}


@pytest.fixture
def find(client, monkeypatch, users, steps_taken, caplog):
    """같은 주소를 옛 view 와 새 view 로 열고, 맡긴 차례와 좌표 칸까지 같은지 본다."""

    def _find(who, url, takes):
        endpoint, before, results = ENDPOINTS[url.partition("?")[0]], _spots(), []
        for view in VIEWS[endpoint]:
            asked: list[int] = []

            def take(number, *_args, _asked=asked, **_kwargs):
                _asked.append(number)
                return takes(number)

            for module in ("foms.api.erp_map", "foms.api.measurement.map", "foms.api.shipment.ship_map",
                           "foms.areas.site_map.service.geocode_queue"):
                monkeypatch.setattr(f"{module}.enqueue_geocode_order_address", take)
            monkeypatch.setitem(client.application.view_functions, endpoint, view)
            login_user(client, db_session.get(User, users[who]))
            steps_taken.clear()
            caplog.clear()
            made = answer(client.get(url))
            notes = [(note.levelname, re.sub("0x[0-9a-f]+", "자리", note.getMessage()), bool(note.exc_info)) for note in caplog.records
                     if note.levelname != "INFO" and note.getMessage() != "지도 자료를 만들지 못했다"]  # 새 코드만 남기는 기록
            taken = list(steps_taken)
            results.append((made, asked, _spots(), taken, notes))
            _put_back(before)
        assert results[1] == results[0], (who, url)
        return results[0][0][0], results[0][1], {number for number, spot in results[0][2].items() if spot != before[number]}

    return _find


@pytest.mark.parametrize("queue", QUEUES)
@pytest.mark.parametrize("broken", [False, True], ids=["찾음", "고장"])
def test_missing_spots_are_found_the_same(find, monkeypatch, queue, broken):
    if broken:
        monkeypatch.setattr(sample.FakeConverter, "convert_address_with_reason", lambda *_a: 1 / 0)
    asked_all, changed_all = set(), set()
    for who, url in _listed("site_map_write.txt"):
        if url.partition("?")[0] in ("/api/map_data", "/api/generate_map"):
            _status, asked, changed = find(who, url, QUEUES[queue])
            asked_all |= set(asked)
            changed_all |= changed
    assert len(asked_all) > 5 and changed_all


def test_waiting_rule_is_the_same(app):
    """좌표 상태와 맡긴 때를 섞는다. 실측 목록이 부르는 묶음 맡기기도 함께 본다."""
    assert geocode_queue.geocode_order_address(999999) is geocode_order_address(999999) is None
    assert geocode_queue.apply_mine_filter([1], mine=True, current_user=None) == old_measure._apply_mine_filter(
        [1], mine=True, current_user=None) == [1]
    now = datetime.datetime(2026, 12, 16, 5)
    ages = (None, *(now - datetime.timedelta(minutes=minutes) for minutes in (0, 1, 29, 31, 59, 61, 24 * 60 - 1, 24 * 60, 24 * 60 + 1, 9999)))
    orders = [SimpleNamespace(id=number, geocode_status=status, geocoded_at=when, lat=lat, lng=lat, address=where, structured_data={}, is_erp_order=False)
              for number, (status, when, lat, where) in enumerate(itertools.product(
                  (None, "", "pending", "failed", "address_error", "success", "FAILED"), ages, (None, 37.1), ("서울 1", "-", " ", None)))]
    for order in orders:
        assert geocode_queue._should_requeue_geocode(order, now=now) == old_measure._should_requeue_geocode(order, now=now)
    results = []
    for module, enqueue in ((geocode_queue, geocode_queue.enqueue_missing_measurement_geocodes),
                            (old_measure, old_measure._enqueue_missing_measurement_geocodes)):
        rows, asked = copy.deepcopy(orders), []
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(module, "enqueue_geocode_order_address", asked.append)
            enqueue(SimpleNamespace(commit=lambda _asked=asked: _asked.append("저장")), rows)
        results.append((asked, [(row.geocode_status, row.geocoded_at) for row in rows]))
    assert results[0] == results[1] and results[0][0][-1] == "저장"


@pytest.mark.parametrize(("broken", "status"), [(lambda *_a, **_k: None, 200), (lambda *_a, **_k: 1 / 0, 500)], ids=["못 만듦", "예외"])
def test_map_that_cannot_be_drawn_answers_the_same(find, monkeypatch, broken, status):
    for maker, name in itertools.product((map_page.FOMSMapGenerator, map_generator.FOMSMapGenerator), ("create_map", "create_empty_map")):
        monkeypatch.setattr(maker, name, broken)
    for url in ("/api/generate_map?dashboard=measurement&date=2026-12-16", "/api/generate_map?dashboard=measurement&date=2030-01-01",
                "/api/generate_map?dashboard=as", "/api/generate_map?dashboard=as&q=%EC%97%86%EB%8A%94%EB%A7%90",
                "/api/generate_map", "/api/generate_map?status=ZZZ"):
        assert find("admin", url, QUEUES["받음"])[0] == status
