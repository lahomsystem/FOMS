"""주문 행위 1건을 구조화 감사로 남기는 공용 몸통(퀘스트 · 시공 · AS · 생산 API 가 같이 쓴다).

네 API 모듈(``quest`` · ``construction.orders`` · ``cs.as_orders`` · ``production.orders``)이 글자까지 같은 함수를 하나씩
들고 있었다. 감사 줄을 쓰는 ``log_access`` 는 웹 층(``foms.web.auth``)에 있어 서비스가 직접 가져다 쓰면 층 규칙에 걸린다 —
그래서 **쓸 내용만 만들어 돌려준다**. 각 API 모듈은 자기 전역 ``log_access`` 로 그 내용을 쓰는 얇은 ``_audit_*`` 만 둔다
(시험이 모듈 전역 ``log_access`` · ``_audit_*`` 를 바꿔치기해도 그대로 먹고, 감사 범위 스캐너도 ``log_access`` 호출을 그 자리에서 본다).
"""
from __future__ import annotations

from typing import Any, Optional

from foms.services.audit_message_display import describe_order_action
from foms.services.orders.audit_order_context import order_audit_context

__all__ = ["build_order_action_audit"]


def build_order_action_audit(
    order: Any,
    action: str,
    user_id: Any,
    note: Optional[str] = None,
    extra: Optional[dict[str, Any]] = None,
) -> tuple[str, Any, dict[str, Any]]:
    """행위 1건의 감사 줄 내용을 만든다(문장은 표시 SSOT 가 만든다).

    돌려준 ``(문장, 행위자, 나머지 칸)`` 을 ``log_access(문장, 행위자, **칸)`` 으로 쓴다.
    라우트가 뒤에서 ``db.commit()`` 하므로 같은 트랜잭션에 싣는다(``auto_commit=False``) —
    상태 변경과 감사 기록이 함께 커밋되거나 함께 사라진다.

    :param order: 대상 :class:`~models.Order`.
    :param action: 행위 코드(``QUEST_CREATED`` · ``AS_STARTED`` 등).
    :param user_id: 행위자 user id.
    :param note: 문장 뒤에 붙일 짧은 부연(사유 · 단계 · 판정값 등).
    :param extra: ``detail`` 에 추가로 담을 구조화 값.
    """
    context = order_audit_context(order)
    message = describe_order_action(order_id=order.id, action=action, note=note, **context)
    fields = dict(
        auto_commit=False,
        action=action, target_type="order", target_id=int(order.id),
        detail={**(extra or {}), **context},
    )
    return message, user_id, fields
