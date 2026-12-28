"""협력사 희망 판: 옛 코드와 같은 판을 만들고, 정하기 · 되돌리기도 같은 답 · 같은 기록을 남긴다."""

from __future__ import annotations

import datetime
from types import SimpleNamespace
from typing import Any

import pytest

from db import db_session
from foms.areas.ship_board.routes import partner_request
from foms.areas.ship_board.service import request_board, request_board_save
from foms.api.shipment import partner_request as old_routes
from foms.services.partners import request_board as old_board
from foms.services.orders.construction_schedule import ScheduleConflict, ScheduleInputError
from models import Order, OrderFieldChange, PartnerOrg
from tests.areas.ship_assign.both_ways import first_differences, run_once
from tests.areas.ship_assign.conftest import modes  # noqa: F401 — both 가 이름으로 받는다
from tests.areas.ship_assign.seeds import DAY, U1, U2, add_order, add_user, item
from tests.areas.ship_board.test_tablet_sheet import (
    CREW,
    DESK,
    OFFICE,
    both,  # noqa: F401 — 시험이 이름으로 받는다
)

TODAY = datetime.date(2026, 12, 16)
HOPE = "2026-12-20"
CONFIRM = "/api/erp/shipment/partner-requests/{}/confirm"
REVERT = "/api/erp/shipment/partner-requests/{}/revert"
SCHEDULE = "/api/orders/{}/construction-schedule"
SPY = (partner_request, "_gate")


def _org(name: str) -> int:
    org = PartnerOrg(name=name)
    db_session.add(org)
    db_session.flush()
    return org.id


def _asked(org_id: int | None, hope: Any = HOPE, *, day: str = "", stage: str = "DRAWING", items: list | None = None) -> int:
    """협력사가 ``hope`` 를 바란 주문. ``day`` 를 주면 우리 시공일도 있다."""
    construction = {"date": day, "time": "오후"} if day else {}
    request = {"date": hope, "time": "오전"} if isinstance(hope, str) else hope
    order_id = add_order(status=stage, days=(day,) if day else (), columns={"partner_org_id": org_id}, document={
        "parties": {"manager": {"name": "가짜영업"}}, "workflow": {"stage": stage}, "items": items or [item(U1)],
        "schedule": {"construction": construction}, "partner_intake": {"requested_construction": request}})
    order = db_session.get(Order, order_id)
    order.erp_stage_code, order.erp_construction_date = stage, day or None
    db_session.commit()
    return order_id


# ── 판 만들기 ──────────────────────────────────────────────────────────────


def _wish(order_id: int, date: str, partner: str) -> dict[str, Any]:
    return {"id": order_id, "customer_name": "가짜손님", "partner_name": partner, "date": date, "time": "", "text": date,
            "product": "", "address": ""}


def _panel(day: str, total: Any, used: Any, **flags: Any) -> dict[str, Any]:
    return {"date": day, "total_capacity": total, "used_capacity": used, **flags}


PANEL = [_panel("2026-12-16", 30, 0), _panel("2026-12-17", 30, 15), _panel("2026-12-18", 30, 15.1), _panel("2026-12-19", 0, 5),
         _panel("2026-12-20", 30, 45, is_weekend=True), _panel("2026-12-25", 30, -3, is_holiday=True), _panel("2026-12-30", None, None),
         _panel("2026-12-31", 30, 0), {}]


