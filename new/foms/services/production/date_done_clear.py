"""날짜 완료 표시 하나 지우기 — 운영 도구 ``tools/ops/clear_production_date_done.py`` 가 부른다(Opus 검토 빈틈 7).

밤 넘김 · 잘못 누른 [12/16 제작 완료]를 화면 없이 되돌릴 때 쓴다. "주문 번호 + 날짜" 하나만 지운다.

* 생산 단계 주문만 — 시공 대기로 넘어간 주문은 [완료 취소]가 날짜 표시를 모두 지우는 길이 따로 있다(화면에서 한다).
* 지우기는 화면의 [12/16 완료 취소]와 같은 함수(:func:`~foms.services.production.factory_marks.clear_date_done`)를 쓰고,
  ``copy.deepcopy`` → 지움 → 재대입 → ``flag_modified`` 를 엔진 콜백 안에서 한다(버전 +1 · 영수증 한 장).
* 기록: 주문 이력에 ``PRODUCTION_DATE_UNCOMPLETED`` 한 줄(화면 완료 취소와 같은 이벤트 · ``source`` = ``ops_cli``) — 지운 표시의
  옛 값(누가 · 언제 · 어느 길로)을 ``cleared`` 에 그대로 남긴다.
* 미리 보기(``apply=False``)는 아무것도 안 쓴다. 커밋 · 되감기는 이 함수가 한다.
"""
from __future__ import annotations

import copy
from typing import Any

from sqlalchemy.orm.attributes import flag_modified

from foms.services.erp_display import _ensure_dict
from foms.services.orders.revision import execute_single_order_write, lock_order_row
from foms.services.orders.state_axes import read_main_stage
from foms.services.production.date_complete import DATE_UNCOMPLETED_EVENT, POLICY_DATE_DONE  # 화면 [완료 취소]와 같은 이벤트 · 정책
from foms.services.production.factory_marks import DATE_DONE_KEY, clear_date_done
from models import OrderEvent

SOURCE_OPS_CLI = "ops_cli"

#: 결과 ``status`` 값.
NOT_FOUND = "not_found"
NOT_PRODUCTION = "not_production"
NO_MARK = "no_mark"
WOULD_CLEAR = "would_clear"
CLEARED = "cleared"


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


__all__ = ["CLEARED", "NOT_FOUND", "NOT_PRODUCTION", "NO_MARK", "WOULD_CLEAR", "clear_date_mark"]
