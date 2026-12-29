"""협력사 주문의 AS 도면 (설계서 docs/specs/2026-12-29-partner-as-drawing_SPEC.md).

우리 주문처럼 부탁 → 그리기 → 보내기 → 확인이 되고, AS 접수가 없을 때 도면팀이 먼저 시작하는 길만 닫힌다.
협력사 계정은 AS 도면 주소를 쓰지 못한다.
"""

from __future__ import annotations

from types import SimpleNamespace

from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.orders import as_drawing as asd
from models import Order, PartnerOrg, User
from tests.domains.test_as_drawing_dashboard_request import _register, _request, _row
from tests.domains.test_as_drawing_files import PNG, _send, _upload, store  # noqa: F401 - 픽스처도 함께 가져온다
from tests.domains.test_as_drawing_round import (  # noqa: F401 - 픽스처도 함께 가져온다
    _as,
    _order,
    _reset_cache_runtime,
    _sd,
    _start,
    _user,
    storage,
)
from tests.domains.test_as_drawing_workbench import _detail, _row_html, _workbench


def _partner_order(**kwargs) -> int:
    oid = _order(**kwargs)
    db_session.get(Order, oid).partner_org_id = 999
    db_session.commit()
    return oid


def _partner_user(username) -> SimpleNamespace:
    """협력사 계정은 만들 때부터 소속이 있어야 하고, 그 협력사가 없으면 로그인이 바로 끊긴다."""
    org = PartnerOrg(name=f"{username}-org")
    db_session.add(org)
    db_session.commit()
    user = User(username=username, password=generate_password_hash("pw"), role="PARTNER",
                name=f"{username}-name", is_active=True, partner_org_id=org.id)
    db_session.add(user)
    db_session.commit()
    return SimpleNamespace(id=user.id, username=user.username, role=user.role, name=user.name)


def _ok(res):
    assert res.status_code == 200, res.get_json()


def _post(client, oid, path, **body):
    return client.post(f"/api/orders/{oid}/{path}", json=body)


def _status(oid) -> str:
    return asd.rounds(_sd(oid))[-1]["status"]


def _send_first_drawing(client, oid, admin, drafter):
    """CS 가 접수하고 부탁한 뒤 도면팀이 파일을 올려 보낸다. 끝나면 CS 로 돌아온다."""
    _as(client, admin)
    _register(client, oid)
    _ok(_request(client, oid, memo="문짝"))
    _as(client, drafter)
    _ok(_upload(client, oid, ("as1.png", PNG)))
    _ok(_send(client, oid))
    assert _status(oid) == asd.STATUS_TRANSFERRED
    _as(client, admin)


def test_partner_order_request_send_revise_confirm(client, store):
    admin = _user("pas_admin1", role="ADMIN", team="CS")
    drafter = _user("pas_draw1")
    oid = _partner_order(drawing_ids=[drafter.id], name="협력사흐름고객")

    _send_first_drawing(client, oid, admin, drafter)
    _ok(_post(client, oid, "drawing/as/request-revision", reason="치수 다시"))
    assert _status(oid) == asd.STATUS_RETURNED
    _as(client, drafter)
    _ok(_upload(client, oid, ("as2.png", PNG)))
    _ok(_send(client, oid))
    _as(client, admin)
    _ok(_post(client, oid, "drawing/as/confirm"))

    assert _status(oid) == asd.STATUS_CONFIRMED


def test_partner_order_confirm_and_request_again_after_as_reopened(client, store):
    """도면이 와 있는 채로 AS 가 끝나고 다시 접수된 주문."""
    admin = _user("pas_admin2", role="ADMIN", team="CS")
    drafter = _user("pas_draw2")
    oid = _partner_order(drawing_ids=[drafter.id], name="협력사재접수고객")
    _send_first_drawing(client, oid, admin, drafter)
    first_cycle = asd.rounds(_sd(oid))[0]["cycle_id"]
    _ok(_post(client, oid, "as/schedule", visit_date="2026-12-15"))
    _ok(_post(client, oid, "as/start", reason="방문", description="방문"))
    _ok(_post(client, oid, "as/complete", note="끝"))
    _register(client, oid, content="문 처짐 다시")

    _ok(_post(client, oid, "drawing/as/confirm"))
    _ok(_request(client, oid, memo="문짝 다시"))

    sd = _sd(oid)
    rnd = asd.current_round(sd)
    assert asd.round_no(sd, rnd) == 2
    assert rnd["cycle_id"] == asd.open_as_cycle_id(sd) != first_cycle


