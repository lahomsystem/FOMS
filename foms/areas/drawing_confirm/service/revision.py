"""도면 수정 요청의 규칙. 요청 · 고치기 · 취소가 함께 쓴다."""

from __future__ import annotations

from typing import Any, NamedTuple

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.revision import execute_single_order_write
from models import Order, User


class Refusal(NamedTuple):
    """거절하는 답. ``code`` 는 화면이 까닭을 가려야 할 때만 있다."""

    message: str
    status: int
    code: str | None = None


def is_drawing_team(user: User) -> bool:
    """도면팀 사람인가."""
    return (getattr(user, 'team', None) or '').strip() == 'DRAWING'


def written_at() -> str:
    """이력에 적는 지금 시각(UTC)."""
    return now_utc_naive().strftime('%Y-%m-%d %H:%M:%S')


def put_document(
    db: Session, order_id: int, document: dict[str, Any], *, user_id: int, policy_id: str, payload: Any,
) -> None:
    """고친 문서를 주문에 넣고 판 번호를 올린다. 저장(commit)은 부른 쪽이 한다."""
    def write(locked: Order) -> None:
        """잠근 주문에 고친 문서를 넣는다."""
        locked.structured_data = document
        flag_modified(locked, 'structured_data')

    execute_single_order_write(
        db, order_id=order_id, actor_user_id=user_id, policy_id=policy_id, payload=payload, write=write)


def _order_customer_name(s_data: dict[str, Any]) -> str:
    """주문 문서의 고객 이름(없으면 빈 문자열)."""
    return (((s_data.get('parties') or {}).get('customer') or {}).get('name') or '').strip()


def _order_label(order_id: int, customer_name: str) -> str:
    """알림 글에 적는 주문 이름 — 번호만으로는 어느 집인지 몰라 고객 이름을 붙인다."""
    return f"주문 #{order_id}" + (f" ({customer_name})" if customer_name else "")


def _resolve_revision_restore_status(history: list[Any]) -> str:
    """수정 요청을 취소한 뒤 돌아갈 도면 상태를 정한다.

    남은 이력을 뒤에서부터 보아, 도면 전달이 먼저 나오면 'TRANSFERRED', 도면 확정이 먼저 나오면 'CONFIRMED' 다.
    수정 요청은 이 두 상태에서만 할 수 있어 늘 하나는 있지만, 없으면 'TRANSFERRED' 로 둔다.

    Args:
        history: 취소할 수정 요청을 뺀 도면 이력.
    Returns:
        돌아갈 도면 상태.
    """
    for h in reversed(history):
        if not isinstance(h, dict):
            continue
        action = h.get('action')
        if action == 'TRANSFER':
            return 'TRANSFERRED'
        if action == 'CONFIRM_RECEIPT':
            return 'CONFIRMED'
    return 'TRANSFERRED'
