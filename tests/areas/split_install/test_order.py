"""주문 화면의 분할시공: 그날 시공할 도면을 잇는 주소, 도면을 묻는 조건, 화면에 그릴 값.

가장 중요한 것은 이미 사람이 정한 도면과 제품의 연결을 지우거나 바꾸지 않는 것이다.
음성 대조: 시공일이 하루인 주문에는 아무것도 적지 않고 묻지도 않는다.
"""

from __future__ import annotations

import copy
import datetime
import json
import re
from typing import Any, Callable

import pytest
from flask import g, render_template, session

import foms.services.split_install.rounds as rounds_module
import foms.services.split_install.view as view_module
from db import db_session
from foms.services.sales_commission import settings as commission
from models import OrderEvent, SecurityLog, User
from tests.areas.split_install.scene import BAR, FIRST, FRIDGE, HANGER, POWDER, SECOND, drawing, order_of, split_order
from tests.support.drawing_fix_transfer_seed import login, make_user, team  # noqa: F401  team = 시험 준비물

THIRD = "2027-01-12"
GONE = "00000000-0000-4000-8000-000000000099"
TABS = [f"{folder}/erp_order_tab{kind}.html" for folder in ("orders/partials", "order_edit") for kind in ("", "_mobile")]


@pytest.fixture(autouse=True)
def before_all(monkeypatch: pytest.MonkeyPatch) -> None:
    """1차보다 앞선 날."""
    monkeypatch.setattr(view_module, "get_today_kst", lambda: datetime.date(2026, 12, 24))


@pytest.fixture
def sales(client: Any, team: Any) -> Any:  # noqa: F811
    login(client, team.sales)
    return client


def _edit(oid: int, change: Callable[[dict[str, Any]], None]) -> int:
    order = order_of(oid)
    doc = copy.deepcopy(order.structured_data)
    change(doc)
    order.structured_data = doc
    db_session.commit()
    return oid


def _unlinked(links: tuple[list[str] | None, ...] = (None, None, None), **more: Any) -> int:
    """도면마다 이어진 제품을 정한 주문. ``None`` 이면 어느 제품 도면인지 모른다."""
    def change(doc: dict[str, Any]) -> None:
        for row, refs in zip(doc["drawing_current_files"], links, strict=True):
            row.pop("item_uids", None)
            if refs is not None:
                row["item_uids"] = refs
    return _edit(split_order(linked=False, **more), change)


def _links(oid: int) -> list[Any]:
    db_session.expire_all()
    return [row.get("item_uids") for row in order_of(oid).structured_data["drawing_current_files"]]


def _pick(client: Any, oid: int, *numbers: int, day: str = SECOND, **headers: str) -> tuple[int, dict[str, Any]]:
    answer = client.post(f"/api/orders/{oid}/split/drawings", headers=headers,
                         json={"day": day, "keys": [drawing(oid, number) for number in numbers]})
    return answer.status_code, answer.get_json()


def _read(client: Any, oid: int) -> Any:
    answer = client.get(f"/api/orders/{oid}/split")
    assert answer.status_code == 200
    return answer.get_json()["data"]


def _notes(data: dict[str, Any]) -> dict[str, str]:
    return {product["ref"]: product["note"] for one in data["rounds"] for product in one["products"]}


# --- 도면을 잇는다 ---


def test_the_picked_drawing_goes_to_that_day_and_the_rest_to_the_other_days(sales) -> None:
    oid = _unlinked(hanger=True)
    status, body = _pick(sales, oid, 1)
    assert status == 200
    assert _links(oid) == [[FRIDGE], [BAR, POWDER], [BAR, POWDER]]
    data = body["data"]
    assert (data["unknown"], data["ask"], data["mutation_version"]) == ([], None, data["base_mutation_version"] + 1)
    assert data["mutation_version"] == order_of(oid).mutation_version
    assert _notes(data) == {FRIDGE: "2차 · 도면 1번", BAR: "1차", POWDER: "1차", HANGER: "1차 · 도면 없음"}


def test_several_drawings_can_be_picked(sales) -> None:
    oid = _unlinked()
    assert _pick(sales, oid, 1, 3)[0] == 200
    assert _links(oid) == [[FRIDGE], [BAR, POWDER], [FRIDGE]]


