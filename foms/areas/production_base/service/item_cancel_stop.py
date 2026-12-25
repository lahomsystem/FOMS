"""품목 취소로 빠진 도면에서 하던 작업을 멈춤으로 닫는다."""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional

from foms.areas.production_base.service import mark_crew as mc
from foms.areas.production_base.service.part_mark_rules import ACTION_DONE
from foms.areas.production_base.service.part_mark_write import flush_writes, plan_write
from foms.areas.production_base.service.part_marks_query import order_marks
from foms.areas.production_base.service.restart_card import VIA_RESTART, stopping
from foms.services.datetime_kst import now_utc_naive


def stop_excluded_sheets(db: Any, order: Any, keys: Iterable[str], user: Any,
                         now: Optional[datetime.datetime] = None) -> list[int]:
    """빠진 도면(``keys``)에서 아직 안 끝난 작업을 '작업 멈춤'으로 닫고, 닫힌 사람 id 를 돌려준다. 커밋은 부르는 쪽이 한다.

    닫은 뒤에는 작업 중인 사람으로 잡히지 않으므로, 현장 알람은 이 id 로 누구에게 알릴지 안다. ``order`` 는 잠근 주문,
    ``user`` 는 취소한 사람이고, ``now`` 는 UTC naive 다.
    """
    wanted = sorted({str(k) for k in keys if k})
    if not wanted:
        return []
    now = now or now_utc_naive()
    writes, stopped = [], []
    for row, decision in stopping(order_marks(db, int(order.id)), wanted, now):
        write = plan_write(order, {"key": row.drawing_key, "sheet_id": row.sheet_id}, row, part=str(row.part),
                           target=decision.target, user=user, action=ACTION_DONE, override=False, decision=decision, now=now)
        write.event["payload"]["via"] = VIA_RESTART
        writes.append(write)
        open_before = {m.get("uid") for m in mc.crew_of(row) if not mc.is_done(m)}
        stopped += [m["uid"] for m in decision.crew if mc.is_stopped(m) and m.get("uid") in open_before
                    and isinstance(m.get("uid"), int) and m["uid"] not in stopped]
    flush_writes(db, writes)
    return stopped
