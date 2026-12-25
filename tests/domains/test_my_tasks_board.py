"""'내 할 일' 목록의 주소 — 누구에게 답하는지, 답의 꼴, 단추를 싣는 화면, 조회 수.

이름 · 전화 · 주소는 모두 지어낸 것이다.
"""

from __future__ import annotations

import datetime
from typing import Any, get_type_hints

import pytest
from sqlalchemy import event

from db import db_session
from foms.core.db import get_db
from foms.areas.my_tasks import schemas
from foms.areas.my_tasks.service.board import my_tasks
from foms.areas.my_tasks.service.gather import gather
from foms.services.orders.sales_delivery_link import write_link
from foms.services.sales_commission.settings import is_freelancer
from models import PartnerOrg, User
from tests.support.my_tasks_orders import (
    NOW,
    arrived,
    as_round,
    board,
    make_seller,
    opened_as,
    put_order,
    recent,
)
from tests.support.session_login import login_user
from tests.support.users import create_user

_URL = "/api/my-tasks"
_PRIVATE = "private, no-store"
#: 로그인해야 하는, 지금 쓰는 다른 JSON 주소.
_OTHER_JSON_URL = "/erp/api/notifications/badge"
#: 로그인한 화면이면 어디에나 실리는 공용 틀 안의 자리.
_BUTTON_MARK = 'id="mytask-root"'
_PAGE_URL = "/erp/dashboard"
_AS = {"status": "AS_RECEIVED"}
_MAX_QUERIES = 8


@pytest.fixture(autouse=True)
def _switch_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FOMS_MY_TASKS", "1")


@pytest.fixture(autouse=True)
def _same_now(monkeypatch: pytest.MonkeyPatch) -> None:
    """주소로 불러도 준비물과 같은 때(NOW)로 답하게 한다. 실제 오늘을 보면 준비물의 시공일이 지난 뒤부터 깨진다."""
    monkeypatch.setattr("foms.areas.my_tasks.routes.board.now_kst", lambda: NOW)


@pytest.fixture
def seller(app) -> User:
    return make_seller()


def _client(app: Any, user: User | None = None) -> Any:
    client = app.test_client()
    if user is not None:
        login_user(client, user)
    return client


def _person(role: str, team: str | None) -> User:
    return create_user("someone", "아무개", role=role, team=team)


def _ref_order(owner: User) -> int:
    """AS 물건을 함께 전해 줄 실측 주문. 다른 영업의 것이다."""
    return put_order(owner, "MEASURE", name="가상기준", measured="2026-12-29")


def _as_with_drawing(seller: User) -> int:
    """AS 도면이 왔고 AS 방문일이 잡힌 주문."""
    doc = opened_as(as_round("TRANSFERRED", ("TRANSFER", "2026-12-23T10:00", "")))
    doc["shipment"] = {"as_content": "문짝 수정"}
    doc["schedule"] = {"as_visit": {"date": "2026-12-30"}}
    return put_order(seller, "CS", name="가상에이에스", columns=_AS, **doc)


def _as_delivered_by_sales(seller: User, ref: int) -> int:
    """영업이 다른 실측 주문과 함께 AS 물건을 전하기로 한 주문."""
    doc = opened_as(content="손잡이 전달")
    doc["shipment"] = {"as_content": "손잡이 전달", "sales_delivery": True}
    write_link(
        doc, ref_order_id=ref, ref_date="2026-12-29", ref_manager="기준영업",
        actor_user_id=seller.id, actor_name=seller.name,
    )
    return put_order(seller, "CS", name="가상전달", columns=_AS, **doc)


def _drawn_and_unpaid(seller: User) -> int:
    """도면이 왔고, 곧 시공인데 잔금이 남은 주문."""
    return put_order(
        seller, "DRAWING", name="가상도면", built="2026-12-28",
        totals={"balance": "480000"}, **arrived("2026-12-21T10:00"),
    )


def _unmeasured(seller: User) -> int:
    return put_order(seller, "MEASURE", name="가상미정")


def _being_drawn(seller: User) -> int:
    return put_order(seller, "DRAWING", name="가상작업")


def _measured_later(seller: User) -> int:
    """실측일만 잡혀 있어 문서를 통째로 읽지 않아도 되는 주문."""
    return put_order(seller, "MEASURE", name="가상실측", measured="2027-01-20")


def _not_built_in_time(seller: User) -> int:
    """시공일이 지났는데 시공이 안 끝난 주문."""
    return put_order(seller, "CONSTRUCTION", name="가상지남", built="2026-12-22")


def _built_unpaid(seller: User) -> int:
    """시공은 끝났는데 잔금이 남은 주문."""
    return put_order(
        seller, "COMPLETED", name="가상미수", built="2026-12-19", stage_at=recent(),
        totals={"balance_amount": 350_000},
    )


