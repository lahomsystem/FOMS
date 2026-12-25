"""제품 취소의 규칙."""

from __future__ import annotations

import hashlib
import json

from foms.api.drawing.erp_orders_drawing import log_access
from foms.services.audit_message_display import describe_order_action
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.production.item_cancel_tag import ITEM_CANCEL_EVENT
from models import Order


def _cancelled_item_names(sd: dict, at_iso: str) -> list[str]:
    """방금(at_iso) 취소 표시가 붙은 품목 이름 — 알림 본문용(F-13)."""
    names: list[str] = []
    for it in (sd.get("items") or []) if isinstance(sd, dict) else []:
        cancel = it.get("cancel") if isinstance(it, dict) else None
        if isinstance(cancel, dict) and str(cancel.get("at") or "") == at_iso:
            names.append(str(it.get("product_name") or it.get("name") or "품목").strip())
    return names


def _audit(sess, order: Order, user, payload: dict, note: str) -> None:
    """보안 기록 한 줄(사장님 2026-12-02 답 244 (가)) — 취소 쓰기와 같은 tx(호출자 세션을 넘겨 ``get_db()`` 를 새로 붙이지 않는다).

    글 = "주문 #번호 (고객명) — 확정 뒤 제품 취소: 품목 · 사유". 고객명까지만(``order_audit_context`` — 연락처 · 주소는 안 넣는다).
    detail = 주문 기록 사건 payload(취소 품목 · 빠진 도면) + 그 표기.
    """
    context = order_audit_context(order)
    log_access(describe_order_action(order_id=order.id, action=ITEM_CANCEL_EVENT, note=note, **context), user.id,
               auto_commit=False, action=ITEM_CANCEL_EVENT, target_type="order", target_id=int(order.id),
               detail={**payload, **context}, db=sess)


def _hashes(order_id: int, uid: str, reason: str, note: str) -> tuple[str, str]:
    scope = hashlib.sha256(f"ITEM_CANCEL:{order_id}:{uid}".encode()).hexdigest()
    body = json.dumps({"uid": uid, "reason": reason, "note": note}, sort_keys=True, ensure_ascii=False)
    return scope, hashlib.sha256(body.encode()).hexdigest()
