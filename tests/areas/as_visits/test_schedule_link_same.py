"""AS 방문을 다른 주문의 시공 일정에 잇고 떼는 주소를 옛 코드와 새 코드로 견준다."""

from __future__ import annotations

import pytest

from foms.services.shipment.as_recommendation import ASRecommendationError
from tests.areas.as_visits.link_pair import (
    add_as,
    add_freelancer,
    add_ship,
    broken,
    edited,
    emptied,
    link,
    office,  # noqa: F401 — pytest 가 이름으로 찾는 준비
    pair,  # noqa: F401 — pytest 가 이름으로 찾는 준비
)
from tests.areas.as_visits.register_pair import add_order

DAY, NEXT, OTHER = "2026-05-05", "2026-05-12", "2026-06-01"
AUDIT = "_audit_as"
CLEARED_CACHE = "_invalidate_shipment_asrec_caches"
LOCKED = "_load_order_structured_data_for_update"
FAILS = [ValueError("맞지 않음"), RuntimeError("멈춤")]
OLD_LINK = {"ref_order_id": 2, "ref_date": DAY, "source": "nearby", "linked_at": "2026-04-02T00:00:00"}


def _visit(left):
    return left.document["schedule"]["as_visit"]


def _snapshots(left, order_id):
    row = next(row for row in left.rows["orders"] if row["id"] == order_id)
    return row["structured_data"]["shipment"].get("recommendations") or []


def _texts(left):
    return [line["text"] for line in left.document["shipment"].get("as_log", []) if line["type"] == "system"]


def _nearby(user_id, **changed):
    """출고 화면을 거치지 않고 이은 옛 연결이 있는 AS 주문."""
    return add_as(user_id, schedule={"as_visit": {"date": DAY, "schedule_link": {**OLD_LINK, **changed}}})


def _visit_moved(_order, document):
    document["schedule"]["as_visit"]["date"] = OTHER


def _construction_moved(order, document):
    order.erp_construction_date = NEXT
    document["schedule"]["construction"]["date"] = NEXT


def test_link(pair, office):  # noqa: F811 — pytest 준비를 받는다
    add_as(office)
    ref = add_ship(DAY, "김철수", "이영희")
    left = pair(office, link("link", ref))
    assert left.status == 200 and _visit(left)["date"] == DAY and len(_snapshots(left, ref)) == 1
    assert len(left.calls(AUDIT)) == 1 and not left.calls("detach_as_recommendation_and_commit")


def test_link_over_another_visit_date_needs_a_yes(pair, office):  # noqa: F811 — pytest 준비를 받는다
    add_as(office, schedule={"as_visit": {"date": OTHER}})
    ref = add_ship(DAY, "김철수")
    left = pair(office, link("link", ref), link("link", ref, force=True))
    refused, done = left.answers[1:]
    assert refused[0] == 409 and refused[1]["code"] == "AS_VISIT_CONFLICT"
    assert (refused[1]["existing_visit_date"], refused[1]["ref_date"]) == (OTHER, DAY)
    assert done[0] == 200 and len(left.calls(AUDIT)) == 1


def test_move_the_link_to_another_order(pair, office):  # noqa: F811 — pytest 준비를 받는다
    add_as(office)
    first, second = add_ship(DAY, "김철수"), add_ship(NEXT, "이영희")
    left = pair(office, link("link", first), link("link", second, force=True))
    assert left.status == 200 and _visit(left)["schedule_link"]["ref_order_id"] == second
    assert not _snapshots(left, first) and len(_snapshots(left, second)) == 1
    assert len(left.calls("detach_as_recommendation_and_commit")) == 1


def test_link_to_the_same_order_again(pair, office):  # noqa: F811 — pytest 준비를 받는다
    add_as(office)
    ref = add_ship(DAY, "김철수")
    left = pair(office, link("link", ref), link("link", str(ref)))
    assert left.status == 200 and not left.calls("detach_as_recommendation_and_commit")


def test_link_is_kept_when_the_old_order_cannot_be_cleaned(pair, office):  # noqa: F811 — pytest 준비를 받는다
    add_as(office)
    first, second = add_ship(DAY, "김철수"), add_ship(NEXT, "이영희")
    left = pair(office, link("link", first), broken("detach_as_recommendation_and_commit", RuntimeError("멈춤")),
                link("link", second, force=True))
    assert left.status == 200 and len(_snapshots(left, first)) == 1
    assert any("옛 출고 넣기 기록 지우기 실패" in line[2] for line in left.logs)


def test_link_over_a_link_made_without_the_shipment_page(pair, office):  # noqa: F811 — pytest 준비를 받는다
    _nearby(office)
    add_ship(DAY, "김철수")
    ref = add_ship(NEXT, "이영희")
    left = pair(office, link("link", ref, force=True))
    assert left.status == 200 and not left.calls("has_as_recommendation_snapshot")


@pytest.mark.parametrize("err", [*FAILS, ASRecommendationError("안 됨", 409, "AS_COMPLETED"),
                                 ASRecommendationError("까닭", 422, "처음 보는 까닭")])
def test_link_that_fails(pair, office, err):  # noqa: F811 — pytest 준비를 받는다
    add_as(office)
    ref = add_ship(DAY, "김철수")
    left = pair(office, broken("apply_as_recommendation_and_commit", err), link("link", ref))
    assert left.status in (409, 422, 500) and not left.calls(AUDIT) and not _snapshots(left, ref)


def test_link_without_an_open_case_or_to_an_as_order(pair, office):  # noqa: F811 — pytest 준비를 받는다
    closed, ref = add_order("CS").id, add_ship(DAY)
    assert pair(office, link("link", ref, order_id=closed)).body["code"] == "NO_AS_CYCLE"