def _board_both(monkeypatch, partners: tuple[str, ...], hopes: tuple[str, ...], changes: list[dict], tag: str = "",
                panel: list[dict] | None = None, items: list[dict] | None = None) -> dict[str, Any]:
    """같은 요청으로 두 판을 만들어 견준다. 앞의 둘은 화면이 이미 읽은 주문이고 나머지는 따로 읽는다."""
    def build(module: Any) -> tuple[Any, str]:
        monkeypatch.setattr(module, "factory_tag", lambda sd: tag if len(sd["items"]) == 2 else "")
        monkeypatch.setattr(module, "recent_partner_schedule_changes", lambda db: [dict(c) for c in changes])

        def seed() -> list[int]:
            return [_asked(None, hope, items=items or ([item(U1), item(U2)] if n % 2 else None)) for n, hope in enumerate(hopes)]

        def act(ids: list[int]) -> Any:
            pending = [_wish(oid, hope, partners[n % len(partners)]) for n, (oid, hope) in enumerate(zip(ids, hopes, strict=True))]
            read = [(db_session.get(Order, oid), hope) for oid, hope in list(zip(ids, hopes, strict=True))[:2]]
            return module.build_request_board(db_session, pending, read, PANEL if panel is None else panel, TODAY)

        return run_once(monkeypatch, seed, act)

    old, old_log = build(old_board)
    new, new_log = build(request_board)
    assert new == old
    assert first_differences(old_log, new_log) == []
    return new


HOPES = ("2026-12-17", "2026-12-18", "2026-12-18", "2026-12-16", "2026-12-30", "2026-12-31", "")


def test_판은_내일부터_열나흘이고_밖은_따로_모은다(app, monkeypatch) -> None:
    board = _board_both(monkeypatch, ("가짜협력사",), HOPES, [])
    assert [d["date"] for d in board["days"]] == [d["date"] for d in PANEL[1:7]]
    assert [len(d["items"]) for d in board["days"]] == [1, 2, 0, 0, 0, 1]
    assert [chip["date"] for chip in board["later"]] == ["2026-12-16", "2026-12-31", ""]
    assert [d["is_tomorrow"] for d in board["days"]] == [True] + [False] * 5
    assert board["earliest"]["date"] == "2026-12-17"
    assert board["count"] == 7


def test_남은_자수와_찬_만큼(app, monkeypatch) -> None:
    days = _board_both(monkeypatch, ("가짜협력사",), HOPES, [])["days"]
    assert [d["remaining"] for d in days] == [15.0, 14.9, -5.0, -15.0, 33.0, 0.0]
    assert [d["tight"] for d in days] == [False, True, True, True, False, True]
    assert [d["fill"] for d in days] == [50, 50, 0, 100, 0, 0]
    assert [(d["is_off"], d["is_holiday"]) for d in days] == [(False, False)] * 3 + [(True, False), (True, True), (False, False)]


@pytest.mark.parametrize("partners, single, label", [
    (("가짜협력사",), "가짜협력사", ""), (("가짜협력사", "가짜둘째"), "", "가짜협력사"), (("",), "", ""),
    (("가짜협력사", ""), "가짜협력사", ""),
])
def test_협력사가_하나면_칩에서_이름을_뺀다(app, monkeypatch, partners, single, label) -> None:
    board = _board_both(monkeypatch, partners, HOPES, [])
    assert board["single_partner"] == single
    assert board["days"][0]["items"][0]["label_partner"] == label


@pytest.mark.parametrize("hopes, tag, has", [
    (HOPES, "2공장", True), (HOPES, "", False), (("2026-12-16", "2027-01-05"), "2공장", True), (("2026-12-17",), "2공장", False),
    (("2026-12-16", "2026-12-17"), "2공장", True),
])
def test_공장_꼬리표(app, monkeypatch, hopes, tag, has) -> None:
    assert _board_both(monkeypatch, ("가짜협력사",), hopes, [], tag)["has_factory_tag"] is has


def test_이미_읽은_주문은_그날_자수만_센다(app, monkeypatch) -> None:
    """화면이 읽은 앞의 두 주문은 바란 날의 품목만, 따로 읽은 셋째 주문은 품목을 모두 센다."""
    items = [{**item(U1, "1000"), "construction_date": "2026-12-17"}, {**item(U2, "2400"), "construction_date": "2026-12-18"}]
    board = _board_both(monkeypatch, ("가짜협력사",), ("2026-12-17", "2026-12-18", "2026-12-19"), [], items=items)
    assert [chip["units"] for day in board["days"] for chip in day["items"]] == [3.3, 8.0, 11.3]


