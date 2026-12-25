"""새벽 견주기 시험의 자료. 빈 DB 에 표를 만들고 관리자 하나와, 로그에 나오면 안 되는 이름 · 전화 · 금액이 든 주문 하나를 넣는다.

    DATABASE_URL=<빈 DB> python tests/support/night_compare_seed.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

#: 로그 어디에도 나오면 안 되는 말.
SECRETS = ("김비밀", "박직원", "010-9876-5432", "9876", "7654321", "7,654,321", "비밀동", "틀린", "1111")


def seed() -> None:
    from db import Base, db_session, engine

    import models

    Base.metadata.create_all(bind=engine)
    from app import app
    from foms.platform import area_switch

    data = {"workflow": {"stage": "COMPLETED"}, "parties": {"customer": {"name": "김비밀", "phone": "010-9876-5432"}},
            "site": {"address_full": "비밀동 9876"}, "schedule": {"construction": {"date": "2026-12-10"}},
            "payments": {"total": 7654321}, "items": [{"product_name": "붙박이장", "price": 7654321}]}
    with app.app_context():
        db_session.add(models.User(username="night_admin", password="-", role="ADMIN", name="박직원", is_active=True))
        db_session.add(models.Order(
            received_date="2026-12-01", customer_name="김비밀", phone="010-9876-5432", address="비밀동 9876", product="붙박이장",
            status="COMPLETED", is_erp_order=True, erp_stage_code="COMPLETED", erp_construction_date="2026-12-10",
            payment_amount=7654321, structured_data=data))
        db_session.commit()
        area_switch.turn(db_session, "completion", "old")
        db_session.commit()


if __name__ == "__main__":
    seed()
