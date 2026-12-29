"""다시 확인할 날 아침에 한 번만, 맞는 사람에게 가는지."""

from __future__ import annotations

import copy
import datetime
from typing import Any

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.core.clock import get_today_kst, now_kst
from foms.services.order_hold import morning
from foms.services.order_hold.morning import remind_holds_to_check
from models import Notification, User
from scripts.maintenance import run_notification_escalation as loop
from tests.areas.order_hold.notices import add_people, dead, forget, told
from tests.areas.order_hold.scene import SECRET, SHOE, Scene, day, ok
from tests.support.users import create_user

pytestmark = pytest.mark.usefixtures("people")


@pytest.fixture
def people(scene: Scene) -> None:
    add_people()


def _at(hour: int, days: int = 0) -> datetime.datetime:
    noon = now_kst().replace(hour=hour, minute=0, second=0, microsecond=0)
    return noon + datetime.timedelta(days=days)


def _run(hour: int = 9, days: int = 0) -> dict[str, Any]:
    found = remind_holds_to_check(db_session, now=_at(hour, days))
    db_session.commit()
    return found


def _edit(scene: Scene, **hold: Any) -> None:
    """보류 문서를 바로 고친다."""
    order = scene.order
    doc = copy.deepcopy(order.structured_data)
    doc["workflow"]["hold"].update(hold)
    order.structured_data = doc
    flag_modified(order, "structured_data")
    db_session.commit()


def _held(scene: Scene, stage: str = "DRAWING", owner: Any = None, **more: Any) -> None:
    """오늘 다시 확인할 보류. 창에서는 내일부터 고를 수 있어 날짜는 문서에 바로 적는다. 보류한 알림은 지운다."""
    org = "가상가구" if owner and owner["kind"] == "partner" else None
    scene.make(stage, org=org)
    ok(scene.hold(memo=SECRET, **({"owner": owner} if owner else {}), **more))
    _edit(scene, check_date=day(0))
    forget()


def test_goes_once_after_nine(scene: Scene) -> None:
    _held(scene)
    assert _run(8)["checked"] == 0 and told() == []
    assert _run(9)["reminded"] == 1
    assert [_run(hour)["reminded"] for hour in (9, 10, 23)] == [0, 0, 0]
    [check] = told()
    assert (check.kind, check.to) == ("ORDER_HOLD_CHECK", {"staff", "cs2"})
    assert check.text == f"보류한 홍길동 고객 주문(#{scene.id})을 오늘 다시 확인해 주세요. 까닭: 자재가 안 들어옴."


def test_not_before_and_not_after_the_day(scene: Scene) -> None:
    _held(scene)
    assert [_run(days=offset)["checked"] for offset in (-1, 1)] == [0, 0]


def test_goes_again_on_the_new_day(scene: Scene) -> None:
    _held(scene)
    _run()
    ok(scene.wait(check_date=day(3)))
    assert _run(10)["reminded"] == 0
    assert _run(days=3)["reminded"] == 1
    assert len(told()) == 2


def test_released_or_finished_order_is_quiet(scene: Scene) -> None:
    _held(scene)
    ok(scene.free())
    assert _run()["checked"] == 0


@pytest.mark.parametrize("stage, team, to", [
    ("CONSTRUCTION", "CONSTRUCTION", {"shipper"}), ("PRODUCTION", "PRODUCTION", {"maker", "lead"}), ("DRAWING", "DRAWING", {"drawer"})])
def test_team_in_charge(scene: Scene, stage: str, team: str, to: set[str]) -> None:
    _held(scene, stage, {"kind": "team", "id": team})
    _run()
    assert [row.to for row in told()] == [to]


@pytest.mark.parametrize("manager, to", [("가짜seller", {"seller"}), ("없는사람", {"seller", "seller2"})])
def test_sales_team_means_the_seller_of_that_order(scene: Scene, manager: str, to: set[str]) -> None:
    create_user("seller2", "다른영업", team="SALES", hash_password=False)
    _held(scene, "CONFIRM", {"kind": "team", "id": "SALES"})
    order = scene.order
    doc = copy.deepcopy(order.structured_data)
    doc["parties"]["manager"] = {"name": manager}
    order.structured_data, order.manager_name = doc, manager
    flag_modified(order, "structured_data")
    db_session.commit()
    _run()
    assert [row.to for row in told()] == [to]


def test_partner_people_without_our_memo(scene: Scene) -> None:
    _held(scene, "DRAWING", {"kind": "partner", "id": scene.orgs["가상가구"]}, items=[SHOE])
    assert _run()["reminded"] == 1 and _run(10)["reminded"] == 0
    [check] = told()
    assert (check.kind, check.to) == ("PARTNER_HOLD_CHECK", {"p1"})
    assert SECRET not in check.title + check.text
    assert "홍*동" in check.text and "홍길동" not in check.title + check.text


def test_team_of_the_stage_when_no_one_is_left(scene: Scene) -> None:
    _held(scene, "DRAWING", {"kind": "partner", "id": scene.orgs["가상가구"]})
    db_session.get(User, scene.partner).is_active = False
    db_session.commit()
    _run()
    assert [(row.kind, row.to) for row in told()] == [("ORDER_HOLD_CHECK", {"drawer"})]


@pytest.mark.parametrize("is_active, to", [(True, {"seller"}), (False, {"drawer"})])
def test_one_person_in_charge(scene: Scene, is_active: bool, to: set[str]) -> None:
    _held(scene, "DRAWING")
    seller = db_session.query(User).filter_by(username="seller").one()
    seller.is_active = is_active
    db_session.commit()
    _edit(scene, owner={"kind": "user", "id": seller.id, "name": seller.name})
    _run()
    assert [row.to for row in told()] == [to]


def test_hold_without_an_owner_goes_to_the_team(scene: Scene) -> None:
    _held(scene, "DRAWING")
    _edit(scene, owner=None)
    _run()
    assert [row.to for row in told()] == [{"drawer"}]


def test_one_bad_order_does_not_stop_the_rest(scene: Scene, monkeypatch: pytest.MonkeyPatch) -> None:
    _held(scene)
    bad = scene.id
    _held(scene)
    real = morning.check_words
    monkeypatch.setattr(morning, "check_words", lambda order, *rest: dead() if order.id == bad else real(order, *rest))
    assert (_run()["reminded"], [row.order_id for row in db_session.query(Notification)]) == (1, [scene.id])


def test_loop_calls_it_and_survives_failure(app: Any, scene: Scene, monkeypatch: pytest.MonkeyPatch) -> None:
    _held(scene)
    sent: list[int] = []
    monkeypatch.setattr(loop, "enqueue_push_for_notification", lambda number, db: sent.append(number) or {"enqueued": True})
    monkeypatch.setattr(morning, "now_kst", lambda: _at(9))
    with app.app_context():
        result = loop._sweep_once(dry_run=False)["order_hold_check"]
    assert result == {"checked": 1, "reminded": 1, "pushed": 1} and len(sent) == 1
    monkeypatch.setattr(loop.order_hold_morning, "remind_holds_to_check", dead)
    with app.app_context():
        assert loop._sweep_once(dry_run=False)["order_hold_check"] == {"error": "sweep_failed"}


def test_switched_off_reads_nothing(scene: Scene, monkeypatch: pytest.MonkeyPatch) -> None:
    _held(scene)
    monkeypatch.setenv("FOMS_ORDER_HOLD", "0")
    assert remind_holds_to_check(None, now=_at(9))["checked"] == 0
    assert get_today_kst().isoformat() == scene.saved["check_date"]