def test_partner_order_without_reception_cannot_be_started_by_drawing_team(client):
    drafter = _user("pas_draw3")
    oid = _partner_order(name="협력사접수없음고객")
    ours = _order(name="우리접수없음고객")   # 견줄 것: 접수하며 시작한다
    _as(client, drafter)
    before = _sd(oid)

    assert client.get(f"/api/orders/{oid}/drawing/as").get_json()["data"]["can_start"] is False
    res = _start(client, oid, memo="문짝", as_register={"content": "문 처짐"})

    assert res.status_code == 409 and res.get_json()["code"] == "AS_NOT_OPEN"
    after = _sd(oid)
    assert asd.rounds(after) == [] and asd.open_as_cycle_id(after) is None and after == before
    _ok(_start(client, ours, memo="문짝", as_register={"content": "문 처짐"}))
    assert asd.open_as_cycle_id(_sd(ours))


def test_partner_order_with_reception_can_be_started_by_drawing_team(client):
    admin = _user("pas_admin4", role="ADMIN", team="CS")
    drafter = _user("pas_draw4")
    oid = _partner_order(name="협력사접수있음고객")
    _as(client, admin)
    _register(client, oid)
    _as(client, drafter)

    assert client.get(f"/api/orders/{oid}/drawing/as").get_json()["data"]["can_start"] is True
    _ok(_start(client, oid, memo="문짝"))
    assert _status(oid) == asd.STATUS_IN_PROGRESS


def test_as_board_shows_request_button_for_partner_order(client):
    admin = _user("pas_admin5", role="ADMIN", team="CS")
    oid = _partner_order(name="협력사화면고객")
    _as(client, admin)
    _register(client, oid)

    html = client.get("/erp/as?tab=incomplete").get_data(as_text=True)

    assert "data-as-drawing-request" in _row(html, oid)


def test_workbench_partner_order_with_round(client):
    admin = _user("pas_admin6", role="ADMIN", team="CS")
    drafter = _user("pas_draw6")
    oid = _partner_order(drawing_ids=[drafter.id], name="협력사작업실고객")
    _as(client, admin)
    _register(client, oid)
    _ok(_request(client, oid, memo="문짝"))
    _as(client, drafter)

    assert "AS 도면 그리기 · 1차" in _row_html(_workbench(client), oid)
    body = _detail(client, oid)
    assert 'id="dw-as-card"' in body and "AS 도면 그리기</a>" in body


def test_workbench_partner_order_without_reception_has_no_start(client):
    drafter = _user("pas_draw7")
    oid = _partner_order(name="협력사검색고객", with_wizard=False)
    ours = _order(name="우리검색고객", with_wizard=False)
    _as(client, drafter)

    assert "data-dw-as-start-open" not in _detail(client, oid)
    assert "AS 접수부터 해 주세요" in _row_html(_workbench(client, "&q=협력사검색고객"), oid)
    assert "data-dw-as-start-open" in _detail(client, ours)
    assert "AS 도면 시작할 수 있어요" in _row_html(_workbench(client, "&q=우리검색고객"), ours)


def test_workbench_card_asks_for_reception_after_partner_as_is_closed(client, store):
    """지난 AS 도면만 남은 협력사 주문은 시작 단추가 없으니 접수부터 하라고 알린다."""
    admin = _user("pas_admin9", role="ADMIN", team="CS")
    drafter = _user("pas_draw9")
    oid = _partner_order(drawing_ids=[drafter.id], name="협력사지난도면고객")
    _send_first_drawing(client, oid, admin, drafter)
    _ok(_post(client, oid, "drawing/as/confirm"))
    _ok(_post(client, oid, "as/schedule", visit_date="2026-12-15"))
    _ok(_post(client, oid, "as/start", reason="방문", description="방문"))
    _ok(_post(client, oid, "as/complete", note="끝"))
    _as(client, drafter)

    body = _detail(client, oid)
    assert "AS 접수부터 해 주세요" in body and "[AS 도면 시작]으로" not in body
    assert "data-dw-as-start-open" not in body


def test_partner_account_cannot_use_as_drawing_addresses(client):
    admin = _user("pas_admin8", role="ADMIN", team="CS")
    partner = _partner_user("pas_partner8")
    oid = _partner_order(name="협력사계정고객")
    _as(client, admin)
    _register(client, oid)
    _ok(_request(client, oid))
    before = _sd(oid)
    _as(client, partner)

    base = f"/api/orders/{oid}/drawing/as"
    codes = {"get": client.get(base).status_code}
    for name in ("start", "request", "transfer", "confirm", "request-revision", "cancel"):
        codes[name] = client.post(f"{base}/{name}", json={"reason": "x"}).status_code

    assert set(codes.values()) == {403}, codes
    assert _sd(oid) == before
