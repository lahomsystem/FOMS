"""주문에 잘못 남은 날짜 완료 표시 하나를 지운다. 운영 도구가 부른다."""

from __future__ import annotations

import copy
from typing import Any

from foms.areas.production_base.service.date_complete import (
    DATE_UNCOMPLETED_EVENT,
    POLICY_DATE_DONE,
)
from foms.areas.production_base.service.factory_marks import (
    DATE_DONE_KEY,
    clear_date_done,
)
from foms.areas.production_base.service.order_write_helpers import (
    _request_hash,
    _scope_hash,
)
from foms.areas.production_steps.schemas.date_done_clear import (
    CLEARED,
    NO_MARK,
    NOT_FOUND,
    NOT_PRODUCTION,
    SOURCE_OPS_CLI,
    WOULD_CLEAR,
)
from foms.core.order_doc import editing, execute_order_mutation, lock_order_row
from foms.services.erp_display import _ensure_dict
from foms.services.orders.state_axes import read_main_stage
from models import Order, OrderEvent


def _entry(order: Any, day: str) -> Any:
    production = _ensure_dict(order.structured_data).get("production")
    table = production.get(DATE_DONE_KEY) if isinstance(production, dict) else None
    return copy.deepcopy(table.get(day)) if isinstance(table, dict) and day in table else None


def _erase(session: Any, order_id: int, day: str, user: Any, entry: dict[str, Any]) -> None:
    """표시를 지우고, 지운 내용을 이벤트 한 줄로 남긴다."""

    def _mutate(sess: Any, locked: list[Order]) -> dict[int, list[str]]:
        with editing(locked[0]) as sd:
            clear_date_done(sd, (day,))
        payload = {"date": day, "uids": list(entry.get("uids") or []), "keys": list(entry.get("keys") or []),
                   "by_name": getattr(user, "name", None), "source": SOURCE_OPS_CLI, "domain": "PRODUCTION_DOMAIN",
                   "action": DATE_UNCOMPLETED_EVENT, "cleared": entry}
        sess.add(OrderEvent(order_id=order_id, event_type=DATE_UNCOMPLETED_EVENT, payload=payload,
                            created_by_user_id=int(user.id)))
        return {order_id: ["ORDERS_INDEX", f"ORDER_DETAIL:{order_id}"]}

    execute_order_mutation(session, actor_user_id=int(user.id), policy_id=POLICY_DATE_DONE, order_ids=[order_id],
                           scope_hash=_scope_hash(POLICY_DATE_DONE, order_id),
                           request_hash=_request_hash({"clear_date": day, "source": SOURCE_OPS_CLI}), mutation=_mutate)


def clear_date_mark(session: Any, order_id: int, day: str, user: Any, *, apply: bool) -> dict[str, Any]:
    """주문의 ``day`` 날짜 완료 표시를 지운다. ``apply`` 가 거짓이면 지울 것만 보여 주고 쓰지 않는다.

    Returns:
        ``{status, order_id, date, stage, entry}``. ``status`` 는 ``schemas/date_done_clear.py`` 의 결과 값이고,
        ``entry`` 는 지울(지운) 표시의 내용이다.
    """
    out: dict[str, Any] = {"order_id": int(order_id), "date": day, "stage": None, "entry": None}
    order = lock_order_row(session, order_id)
    if order is None or order.status == "DELETED" or order.deleted_at is not None:
        session.rollback()
        return {**out, "status": NOT_FOUND}
    out.update(stage=read_main_stage(order), entry=_entry(order, day))
    if out["stage"] != "PRODUCTION":
        session.rollback()
        return {**out, "status": NOT_PRODUCTION}
    if out["entry"] is None:
        session.rollback()
        return {**out, "status": NO_MARK}
    if not apply:
        session.rollback()
        return {**out, "status": WOULD_CLEAR}

    try:
        _erase(session, int(order_id), day, user, out["entry"])
        session.commit()
    except Exception:
        session.rollback()
        raise
    return {**out, "status": CLEARED}
