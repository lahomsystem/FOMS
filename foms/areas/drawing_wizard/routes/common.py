"""도면 마법사의 주소."""

from flask import session

from foms.core.auth import log_access
from foms.services.audit_message_display import describe_order_action
from foms.services.orders.audit_order_context import order_audit_context


def _audit_auto_assign(order, assigned: dict | None) -> None:
    """마법사 저장이 도면 담당을 자동 지정했으면 수동 지정과 같은 감사 행위로 남긴다(커밋은 호출자)."""
    if not assigned:
        return
    _audit_wizard(order, "DRAFTSMAN_ASSIGNED", note="1명 배정 (마법사 저장 자동)", extra={
        "assignee_user_ids": [assigned['user_id']], "bulk": False, "auto": True,
        "change_method": "WIZARD_AUTO",
    })


def _audit_wizard(order, action: str, note: str | None = None, extra: dict | None = None,
                  *, auto_commit: bool = False) -> None:
    """도면 마법사 행위 1건을 구조화 감사로 남긴다(문장은 표시 SSOT 가 만든다).

    :param order: 대상 :class:`~models.Order`.
    :param action: 행위 코드(``DRAWING_WIZARD_SAVED`` 등).
    :param note: 문장 뒤에 붙일 짧은 부연(시트명·파일명).
    :param extra: ``detail`` 에 추가로 담을 구조화 값.
    :param auto_commit: 라우트가 뒤에서 커밋하지 않는 경로(에셋 업로드)만 True.
    """
    context = order_audit_context(order)
    log_access(
        describe_order_action(order_id=order.id, action=action, note=note, **context),
        session.get('user_id'),
        auto_commit=auto_commit,
        action=action, target_type="order", target_id=int(order.id),
        detail={**(extra or {}), **context},
    )
