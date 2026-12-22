"""시공팀이 AS 를 접수하면 채널톡 AS방에도 바로 보낸다(사장님 2026-12-14 "시공팀이 AS 접수 시 채널톡 푸쉬도 자동으로").

보내기는 협력사 AS 접수와 같은 길(:func:`run_manual_push` ``push_kind='as'`` — 같은 방 · 같은 글 · 같은 이력 칸,
사진은 이번 건 최신분을 서버가 고른다). 같은 건을 다시 접수하면 다시 보내기로 나가고 머리말을 붙인다.
보내기가 실패해도 접수는 이미 끝났다 — 결과 한 줄만 돌려준다.
"""
from __future__ import annotations

import logging
from typing import Any

from foms.api.channel.channel_integration import run_manual_push
from foms.services.channel_as_push_cycle import PUSH_HISTORY_KEY, judge_as_push
from foms.services.channel_dispatch import dispatch_order_event
from foms.services.error_logging import log_handled_exception
from foms.services.orders.order_mutation_policy import normalize_team
from models import Order

logger = logging.getLogger(__name__)

RESEND_NOTE = "시공팀이 접수 내용을 다시 보냈습니다"
SENT_NOTE = "AS방에 보냈습니다."
FAILED_NOTE = "AS방 보내기는 실패했습니다. AS 화면에서 다시 보내 주세요."

__all__ = ["is_construction_member", "push_as_room_after_cancel", "push_as_room_after_register"]


def is_construction_member(user: Any) -> bool:
    """시공팀 사람인가(관리자 뺌 — 출고 세부 창 ``_is_installer`` 와 같은 판정)."""
    return bool(user) and getattr(user, "role", None) != "ADMIN" and normalize_team(getattr(user, "team", None)) == "CONSTRUCTION"


def push_as_room_after_register(db, user: Any, order_id: int) -> dict[str, Any]:
    """접수 직후 AS방 보내기 한 건. 반환 ``{"sent": bool, "message": str}``."""
    try:
        db.expire_all()
        order = db.query(Order).filter(Order.id == order_id, Order.active_filter()).first()
        if order is None:
            return {"sent": False, "message": FAILED_NOTE}
        sd = order.structured_data if isinstance(order.structured_data, dict) else {}
        note = RESEND_NOTE if judge_as_push(sd).resend else ""
        body, status = run_manual_push(
            db, {"order_id": order.id, "text": "", "push_kind": "as", "change_note": note}, user,
        )
    except Exception:  # noqa: BLE001 - 접수는 끝났다, 보내기 실패만 알린다
        db.rollback()
        log_handled_exception("construction AS push")
        return {"sent": False, "message": FAILED_NOTE}
    if body.get("success"):
        return {"sent": True, "message": SENT_NOTE}
    db.rollback()
    logger.warning("[시공팀 AS PUSH] 실패 order=%s status=%s msg=%s", order_id, status, body.get("message"))
    return {"sent": False, "message": FAILED_NOTE}


def push_as_room_after_cancel(order: Any, user: Any, cycle_id: Any) -> bool:
    """시공 탭 [AS 접수 취소] 뒤 — 그 건의 접수 글이 AS방에 나갔을 때만 취소 글을 올린다(사장님 2026-12-22).

    본문을 서버가 접수 글로 바꾸는 :func:`run_manual_push` 대신 바로 보낸다. 실패해도 취소는 그대로다.
    """
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    history = sd.get(PUSH_HISTORY_KEY) if isinstance(sd.get(PUSH_HISTORY_KEY), dict) else {}
    if not cycle_id or not history.get("pushed") or str(history.get("as_cycle_id") or "") != str(cycle_id):
        return False
    name = getattr(user, "name", None) or ""
    text = f"[AS 접수 취소] {order.customer_name or '-'} (주문 {order.id})\n잘못 접수한 AS라서 취소했습니다."
    try:
        sent = dispatch_order_event("manual", {
            "order_id": order.id, "customer_name": order.customer_name, "text": text, "push_kind": "as",
            "files": [], "pushed_by_name": name}, raise_on_error=True)
        return bool(sent.get("success"))
    except Exception:  # noqa: BLE001 - 취소는 끝났다, 보내기 실패만 남긴다
        log_handled_exception("construction AS cancel push")
        return False
