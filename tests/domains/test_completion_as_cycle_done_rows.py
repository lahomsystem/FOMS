"""사무실이 완료일만 적어 끝낸 AS 도 그날 완료 탭 줄로 남는다(사장님 2026-12-22 "완료탭 당일에 다 보여 줘야 돼").

설계서 docs/specs/2026-12-22-as-main-installer-visible_SPEC.md C7. 이 길로 끝낸 AS 는 as_log 에 기록이 없어
다음 AS 를 접수하면 그날 줄이 사라졌다.
"""
from __future__ import annotations

import copy
import datetime
from types import SimpleNamespace

import pytest

from db import db_session
from foms.services.cs import completion_as_visits as av
from models import Order
from tests.domains.test_as_assignees import _complete
from tests.domains.test_as_cancel import _login, _order, _register

TODAY = datetime.date(2026, 12, 16)
ADMIN = SimpleNamespace(as_installer=True, name="관리자", username="cd_admin")


def _cycle(cid, received, completed=None, names=("가짜이기복",), **extra):
    moves = [{"to": "RECEIVED"}] + ([{"to": "COMPLETED"}] if completed else [])
    cycle = {"cycle_id": cid, "received_date": received, "transitions": moves,
             "assignees": [{"names": list(names), "at": received}], **extra}
    if completed:
        cycle["completed_date"] = completed
    return cycle


def add_cycle_order(session, name, *, log=(), status="AS_RECEIVED", only_open=False, first=None):
    """첫 AS(이기복)는 12-10 완료, 둘째 AS(김대수)는 접수만 된 주문."""
    cycles = [] if only_open else [first or _cycle("a1", "2026-12-08", "2026-12-10")]
    if status != "AS_COMPLETED":
        cycles.append(_cycle("a2", "2026-12-12", names=("가짜김대수",)))
    order = Order(
        received_date="2026-12-01", customer_name=name, phone="010-0000-0000", address="Suwon", product="장",
        status=status, is_erp_order=True, as_axis_status="received",
        structured_data={"parties": {"customer": {"name": name}, "sales": {"name": "영업A"}},
                         "shipment": {"as_log": list(log), "construction_workers": ["가짜김대수"]},
                         "as_lifecycle": {"current_cycle_id": cycles[-1]["cycle_id"], "cycles": cycles}})
    session.add(order)
    session.flush()
    return order


def _rows(order, user=ADMIN):
    return [r for r in av.load_as_visits(db_session, user, today=TODAY, period="recent") if r["order_id"] == order.id]


def test_day_line_stays_after_next_as_and_names_that_installer(app) -> None:
    with app.app_context():
        rows = _rows(add_cycle_order(db_session, "차수완료"))
        assert [(r["visit_date"], r["verdict"], r["installer"]) for r in rows] == [("2026-12-10", "done", "가짜이기복")]


def test_current_completed_as_is_not_listed_twice(app) -> None:
    """지금 AS 완료 상태인 마지막 건은 주문 줄이 이미 보인다."""
    with app.app_context():
        assert _rows(add_cycle_order(db_session, "지금완료", status="AS_COMPLETED")) == []


@pytest.mark.parametrize("log, days", [
    ([{"id": "v", "ts": "2026-12-10T03:00:00", "type": "verdict", "verdict": "resolved", "round": 1, "cycle_id": "a1"}],
     ["2026-12-10"]),
    ([{"id": "v", "ts": "2026-12-09T03:00:00", "type": "verdict", "verdict": "resolved", "round": 1}], ["2026-12-09"]),
    ([{"id": "c", "ts": "2026-12-10T03:00:00", "type": "completion", "round": 1, "cycle_id": "a1", "by": "가짜이기복"}],
     ["2026-12-10"]),
    # 미결 판정만 있던 건은 미결 날과 끝낸 날이 따로 보인다
    ([{"id": "v", "ts": "2026-12-09T03:00:00", "type": "verdict", "verdict": "unresolved", "round": 1, "cycle_id": "a1"}],
     ["2026-12-10", "2026-12-09"]),
])
def test_one_visit_makes_one_line(app, log, days) -> None:
    with app.app_context():
        assert [r["visit_date"] for r in _rows(add_cycle_order(db_session, "겹침", log=log))] == days


