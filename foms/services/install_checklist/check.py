"""기사님이 체크리스트 한 줄을 확인하거나 확인을 취소한다."""

from __future__ import annotations

import hashlib
from typing import Any

from foms.services.install_checklist.schemas import (
    CHECKED_EVENT,
    CHECKED_POLICY,
    DOC_KEY,
    FINISHED,
    GONE,
    check_key,
)
from foms.services.install_checklist.publish import read_list
from foms.core.auth import log_access
from foms.core.clock import now_utc_naive
from foms.core.order_doc import editing, execute_order_mutation, read_doc
from foms.services.orders.order_action_audit import build_order_action_audit
from foms.services.orders.state_axes import read_main_stage
from models import Order, User

_FINISHED_STAGES = {"COMPLETED", "완료", "AS_WAIT", "CS", "AS"}


class CheckRefused(Exception):
    """확인을 바꿀 수 없다. 글은 화면에 그대로 보인다."""


def is_finished(order: Order) -> bool:
    """시공을 마친 집인지. 마친 뒤에는 체크리스트를 보기만 한다."""
    return read_main_stage(order) in _FINISHED_STAGES


def _hash(*parts: Any) -> str:
    return hashlib.sha256(":".join(map(str, parts)).encode()).hexdigest()


def _mark(order: Order, sheet_id: str, item_id: str, is_checked: bool, user: User) -> None:
    """잠근 주문의 체크리스트에 확인을 적거나 지운다."""
    if is_finished(order):
        raise CheckRefused(FINISHED)
    rows = (read_list(read_doc(order.structured_data))["sheets"].get(sheet_id) or {}).get("items") or []
    at = next((index for index, row in enumerate(rows) if row["id"] == item_id), None)
    if at is None:
        raise CheckRefused(GONE)
    with editing(order) as doc:
        saved = doc[DOC_KEY]
        checks = saved.setdefault("checks", {})
        key = check_key(sheet_id, item_id)
        if is_checked:
            checks[key] = {"at": now_utc_naive().isoformat(timespec="seconds"), "by_id": user.id, "by_name": user.name}
            saved["sheets"][sheet_id]["items"][at].pop("changed", None)
        else:
            checks.pop(key, None)


def set_check(db: Any, order: Order, sheet_id: str, item_id: str, is_checked: bool, user: User) -> None:
    """한 줄의 확인을 켜거나 끈다. 같은 값을 다시 보내도 결과가 같다. 저장(commit)은 부르는 쪽이 한다.

    Raises:
        CheckRefused: 도면팀이 그 줄을 지웠거나 시공을 마친 집이다.
    """
    def mutate(session: Any, orders: list[Order]) -> dict[int, list[str]]:
        session.refresh(orders[0])
        _mark(orders[0], sheet_id, item_id, is_checked, user)
        return {order.id: [f"ORDER_DETAIL:{order.id}"]}

    execute_order_mutation(
        db, actor_user_id=user.id, policy_id=CHECKED_POLICY, order_ids=[order.id],
        scope_hash=_hash(CHECKED_POLICY, order.id), request_hash=_hash(sheet_id, item_id, is_checked), mutation=mutate)
    message, actor, fields = build_order_action_audit(
        order, CHECKED_EVENT, user.id, note="확인" if is_checked else "확인 취소",
        extra={"sheet_id": sheet_id, "item_id": item_id, "checked": is_checked})
    log_access(message, actor, **fields)
