"""매니저 이름으로 영업 담당을 저절로 정한다."""

from __future__ import annotations

import logging

from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.queries.holdbox import is_owned_by, only_active_user_named
from foms.areas.naver.service.constants import OWNER_USERNAME
from foms.services.orders.assignment import replace_sales_owner_in_tx

logger = logging.getLogger("foms.services.integrations.naver_commerce.auto_assign")

#: 저절로 배정했을 때 남기는 교체 사유. 사람이 지정한 것과 구분하려고 글을 고정한다.
AUTO_ASSIGN_REASON = "ERP 주문담당자 입력에 따른 자동 배정"


def _manager_name(structured_data: Any) -> str:
    """``structured_data`` 에서 주문담당자 이름을 꺼낸다(없으면 빈 문자열)."""
    if not isinstance(structured_data, dict):
        return ""
    parties = structured_data.get("parties")
    if not isinstance(parties, dict):
        return ""
    manager = parties.get("manager")
    if not isinstance(manager, dict):
        return ""
    return str(manager.get("name") or "").strip()


def auto_assign_sales_owner_from_manager(
    session: Session, *, order_id: int, structured_data: Any, actor_user_id: Optional[int],
    now: Optional[datetime] = None,
) -> Optional[int]:
    """담당 미정인 주문의 영업 담당을 주문담당자 이름의 주인으로 옮긴다.

    주문을 저장하는 쪽이 주문 줄을 잠근 채 같은 트랜잭션에서 부른다. 여기서 실패해도 주문 저장은 이어진다.

    Args:
        session: 저장 중인 세션(commit 은 부른 쪽이 한다).
        order_id: 주문 번호.
        structured_data: 저장 직전의 주문 문서.
        actor_user_id: 저장한 사용자. 없으면 배정받는 사람 본인으로 적는다.
        now: 배정 시각(시험에서 넣는다).

    Returns:
        새로 배정한 사용자 번호. 배정하지 않았으면 ``None``.
    """
    try:
        return _assign(session, order_id=order_id, name=_manager_name(structured_data),
                       actor_user_id=actor_user_id, now=now)
    except Exception:  # noqa: BLE001 — 담당 배정이 어떤 까닭으로 실패해도 주문 저장을 막지 않는다
        logger.exception("[NAVER] 담당자 자동 배정 실패 order=%s", order_id)
        return None


def _assign(session: Session, *, order_id: int, name: str, actor_user_id: Optional[int],
            now: Optional[datetime]) -> Optional[int]:
    """담당 미정이고 이름의 주인이 한 명일 때만 배정하고 그 번호를 준다."""
    if not name:
        return None
    if not is_owned_by(session, order_id, OWNER_USERNAME):
        return None
    user = only_active_user_named(session, name, except_username=OWNER_USERNAME)
    if user is None:
        logger.info(
            "[NAVER] 담당자 자동 배정 보류 order=%s name=%r — 활성 사용자 1명 확정 실패",
            order_id, name,
        )
        return None
    # 배정 쓰기가 실패하면 여기까지만 되돌린다. 이 묶음이 없으면 PostgreSQL 이 트랜잭션 전체를
    # 못 쓰게 만들어 뒤따르는 주문 저장까지 실패한다.
    with session.begin_nested():
        replace_sales_owner_in_tx(
            session, order_id=int(order_id), user_id=int(user.id),
            actor_user_id=int(actor_user_id or user.id),
            reason=AUTO_ASSIGN_REASON, now=now,
        )
    logger.warning("[NAVER] 담당자 자동 배정 order=%s user=%s(%s)",
                   order_id, user.id, name)
    return int(user.id)