def test_closed_without_visit_is_not_a_line(app) -> None:
    from foms.services.orders.as_no_visit_policy import NO_VISIT_KEY

    with app.app_context():
        first = _cycle("a1", "2026-12-08", "2026-12-10", **{NO_VISIT_KEY: {"reason": "전화로 해결"}})
        assert _rows(add_cycle_order(db_session, "방문없음", first=first)) == []


def test_two_installers_each_find_their_line_and_office_sees_all(app) -> None:
    def who(name, team):
        return SimpleNamespace(as_installer=False, name=name, username="u", role="STAFF", team=team, id=None)

    with app.app_context():
        order = add_cycle_order(db_session, "둘이감",
                                first=_cycle("a1", "2026-12-08", "2026-12-10", names=("가짜이기복", "가짜박기사")))
        assert _rows(order)[0]["installer"] == "가짜이기복 · 가짜박기사"
        for user, count in ((who("가짜박기사", "CONSTRUCTION"), 1), (who("가짜이기복", "CONSTRUCTION"), 1),
                            (who("다른기사", "CONSTRUCTION"), 0), (who("남", "SALES"), 0), (who("사무실", "CS"), 1)):
            assert len(_rows(order, user)) == count, user


def test_real_office_flow_keeps_line_and_worker_filter_finds_it(client) -> None:
    """접수 → 완료 → 다시 접수를 실제 길로 밟아도 줄이 남고, 기사 이름으로 거르면 나온다."""
    _login(client)
    oid = _order(stage="COMPLETED")
    _register(client, oid, "첫 접수", as_worker_names=["가짜이기복"])
    _complete(client, oid)
    _register(client, oid, "둘째 접수", as_worker_names=["가짜김대수"])

    def installers(query=""):
        body = client.get("/api/orders/completion?period=older" + query).get_json()
        return [v["installer"] for v in body["as_visits"] if v["order_id"] == oid]

    assert installers() == ["가짜이기복"]
    assert installers("&worker=가짜이기복") == ["가짜이기복"]
    assert installers("&worker=가짜김대수") == []


@pytest.mark.parametrize("log, first_text, want", [
    ([], "문짝 처짐", "문짝 처짐"),
    ([{"id": "r1", "ts": "2026-12-08T03:00:00", "type": "reception", "text": "문짝 처짐, 경첩 교체", "cycle_id": "a1"},
      {"id": "r2", "ts": "2026-12-12T03:00:00", "type": "reception", "text": "서랍 소음", "cycle_id": "a2"}],
     "문짝 처짐", "문짝 처짐, 경첩 교체"),
    ([], "", ""),
])
def test_past_as_line_keeps_its_own_content_after_next_receipt(app, log, first_text, want) -> None:
    """지난 AS 줄의 AS 내용은 그 건 글이다 — 다음 접수가 덮은 글("서랍 소음")을 빌리지 않는다."""
    with app.app_context():
        first = _cycle("a1", "2026-12-08", "2026-12-10", initial_content=first_text)
        done = {"id": "c2", "ts": "2026-12-13T03:00:00", "type": "completion", "round": 1, "cycle_id": "a2", "by": "가짜김대수"}
        order = add_cycle_order(db_session, "내용따로", log=[*log, done], first=first)
        sd = copy.deepcopy(order.structured_data)
        sd["shipment"]["as_content"] = "서랍 소음"
        order.structured_data = sd
        db_session.flush()
        assert {r["visit_date"]: r["as_content"] for r in _rows(order)} == {"2026-12-10": want, "2026-12-13": "서랍 소음"}
