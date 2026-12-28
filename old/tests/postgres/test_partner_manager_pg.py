"""PARTNER-04 (PG 레인): 협력사 주문 담당 바꾸기 — 실제 교체 계약.

SQLite 레인은 ``order_assignments`` 부분 유니크(active 행만)를 전체 유니크로 굳혀, 이력용 비활성 행이
남는 교체 자체가 IntegrityError 로 죽는다. 그래서 교체 성공 경로는 실 PostgreSQL 로만 고정한다
(거부 경로는 :mod:`tests.security.test_partner_manager`).

1. 같은 회사 직원으로 바꾸면 그 직원이 active SALES owner 가 되고, 앞 담당은 비활성 이력으로 남는다.
2. 담당 칸(이름 · 연락처) · ``orders.manager_name`` · 담당이던 사람의 quest ``owner_person`` 이 함께 바뀐다.
3. 바꾼 뒤 앞 담당이 연락처를 바꿔도 이 주문은 안 바뀐다(새 담당 몫).
"""

from __future__ import annotations


from sqlalchemy.orm import Session

from models import OrderAssignment, PartnerOrg, SecurityLog, User
from tests.postgres._helpers import time_suffix as _suffix
from tests.support.partner_portal_paths import (
    change_partner_order_manager,
    create_partner_order,
    set_partner_user_phone,
)


def _partner(session: Session, org: PartnerOrg, name: str, phone: str) -> User:
    user = User(username=f"pm-{_suffix()}", password="pw-not-committed", name=name, role="PARTNER",
                team=None, is_active=True, partner_org_id=org.id, contact_phone=phone)
    session.add(user)
    session.flush()
    return user


def test_partner_manager_change_replaces_sales_owner(pg_session: Session) -> None:
    org = PartnerOrg(name=f"가나가구-{_suffix()}")
    pg_session.add(org)
    pg_session.flush()
    first = _partner(pg_session, org, "가나 직원", "010-1111-2222")
    second = _partner(pg_session, org, "가나 둘째", "010-3333-4444")
    order = create_partner_order(pg_session, first, org, {
        "customer_name": "홍길동", "customer_phone": "010-0000-0000", "address": "서울 1",
        # 실측을 마친 주문 — 도면 단계로 들어온다(실측 전이면 실측 예정, 2026-11-01).
        "measured_done": True, "measured_on": "2026-10-01",
        "items": [{"product_name": "붙박이장", "spec_rows": [{"spec_width": "2400"}]}],
    })
    pg_session.flush()

    change_partner_order_manager(pg_session, first, order.id, second.id)
    pg_session.flush()
    pg_session.expire_all()

    rows = (pg_session.query(OrderAssignment)
            .filter(OrderAssignment.order_id == order.id, OrderAssignment.domain == "SALES")
            .order_by(OrderAssignment.id).all())
    assert [(r.user_id, r.active) for r in rows] == [(first.id, False), (second.id, True)]
    sd = order.structured_data
    assert sd["parties"]["manager"]["name"] == f"가나 둘째 ({org.name})"
    assert sd["parties"]["manager"]["phone"] == "010-3333-4444"
    assert order.manager_name == f"가나 둘째 ({org.name})"
    quest = next(q for q in sd["quests"] if q.get("stage") == "DRAWING")  # 저장하면 바로 도면 단계(2026-10-28)
    assert quest["owner_person"] == str(second.id)
    log = pg_session.query(SecurityLog).filter_by(target_id=order.id, action="PARTNER_ORDER_MANAGER_CHANGED").one()
    assert log.user_id == first.id and log.target_type == "order"

    assert set_partner_user_phone(pg_session, first, "010-5555-6666", actor_user_id=first.id) == 0
    assert set_partner_user_phone(pg_session, second, "010-7777-8888", actor_user_id=second.id) == 1
    pg_session.flush()
    pg_session.expire_all()
    assert order.structured_data["parties"]["manager"]["phone"] == "010-7777-8888"
