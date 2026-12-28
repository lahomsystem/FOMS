"""도면 마법사 시험 도우미 — 최소 ERP 주문 1건과 도면팀 관리자 로그인(여러 파일의 복사본을 모았다)."""

from __future__ import annotations

from datetime import date

from werkzeug.security import generate_password_hash

from db import db_session
from models import Order, User


def make_wizard_erp_order() -> Order:
    """마법사 렌더에 필요한 최소 ERP 주문 1건."""
    order = Order(
        received_date=date.today().strftime("%Y-%m-%d"),
        customer_name="서으뜸",
        phone="010-1111-2222",
        address="대구",
        product="붙박이장",
        status="DRAWING",
        manager_name="하우드 김성일",
        is_erp_order=True,
        structured_data={"parties": {"customer": {"name": "서으뜸"}}},
    )
    db_session.add(order)
    db_session.commit()
    return order


def login_drawing_admin(client, username: str, name: str | None = None) -> User:
    """도면팀 ADMIN 을 만들어 세션에 로그인시킨다(마법사 편집 권한). 이름을 안 주면 '<아이디>-name'."""
    user = User(
        username=username,
        password=generate_password_hash("x"),
        role="ADMIN",
        team="DRAWING",
        name=name or f"{username}-name",
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"] = user.id
        sess["username"] = user.username
        sess["role"] = user.role
    return user