def test_what_people_already_chose_stays(sales) -> None:
    """고르지 않은 도면은 모르는 것만 잇는다. 이미 도면이 있는 제품의 둘째 장일 수 있어 그날 제품 모두에 잇는다."""
    oid = _unlinked((None, [BAR], None))
    assert _pick(sales, oid, 1)[0] == 200
    assert _links(oid) == [[FRIDGE], [BAR], [BAR, POWDER]]


def test_picking_a_drawing_of_another_item_adds_and_never_replaces(sales) -> None:
    oid = _unlinked(([POWDER, BAR], [BAR], None))
    assert _pick(sales, oid, 1)[0] == 200
    assert _links(oid) == [[POWDER, BAR, FRIDGE], [BAR], [BAR, POWDER]]


def test_every_way_of_picking_keeps_every_old_link(sales) -> None:
    before = ([BAR], None, [POWDER, BAR])
    for numbers in ((1,), (2,), (3,), (1, 2), (1, 2, 3)):
        for day in (FIRST, SECOND):
            oid = _unlinked(before)
            _pick(sales, oid, *numbers, day=day)
            for old, new in zip(before, _links(oid), strict=True):
                assert (new or [])[:len(old or [])] == (old or []), (numbers, day)


def test_an_item_that_left_the_order_stays_written_on_its_drawing(sales) -> None:
    oid = _unlinked(([GONE], [GONE, BAR], None))
    assert _pick(sales, oid, 1)[0] == 200
    assert _links(oid) == [[GONE, FRIDGE], [GONE, BAR], [BAR, POWDER]]


def test_a_drawing_that_knows_its_item_from_the_wizard_sheet_is_left_alone(sales) -> None:
    def change(doc: dict[str, Any]) -> None:
        doc["drawing_current_files"][1]["sheet_id"] = "s1"
        doc["drawing_wizard"]["sheets"][1]["product_index"] = 1
    oid = _edit(_unlinked(), change)
    assert _pick(sales, oid, 1)[0] == 200
    assert _links(oid) == [[FRIDGE], None, [BAR, POWDER]]


def test_the_rest_of_the_order_is_not_touched(sales) -> None:
    oid = _unlinked()
    before = copy.deepcopy(order_of(oid).structured_data)
    assert _pick(sales, oid, 1)[0] == 200
    db_session.expire_all()
    after = copy.deepcopy(order_of(oid).structured_data)
    for doc in (before, after):
        for row in doc["drawing_current_files"]:
            row.pop("item_uids", None)
    assert after == before


def test_drawings_nobody_needs_on_the_other_days_stay_unknown(sales) -> None:
    def change(doc: dict[str, Any]) -> None:
        for item in doc["items"][1:]:
            item["no_drawing"] = True
    oid = _edit(_unlinked(), change)
    assert _read(sales, oid)["ask"]["rest"] == ""
    assert _pick(sales, oid, 1)[0] == 200
    assert _links(oid) == [[FRIDGE], None, None]


def test_three_days_are_asked_from_the_last(sales) -> None:
    oid = _unlinked(days={FRIDGE: SECOND, POWDER: THIRD})
    ask = _read(sales, oid)["ask"]
    assert (ask["day"], ask["label"], ask["names"], ask["rest"]) == (THIRD, "1/12", "파우더장", "12/28 · 1/6")
    status, body = _pick(sales, oid, 3, day=THIRD)
    assert status == 200 and _links(oid) == [None, None, [POWDER]]
    ask = body["data"]["ask"]
    assert (ask["day"], ask["names"], ask["rest"]) == (SECOND, "냉장고장", "12/28")
    assert _pick(sales, oid, 1)[1]["data"]["ask"] is None
    assert _links(oid) == [[FRIDGE], [BAR], [POWDER]]


def test_a_drawing_of_an_item_that_left_the_order_is_asked_again(sales) -> None:
    oid = _unlinked(([GONE], [BAR], [POWDER]))
    data = _read(sales, oid)
    assert (data["ask"]["names"], data["unknown"]) == ("냉장고장", [drawing(oid, 1)])


