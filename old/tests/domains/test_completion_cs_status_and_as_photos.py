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


def test_as_photo_uploader_side_installer_vs_as_staff(client, app) -> None:
    """AS 사진 올린 사람이 시공팀이면 installer, 그 밖 · 모르면 as_staff (2026-12-16 — 카드에서 두 묶음으로 나눈다)."""
    with app.app_context():
        _login(client)
        installer = User(username="as_side_inst", password="x", role="USER", team="CONSTRUCTION", name="시공자")
        office = User(username="as_side_off", password="x", role="USER", team="CS", name="AS 담당")
        db_session.add_all([installer, office])
        db_session.flush()
        order = _order("AS_RECEIVED", "가상고객라")
        order.structured_data = {
            "parties": {"customer": {"name": "가상고객라"}},
            "shipment": {"as_log": [
                {"id": "log-inst", "type": "memo", "by_id": installer.id},
                {"id": "log-off", "type": "memo", "by_id": office.id},
            ]},
        }
        for name, log_id, uid in (
            ("by_user_inst.jpg", "log-off", installer.id),   # 올린 사람(첨부)이 먼저
            ("by_log_inst.jpg", "log-inst", None),           # 올린 사람 모름 → 기록 줄 쓴 사람
            ("by_log_off.jpg", "log-off", None),
            ("no_log.jpg", None, None),                      # 아무것도 모름 → AS 담당
        ):
            db_session.add(OrderAttachment(
                order_id=order.id, filename=name, file_type="image", file_size=1,
                storage_key=f"orders/{order.id}/{name}", category="as", as_log_id=log_id, user_id=uid,
            ))
        _photo(order.id, "construction", "c1.jpg")
        db_session.commit()

        rows = {r["id"]: r for r in client.get("/api/orders/completion").get_json()["orders"]}
        side = {p["filename"]: p["uploader_side"] for p in rows[order.id]["construction_photos"]}
        assert side == {
            "c1.jpg": None,
            "by_user_inst.jpg": "installer",
            "by_log_inst.jpg": "installer",
            "by_log_off.jpg": "as_staff",
            "no_log.jpg": "as_staff",
        }
