"""직원 · 프리랜서 · 협력사가 저마다 할 수 있는 보류."""

from __future__ import annotations

from db import db_session
from foms.services.order_hold.reasons import PARTNER_REASONS
from foms.services.sales_commission.settings import (
    add_rate,
    load_settings,
    save_freelancer,
)
from models import OrderFreelancerLink, User
from tests.areas.order_hold.scene import SECRET, TEAM_CS, Scene, day, ok
from tests.support.session_login import login_user
from tests.support.users import create_user


def test_only_people_who_edit_orders(scene: Scene) -> None:
    scene.who = create_user("factory", "가짜공장", team="PRODUCTION", hash_password=False, returns="id")
    assert not scene.show()["can_hold"]
    assert scene.hold().status_code == 403 and scene.order.status == "PRODUCTION"


def _add_freelancer(name: str) -> int:
    """직원이 화면에서 하듯 프리랜서로 등록하고 수수료율까지 넣는다."""
    user_id = create_user("free", name, team="SALES", hash_password=False, returns="id")
    info = {"match_name": name, "start_month": "2020-01", "tax_type": "NONE", "active": True}
    version = save_freelancer(db_session, user_id, info, base_version=load_settings(db_session)[0], actor_user_id=None)[0]
    db_session.commit()
    rate = {"effective_month": "2020-01", "lahom_bp": 400, "haud_bp": 600, "personal_bp": 800}
    add_rate(db_session, user_id, rate, base_version=version, actor_user_id=None)
    db_session.commit()
    return user_id


def test_freelancer_holds_only_own_orders(scene: Scene) -> None:
    other = scene.id
    free_id = _add_freelancer("가짜프리")
    mine = scene.make(parties={"customer": {"name": "홍길동"}, "manager": {"name": "가짜프리"}})
    scene.order.manager_name = "가짜프리"
    if not db_session.query(OrderFreelancerLink).filter_by(order_id=mine, user_id=free_id).count():
        db_session.add(OrderFreelancerLink(order_id=mine, user_id=free_id, relation="MANAGER_PRIMARY"))
    db_session.commit()
    scene.who = free_id
    shown = scene.show()
    assert {"kind": "user", "id": free_id, "name": "가짜프리"} in shown["owners"]
    assert "SALES" not in [owner["id"] for owner in shown["owners"]]
    ok(scene.hold(owner={"kind": "user", "id": free_id}))
    ok(scene.wait())
    ok(scene.free())
    scene.id = other
    assert [answer.status_code for answer in (scene.call("get"), scene.hold())] == [404, 404]


def test_partner_owns_its_hold(scene: Scene) -> None:
    scene.make("PRODUCTION", org="가상가구")
    scene.who = scene.partner
    shown = scene.show()
    ours = {"kind": "partner", "id": scene.orgs["가상가구"], "name": "가상가구"}
    assert shown["owners"] == [ours, {"kind": "team", "id": "HQ", "name": "본사"}]
    assert [reason["text"] for reason in shown["reasons"]] == list(PARTNER_REASONS["생산 중"])
    assert shown["stage_name"] == "생산 중" and not shown["construction"]["can_clear"]
    ok(scene.hold(owner=ours, memo="협력사 메모"))
    assert ok(scene.wait())["hold"]["memo"] == "협력사 메모"
    assert ok(scene.free(wish_date=day(30)))["hold"] is None
    assert scene.order.erp_construction_date == day(10)
    event = scene.events("ORDER_HOLD_RELEASED")[0]
    assert (event["wish_date"], event["by_side"]) == (day(30), "partner")


def test_partner_cannot_touch_head_office_hold_or_read_its_memo(scene: Scene) -> None:
    scene.make("CONFIRM", org="가상가구")
    ok(scene.hold(memo=SECRET))
    scene.who = scene.partner
    answer = scene.call("get")
    assert SECRET not in answer.get_data(as_text=True)
    hold = answer.get_json()["data"]["hold"]
    assert hold["owner"]["name"] == "본사" and not {"by_side", "partner_memo"} & set(hold)
    for refused in (scene.wait(), scene.free()):
        assert refused.status_code == 403 and SECRET not in refused.get_data(as_text=True)
    stale = scene.hold(version=0)
    assert stale.status_code == 409 and SECRET not in stale.get_data(as_text=True)
    assert scene.saved["active"]


def test_partner_memo_does_not_replace_staff_memo(scene: Scene) -> None:
    scene.make(org="가상가구")
    ours = {"kind": "partner", "id": scene.orgs["가상가구"]}
    ok(scene.hold(owner=ours, memo=SECRET))
    scene.who = scene.partner
    assert ok(scene.wait(memo="협력사 메모"))["hold"]["memo"] == "협력사 메모"
    scene.who = scene.staff
    hold = scene.show()["hold"]
    assert (hold["memo"], hold["partner_memo"]) == (SECRET, "협력사 메모")


def test_head_office_becomes_the_team_of_that_stage(scene: Scene) -> None:
    for stage, team in (("PRODUCTION", "PRODUCTION"), ("CONFIRM", "CS")):
        scene.make(stage, org="가상가구")
        scene.who = scene.partner
        ok(scene.hold(owner={"kind": "team", "id": "HQ"}))
        assert scene.saved["owner"]["id"] == team and scene.saved["by_side"] == "partner"


def test_partner_limits(scene: Scene) -> None:
    scene.make(org="가상가구")
    scene.who = scene.partner
    ours = {"kind": "partner", "id": scene.orgs["가상가구"]}
    assert scene.hold(owner=ours, construction="clear").status_code == 400
    assert scene.hold(owner=TEAM_CS).status_code == 400
    ok(scene.hold(owner=ours))
    assert scene.free(construction_date=day(20)).status_code == 400
    scene.who = scene.other_partner
    assert {answer.status_code for answer in (scene.call("get"), scene.hold(), scene.wait(), scene.free())} == {404}
    scene.make("CS", org="가상가구")
    scene.who = scene.partner
    assert not scene.show()["can_hold"] and scene.hold(owner=ours).status_code == 403
    scene.make("COMPLETED", org="가상가구", status="AS_RECEIVED")
    assert ok(scene.hold(owner=ours))["stage_name"] == "AS 진행 중"


def test_staff_cannot_use_partner_address(scene: Scene) -> None:
    login_user(scene.client, db_session.get(User, scene.staff))
    assert scene.client.get(f"/api/partner/orders/{scene.id}/hold").status_code == 403
