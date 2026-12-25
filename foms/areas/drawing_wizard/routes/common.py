"""도면 마법사의 주소들이 함께 쓰는 감사 기록."""

from flask import session

from foms.core.auth import log_access
from foms.services.audit_message_display import describe_order_action
from foms.services.orders.audit_order_context import order_audit_context


def _audit_auto_assign(order, assigned: dict | None) -> None:
    """마법사 저장이 도면 담당을 자동으로 정했으면, 손으로 정한 것과 같은 이름으로 감사 기록을 남긴다."""
    if not assigned:
        return
    _audit_wizard(order, "DRAFTSMAN_ASSIGNED", note="1명 배정 (마법사 저장 자동)", extra={
        "assignee_user_ids": [assigned['user_id']], "bulk": False, "auto": True,
        "change_method": "WIZARD_AUTO",
    })


def _audit_wizard(order, action: str, note: str | None = None, extra: dict | None = None,
                  *, auto_commit: bool = False) -> None:
    """마법사에서 한 일 하나를 감사 기록으로 남긴다. 보이는 문장은 ``describe_order_action`` 이 만든다.

    :param order: 대상 :class:`~models.Order`.
    :param action: 한 일의 이름(``DRAWING_WIZARD_SAVED`` 등).
    :param note: 문장 뒤에 붙일 짧은 설명(시트명·파일명).
    :param extra: ``detail`` 에 더 담을 값.
    :param auto_commit: 뒤에 커밋하지 않는 주소(그림 올리기)에서만 True.
    """
    context = order_audit_context(order)
    log_access(
        describe_order_action(order_id=order.id, action=action, note=note, **context),
        session.get('user_id'),
        auto_commit=auto_commit,
        action=action, target_type="order", target_id=int(order.id),
        detail={**(extra or {}), **context},
    )