@pytest.mark.parametrize("panel", [[], [{}], [_panel("2026-12-16", 30, 0)]])
def test_보일_날이_없으면_빈_판이다(app, monkeypatch, panel) -> None:
    board = _board_both(monkeypatch, ("가짜협력사",), ("2026-12-17",), [], panel=panel)
    assert (board["days"], board["earliest"], len(board["later"])) == ([], None, 0)


def test_요청이_없으면_빈_판이다(app, monkeypatch) -> None:
    board = _board_both(monkeypatch, ("가짜협력사",), (), [])
    assert (board["count"], board["later"], board["earliest"], board["single_partner"]) == (0, [], None, "")


def _change(**changed: Any) -> dict[str, Any]:
    return {"order_id": 1, "customer_name": "가짜손님", "before": "", "after": DAY, "hope": HOPE, "time": "오전",
            "at": datetime.datetime(2026, 12, 15, 20, 30), "actor_name": "가짜출고담당", "actor_team": "SHIPMENT", **changed}


@pytest.mark.parametrize("change, moved, at_text", [
    (_change(), True, "12-16 05:30"),
    (_change(after=HOPE), False, "12-16 05:30"),
    (_change(before="2026-12-19"), False, "12-16 05:30"),
    (_change(before=DAY, after=""), False, "12-16 05:30"),
    (_change(hope=""), False, "12-16 05:30"),
    (_change(at=None, actor_name="", actor_team=""), True, ""),
    (_change(actor_team="", hope="엉터리"), True, "12-16 05:30"),
    (_change(actor_name=""), True, "12-16 05:30"),
])
def test_기록_한_줄(app, monkeypatch, change, moved, at_text) -> None:
    line, = _board_both(monkeypatch, ("가짜협력사",), (), [change])["history"]
    assert (line["moved"], line["at_text"]) == (moved, at_text)


@pytest.mark.parametrize("count, more", [(6, 0), (7, 1), (9, 3)])
def test_기록은_여섯_줄까지_먼저_보인다(app, monkeypatch, count, more) -> None:
    board = _board_both(monkeypatch, ("가짜협력사",), (), [_change(order_id=n) for n in range(count)])
    assert [line["order_id"] for line in board["history"] + board["history_more"]] == list(range(count))
    assert (len(board["history"]), len(board["history_more"])) == (6, more)


def test_진짜_기록으로도_같다(app, monkeypatch) -> None:
    def build(module: Any) -> tuple[Any, str]:
        def seed() -> None:
            org_id = _org("가짜협력사")
            who = add_user("가짜출고담당", team="SHIPMENT")
            for n in range(8):
                db_session.add(OrderFieldChange(
                    change_set_id=f"가짜{n}", order_id=_asked(org_id, day=DAY), path="schedule.construction.date",
                    path_template="schedule.construction.date", op="set", before_value=None if n % 2 else HOPE,
                    after_value=DAY, actor_user_id=who if n % 3 else None, created_at=datetime.datetime(2026, 12, 16 - n, 3)))
            db_session.commit()

        return run_once(monkeypatch, seed, lambda _: module.build_request_board(db_session, [], [], PANEL, TODAY))

    (old, old_log), (new, new_log) = build(old_board), build(request_board)
    assert new == old
    assert first_differences(old_log, new_log) == []
    assert new["history"]


# ── 정하기 · 바꾸기 · 되돌리기 ─────────────────────────────────────────────────


@pytest.fixture()
def post(both):  # noqa: F811 — 위에서 불러온 준비를 받는다
    """한 번 보내 두 코드를 견주고 ``(상태, 답)`` 을 준다. 표에 남은 것 · SQL · commit · 알림 차례도 함께 견준다."""
    import json

    def send(url: str, seed, body: Any, *, who=OFFICE, calls: int = 1) -> tuple[int, dict]:
        (status, _headers, text), = both(
            seed, lambda client, oid: [client.post(url.format(oid), json=body, headers={"X-Requested-With": "XMLHttpRequest"})],
            SPY, who=who, calls=calls)
        return status, json.loads(text)

    return send


def _partner(**changed: Any):
    return lambda: _asked(_org("가짜협력사"), **changed)


