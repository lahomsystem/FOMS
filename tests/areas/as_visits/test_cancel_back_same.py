"""AS 접수를 취소하면 앞 건과 접수 전 값 가운데 어느 것으로 돌아가는지 옛 함수와 견준다."""

from __future__ import annotations

from functools import partial
from typing import Any

import pytest

from db import db_session
from foms.areas.as_visits.service.cycle_rules import CLASSIFICATION_FIELDS, SALES_DELIVERY_KEYS
from foms.areas.as_visits.service.schedule_link import LINK_PATH
from models import Order
from tests.areas.as_visits.register_pair import add_order, add_people, compare
from tests.areas.as_visits.service_pair import FINISH, START, act, opened
from tests.areas.as_visits.test_cancel_same import CANCEL, OLD_LINE, edit, forget_before

LINK, _METHOD, PARCEL = SALES_DELIVERY_KEYS
SECOND = opened(as_content="<p>둘째</p>", received_date="2026-04-08", shipping_scheduled_date="2026-04-20")


@pytest.fixture
def both(app, monkeypatch, caplog):
    """두 코드를 견주는 함수. 1번 사람이 누른다."""
    return partial(compare, app, monkeypatch, caplog, add_people()["office"])


def mark_first(_order: Order, sd: dict[str, Any]) -> None:
    """끝난 첫 건에 분류와 비용을 적고, 접수 글을 고친다."""
    first = sd["as_lifecycle"]["cycles"][0]
    first.update(classification=dict.fromkeys(CLASSIFICATION_FIELDS, True), billing_snapshot={"amount": 3000})
    log = [*(sd["shipment"].get("as_log") or [])]
    sd["shipment"]["as_log"] = [*log, {**OLD_LINE, "id": "z", "type": "reception", "text": "고친 글",
                                       "cycle_id": first["cycle_id"]}]


@pytest.mark.parametrize("forget", [False, True])
def test_back_to_the_case_before(both, forget):
    add_order()

    def link(_order: Order, sd: dict[str, Any]) -> None:
        place = sd
        for key in LINK_PATH[:-1]:
            place = place.setdefault(key, {})
        place[LINK_PATH[-1]] = {"order_id": 7}

    left = both(opened(received_date="2026-04-01"), START, FINISH, edit(mark_first), SECOND, edit(link),
                *([edit(forget_before)] if forget else []), CANCEL)
    assert left.answers[-1][0] == 200
    shipment = left.document["shipment"]
    assert shipment["as_content"] == "고친 글" and all(shipment[field] is True for field in CLASSIFICATION_FIELDS)
    if forget:
        assert shipment["as_billing"] == {"amount": 3000}


@pytest.mark.parametrize("key", ["as_received_date", "as_completed_date"])
def test_dates_kept_before_register_win_over_the_case_before(both, key):
    add_order()

    def other_day(_order: Order, sd: dict[str, Any]) -> None:
        sd["as_lifecycle"]["cycles"][-1]["pre_register"][key] = "2026-02-02"

    left = both(opened(), START, FINISH, SECOND, edit(other_day), CANCEL)
    assert left.rows["orders"][0][key] == "2026-02-02"


def test_older_line_does_not_stop_when_a_case_is_left(both):
    add_order()

    def write(_order: Order, sd: dict[str, Any]) -> None:
        sd["shipment"]["as_log"] = [OLD_LINE, *(sd["shipment"].get("as_log") or [])]

    left = both(opened(), START, FINISH, SECOND, edit(write), edit(forget_before), CANCEL)
    assert left.answers[-1][0] == 200


def test_own_older_line_does_not_stop(both):
    add_order()

    def write(_order: Order, sd: dict[str, Any]) -> None:
        now = sd["as_lifecycle"]["current_cycle_id"]
        sd["shipment"]["as_log"] = [{**OLD_LINE, "cycle_id": now}]

    assert both(opened(), edit(write), edit(forget_before), CANCEL).answers[-1][0] == 200


def test_shipping_day_goes_back(both):
    add_order().shipping_scheduled_date = "2026-03-20"
    db_session.commit()
    left = both(SECOND, CANCEL)
    assert left.answers[-1][0] == 200 and left.rows["orders"][0]["shipping_scheduled_date"] == "2026-03-20"


@pytest.mark.parametrize("day", ["2026-03-01", "2026-04-08T03:00:00", "2026-04-09", None])
def test_delivery_when_before_is_unknown(both, day):
    add_order()

    def deliver(_order: Order, sd: dict[str, Any]) -> None:
        sd["shipment"].update({LINK: {"user_id": 3, "assigned_at": day}, PARCEL: {"sent_at": day}})

    left = both(opened(), edit(deliver), edit(forget_before), CANCEL)
    kept = day == "2026-03-01"
    assert (LINK in left.document["shipment"], PARCEL in left.document["shipment"]) == (kept, kept)


@pytest.mark.parametrize("wrote", [True, False])
def test_main_workers_written_alone(both, wrote):
    add_order(shipment={"construction_workers": ["김철수"], "main_installers": ["김철수"]})

    def only_main(_order: Order, sd: dict[str, Any]) -> None:
        prior = sd["as_lifecycle"]["cycles"][0]["pre_register"]
        prior.pop("construction_workers", None)
        prior["wrote_main_installers"] = wrote

    both(opened(), edit(only_main), act("cancel_as_cycle", reason="잘못"))
