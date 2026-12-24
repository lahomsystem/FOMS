"""지방 주문 자동 보내기 — sidefx 워커 처리기(``REGIONAL_AUTO_SHARE`` 아웃박스 행 하나를 보낸다).

판정 · 물음 · 표시는 :mod:`foms.services.orders.regional_auto_share` 에 있다. 파일 크기 래칫(500줄)
때문에 워커 쪽만 따로 떼었다. 그쪽 함수는 모듈 이름(``ras.``)으로 불러 시험이 바꿔 끼운 것을 그대로 쓴다.
"""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.services.auth.partner_scope import is_partner_order
from foms.services.orders import regional_auto_share as ras
from foms.services.orders.share_bundle_send import TRIGGERS, record_failure_after_rollback, send_bundle_alimtalk
from models import DomainSideEffectOutbox, Order, OrderEvent

logger = logging.getLogger(__name__)


def _notify_failed(session, order_id: int, error_code: str) -> None:
    """관리자에게 못 보냄을 알린다. 알림 쪽이 아직 없거나 터져도 발송 결과는 그대로 둔다."""
    try:
        order = session.get(Order, order_id)
        if order is not None:
            ras.notify_admin_send_failed(session, order, error_code)
    except Exception:  # noqa: BLE001 — 알림 실패가 발송 기록을 깨면 안 된다. 로그로 남긴다.
        logger.exception("[regional-auto-share] 관리자 알림 실패 order=%s error=%s", order_id, error_code)


def handle_regional_auto_share(row: DomainSideEffectOutbox) -> None:
    """sidefx 워커 처리기 — ``REGIONAL_AUTO_SHARE`` 행 하나를 보낸다.

    알림톡은 한 번 나가면 되돌릴 수 없으므로 발송 단계의 실패는 재시도하지 않는다(재시도가 고객에게
    같은 알림톡을 두 번 보낼 수 있다). 실패(``ok`` False)와 예외는 모두 관리자 알림으로 알린다.
    """
    session = Session.object_session(row)
    if session is None:
        raise RuntimeError(f"outbox row {row.id} is not attached to a session")
    payload = row.payload if isinstance(row.payload, dict) else {}
    try:
        order_id = int(payload["order_id"])
    except (KeyError, TypeError, ValueError):
        logger.warning("[regional-auto-share] order_id 없음 (id=%s) — 건너뜀", row.id)
        return
    trigger = str(payload.get("trigger") or "drawing_transfer")
    if trigger not in TRIGGERS or trigger == "manual":
        trigger = "drawing_transfer"
    try:
        if _guard_before_send(session, row, order_id, payload):
            return
        result = send_bundle_alimtalk(order_id, actor_user_id=None, trigger=trigger,
                                      session=session, outbox_id=int(row.id))
    except Exception:  # noqa: BLE001 — 발송 도중 예외는 재시도하지 않고 알린다(이중 발송 방지)
        session.rollback()
        logger.exception("[regional-auto-share] 발송 중 예외 order=%s", order_id)
        record_failure_after_rollback(session, order_id, trigger=trigger, error="send_exception",
                                      outbox_id=int(row.id))
        _notify_failed(session, order_id, "send_exception")
        return
    if result.get("record_error") and result["ok"]:
        logger.warning("[regional-auto-share] 보냈으나 기록 실패 order=%s — 관리자 알림 생략", order_id)
        return
    if not result["ok"]:
        logger.warning("[regional-auto-share] 못 보냄 order=%s status=%s error=%s",
                       order_id, result["status"], result["error"])
        _notify_failed(session, order_id, str(result["error"] or "unknown"))


def _own_events(session, order_id: int, outbox_id: int) -> list[OrderEvent]:
    """이 아웃박스 행으로 남긴 SHARE_ALIMTALK 이벤트(주문 이벤트 수가 적어 파이썬에서 거른다)."""
    events = (session.query(OrderEvent)
              .filter(OrderEvent.order_id == order_id, OrderEvent.event_type == "SHARE_ALIMTALK")
              .order_by(OrderEvent.id).all())
    return [e for e in events if isinstance(e.payload, dict) and e.payload.get("outbox_id") == outbox_id]


def _has_sent_bundle(session, order_id: int) -> bool:
    events = (session.query(OrderEvent)
              .filter(OrderEvent.order_id == order_id, OrderEvent.event_type == "SHARE_ALIMTALK").all())
    return any(isinstance(e.payload, dict) and e.payload.get("kind") == "bundle"
               and e.payload.get("status") == "sent" for e in events)


def _marker_changed(order: Order, payload: dict[str, Any]) -> bool:
    """예약할 때 적은 표지가 지금 값과 다른가. 표지 함수가 아직 없으면 확인하지 않는다."""
    booked = payload.get("transfer_marker")
    if booked is None:
        return False
    return ras.current_transfer_marker(order) != booked


def _guard_before_send(session, row: DomainSideEffectOutbox, order_id: int,
                       payload: dict[str, Any]) -> bool:
    """보내기 직전 다시 확인한다. 보내지 않고 건너뛸 일이면 ``True``.

    건너뛰어도 관리자 실패 알림은 보내지 않는다. 같은 행으로 이미 나갔거나 나가던 중이면
    고객에게 다시 보내지 않는다(나가던 중이던 것은 ``unknown_after_crash`` 실패로 바꾸고 알린다).
    """
    prior = _own_events(session, order_id, int(row.id))
    if any(e.payload.get("status") == "sent" for e in prior):
        logger.info("[regional-auto-share] 이미 보냄 row=%s — 건너뜀", row.id)
        return True
    stuck = [e for e in prior if e.payload.get("status") == "in_flight"]
    if stuck:
        for e in stuck:
            e.payload = {**e.payload, "status": "failed", "error": "unknown_after_crash"}
            flag_modified(e, "payload")
        session.commit()
        logger.error("[regional-auto-share] 발송 중 멈춘 흔적 row=%s order=%s — 다시 보내지 않음",
                     row.id, order_id)
        _notify_failed(session, order_id, "unknown_after_crash")
        return True
    if prior:  # 이 행으로 이미 실패를 남겼다 — 다시 시도하지 않는다
        return True
    order = session.query(Order).filter(Order.id == order_id, Order.active_filter()).one_or_none()
    if (not ras.is_enabled(session) or order is None
            or not bool(getattr(order, "is_regional", False)) or is_partner_order(order)):
        logger.info("[regional-auto-share] 대상 아님·스위치 꺼짐 order=%s — 건너뜀", order_id)
        return True
    if _has_sent_bundle(session, order_id):
        logger.info("[regional-auto-share] 이미 보낸 도면+계약서 있음 order=%s — 건너뜀", order_id)
        return True
    if _marker_changed(order, payload):
        logger.info("[regional-auto-share] 넘기기 표지 바뀜 order=%s — 건너뜀", order_id)
        return True
    return False


__all__ = ["handle_regional_auto_share"]