def _deleted() -> int:
    order_id = _asked(_org("가짜협력사"), day=DAY)
    db_session.get(Order, order_id).deleted_at = datetime.datetime(2026, 12, 1)
    db_session.commit()
    return order_id


def _split() -> int:
    """이틀에 나눠 시공하는 우리 주문."""
    order_id = add_order(status="DRAWING", days=(DAY, HOPE), items=[{**item(U1), "construction_date": DAY},
                                                                   {**item(U2), "construction_date": HOPE}])
    order = db_session.get(Order, order_id)
    order.structured_data = {**order.structured_data, "schedule": {"construction": {"date": f"{DAY}, {HOPE}", "time": "오전"}}}
    db_session.commit()
    return order_id


@pytest.mark.parametrize("url", [CONFIRM, SCHEDULE, REVERT])
@pytest.mark.parametrize("who, allowed", [
    (OFFICE, True), (DESK, True), (("가짜영업", "STAFF", "SALES"), True), (("가짜관리", "ADMIN", "CS"), True),
    (CREW, False), (("가짜손님눈", "VIEWER", "CS"), False),
])
def test_정할_수_있는_사람만_쓴다(post, url, who, allowed) -> None:
    status, answer = post(url, _partner(day=DAY if url == REVERT else ""), {"date": HOPE, "time": "오전"}, who=who)
    assert (status, answer["success"]) == ((200, True) if allowed else (403, False))


@pytest.mark.parametrize("url", [CONFIRM, SCHEDULE, REVERT])
@pytest.mark.parametrize("seed", [lambda: 99999, _deleted])
def test_없거나_지운_주문(post, url, seed) -> None:
    status, answer = post(url, seed, {"date": HOPE, "time": "오전"})
    assert (status, answer["code"]) == (404, "NOT_FOUND")


@pytest.mark.parametrize("url, status", [(CONFIRM, 404), (REVERT, 404), (SCHEDULE, 200)])
def test_협력사_주소는_우리_주문을_안_받는다(post, url, status) -> None:
    assert post(url, lambda: _asked(None, day=DAY if url == REVERT else ""), {"date": HOPE, "time": "오전"})[0] == status


@pytest.mark.parametrize("url", [CONFIRM, SCHEDULE])
@pytest.mark.parametrize("body", [
    None, {}, {"date": ""}, {"date": "2026-12-01"}, {"date": "엉터리"}, {"date": HOPE, "time": "한밤"}, {"date": None, "time": "오전"},
])
def test_잘못_고른_날과_시간(post, url, body) -> None:
    status, answer = post(url, _partner(), body)
    assert (status, answer["code"]) == (400, "INVALID")


@pytest.mark.parametrize("url, changed, code", [
    (CONFIRM, {"day": DAY}, "ALREADY_SCHEDULED"), (CONFIRM, {"stage": "CONSTRUCTION"}, "ALREADY_SCHEDULED"),
    (REVERT, {}, "NOT_SCHEDULED"), (REVERT, {"day": DAY, "stage": "CONSTRUCTION"}, "NOT_SCHEDULED"),
])
def test_먼저_바뀐_주문(post, url, changed, code) -> None:
    status, answer = post(url, _partner(**changed), {"date": HOPE, "time": "오전"})
    assert (status, answer["code"]) == (409, code)


@pytest.mark.parametrize("hope, moved", [(HOPE, False), (DAY, True), ("", False), (["엉터리"], False), (None, False)])
def test_희망일과_다른_날로_정했는지_알린다(post, hope, moved) -> None:
    status, answer = post(CONFIRM, _partner(hope=hope), {"date": HOPE, "time": "오전"})
    assert (status, answer["data"]["moved"], answer["data"]["date"]) == (200, moved, HOPE)


def test_되돌리면_시공일이_빈다(post) -> None:
    status, answer = post(REVERT, _partner(day=DAY), {})
    assert (status, answer["data"]["date"], answer["data"]["before_date"]) == (200, "", DAY)


