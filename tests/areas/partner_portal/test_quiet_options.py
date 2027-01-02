"""협력사 품목 옵션을 도면팀이 보고 고치는 함수가 옛 코드와 새 코드에서 같게 도는지 본다."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from db import db_session
from foms.areas.partner_portal.service import item_options as new_options
from foms.services.partners import item_options as old_options
from models import Order, OrderItemOption, PartnerPriceList, User
from tests.security.partner_fixtures import _PAYLOAD, _create, world  # noqa: F401
from tests.security.test_partner_item_options import SHEET, _item, priced  # noqa: F401
from tests.support.naver_twin import DB, Twin

NONE = {"state": "none"}


def _order(app: Any, world: dict, names: tuple = ("슬라이딩", "붙박이장"), options: dict | None = None) -> int:
    items = [_item(name, **(options if options is not None else NONE)) for name in names]
    resp = _create(app, world["partner_a"], {**_PAYLOAD, "items": items})
    assert resp.status_code == 200, resp.get_json()
    db_session.expire_all()
    return resp.get_json()["data"]["order_id"]


def _uids(order_id: int) -> list[str]:
    return [it["uid"] for it in db_session.get(Order, order_id).structured_data["items"]]


def _review(module: Any) -> Any:
    def run(db: Any, order_id: int) -> Any:
        return module.option_review(db, db.get(Order, order_id))

    return run


@pytest.mark.parametrize("case", ["rows", "no_rows", "no_sheet", "one_item_without_row", "no_item_with_row"])
def test_option_review(app, priced, case):
    order_id = _order(app, priced)
    if case == "no_rows":
        db_session.query(OrderItemOption).delete()
    if case == "no_sheet":
        db_session.query(OrderItemOption).update({"price_list_id": None})
        db_session.query(PartnerPriceList).delete()
    if case in ("one_item_without_row", "no_item_with_row"):
        uids = _uids(order_id)
        gone = uids[:1] if case == "one_item_without_row" else uids
        db_session.query(OrderItemOption).filter(OrderItemOption.item_uid.in_(gone)).delete()
    db_session.commit()
    Twin(db_session, app).same((_review(old_options), _review(new_options)), DB, order_id)


def _prepare(module: Any, stored: dict) -> Any:
    def run(db: Any, order_id: int, raw: Any) -> Any:
        order = db.get(Order, order_id)
        apply = module.prepare_review_options(db, order, raw)
        if apply is None:
            return None
        doc = copy.deepcopy(order.structured_data)
        apply(doc, stored["user_id"])
        db.commit()
        return doc["items"]

    return run


REVIEWS = {
    "same": ({"state": "none"}, None),
    "changed_with_reason": ({"state": "later", "reason": "현장 확인"}, None),
    "changed_no_reason": ({"state": "later"}, "ItemOptionsError"),
    "unknown_item": ({"state": "none"}, "ItemOptionsError"),
    "later_after_approval": ({"state": "later", "reason": "x"}, "ItemOptionsError"),
    "after_approval": ({"state": "none"}, None),
    "no_sheet": ({"state": "none"}, "ItemOptionsError"),
    "empty": (None, None),
    "not_partner": ({"state": "none"}, None),
}


@pytest.mark.parametrize("case", sorted(REVIEWS))
def test_prepare_review(app, priced, case):
    entry, error = REVIEWS[case]
    order_id = _order(app, priced)
    order = db_session.get(Order, order_id)
    if "approval" in case:
        sd = copy.deepcopy(order.structured_data)
        sd["blueprint"] = {"customer_confirmed": True, "confirmed_by": "홍길동 (협력사)"}
        sd["quests"] = [{"stage": "고객컨펌", "status": "COMPLETED", "assignee_approval": {"approved": True}}]
        order.structured_data = sd
    if case == "not_partner":
        order.partner_org_id = None
    if case == "no_sheet":
        db_session.query(OrderItemOption).update({"price_list_id": None})
        db_session.query(PartnerPriceList).delete()
    db_session.commit()
    uid = "없는 품목" if case == "unknown_item" else _uids(order_id)[0]
    raw = {uid: entry} if entry is not None else {}
    twin = Twin(db_session, app)
    stored = {"user_id": db_session.get(User, priced["partner_a"]).id}
    twin.same((_prepare(old_options, stored), _prepare(new_options, stored)), DB, order_id, raw, error=error)


def _confirm(module: Any) -> Any:
    def run(db: Any, order_id: int, raw: Any) -> Any:
        order = db.get(Order, order_id)
        doc = copy.deepcopy(order.structured_data)
        mark = module.confirm_partner_options(db, order, raw, None, s_data=doc)
        db.commit()
        return [mark, doc["items"]]

    return run


@pytest.mark.parametrize("gone", ["PARTNER", "none_removed"])
def test_confirm_fills_later(app, priced, gone):
    order_id = _order(app, priced, ("슬라이딩",), {"state": "later"})
    db_session.query(OrderItemOption).filter(OrderItemOption.stage == gone).delete()
    db_session.commit()
    raw = {_uids(order_id)[0]: NONE}
    Twin(db_session, app).same((_confirm(old_options), _confirm(new_options)), DB, order_id, raw)
