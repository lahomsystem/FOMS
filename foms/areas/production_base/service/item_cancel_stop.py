"""item_cancel_stop.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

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
    """빠진 장(``keys``)의 열린 몫을 '작업 멈춤'으로 닫는다(같은 tx — 커밋은 부르는 쪽).

    Args:
        db: 세션(같은 tx — 주문 행은 잠겨 있다).
        order: 잠근 주문.
        keys: 이번 취소로 확정 도면에서 빠진 장 key 들.
        user: 취소한 사람(사건 ``by_name`` · 칸 ``updated_by`` — 바뀐 기록 줄 이름은 닫힌 몫 사람이다).
        now: 쓰는 시각(UTC naive, 없으면 지금).

    Returns:
        이번에 몫이 닫힌 사람 id(겹침 없이, 처음 나온 차례) — 현장 알람이 '작업하던 사람'으로 받는다(닫은 뒤에는 작업 중이 아니므로).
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