@pytest.mark.parametrize("body, time", [
    ({"date": HOPE}, "오후"), ({"date": HOPE, "time": ""}, ""), ({"date": HOPE, "time": "종일"}, "종일"),
])
def test_시간_칸을_안_보내면_있던_시간을_둔다(post, body, time) -> None:
    status, answer = post(SCHEDULE, _partner(day=DAY), body)
    assert (status, answer["data"]["time"], answer["data"]["before_date"]) == (200, time, DAY)


@pytest.mark.parametrize("switch, from_date, status, left", [
    ("1", HOPE, 200, [DAY, "2026-12-22"]), ("1", DAY, 200, [HOPE, "2026-12-22"]), ("1", "2026-12-29", 400, None),
    ("0", "2026-12-29", 200, None),
])
def test_나눠_시공하는_주문은_고른_날만_옮긴다(post, monkeypatch, switch, from_date, status, left) -> None:
    monkeypatch.setenv("FOMS_ITEM_CONSTRUCTION_DONE_ENABLED", switch)
    got, answer = post(SCHEDULE, _split, {"date": "2026-12-22", "from_date": from_date})
    assert got == status
    if left:
        assert (answer["data"]["all_construction_dates"], answer["data"]["split"]) == (left, True)


@pytest.mark.parametrize("url", [CONFIRM, SCHEDULE])
def test_목록을_보내면_저장_실패로_답한다(post, url) -> None:
    status, answer = post(url, _partner(), ["엉터리"])
    assert (status, answer["success"]) == (500, False)


@pytest.mark.parametrize("url", [CONFIRM, SCHEDULE, REVERT])
def test_기록을_못_남기면_시공일도_되감는다(post, monkeypatch, url) -> None:
    def broken(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("가짜 고장")

    for module in (old_routes, request_board_save):
        monkeypatch.setattr(module, "log_access", broken)
    status, answer = post(url, _partner(day=DAY if url == REVERT else ""), {"date": HOPE, "time": "오전"})
    assert (status, answer["success"]) == (500, False)
    order = db_session.query(Order).one()
    assert (order.structured_data["schedule"]["construction"].get("date") or "") == (DAY if url == REVERT else "")


@pytest.mark.parametrize("url", [CONFIRM, SCHEDULE, REVERT])
def test_누가_무엇을_바꿨는지_같은_값으로_남긴다(post, monkeypatch, url) -> None:
    """기록은 저장과 한 번에 커밋해야 하므로 ``auto_commit`` 까지 같은지 본다."""
    noted: list[tuple] = []
    for module in (old_routes, request_board_save):
        monkeypatch.setattr(module, "log_access", lambda *args, **kwargs: noted.append((args, kwargs)))
    assert post(url, _partner(day=DAY if url == REVERT else ""), {"date": HOPE, "time": "오전"})[0] == 200
    old, new = noted
    assert new == old
    assert new[1]["auto_commit"] is False


@pytest.mark.parametrize("error, revert, status, code", [
    (request_board_save.OrderNotFound(), False, 404, "NOT_FOUND"), (ScheduleInputError("가짜"), False, 400, "INVALID"),
    (ScheduleConflict("가짜"), False, 409, "ALREADY_SCHEDULED"), (ScheduleConflict("가짜"), True, 409, "NOT_SCHEDULED"),
    (RuntimeError("가짜"), False, 500, "SERVER_ERROR"),
])
def test_못_쓰면_바로_되감고_답한다(app, monkeypatch, error, revert, status, code) -> None:
    done: list[str] = []

    def broken(*_args: Any, **_kwargs: Any) -> None:
        raise error

    monkeypatch.setattr(partner_request, "_gate", lambda: (None, None))
    monkeypatch.setattr(partner_request, "get_db", lambda: SimpleNamespace(rollback=lambda: done.append("되감음")))
    monkeypatch.setattr(partner_request, "save_schedule", broken)
    with app.test_request_context(method="POST", json={}):
        answer, got = partner_request._save(1, "가짜", partner_only=False, revert=revert)
    assert (got, answer.get_json()["code"], done) == (status, code, ["되감음"])
