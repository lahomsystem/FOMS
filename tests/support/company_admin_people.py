"""회사 관리 시험에서 쓰는, 지어낸 사용자와 걸린 자료."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.production import mark_crew
from foms.services.security.password_policy import POLICY_VERSION_LEGACY, POLICY_VERSION_STRONG
from models import (
    Order,
    OrderAssignment,
    OrderDraft,
    PartnerOrg,
    PasswordResetRequest,
    ProductionPartMark,
    User,
)

PASSWORD = "Abcdef12"
_HASH = generate_password_hash(PASSWORD)


def add_person(username: str, *, is_legacy: bool = False, **fields: Any) -> int:
    """사용자 한 명을 만들고 번호를 돌려준다. 적지 않은 칸은 영업팀 직원이다."""
    values: dict[str, Any] = {
        "name": f"{username} 가짜", "role": "STAFF", "team": "SALES", "is_active": True,
        "password": _HASH, "approval_status": "ACTIVE",
        "password_policy_version": POLICY_VERSION_LEGACY if is_legacy else POLICY_VERSION_STRONG,
    }
    user = User(username=username, **{**values, **fields})
    db_session.add(user)
    db_session.commit()
    return user.id


def add_admin(username: str = "boss", **fields: Any) -> int:
    return add_person(username, **{"role": "ADMIN", "team": "CS", **fields})


def add_waiting(username: str = "newbie", **fields: Any) -> int:
    """가입 승인을 기다리는 사람."""
    return add_person(username, **{"role": "VIEWER", "team": None, "approval_status": "PENDING", **fields})


def add_partner(username: str = "partner_kim") -> int:
    org = PartnerOrg(name="가짜협력사")
    db_session.add(org)
    db_session.commit()
    return add_person(username, role="PARTNER", team=None, partner_org_id=org.id)


def add_reset_request(user_id: int, username: str = "forgot") -> int:
    row = PasswordResetRequest(username_submitted=username, user_id=user_id, status="PENDING", request_ip="127.0.0.1")
    db_session.add(row)
    db_session.commit()
    return row.id


def _add_order() -> int:
    order = Order(received_date="2026-12-01", customer_name="가짜고객", phone="010-0000-0000", address="가짜주소", product="책상")
    db_session.add(order)
    db_session.commit()
    return order.id


def add_order_assignment(user_id: int) -> None:
    """주문 하나를 이 사람에게 맡긴다. 이 줄은 끊을 수도 지울 수도 없어서 사용자 줄을 지우지 못한다."""
    db_session.add(OrderAssignment(order_id=_add_order(), user_id=user_id, domain="SALES", source="SELF_CLAIM",
                                   assigned_by_user_id=user_id))
    db_session.commit()


def add_held_marks(user_id: int, helper_id: int | None = None, count: int = 2) -> None:
    """이 사람이 생산 도면 ``count`` 장을 맡아 작업하고 있다. ``helper_id`` 는 거기에 함께 들어온 사람이다. 남이 맡은 장도 하나 둔다."""
    order_id = _add_order()
    now, crew = datetime(2026, 12, 1, 9), []
    for one in filter(None, (user_id, helper_id)):
        crew = mark_crew.join(crew, one, db_session.get(User, one).name, now)
    for index in range(count):
        db_session.add(ProductionPartMark(order_id=order_id, drawing_key=f"key-{index}", part="edge",
                                          holders=crew, **mark_crew.summarize(crew)))
    db_session.add(ProductionPartMark(order_id=order_id, drawing_key="other", part="edge", state="NEED"))
    db_session.commit()


def add_draft(user_id: int, key: str, *, data: Any = None, history: Any = None, order_id: int | None = None) -> int:
    """새 주문 마법사의 초안 한 건. ``history`` 를 주지 않으면 실측방에 안내를 보낸 초안이다."""
    values = {"customer_name": "가짜고객", "phone": "010-0000-0000", "address": "가짜주소"} if data is None else data
    draft = OrderDraft(user_id=user_id, order_id=order_id, draft_key=key, step=4,
                       payload={"schema_version": 1, "step": 4, "data": values},
                       send_history=sent_at("2026-12-01T03:04:05+00:00") if history is None else history,
                       expires_at=datetime(2027, 1, 1))
    db_session.add(draft)
    db_session.commit()
    return draft.id


def sent_at(when: str) -> dict[str, Any]:
    """``when`` 에 실측방에 안내를 보낸 기록."""
    return {"channeltalk_push_measure_room": {"pushed": True, "sent_at": when, "message_id": "m1", "group_id": "g"}}


def add_registered_draft(user_id: int, key: str) -> int:
    """이미 주문이 된 초안."""
    return add_draft(user_id, key, order_id=_add_order())
