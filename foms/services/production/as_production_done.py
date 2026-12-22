"""생산 탭 'AS' 묶음 줄의 [AS 생산 완료] · [취소](2026-12-22 사장님 "AS도 생산에서 만들거나 자재를 챙겨야 되니깐 완료 버튼 하나는 만들어").

기록은 따로 칸을 두지 않고 AS 기록(``sd['shipment']['as_log']``)에 ``type="production"`` 한 줄씩 쌓는다(append-only) —
누가 · 언제 눌렀고 취소했는지가 AS 기록 화면에 그대로 남는다. 지금 상태 = 지금 회차(round) · 지금 접수 건(cycle_id)의
지워지지 않은 마지막 production 줄의 ``done``. 미결 판정으로 회차가 바뀌거나 새 접수 건이 열리면 다시 '아직'이 된다.
"""

from __future__ import annotations

import copy
from typing import Any, Optional

from sqlalchemy.orm.attributes import flag_modified

from foms.services.datetime_kst import format_datetime_kst
from foms.services.orders.as_log import append_production_log, current_as_cycle_id, current_as_round

PRODUCTION_LOG_TYPE = "production"


def _log(sd: Any) -> list:
    shipment = sd.get("shipment") if isinstance(sd, dict) else None
    log = shipment.get("as_log") if isinstance(shipment, dict) else None
    return log if isinstance(log, list) else []


def _round_of(entry: dict) -> int:
    try:
        return int(entry.get("round") or 1)
    except (TypeError, ValueError):
        return 1


def as_production_state(sd: Any) -> Optional[dict[str, Any]]:
    """지금 회차 · 접수 건의 생산 완료 상태. 완료면 ``{"by", "ts", "at_text"}``(KST "MM/DD HH:MM"), 아니면 None. 쿼리 0."""
    if not isinstance(sd, dict):
        return None
    round_no, cycle_id = current_as_round(sd), current_as_cycle_id(sd)
    last = None
    for entry in _log(sd):
        if (isinstance(entry, dict) and entry.get("type") == PRODUCTION_LOG_TYPE and entry.get("deleted") is not True
                and (entry.get("cycle_id") or None) == cycle_id and _round_of(entry) == round_no):
            last = entry
    if last is None or last.get("done") is not True:
        return None
    ts = last.get("ts")
    return {"by": str(last.get("by") or ""), "ts": ts, "at_text": format_datetime_kst(ts, "%m/%d %H:%M") if ts else ""}


def set_as_production_done(db: Any, order: Any, user: Any, done: bool) -> dict[str, Any]:
    """생산 완료 · 완료 취소 한 줄을 쌓는다. 지금 상태와 같으면 쓰지 않는다(멱등). 커밋은 부르는 쪽이 한다.

    Returns:
        ``{"as_done": 상태(as_production_state 꼴), "changed": 쓴 줄이 있나}``.
    """
    del db  # 같은 세션에 붙은 주문만 고친다 — 커밋 · 감사는 API 가 맡는다
    sd_now = order.structured_data if isinstance(order.structured_data, dict) else {}
    if (as_production_state(sd_now) is not None) == bool(done):
        return {"as_done": as_production_state(sd_now), "changed": False}
    sd = copy.deepcopy(sd_now)
    append_production_log(sd, done=bool(done), by=getattr(user, "name", "") or "", by_id=getattr(user, "id", None))
    order.structured_data = sd
    flag_modified(order, "structured_data")
    return {"as_done": as_production_state(sd), "changed": True}
