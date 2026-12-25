"""도면 담당 지정과 수령 확인의 규칙."""

from foms.areas.drawing_confirm.service.customer_confirmed import (
    apply_drawing_customer_confirmed_alert,
    finalize_drawing_customer_confirmed_alert,
)
from foms.core.notify import invalidate_badge_cache_for_user_ids
from foms.services.error_logging import log_handled_exception


def _customer_confirmed_alert_rows(db, order, next_stage, actor) -> list:
    """확정 뒤 단계가 고객컨펌(CONFIRM)일 때만 도면팀 알림 줄을 만든다. 실패해도 확정은 그대로(빈 목록).

    생산 이후 재확정처럼 단계가 CONFIRM 이 아니면 도면팀이 할 일이 없으므로 보내지 않는다.

    :param db: 요청 세션(커밋은 호출자).
    :param order: 확정한 주문.
    :param next_stage: 확정 뒤 단계 코드.
    :param actor: 누른 사람(:class:`~models.User`).
    :return: 만든 :class:`~models.Notification` 줄 목록.
    """
    if str(next_stage or '').strip().upper() != 'CONFIRM':
        return []
    try:
        with db.begin_nested():  # 알림 줄이 DB 오류로 깨져도 확정 쪽 쓰기는 살린다
            return apply_drawing_customer_confirmed_alert(
                db, order, actor_user_id=actor.id, actor_name=actor.name or '')
    except Exception:  # noqa: BLE001 — 알림 실패가 확정을 막으면 안 된다
        log_handled_exception("confirm-drawing-receipt customer-confirmed alert rows")
        return []


def _finalize_customer_confirmed_alert(db, notifications) -> None:
    """커밋 뒤 푸시 · 배지 · 실시간. 실패해도 확정 결과는 그대로."""
    if not notifications:
        return
    try:
        finalize_drawing_customer_confirmed_alert(
            db, notifications, invalidate_badges=invalidate_badge_cache_for_user_ids)
    except Exception:  # noqa: BLE001 — 알림 보내기 실패는 확정 결과와 무관
        log_handled_exception("confirm-drawing-receipt customer-confirmed alert finalize")
