"""지방 주문 메모를 고치고 기록을 남긴다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from foms.services.orders.order_field_change_writer import ledger_text, record_field_changes
from foms.services.orders.structured_diff import CONTENT_MODIFIED_MARK
from models import Order, OrderEvent

REGIONAL_MEMO_EVENT = "REGIONAL_MEMO_UPDATED"


def write_memo(session: Session, order: Order, memo: str, *, actor_user_id: Any, change_set_id: str) -> None:
    """메모를 바꾸고, 글이 달라졌으면 바꾼 기록도 같은 묶음에 넣는다. 커밋은 부른 쪽이 한다."""
    change = _memo_change(order.regional_memo, memo)
    order.regional_memo = memo
    session.add(OrderEvent(
        order_id=order.id,
        event_type=REGIONAL_MEMO_EVENT,
        payload={"memo_len": len(memo)},
        created_by_user_id=actor_user_id,
    ))
    if change is not None:
        record_field_changes(
            session, [change], order_id=order.id, actor_user_id=actor_user_id, change_set_id=change_set_id
        )


def _memo_change(before_raw: str | None, after_raw: str) -> dict[str, Any] | None:
    """기록에 남길 바뀐 내용. 앞뒤 빈칸만 다르면 None 이다.

    기록에는 앞부분만 잘라 넣으므로 달라졌는지는 자르기 전 글로 가린다.
    뒤쪽만 고쳐 잘린 글이 같으면 고쳤다는 표시를 붙인다.
    """
    if (before_raw or "").strip() == after_raw.strip():
        return None
    before = ledger_text(before_raw, "regional_memo")
    after = ledger_text(after_raw, "regional_memo")
    if after == before:
        after = f"{after} {CONTENT_MODIFIED_MARK}" if after else CONTENT_MODIFIED_MARK
    if before is None:
        op = "add"
    else:
        op = "clear" if after is None else "set"
    return {"path": "regional_memo", "before": before, "after": after, "op": op}
