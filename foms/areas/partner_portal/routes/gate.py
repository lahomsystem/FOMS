"""협력사 화면 주소가 함께 쓰는 문과 답."""

from __future__ import annotations

from collections.abc import Iterable

from flask import g, jsonify

from foms.core.notify import invalidate_badge_cache_for_user_ids, resolve_notification_recipient_user_ids
from foms.services.auth.partner_scope import partner_can_read_order
from models import Order


def fail(message: str, status: int):
    """실패 응답 ``(json, status)``."""
    return jsonify({"success": False, "data": None, "error": message}), status


def own_order(db, order_id: int) -> Order | None:
    """로그인한 협력사가 볼 수 있는 살아 있는 주문. 다른 회사 것이거나 없으면 None."""
    order = db.query(Order).filter(Order.id == order_id, Order.active_filter()).first()
    return order if partner_can_read_order(g.current_user, order) else None


def refresh_team_badges(db, teams: Iterable[str]) -> None:
    """알림을 받을 수 있는 팀들의 벨 배지 캐시를 비운다(어느 팀에 갔는지는 주문 단계가 정한다)."""
    for team in teams:
        invalidate_badge_cache_for_user_ids(resolve_notification_recipient_user_ids(
            db, target_team=team, target_manager_name=None, include_admin=False))