def test_a_drawing_is_never_left_to_an_outside_team_alone(sales, monkeypatch: pytest.MonkeyPatch) -> None:
    """외주 제품에만 이으면 우리 기사님 화면에서 그 도면이 사라진다. 외주 제품의 도면은 묻지도 않는다."""
    monkeypatch.setattr(rounds_module, "outsource_of", lambda _order: frozenset({POWDER}))
    oid = _unlinked((None, [BAR], None))
    assert _pick(sales, oid, 1)[0] == 200
    assert _links(oid) == [[FRIDGE], [BAR], [BAR]]
    later = _unlinked((None, [BAR], [FRIDGE]), days={POWDER: SECOND})
    assert _read(sales, later)["ask"] is None


def test_each_changed_drawing_leaves_a_record(sales, team) -> None:  # noqa: F811
    oid = _unlinked((None, [BAR], None))
    assert _pick(sales, oid, 1)[0] == 200
    events = db_session.query(OrderEvent).filter_by(order_id=oid, event_type="DRAWING_ITEM_PICKED").order_by(OrderEvent.id).all()
    assert [(one.payload["key"], one.payload["items"], one.payload["before"]) for one in events] == [
        (drawing(oid, 1), ["냉장고장"], []), (drawing(oid, 3), ["홈바장", "파우더장"], [])]
    assert {one.created_by_user_id for one in events} == {team.sales.id}
    assert db_session.query(SecurityLog).filter_by(action="DRAWING_ITEM_PICKED", user_id=team.sales.id).count() == 2


# --- 거절한다 ---


def test_a_stale_screen_is_refused_and_nothing_changes(sales) -> None:
    oid = _unlinked()
    version = str(order_of(oid).mutation_version)
    assert _pick(sales, oid, 1, **{"If-Match": version})[0] == 200
    kept = _links(oid)
    status, body = _pick(sales, oid, 2, **{"If-Match": version})
    assert (status, body["success"], body["error"]) == (409, False, "그사이 주문이 바뀌었습니다. 다시 골라 주세요.")
    assert _links(oid) == kept


@pytest.mark.parametrize("sent, status", [
    (None, 400), ([], 400), ({"day": SECOND}, 400), ({"day": SECOND, "keys": []}, 400), ({"day": SECOND, "keys": [3]}, 400),
    ({"day": "", "keys": ["x"]}, 400), ({"day": SECOND, "keys": ["orders/1/other.png"]}, 409), ({"day": "2027-03-01", "keys": ["x"]}, 409),
])
def test_a_wrong_ask_changes_nothing(sales, sent, status) -> None:
    oid = _unlinked()
    version = order_of(oid).mutation_version
    answer = sales.post(f"/api/orders/{oid}/split/drawings", json=sent)
    assert answer.status_code == status and answer.get_json()["error"]
    assert (_links(oid), order_of(oid).mutation_version) == ([None, None, None], version)


def test_a_day_with_only_items_without_drawings_takes_none(sales) -> None:
    oid = _unlinked(hanger=True, days={HANGER: SECOND})
    assert _pick(sales, oid, 1)[0] == 409
    assert _links(oid) == [None, None, None]


@pytest.mark.parametrize("group, role, allowed", [
    ("CS", "STAFF", True), ("SALES", "STAFF", True), ("DRAWING", "STAFF", True), (None, "ADMIN", True),
    ("PRODUCTION", "STAFF", False), ("CONSTRUCTION", "STAFF", False),
])
def test_who_can_pick(client, group, role, allowed) -> None:
    oid = _unlinked()
    login(client, make_user("가짜직원", team=group, role=role))
    assert _read(client, oid)["can_pick"] is allowed
    assert _pick(client, oid, 1)[0] == (200 if allowed else 403)
    assert (_links(oid)[0] == [FRIDGE]) is allowed


def test_a_freelancer_cannot_pick(client, monkeypatch: pytest.MonkeyPatch) -> None:
    oid, user = _unlinked(), make_user("가짜프리", team="SALES")
    monkeypatch.setattr(commission, "active_freelancers", lambda db: {user.id: {}})
    login(client, user)
    assert _pick(client, oid, 1)[0] in (403, 404)
    assert client.get(f"/api/orders/{oid}/split").status_code in (403, 404)
    assert _links(oid) == [None, None, None]


