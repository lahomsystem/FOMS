"""협력사가 주문을 지우는 주소."""

from __future__ import annotations

from flask import g, jsonify, request, url_for

from foms.areas.partner_portal.routes.gate import fail, refresh_team_badges
from foms.areas.partner_portal.service.order_delete import PartnerDeleteError, delete_partner_order, send_channel_notice
from foms.core.db import get_db
from foms.services.auth.partner_scope import partner_required
from foms.services.common.dashboard_cache import invalidate_dashboard_caches_after_delete_transition
from foms.services.orders.revision import RevisionError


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
        return fail(str(exc), exc.status)
    except RevisionError:
        db.rollback()
        return fail("다른 사람이 먼저 고쳤습니다. 화면을 새로고침해 주세요.", 409)
    invalidate_dashboard_caches_after_delete_transition("partner_order_delete")
    refresh_team_badges(db, (info["team"],))
    sent = send_channel_notice(info, g.current_user)
    return jsonify({"success": True, "data": {"order_id": order_id, "channel_sent": sent,
                                              "redirect": url_for("partner_portal.home")}, "error": None})