def _everything(seller: User, ref: int) -> list[int]:
    """모든 목록에 한 줄씩 나오는 주문 묶음."""
    return [
        _as_with_drawing(seller),
        _as_delivered_by_sales(seller, ref),
        _drawn_and_unpaid(seller),
        _unmeasured(seller),
        _being_drawn(seller),
        _measured_later(seller),
        _not_built_in_time(seller),
        _built_unpaid(seller),
        put_order(seller, "CS", name="가상방문", columns=_AS, **opened_as()),
        put_order(seller, "MEASURE", measured="2026-10-02"),
    ]


# ── 누구에게 답하는지 ────────────────────────────────────────────────────


@pytest.mark.parametrize("value", [None, "", "0", "false"])
def test_스위치를_끄면_없는_주소처럼_답한다(app, monkeypatch, value):
    if value is None:
        monkeypatch.delenv("FOMS_MY_TASKS")
    else:
        monkeypatch.setenv("FOMS_MY_TASKS", value)

    response = _client(app, make_seller()).get(_URL)

    assert response.status_code == 404
    assert response.get_json()["success"] is False
    assert response.get_json()["data"] is None
    assert response.headers["Cache-Control"] == _PRIVATE


def test_로그인하지_않으면_다른_JSON_주소와_같은_답을_한다(app):
    other = _client(app).get(_OTHER_JSON_URL)
    response = _client(app).get(_URL)

    assert other.status_code in (302, 401)
    assert response.status_code == other.status_code
    assert response.headers.get("Location", "").split("?")[0] == other.headers.get(
        "Location", ""
    ).split("?")[0]
    assert b'"counts"' not in response.data


@pytest.mark.parametrize(
    "role, team",
    [
        ("STAFF", "DRAWING"),
        ("STAFF", "PRODUCTION"),
        ("STAFF", "CONSTRUCTION"),
        ("STAFF", "CS"),
        ("MANAGER", "DRAWING"),
        ("STAFF", None),
    ],
)
def test_영업이_아닌_직원에게는_거절한다(app, role, team):
    response = _client(app, _person(role, team)).get(_URL)

    assert response.status_code == 403
    assert response.get_json()["success"] is False
    assert response.get_json()["data"] is None
    assert response.headers["Cache-Control"] == _PRIVATE


def test_협력사_계정에게는_영업팀이라_적혀_있어도_거절한다(app):
    partner = PartnerOrg(name="가상협력사", is_active=True)
    db_session.add(partner)
    db_session.commit()
    user = create_user("partner1", "가상협력", role="PARTNER", team="SALES", partner_org_id=partner.id)

    response = _client(app, user).get(_URL)

    assert response.status_code == 403
    assert response.get_json()["success"] is False
    assert not response.get_json().get("data")


@pytest.mark.parametrize(
    "role, team",
    [("STAFF", "SALES"), ("MANAGER", "SALES"), ("STAFF", "MEASURE"), ("ADMIN", None), ("ADMIN", "DRAWING")],
)
def test_영업과_실측팀과_관리자에게는_답한다(app, role, team):
    response = _client(app, _person(role, team)).get(_URL)

    assert response.status_code == 200
    assert response.get_json()["success"] is True
    assert response.get_json()["error"] is None
    assert response.headers["Cache-Control"] == _PRIVATE


# ── 답의 꼴 ──────────────────────────────────────────────────────────────

_ROWS = {
    "as_drawings": schemas.AsDrawing,
    "confirms": schemas.Confirm,
    "payments": schemas.Payment,
    "waiting": schemas.Waiting,
    "builds": schemas.Build,
    "unbuilt": schemas.Build,
    "overdue": schemas.ScheduleRow,
    "unpaid_after": schemas.Payment,
    "schedule": schemas.ScheduleRow,
    "undated": schemas.UndatedRow,
    "unplanned": schemas.Unplanned,
}


def test_답의_칸이_약속한_모양과_같다(app):
    seller, other = make_seller(), make_seller("other", "기준영업")
    ref = _ref_order(other)
    mine = _everything(seller, ref)
    theirs = _everything(other, ref)

    data = _client(app, seller).get(_URL).get_json()["data"]

    assert set(data) == set(schemas.MyTasks.__annotations__)
    assert set(data["counts"]) == set(schemas.Counts.__annotations__)
    seen: set[int] = set()
    for key, shape in _ROWS.items():
        assert data[key], f"{key} 목록이 비어 모양을 견줄 수 없다"
        for row in data[key]:
            assert set(row) == set(get_type_hints(shape)), key
            seen.add(row["id"])
    for row in [*data["builds"], *data["unbuilt"]]:
        assert all(set(one) == set(schemas.Step.__annotations__) for one in row["steps"])
    for row in [*data["as_drawings"], *data["confirms"]]:
        assert row["files"]
        assert all(set(one) == set(schemas.DrawingFile.__annotations__) for one in row["files"])
    assert seen <= set(mine)
    assert not seen & set(theirs)


