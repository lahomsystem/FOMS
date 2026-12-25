"""date_done_clear.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import copy
from typing import Any

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.production_base.service.date_complete import (
    DATE_UNCOMPLETED_EVENT,
    POLICY_DATE_DONE,
)
from foms.areas.production_base.service.factory_marks import (
    DATE_DONE_KEY,
    clear_date_done,
)
from foms.areas.production_steps.schemas.date_done_clear import (
    CLEARED,
    NO_MARK,
    NOT_FOUND,
    NOT_PRODUCTION,
    SOURCE_OPS_CLI,
    WOULD_CLEAR,
)
from foms.services.erp_display import _ensure_dict
from foms.services.orders.revision import execute_single_order_write, lock_order_row
from foms.services.orders.state_axes import read_main_stage
from models import OrderEvent


def _entry(order: Any, day: str) -> Any:
    production = _ensure_dict(order.structured_data).get("production")
    table = production.get(DATE_DONE_KEY) if isinstance(production, dict) else None
    return copy.deepcopy(table.get(day)) if isinstance(table, dict) and day in table else None


def clear_date_mark(session: Any, order_id: int, day: str, user: Any, *, apply: bool) -> dict[str, Any]:
    """주문 ``order_id`` 의 ``day`` 날짜 완료 표시를 지운다(``apply=False`` 면 보기만).

    Returns:
        ``{status, order_id, date, stage, entry}`` — ``status`` 는 ``not_found`` · ``not_production`` · ``no_mark`` ·
        ``would_clear``(미리 보기) · ``cleared``. ``entry`` = 지울(지운) 표시의 옛 값.
    """
    out: dict[str, Any] = {"order_id": int(order_id), "date": day, "stage": None, "entry": None}
    order = lock_order_row(session, order_id)
    if order is None or order.status == "DELETED" or order.deleted_at is not None:
        session.rollback()
        return {**out, "status": NOT_FOUND}
    out.update(stage=read_main_stage(order), entry=_entry(order, day))  # 단계는 읽기만(쓰기 검사가 첨자 대입을 쓰기로 셈)
    if out["stage"] != "PRODUCTION":
        session.rollback()
        return {**out, "status": NOT_PRODUCTION}
    if out["entry"] is None:
        session.rollback()
        return {**out, "status": NO_MARK}
    if not apply:
        session.rollback()
        return {**out, "status": WOULD_CLEAR}

    def _write(locked: Any) -> None:
        sd = copy.deepcopy(_ensure_dict(locked.structured_data))
        clear_date_done(sd, (day,))
        locked.structured_data = sd
        flag_modified(locked, "structured_data")
        payload = {"date": day, "uids": list(out["entry"].get("uids") or []), "keys": list(out["entry"].get("keys") or []),
                   "by_name": getattr(user, "name", None), "source": SOURCE_OPS_CLI, "domain": "PRODUCTION_DOMAIN",
                   "action": DATE_UNCOMPLETED_EVENT, "cleared": out["entry"]}
        session.add(OrderEvent(order_id=int(locked.id), event_type=DATE_UNCOMPLETED_EVENT, payload=payload,
                               created_by_user_id=int(user.id)))

    try:
        execute_single_order_write(session, order_id=int(order_id), actor_user_id=int(user.id), policy_id=POLICY_DATE_DONE,
                                   payload={"clear_date": day, "source": SOURCE_OPS_CLI}, write=_write)
        session.commit()
    except Exception:
        session.rollback()
        raise
    return {**out, "status": CLEARED}
