"""생산 탭 'AS' 묶음 줄의 [AS 생산 완료] · [취소](2026-12-22 사장님 "AS도 생산에서 만들거나 자재를 챙겨야 되니깐 완료 버튼 하나는 만들어").

기록은 따로 칸을 두지 않고 AS 기록(``sd['shipment']['as_log']``)에 ``type="production"`` 한 줄씩 쌓는다(append-only) —
누가 · 언제 눌렀고 취소했는지가 AS 기록 화면에 그대로 남는다. 지금 상태 = 지금 회차(round) · 지금 접수 건(cycle_id)의
지워지지 않은 마지막 production 줄의 ``done``. 미결 판정으로 회차가 바뀌거나 새 접수 건이 열리면 다시 '아직'이 된다.
생산 완료를 누른 뒤에 새 AS 도면이 오면 그 도면으로 다시 만들어야 하므로 역시 '아직'이 된다(2026-12-24).
"""

from __future__ import annotations

import copy
from typing import Any, Optional

from sqlalchemy.orm.attributes import flag_modified

from foms.services.datetime_kst import format_datetime_kst, parse_iso_as_utc
from foms.services.orders.as_drawing import STATUS_CANCELLED, rounds
from foms.services.orders.as_drawing_sent import last_transfer
from foms.services.orders.as_log import append_production_log, current_as_cycle_id, current_as_round
from foms.services.orders.revision import execute_order_mutation
from foms.services.production.order_write_helpers import _request_hash, _scope_hash

PRODUCTION_LOG_TYPE = "production"
POLICY_AS_PRODUCTION_DONE = "PRODUCTION_AS_DONE"


def _log(sd: Any) -> list:
    shipment = sd.get("shipment") if isinstance(sd, dict) else None
    log = shipment.get("as_log") if isinstance(shipment, dict) else None
    return log if isinstance(log, list) else []


def _round_of(entry: dict) -> int:
    try:
        return int(entry.get("round") or 1)
    except (TypeError, ValueError):
        return 1


def _drawing_sent_after(sd: dict, done_ts: Any) -> bool:
    """생산 완료를 누른 시각 뒤에 보낸 AS 도면이 있는가. 시각을 못 읽으면 False(누른 완료를 그대로 둔다). 그만둔 차수는 뺀다."""
    done_at = parse_iso_as_utc(done_ts)
    if done_at is None:
        return False
    sent = (parse_iso_as_utc((last_transfer(r) or {}).get("at")) for r in rounds(sd) if r.get("status") != STATUS_CANCELLED)
    return any(at is not None and at > done_at for at in sent)


def as_production_state(sd: Any) -> Optional[dict[str, Any]]:
    """지금 회차 · 접수 건의 생산 완료 상태. 완료면 ``{"by", "ts", "at_text"}``(KST "MM/DD HH:MM"), 아니면 None. 쿼리 0.
    누른 뒤에 새 AS 도면이 왔으면 None(공장이 새 도면을 놓치지 않게)."""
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
    if _drawing_sent_after(sd, ts):
        return None
    return {"by": str(last.get("by") or ""), "ts": ts, "at_text": format_datetime_kst(ts, "%m/%d %H:%M") if ts else ""}


def with_production_done(sd_now: Any, user: Any, done: bool) -> Optional[dict[str, Any]]:
    """완료 · 취소 한 줄을 쌓은 새 사본. 지금 상태와 같으면 None(쓸 것 없음). 받은 값은 고치지 않는다."""
    sd_now = sd_now if isinstance(sd_now, dict) else {}
    if (as_production_state(sd_now) is not None) == bool(done):
        return None
    sd = copy.deepcopy(sd_now)
    append_production_log(sd, done=bool(done), by=getattr(user, "name", "") or "", by_id=getattr(user, "id", None))
    return sd


def set_as_production_done(db: Any, order: Any, user: Any, done: bool) -> dict[str, Any]:
    """생산 완료 · 완료 취소 한 줄을 쌓는다. 지금 상태와 같으면 쓰지 않는다(멱등 — 버전도 그대로). 커밋은 부르는 쪽이 한다.

    쓰기는 주문 쓰기 규칙대로 REV-00 ``execute_order_mutation`` 콜백 안에서만(행 잠금 · 버전 +1 · 영수증 — 공장 완료와 같은 길).

    Returns:
        ``{"as_done": 상태(as_production_state 꼴), "changed": 쓴 줄이 있나}``.

    Raises:
        RevisionError: 그사이 주문 행이 사라졌을 때.
    """
    if with_production_done(order.structured_data, user, done) is None:
        return {"as_done": as_production_state(order.structured_data), "changed": False}
    order_id = int(order.id)
    wrote: list[dict[str, Any]] = []

    def _mutate(_sess: Any, locked: list[Any]) -> dict[int, list[str]]:
        target = locked[0]
        sd = with_production_done(target.structured_data, user, done)  # 잠금 아래 최신 값으로 다시 본다
        if sd is not None:
            target.structured_data = sd
            flag_modified(target, "structured_data")
            wrote.append(sd)
        return {order_id: [f"ORDER_DETAIL:{order_id}", "ORDERS_INDEX"]}

    execute_order_mutation(db, actor_user_id=getattr(user, "id", None), policy_id=POLICY_AS_PRODUCTION_DONE, order_ids=[order_id],
                           scope_hash=_scope_hash(POLICY_AS_PRODUCTION_DONE, order_id), request_hash=_request_hash({"done": bool(done)}),
                           mutation=_mutate)
    return {"as_done": as_production_state(order.structured_data), "changed": bool(wrote)}