def test_a_deleted_order_is_not_found(sales) -> None:
    oid = _unlinked()
    order_of(oid).deleted_at = datetime.datetime(2026, 12, 24)
    order_of(oid).status = "DELETED"
    db_session.commit()
    assert (sales.get(f"/api/orders/{oid}/split").status_code, _pick(sales, oid, 1)[0]) == (404, 404)


# --- 물을 때와 묻지 않을 때 ---


def test_the_screen_is_told_what_to_ask(sales) -> None:
    oid = _unlinked()
    data = _read(sales, oid)
    assert data["ask"] == {"day": SECOND, "label": "1/6", "names": "냉장고장", "rest": "12/28"}
    assert data["unknown"] == [drawing(oid, number) for number in (1, 2, 3)]
    assert [(one["no"], one["label"]) for one in data["files"]] == [(1, ""), (2, ""), (3, "")]
    assert [(row["title"], row["names"], row["word"]) for row in data["rows"]] == [
        ("1차 12/28", "홈바장 · 파우더장", "시공 전"), ("2차 1/6", "냉장고장", "시공 전")]


@pytest.mark.parametrize("links", [([FRIDGE], [BAR], [POWDER]), ([FRIDGE, BAR, POWDER], None, None)], ids=["다 정함", "도면 없는 제품이 없음"])
def test_an_order_with_nothing_left_to_decide_is_not_asked(sales, links) -> None:
    assert _read(sales, _unlinked(links))["ask"] is None


def test_an_order_without_drawings_or_already_over_is_not_asked(sales) -> None:
    no_files = _edit(split_order(), lambda doc: doc.update(drawing_current_files=[]))
    assert _read(sales, no_files)["ask"] is None
    assert _read(sales, _unlinked(stage="COMPLETED"))["ask"] is None


def test_an_order_built_in_one_day_says_nothing(sales) -> None:
    oid = _unlinked(days={})
    assert _read(sales, oid) is None
    assert _pick(sales, oid, 1)[0] == 409
    assert _links(oid) == [None, None, None]


def test_an_item_built_by_others_says_so(sales, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rounds_module, "outsource_of", lambda order: frozenset({HANGER}))
    assert _notes(_read(sales, split_order(hanger=True)))[HANGER] == "1차 · 외주 · 도면 없음"


# --- 주문 화면 ---


def _draw(app: Any, name: str, oid: int, user_id: int) -> str:
    from foms.areas.order_edit.service.view_context import build_order_edit_get_context

    with app.test_request_context(f"/edit/{oid}"):
        session["user_id"] = user_id
        user = g.current_user = db_session.get(User, user_id)
        values = {**build_order_edit_get_context(order_of(oid), user=user), "preserved_args": {}, "current_user": user}
        return render_template(name, **values)


def _slot(page: str) -> Any:
    found = re.search(r"<div data-split-order=\"\d+\" data-split='([^']*)'></div>", page)
    return json.loads(found.group(1)) if found else None


@pytest.mark.parametrize("name", TABS)
def test_every_order_screen_carries_the_split(app, team, name) -> None:  # noqa: F811
    seen = _slot(_draw(app, name, _unlinked(), team.sales.id))
    assert (seen["ask"]["names"], len(seen["files"]), seen["can_pick"]) == ("냉장고장", 3, True)


@pytest.mark.parametrize("name", TABS)
def test_an_order_built_in_one_day_has_no_place_for_it(app, team, name) -> None:  # noqa: F811
    page = _draw(app, name, _unlinked(days={}), team.sales.id)
    assert "erp-items" in page
    assert not [word for word in ("data-split", "spl-", "분할", "1차") if word in page]


def test_the_opened_page_has_the_slot_and_the_script(sales) -> None:
    page = sales.get(f"/edit/{_unlinked()}").get_data(as_text=True)
    assert _slot(page)["ask"]["day"] == SECOND
    assert page.count("dist/split-install-ask.js") == 1
