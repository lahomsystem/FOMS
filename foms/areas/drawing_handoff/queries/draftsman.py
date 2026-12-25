"""도면 담당 지정과 수령 확인에 쓸 자료를 DB 에서 읽는다."""

from foms.core.auth import log_access
from foms.services.audit_message_display import describe_order_action
from foms.services.orders.audit_order_context import order_audit_context


def _audit_draftsman_assign(order, assignee_user_ids, actor_user_id, *, bulk: bool = False) -> None:
    """도면 담당자 배정 1건을 구조화 감사로 남긴다.

    라우트가 뒤에서 ``db.commit()`` 하므로 같은 트랜잭션에 싣는다(``auto_commit=False``).

    :param order: 대상 :class:`~models.Order`.
    :param assignee_user_ids: 배정된 담당자 user id 목록.
    :param actor_user_id: 배정을 한 사람의 user id.
    :param bulk: 일괄 배정 여부(문장·detail 에 표시).
    """
    context = order_audit_context(order)
    ids = [int(uid) for uid in (assignee_user_ids or [])]
    log_access(
        describe_order_action(
            order_id=order.id, action="DRAFTSMAN_ASSIGNED",
            note=(f"{len(ids)}명 배정" + (" (일괄)" if bulk else "")), **context,
        ),
        actor_user_id,
        auto_commit=False,
        action="DRAFTSMAN_ASSIGNED", target_type="order", target_id=int(order.id),
        detail={"assignee_user_ids": ids, "bulk": bool(bulk), **context},
    )