def test_단추에_적을_숫자는_할_일_목록의_줄_수다(app):
    seller, other = make_seller(), make_seller("other", "기준영업")
    _everything(seller, _ref_order(other))

    data = _client(app, seller).get(_URL).get_json()["data"]

    todo = sum(len(data[key]) for key in ("as_drawings", "confirms", "payments"))
    assert data["counts"]["todo"] == todo
    assert data["counts"]["late"] == sum(row["late"] for row in data["confirms"])


def test_일정_탭에_적을_숫자는_지금_단계가_늦은_주문의_수다(seller):
    """시공일이 여럿인 주문은 한 번만 센다. 시공일이 지났거나, 오늘까지 끝내면 되거나, 다 만든 주문은 세지 않는다."""
    _not_built_in_time(seller)
    put_order(seller, "PRODUCTION", built="2026-12-24, 2026-12-28")
    put_order(seller, "DRAWING", built="2026-12-29")
    put_order(seller, "DRAWING", built="2026-12-30")
    put_order(seller, "CONSTRUCTION", built="2026-12-24")
    _built_unpaid(seller)
    _as_with_drawing(seller)

    assert board(seller)["counts"]["risky"] == 2


def test_주문이_없으면_모든_목록이_비어_있다(app):
    data = _client(app, make_seller()).get(_URL).get_json()["data"]

    assert data["counts"] == {"todo": 0, "late": 0, "risky": 0}
    assert all(data[key] == [] for key in _ROWS)
    datetime.date.fromisoformat(data["today"])


# ── 단추를 싣는 화면 ─────────────────────────────────────────────────────


def _page(app: Any, user: User) -> str:
    response = _client(app, user).get(_PAGE_URL)
    assert response.status_code == 200
    return response.get_data(as_text=True)


def test_스위치를_켜면_영업_화면에_단추를_싣는다(app):
    assert _BUTTON_MARK in _page(app, make_seller())


def test_스위치를_끄면_화면에_단추를_싣지_않는다(app, monkeypatch):
    monkeypatch.setenv("FOMS_MY_TASKS", "0")

    assert _BUTTON_MARK not in _page(app, make_seller())


def test_영업이_아닌_사람의_화면에는_단추를_싣지_않는다(app):
    assert _BUTTON_MARK not in _page(app, _person("STAFF", "DRAWING"))


# ── 조회 수 ──────────────────────────────────────────────────────────────


def _counted(app: Any, user: User, call: Any) -> tuple[int, Any]:
    """요청 안에서 `call(세션)` 이 보낸 조회 수와 그 답.

    요청이 들어오면 문지기가 프리랜서 설정을 먼저 한 번 읽어 두므로 그것과, 사용자 줄을 읽는 것은 세지 않는다.
    """
    db_session.expire_all()
    _ = (user.id, user.name, user.username, user.role, user.team, user.is_active, user.partner_org_id)
    statements: list[str] = []

    def note(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    with app.test_request_context(_URL):
        db = get_db()
        is_freelancer(db, user)
        engine = db.get_bind()
        event.listen(engine, "before_cursor_execute", note)
        try:
            answer = call(db)
        finally:
            event.remove(engine, "before_cursor_execute", note)
    return len(statements), answer


def _gathered(app: Any, user: User) -> tuple[int, Any]:
    return _counted(app, user, lambda db: gather(db, user, NOW))


def _three(seller: User, ref: int) -> None:
    """AS 를 영업이 전달하는 주문 · 도면이 왔고 잔금이 남은 주문 · 실측일이 빈 주문."""
    _as_delivered_by_sales(seller, ref)
    _drawn_and_unpaid(seller)
    _unmeasured(seller)


@pytest.mark.parametrize("add", [_three, _everything], ids=["세_가지", "모든_목록"])
def test_주문이_열_배가_되어도_조회_수는_여덟_번_이하로_같다(app, add):
    seller, other = make_seller(), make_seller("other", "기준영업")
    ref = _ref_order(other)
    add(seller, ref)
    few, got = _gathered(app, seller)
    once = len(got.mine)

    for _ in range(9):
        add(seller, ref)
    many, got = _gathered(app, seller)

    assert len(got.mine) == once * 10
    assert got.orders and got.records and got.owners
    assert 1 < few <= _MAX_QUERIES
    assert many == few


def test_내_주문이_없으면_한_번만_조회한다(app):
    seller, other = make_seller(), make_seller("other", "기준영업")
    _everything(other, _ref_order(other))

    count, got = _gathered(app, seller)

    assert got.mine == []
    assert count == 1


def test_목록을_만들면서_다시_조회하지_않는다(app):
    seller, other = make_seller(), make_seller("other", "기준영업")
    ref = _ref_order(other)
    for _ in range(3):
        _everything(seller, ref)

    read, _ = _gathered(app, seller)
    built, answer = _counted(app, seller, lambda db: my_tasks(db, seller, NOW))

    assert answer["confirms"] and answer["as_drawings"] and answer["schedule"]
    assert built == read
