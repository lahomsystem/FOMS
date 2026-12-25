"""쓰다 만 주문을 되새길 때 읽는 관리자와 같은 전화의 주문."""

from __future__ import annotations

import datetime as _dt
from typing import Any, List, Optional

from sqlalchemy import func

from foms.areas.notify.schemas.draft_reminder import IDLE_SAME_PHONE_WINDOW_HOURS
from models import Order, User


def _admin_user_ids(db: Any) -> List[int]:
    """활성 ADMIN id 목록."""
    rows = db.query(User.id).filter(User.role == "ADMIN", User.is_active == True)  # noqa: E712
    return [int(r[0]) for r in rows]


def _phone_digits(raw: Any) -> str:
    """연락처에서 숫자만 남긴다(``010-1234-5678`` 과 ``01012345678`` 을 같게)."""
    return "".join(ch for ch in str(raw or "") if ch.isdigit())


def _same_phone_order_exists(db: Any, digits: str, created_at: Optional[_dt.datetime]) -> bool:
    """같은 연락처의 (지우지 않은) 주문이 초안 생성 앞뒤 창 안에 있는가.

    다른 초안으로 같은 고객을 이미 등록한 경우를 거른다 — 운영 10-21~23 이름 적힌 미등록 초안
    8개 중 4개가 그랬다. 이름이 아니라 연락처로 본다("조윤정 (추가건" 같은 이름 꾸밈).
    """
    if len(digits) < 8:
        return False
    window = _dt.timedelta(hours=IDLE_SAME_PHONE_WINDOW_HOURS)
    query = db.query(Order.id).filter(
        func.replace(func.replace(Order.phone, "-", ""), " ", "") == digits,
        Order.deleted_at.is_(None),
    )
    if created_at is not None:
        query = query.filter(Order.created_at >= created_at - window)
    return query.first() is not None
