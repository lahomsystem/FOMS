"""영업 '내 할 일' — 어떤 주문이 내 주문인지(설계서 ``docs/specs/2026-12-24-sales-my-tasks_SPEC.md`` 2절).

``my_orders`` 를 바로 부른다. 나와야 할 주문과 나오면 안 될 주문을 함께 넣고 본다. 이름은 모두 지어낸 것이다.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from db import db_session
from foms.areas.my_tasks.queries.mine import MineOrder, my_orders
from foms.areas.my_tasks.service.stages import before_done, before_drawing, being_drawn, is_built
from foms.services.sales_commission.settings import load_settings, save_freelancer
from models import OrderAssignment, OrderFreelancerLink, PartnerOrg, User
from tests.support.my_tasks_orders import arrived, make_seller, opened_as, put_order, recent

#: 자가실측 네 가지를 모두 마친 주문의 표 칸.
_SELF_DONE = {
    "is_self_measurement": True, "measurement_completed": True, "regional_sales_order_upload": True,
    "regional_blueprint_sent": True, "regional_order_upload": True,
}


@pytest.fixture
def seller(app) -> User:
    return make_seller()


def _numbers(user: object, only: int | None = None) -> list[int]:
    db_session.expire_all()
    return [one.id for one in my_orders(db_session, user, only=only)]


def _one(user: User, number: int) -> MineOrder:
    db_session.expire_all()
    (found,) = my_orders(db_session, user, only=number)
    return found


def _manager(name: str) -> dict:
    return {"parties": {"customer": {"name": "가상손님", "phone": "010-0000-0000"}, "manager": {"name": name}}}


# ── 누구의 주문인가 ──────────────────────────────────────────────────────────


def test_담당_이름이_나인_주문은_나오고_남의_주문은_안_나온다(seller):
    other = make_seller("other", "다른영업")
    mine = put_order(seller, "DRAWING", assigned=False)
    put_order(other, "DRAWING")
    assert _numbers(seller) == [mine]


def test_문서의_영업_담당_번호가_나면_담당_이름이_달라도_나온다(seller):
    other = make_seller("other", "다른영업")
    mine = put_order(None, "DRAWING", assignments={"sales_assignee_user_ids": [seller.id]})
    put_order(None, "DRAWING", assignments={"sales_assignee_user_ids": [other.id]})
    assert _numbers(seller) == [mine]


def _assign(number: int, user: User, source: str, *, active: bool = True, domain: str = "SALES") -> None:
    db_session.add(OrderAssignment(
        order_id=number, user_id=user.id, domain=domain, source=source, active=active, assigned_by_user_id=user.id,
    ))
    db_session.commit()


@pytest.mark.parametrize("source", ["TEAM_REPLACE", "SELF_CLAIM", "BACKFILL"])
def test_담당으로_지정된_주문은_담당_이름이_달라도_나온다(seller, source):
    mine, theirs = (put_order(None, "DRAWING") for _ in range(2))
    _assign(mine, seller, source)
    _assign(theirs, make_seller("other", "다른영업"), source)
    assert _numbers(seller) == [mine]


def test_등록하면서_적힌_담당과_풀린_담당과_도면_담당은_안_본다(seller):
    registered, released, drawing = (put_order(None, "DRAWING") for _ in range(3))
    _assign(registered, seller, "INITIAL_OWNER")
    _assign(released, seller, "TEAM_REPLACE", active=False)
    _assign(drawing, seller, "TEAM_REPLACE", domain="DRAWING")
    assert _numbers(seller) == []


def test_담당으로_지정돼도_협력사_주문과_초안과_지운_주문은_안_나온다(seller):
    org = PartnerOrg(name="가상협력사")
    db_session.add(org)
    db_session.commit()
    for columns in ({"partner_org_id": org.id}, {"status": "DRAFT"}, {"status": "DELETED"}):
        _assign(put_order(None, "DRAWING", columns=columns), seller, "TEAM_REPLACE")
    assert _numbers(seller) == []


def test_프리랜서는_담당으로_지정돼도_이어진_주문만_나온다(seller):
    save_freelancer(
        db_session, seller.id,
        {"match_name": "가상프리랜서", "start_month": "2020-01", "tax_type": "NONE", "active": True},
        base_version=load_settings(db_session)[0], actor_user_id=None,
    )
    linked, assigned = (put_order(None, "DRAWING") for _ in range(2))
    db_session.add(OrderFreelancerLink(order_id=linked, user_id=seller.id, relation="MANAGER_PRIMARY"))
    _assign(assigned, seller, "TEAM_REPLACE")
    assert _numbers(seller) == [linked]


# ── 넣지 않는 주문 ───────────────────────────────────────────────────────────


@pytest.fixture(params=["영업", "관리자"])
def viewer(request, seller) -> tuple[User, str]:
    """보는 사람과, 그 사람 주문이 되게 적는 담당 이름."""
    if request.param == "영업":
        return seller, seller.name
    boss = make_seller("boss", "시험관리자", role="ADMIN", team=None)
    return boss, "양산지사"


def test_협력사_주문은_안_나온다(viewer):
    user, manager = viewer
    org = PartnerOrg(name="가상협력사")
    db_session.add(org)
    db_session.commit()
    ours = put_order(None, "DRAWING", **_manager(manager))
    put_order(None, "DRAWING", columns={"partner_org_id": org.id}, **_manager(manager))
    assert _numbers(user) == [ours]


@pytest.mark.parametrize(
    "columns, doc",
    [({"status": "DRAFT"}, {}), ({}, {"meta": {"draft": True}})],
    ids=["상태가_초안", "문서에_초안_표시"],
)
def test_등록_전_초안은_안_나온다(viewer, columns, doc):
    user, manager = viewer
    ours = put_order(None, "DRAWING", **_manager(manager))
    put_order(None, "DRAWING", columns=columns, **_manager(manager), **doc)
    assert _numbers(user) == [ours]


@pytest.mark.parametrize(
    "columns",
    [{"status": "DELETED"}, {"deleted_at": "2026-12-20 10:00:00"}],
    ids=["상태가_삭제", "지운_시각이_있음"],
)
def test_지운_주문은_AS_가_열려_있어도_안_나온다(viewer, columns):
    user, manager = viewer
    ours = put_order(None, "DRAWING", **_manager(manager))
    put_order(None, "DRAWING", columns=columns, **_manager(manager))
    put_order(None, "CS", columns=columns, **_manager(manager), as_lifecycle=opened_as()["as_lifecycle"])
    assert _numbers(user) == [ours]


def test_완료한_지_60일이_지난_주문은_안_나온다(seller):
    done = put_order(seller, "COMPLETED", stage_at=recent())
    put_order(seller, "COMPLETED", stage_at=recent(90))
    assert _numbers(seller) == [done]


def test_완료한_지_오래돼도_AS_가_열려_있으면_나오고_AS_가_끝나면_안_나온다(seller):
    old = recent(90)
    opened = put_order(seller, "COMPLETED", stage_at=old, columns={"status": "AS_RECEIVED"}, **opened_as())
    put_order(seller, "COMPLETED", stage_at=old, columns={"status": "AS_COMPLETED"}, **opened_as(state="COMPLETED"))
    assert _numbers(seller) == [opened]
    assert _one(seller, opened).as_open is True


@pytest.mark.parametrize("username", ["", None], ids=["빈_글", "없음"])
def test_이름도_번호도_없는_사람은_한_건도_안_나온다(seller, username):
    put_order(seller, "DRAWING")
    put_order(None, "DRAWING", **_manager(""))
    nobody = SimpleNamespace(id=None, name="", username=username, role="STAFF", team="SALES", is_active=True)
    assert _numbers(nobody) == []


def test_번호를_주면_내_주문_그_하나만_나온다(seller):
    mine = put_order(seller, "DRAWING")
    put_order(seller, "DRAWING")
    assert _numbers(seller, only=mine) == [mine]


def test_번호를_줘도_남의_주문과_없는_번호는_안_나온다(seller):
    other = make_seller("other", "다른영업")
    put_order(seller, "DRAWING")
    theirs = put_order(other, "DRAWING")
    assert _numbers(seller, only=theirs) == []
    assert _numbers(seller, only=999999) == []


# ── 줄마다 세우는 표지 ───────────────────────────────────────────────────────


@pytest.mark.parametrize("stage", ["DRAWING", "CONFIRM", "PRODUCTION", "도면", "고객컨펌", "생산"])
def test_도면_고객컨펌_생산_단계에서_온_도면은_컨펌을_기다린다(seller, stage):
    number = put_order(seller, stage, **arrived("2026-12-21T10:00"))
    assert _one(seller, number).awaits_confirm is True


@pytest.mark.parametrize("stage", ["RECEIVED", "MEASURE", "실측", "CONSTRUCTION", "시공"])
def test_실측을_마쳤다고_누르기_전이나_시공_직전에_온_도면도_컨펌을_기다린다(seller, stage):
    number = put_order(seller, stage, **arrived("2026-12-21T10:00"))
    assert _one(seller, number).awaits_confirm is True


@pytest.mark.parametrize("stage", ["COMPLETED", "CS"])
def test_시공이_끝난_주문에_남은_옛_도면_상태는_컨펌_대기가_아니다(seller, stage):
    number = put_order(seller, stage, stage_at=recent(), **arrived("2026-12-21T10:00"))
    assert _one(seller, number).awaits_confirm is False


def test_고쳐_달라고_한_도면은_컨펌_대기가_아니다(seller):
    number = put_order(seller, "CONFIRM", **arrived("2026-12-21T10:00", status="RETURNED"))
    assert _one(seller, number).awaits_confirm is False


def test_옛_칸에만_왔다고_적힌_도면은_컨펌_대기가_아니고_도면팀에도_없다(seller):
    number = put_order(seller, "DRAWING", drawing={"status": "TRANSFERRED"})
    one = _one(seller, number)
    assert (one.old_drawing_status, one.awaits_confirm, being_drawn(one)) == ("TRANSFERRED", False, False)


@pytest.mark.parametrize(
    "stage, status, expected",
    [
        ("DRAWING", None, True), ("도면", None, True), ("CONFIRM", "RETURNED", True),
        ("PRODUCTION", "RETURNED", True), ("DRAWING", "TRANSFERRED", False), ("PRODUCTION", None, False),
        ("생산", "TRANSFERRED", False), ("CONSTRUCTION", "RETURNED", True), ("CONSTRUCTION", None, False),
        ("MEASURE", None, False), ("MEASURE", "RETURNED", True), ("COMPLETED", "RETURNED", False),
    ],
)
def test_도면이_도면팀에_있는지(seller, stage, status, expected):
    doc = {"drawing_status": status} if status else {}
    number = put_order(seller, stage, stage_at=recent(), **doc)
    assert being_drawn(_one(seller, number)) is expected


@pytest.mark.parametrize(
    "stages, expected",
    [
        ("RECEIVED 주문접수 MEASURE 실측", (True, False, False)),
        ("DRAWING 도면 CONFIRM 고객컨펌 PRODUCTION 생산 CONSTRUCTION 시공", (False, True, False)),
        ("CS COMPLETED 완료 AS AS처리 AS_RECEIVED AS_COMPLETED", (False, False, True)),
    ],
    ids=["실측_전", "시공_전", "시공_끝"],
)
def test_어디까지_왔는지는_셋_가운데_하나다(seller, stages, expected):
    for stage in stages.split():
        one = _one(seller, put_order(seller, stage, stage_at=recent()))
        assert (before_drawing(one), before_done(one), is_built(one)) == expected, stage


def test_자가실측_네_가지를_마치면_실측하러_갈_일이_없다(seller):
    number = put_order(seller, "DRAWING", columns=dict(_SELF_DONE))
    assert _one(seller, number).self_measured is True


@pytest.mark.parametrize("missing", sorted(_SELF_DONE))
def test_자가실측_표시나_네_가지_가운데_하나라도_빠지면_실측이_남아_있다(seller, missing):
    number = put_order(seller, "DRAWING", columns={**_SELF_DONE, missing: False})
    assert _one(seller, number).self_measured is False


@pytest.mark.parametrize(
    "stage, expected",
    [("RECEIVED", True), ("MEASURE", True), ("DRAWING", False), ("PRODUCTION", False), ("COMPLETED", False)],
)
def test_실측_전_단계의_주문만_실측일이_비었는지_확인한다(seller, stage, expected):
    number = put_order(seller, stage, stage_at=recent())
    assert _one(seller, number).maybe_unmeasured is expected


def test_AS_가_아닌_주문의_시공일은_시공_일정이다(seller):
    number = put_order(seller, "CONSTRUCTION", built="2026-12-29")
    assert _one(seller, number).install_line is True


def test_AS_주문의_시공일은_본_시공자가_적혀_있어야_시공_일정이다(seller):
    status = {"status": "AS_RECEIVED"}
    old = put_order(seller, "CS", columns=status, **opened_as())
    new = put_order(seller, "CS", columns=status, **{**opened_as(), "shipment": {"main_installers": ["가상기사"]}})
    assert (_one(seller, old).install_line, _one(seller, new).install_line) == (False, True)


@pytest.mark.parametrize(
    "stage, status, expected",
    [("CONSTRUCTION", "RECEIVED", True), ("시공", "MADE", True), ("PRODUCTION", "RECEIVED", False),
     ("CONSTRUCTION", None, False), ("CONSTRUCTION", "DONE", False)],
)
def test_재시공이_열려_있고_시공_단계일_때만_재방문일을_그린다(seller, stage, status, expected):
    number = put_order(seller, stage, columns={"remake_status": status})
    assert _one(seller, number).remake_line is expected
