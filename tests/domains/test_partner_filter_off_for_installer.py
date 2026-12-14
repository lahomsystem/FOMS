"""시공팀은 협력사 거르기를 쓰지 않는다(2026-12-14 운영 긴급).

시공팀 폰에 협력사 거르기 쿠키가 남으면 출고 '내 주문' 이 "앞으로 2주 동안 내 주문 출고가 없어요" 로
비었다. 관리자가 그 계정으로 바꿔 들어가면 관리자 폰에는 쿠키가 없어 멀쩡해 보였다.
"""

from pathlib import Path

from werkzeug.security import generate_password_hash

from db import db_session
from models import Order, User

ROOT = Path(__file__).resolve().parents[2]


def _user(username: str, team: str) -> None:
    db_session.add(User(username=username, password=generate_password_hash("pw"), role="STAFF",
                        team=team, name="가상기사"))
    db_session.commit()


def _order() -> int:
    order = Order(
        received_date="2026-12-01", customer_name="가상고객", phone="02-0000-0000", address="서울",
        product="붙박이", status="COMPLETED", is_erp_order=True,
        structured_data={
            "parties": {"customer": {"name": "가상고객"}},
            "shipment": {"construction_workers": [{"name": "가상기사"}]},
        },
    )
    db_session.add(order)
    db_session.commit()
    return order.id


def _ids(client) -> set[int]:
    return {row["id"] for row in client.get("/api/orders/completion").get_json()["orders"]}


def test_leftover_partner_cookie_ignored_for_installer(client, app) -> None:
    with app.app_context():
        _user("pf_installer", "CONSTRUCTION")
        oid = _order()
        client.post("/login", data={"username": "pf_installer", "password": "pw"}, follow_redirects=True)
        client.set_cookie("foms_partner_org", "all")
        assert oid in _ids(client)


def test_partner_cookie_still_filters_other_teams(client, app) -> None:
    with app.app_context():
        _user("pf_cs", "CS")
        oid = _order()
        client.post("/login", data={"username": "pf_cs", "password": "pw"}, follow_redirects=True)
        client.set_cookie("foms_partner_org", "all")
        assert oid not in _ids(client)


def test_partner_button_hidden_for_installer_in_headers() -> None:
    for rel in ("templates/partials/shared/erp_mobile_shell_header.html",
                "templates/partials/shared/layout_nav.html"):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert "not partner_filter_off_for(current_user)" in text, rel
