"""협력사가 주문을 지우는 주소."""

from __future__ import annotations

from flask import g, jsonify, request, url_for

from foms.api.notifications import invalidate_badge_cache_for_user_ids, resolve_notification_recipient_user_ids
from foms.areas.partner_portal.service.order_delete import PartnerDeleteError, delete_partner_order, send_channel_notice
from foms.core.db import get_db
from foms.services.auth.partner_scope import partner_required
from foms.services.common.dashboard_cache import invalidate_dashboard_caches_after_delete_transition
from foms.services.orders.revision import RevisionError


def _fail(message: str, status: int):
    return jsonify({"success": False, "data": None, "error": message}), status


@partner_required
def delete_order(order_id: int):
    """자기 회사 주문 지우기 — 이유 한 줄 필수, 제작 요청 뒤는 409."""
    db = get_db()
    payload = request.get_json(silent=True) or {}
    try:
        info = delete_partner_order(db, g.current_user, order_id, payload.get("reason"))
        db.commit()
    except PartnerDeleteError as exc:
        db.rollback()
        return _fail(str(exc), exc.status)
    except RevisionError:
        db.rollback()
        return _fail("다른 사람이 먼저 고쳤습니다. 화면을 새로고침해 주세요.", 409)
    invalidate_dashboard_caches_after_delete_transition("partner_order_delete")
    invalidate_badge_cache_for_user_ids(resolve_notification_recipient_user_ids(
        db, target_team=info["team"], target_manager_name=None, include_admin=False))
    sent = send_channel_notice(info, g.current_user)
    return jsonify({"success": True, "data": {"order_id": order_id, "channel_sent": sent,
                                              "redirect": url_for("partner_portal.home")}, "error": None})
