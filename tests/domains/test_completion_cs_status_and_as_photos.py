"""완료 탭 목록: CS팀 확인 중('CS') 집과 AS 사진도 보인다(2026-12-14).

기사님이 완료를 누르면 주문이 'CS' 로 넘어가는데 목록이 COMPLETED · AS_* 만 골라
막 끝낸 집 시공 사진이 어디에도 안 보였다. AS 카드도 AS 사진(category='as')을 안 실어
늘 "시공 사진이 없습니다" 로 나왔다.
"""

from werkzeug.security import generate_password_hash

from db import db_session
from models import Order, OrderAttachment, User


def _login(client) -> None:
    db_session.add(User(
        username="completion_cs_user",
        password=generate_password_hash("admin"),
        role="ADMIN",
        team="CS",
        name="완료 시험",
    ))
    db_session.commit()
    client.post("/login", data={"username": "completion_cs_user", "password": "admin"}, follow_redirects=True)


def _order(status: str, name: str) -> Order:
    order = Order(
        received_date="2026-12-01",
        customer_name=name,
        phone="010-0000-0000",
        address="Seoul",
        product="붙박이",
        status=status,
        is_erp_order=True,
        structured_data={"parties": {"customer": {"name": name}}},
    )
    db_session.add(order)
    db_session.flush()
    return order


def _photo(order_id: int, category: str, filename: str) -> None:
    db_session.add(OrderAttachment(
        order_id=order_id,
        filename=filename,
        file_type="image",
        file_size=1,
        storage_key=f"orders/{order_id}/{filename}",
        category=category,
    ))


def test_cs_status_order_listed_with_construction_photos(client, app) -> None:
    with app.app_context():
        _login(client)
        cs_order = _order("CS", "가상고객가")
        _photo(cs_order.id, "construction", "c1.jpg")
        hidden = _order("CONSTRUCTION", "가상고객나")
        db_session.commit()

        rows = {r["id"]: r for r in client.get("/api/orders/completion").get_json()["orders"]}
        assert cs_order.id in rows
        assert hidden.id not in rows
        assert [p["filename"] for p in rows[cs_order.id]["construction_photos"]] == ["c1.jpg"]


def test_as_photos_follow_construction_photos(client, app) -> None:
    with app.app_context():
        _login(client)
        as_order = _order("AS_RECEIVED", "가상고객다")
        _photo(as_order.id, "as", "a1.jpg")
        _photo(as_order.id, "construction", "c1.jpg")
        _photo(as_order.id, "drawing", "d1.jpg")
        db_session.commit()

        rows = {r["id"]: r for r in client.get("/api/orders/completion").get_json()["orders"]}
        photos = rows[as_order.id]["construction_photos"]
        assert [(p["filename"], p["category"]) for p in photos] == [("c1.jpg", "construction"), ("a1.jpg", "as")]
