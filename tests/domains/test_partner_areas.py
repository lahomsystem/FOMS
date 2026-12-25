"""협력사 구역 셋이 옛 주소를 하나도 빠뜨리거나 겹치지 않고 새 함수에 잇는지 본다."""

from __future__ import annotations

import inspect
from collections import Counter

import pytest

from foms.areas.partner_admin.routes import NEW_VIEWS as ADMIN
from foms.areas.partner_bills.routes import NEW_VIEWS as BILLS
from foms.areas.partner_portal.routes import NEW_VIEWS as PORTAL
from foms.platform.new_areas import failures

#: 옛 주소가 사는 묶음. 출고 구역의 주소 셋(``erp_shipment.*``)은 여기에 없다.
OLD_GROUPS = (
    "partner_portal",
    "partner_api",
    "partner_as",
    "partner_channel_push",
    "partner_notice",
    "partner_order_delete",
    "partner_statements_portal",
    "partner_statements_api",
    "erp_partner_statements_page",
    "partner_statements_staff_api",
    "partner_option_fill_api",
    "partner_options_staff_api",
    "partner_payments_staff_api",
    "partner_price_list_api",
)


def test_every_old_address_has_one_new_view(app):
    old = {name for name in app.view_functions if name.split(".")[0] in OLD_GROUPS or name.startswith("admin.partner")}
    new = Counter([*ADMIN, *BILLS, *PORTAL])
    assert set(new) == old
    assert max(new.values()) == 1


@pytest.mark.parametrize(("views", "count"), [(ADMIN, 17), (BILLS, 29), (PORTAL, 33)])
def test_address_counts(views, count):
    assert len(views) == count


def test_all_three_are_installed(app):
    assert not {name: why for name, why in failures(app).items() if name.startswith("partner_")}


def test_new_view_takes_the_same_arguments(app):
    """같은 주소에 달리므로 받는 값의 이름이 같아야 한다."""
    for name, view in {**ADMIN, **BILLS, **PORTAL}.items():
        old = app.view_functions[name]
        assert list(inspect.signature(view).parameters) == list(inspect.signature(inspect.unwrap(old)).parameters), name
