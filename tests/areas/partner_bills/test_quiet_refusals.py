"""거래명세서 구역에서 아직 지나가지 않던 거절과 실패를 옛 코드와 견준다."""
from __future__ import annotations

import pytest
from sqlalchemy.exc import OperationalError

import foms.api.partner_option_fill_staff as old_route
import foms.areas.partner_bills.routes.option_fill as new_route
import foms.areas.partner_bills.service.option_correct as new_correct
import foms.areas.partner_bills.service.option_fill as new_fill
import foms.areas.partner_bills.service.width_presets as new_presets
import foms.services.partners.option_correct as old_correct
import foms.services.partners.option_fill as old_fill
import foms.services.partners.width_presets as old_presets
from db import db_session
from models import Order, OrderItemOption, PartnerOrg, PartnerStatement
from tests.domains._crew_pay_money_support import answer, boom, new, step, stored, twice, user
from tests.domains._crew_pay_money_support import quiet  # noqa: F401 - 바깥을 막는 준비물
from tests.domains._crew_pay_plant_support import web

DB_DOWN = OperationalError("select", {}, Exception("끊김"))
PRESETS = [{"name": "기본", "minus": 60}]


def partner_order(**kw) -> int:
    org = PartnerOrg(name="꾸민 협력사")
    db_session.add(org)
    db_session.commit()
    body = {"items": [{"uid": "u1", "product_name": "가짜장"}]}
    row = Order(**{"received_date": "2027-01-02", "customer_name": "홍길동", "phone": "010-0000-0000",
                   "address": "가짜시", "product": "가짜장", "status": "COMPLETED", "is_erp_order": True,
                   "structured_data": body, "partner_org_id": org.id, **kw})
    db_session.add(row)
    db_session.commit()
    return int(row.id)


@pytest.mark.parametrize("base_version", ["abc", [1], "1.5"])
def test_preset_save_with_unreadable_version(app, quiet, monkeypatch, base_version):
    def story(service):
        presets = new_presets if service is new else old_presets
        first = step(presets.save_presets, db_session, 1, PRESETS, base_version=0)
        return [first, step(presets.save_presets, db_session, 1, PRESETS, base_version=base_version)]

    seen = twice(monkeypatch, story, area="partner_bills")
    assert seen["답"][1]["번호"] == 409


def test_correct_options_when_order_left_the_partner(app, quiet, monkeypatch):
    def story(service):
        correct = new_correct if service is new else old_correct
        order_id = partner_order()
        org_id = db_session.get(Order, order_id).partner_org_id
        head = PartnerStatement(partner_org_id=org_id, order_id=order_id)
        db_session.add(head)
        db_session.commit()
        db_session.get(Order, order_id).partner_org_id = None
        db_session.commit()
        return answer(correct.correct_options, db_session, head.id, {"u1": {}}, 1, None)

    seen = twice(monkeypatch, story, area="partner_bills")
    assert seen["답"]["번호"] == 404


@pytest.mark.parametrize("missing", [False, True])
def test_fill_options_without_price_list(app, quiet, monkeypatch, missing):
    def story(service):
        fill = new_fill if service is new else old_fill
        order_id = partner_order()
        return answer(fill.fill_options, db_session, order_id + (100 if missing else 0), {}, None)

    seen = twice(monkeypatch, story, area="partner_bills")
    assert ("단가표" in seen["답"]["글"]) is not missing


def test_fill_save_when_database_drops(app, quiet, monkeypatch):
    def story(service):
        route = new_route if service is new else old_route
        boss = user("회계", "ADMIN", None)
        order_id = partner_order()
        ask = web(app, boss)
        with monkeypatch.context() as patch:
            patch.setattr(route, "fill_options", boom(DB_DOWN))
            said = ask(f"/orders/{order_id}/options", {"items": {}}, base="/api/partner-statements")
        return [said, stored((OrderItemOption,))]

    seen = twice(monkeypatch, story, area="partner_bills")
    assert seen["답"][0][0] == 500