@pytest.mark.parametrize("action", ["relink", "ack"])
def test_moved_construction_date(pair, office, action):  # noqa: F811 — pytest 준비를 받는다
    add_as(office)
    ref = add_ship(DAY, "김철수")
    left = pair(office, link("link", ref), edited(ref, _construction_moved), link(action))
    assert left.status == 200 and _visit(left)["date"] == DAY and "restored" not in left.body
    assert NEXT in str(_visit(left)["schedule_link"])
    assert len(left.calls(AUDIT)) == 2 and len(left.calls(CLEARED_CACHE)) == 1
    assert left.journal.index(left.calls(AUDIT)[-1]) < left.journal.index(left.calls(CLEARED_CACHE)[0])


@pytest.mark.parametrize("err", FAILS, ids=["409", "500"])
@pytest.mark.parametrize("action", ["relink", "ack", "unlink"])
def test_failed_save_is_rolled_back(pair, office, action, err):  # noqa: F811 — pytest 준비를 받는다
    _nearby(office)
    add_ship(NEXT)
    left = pair(office, broken(LOCKED, err), link(action))
    assert left.status == (409 if isinstance(err, ValueError) else 500)
    assert not left.calls(AUDIT) and not left.calls(CLEARED_CACHE)
    assert any("연결만 해제 실패" in line[2] for line in left.logs) == (action == "unlink")


@pytest.mark.parametrize(("action", "status"), [("relink", 409), ("ack", 409), ("unlink", 200)])
def test_link_is_gone_after_the_lock(pair, office, action, status):  # noqa: F811 — pytest 준비를 받는다
    _nearby(office)
    add_ship(NEXT)
    assert pair(office, emptied, link(action)).status == status


@pytest.mark.parametrize("action", ["relink", "ack", "unlink"])
def test_same_request_twice(app, pair, office, action):  # noqa: F811 — pytest 준비를 받는다
    app.config["PROPAGATE_EXCEPTIONS"] = False
    _nearby(office)
    add_ship(NEXT)
    left = pair(office, link(action, key="k"), link(action, key="k"))
    assert [status for status, _ in left.answers[1:]] == [200, 200 if action == "unlink" else 500]


def test_unlink_restores_the_visit(pair, office):  # noqa: F811 — pytest 준비를 받는다
    add_as(office)
    ref = add_ship(DAY, "김철수")
    left = pair(office, link("link", ref), link("unlink"), link("unlink"))
    first, again = left.answers[2][1], left.answers[3][1]
    assert first["restored"] is True and first["cleared"] is True and again["cleared"] is False
    assert not _visit(left).get("date") and not _snapshots(left, ref)
    assert len(left.calls(AUDIT)) == 2


def test_unlink_keeps_a_visit_changed_by_hand(pair, office):  # noqa: F811 — pytest 준비를 받는다
    add_as(office)
    ref = add_ship(DAY, "김철수")
    left = pair(office, link("link", ref), edited(1, _visit_moved), link("unlink"))
    assert left.body["restored"] is False and "연결만 풀었습니다" in left.body["message"]
    assert _visit(left)["date"] == OTHER and not _visit(left).get("schedule_link")


@pytest.mark.parametrize("changed", [{}, {"source": "shipment_asrec"}, {"ref_order_id": 99, "source": "shipment_asrec"}])
def test_unlink_only(pair, office, changed):  # noqa: F811 — pytest 준비를 받는다
    _nearby(office, **changed)
    add_ship(DAY)
    left = pair(office, link("unlink"))
    assert left.body["restored"] is False and left.body["cleared"] is True and _visit(left)["date"] == DAY
    assert _texts(left)[-1] == "기준 일정 매칭 해제"


@pytest.mark.parametrize("err", [*FAILS, ASRecommendationError("안 맞음", 409, "RECOMMENDATION_MISMATCH")])
def test_unlink_that_fails(pair, office, err):  # noqa: F811 — pytest 준비를 받는다
    add_as(office)
    ref = add_ship(DAY, "김철수")
    left = pair(office, link("link", ref), broken("cancel_or_detach_as_recommendation_and_commit", err), link("unlink"))
    assert left.status in (409, 500) and len(left.calls(AUDIT)) == 1 and _visit(left)["date"] == DAY


@pytest.mark.parametrize(("data", "status"), [
    ({}, 400), ({"action": "지움"}, 400), ({"action": "relink"}, 409), ({"action": "ack"}, 409),
    ({"action": "unlink"}, 200), ({"action": "link"}, 400), ({"action": "link", "ref": "둘"}, 400),
    ({"action": "link", "ref": 1}, 400), ({"action": "link", "ref": 99}, 404), ({"action": "link", "ref": 2}, 400),
    ({"action": "link", "ref": 3}, 404), ({"action": " link ", "ref": 4}, 409),
    ({"action": "link", "ref": 2, "order_id": 99}, 404)])
def test_requests_that_change_nothing(pair, office, data, status):  # noqa: F811 — pytest 준비를 받는다
    add_as(office)
    add_ship(None)
    add_ship(DAY, stage="DELETED")
    add_ship(DAY, stage="AS_RECEIVED")
    left = pair(office, link(**data))
    assert left.status == status and not left.calls(AUDIT)


@pytest.mark.parametrize("action", ["link", "relink", "ack"])
def test_unreadable_order_looks_missing(pair, office, action):  # noqa: F811 — pytest 준비를 받는다
    _nearby(office)
    add_ship(NEXT, "박시공")
    left = pair(add_freelancer(1), link(action, 2), link("link", 99))
    hidden, missing = left.answers[1:]
    assert hidden == missing and hidden[0] == 404
    assert NEXT not in str(hidden) and "박시공" not in str(hidden)
