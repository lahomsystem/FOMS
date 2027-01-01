"""시공 시간을 주문 칸에 맞춰 적는다."""

from __future__ import annotations

import copy
from typing import Any

from sqlalchemy import inspect, select


def _times(sd: Any) -> tuple[str, str]:
    """``(일정 시간, 출고 시간)`` 을 앞뒤 공백 없이 돌려준다."""
    if not isinstance(sd, dict):
        return "", ""
    schedule = sd.get("schedule") if isinstance(sd.get("schedule"), dict) else {}
    cons = schedule.get("construction") if isinstance(schedule.get("construction"), dict) else {}
    shipment = sd.get("shipment") if isinstance(sd.get("shipment"), dict) else {}
    return str(cons.get("time") or "").strip(), str(shipment.get("construction_time") or "").strip()


def mirrored_construction_time(old_sd: Any, new_sd: Any) -> tuple[str, str] | None:
    """맞출 값을 정한다. 고칠 것이 없으면 None, 있으면 ``(대상 칸, 값)`` — 대상은 'schedule' 또는 'shipment'."""
    new_c, new_s = _times(new_sd)
    if new_c == new_s:
        return None
    old_c, old_s = _times(old_sd)
    c_changed, s_changed = new_c != old_c, new_s != old_s
    if s_changed and not c_changed:
        return "schedule", new_s
    if c_changed and not s_changed:
        return "shipment", new_c
    # 둘 다 바뀌었거나(새 주문 등) 둘 다 그대로인데 어긋나 있으면(옛 데이터) 빈 칸만 채운다.
    # 둘 다 값이 있으면 일부러 넣은 값이니 건드리지 않는다.
    if not new_c:
        return "schedule", new_s
    if not new_s:
        return "shipment", new_c
    return None


def mirror_construction_time(order: Any, session: Any = None) -> bool:
    """flush 직전 주문의 시공시간 두 칸을 맞춘다. 고쳤으면 True.

    옛 값은 DB 에 저장된 값을 직접 읽는다 — JSON 칸은 통째 대입하면 SQLAlchemy 속성 기록에 옛 값이 남지 않는다.
    """
    new_sd = getattr(order, "structured_data", None)
    if not isinstance(new_sd, dict):
        return False
    new_c, new_s = _times(new_sd)
    if new_c == new_s:  # 이미 같으면 DB 를 읽지 않는다(대부분의 저장)
        return False
    old_sd: Any = {}
    order_id = getattr(order, "id", None)
    if order_id is not None and session is not None:
        table = type(order).__table__
        stored = select(table.c.structured_data).where(table.c.id == order_id)
        if inspect(order).attrs.structured_data.history.has_changes():
            row = session.connection().execute(stored).first()
            old_sd = row[0] if row else {}
        else:
            # 문서를 고치지 않은 저장은 읽은 지 오래된 문서를 들고 있을 수 있다. 그사이 저장된 것을
            # 되돌리지 않도록, 잠그고 다시 읽은 문서 위에서 두 칸만 맞춘다.
            row = session.connection().execute(stored.with_for_update()).first()
            old_sd = new_sd = row[0] if row else {}
    decision = mirrored_construction_time(old_sd, new_sd)
    if decision is None:
        return False
    target, value = decision
    sd = copy.deepcopy(new_sd)
    if target == "schedule":
        if not isinstance(sd.get("schedule"), dict):
            sd["schedule"] = {}
        if not isinstance(sd["schedule"].get("construction"), dict):
            sd["schedule"]["construction"] = {}
        sd["schedule"]["construction"]["time"] = value
    else:
        if not isinstance(sd.get("shipment"), dict):
            sd["shipment"] = {}
        sd["shipment"]["construction_time"] = value
    order.structured_data = sd  # 새 dict 를 통째 대입 — SQLAlchemy 가 바뀐 값으로 본다
    return True
