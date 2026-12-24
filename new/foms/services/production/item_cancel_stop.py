"""품목 취소로 확정 도면에서 빠진 장의 열린 '작업 중' 기록 닫기(사장님 2026-12-02 답 230 ①, 글자 그대로 "취소할 때 '작업 중' 표시 닫기" —
질문 창 설명 "품목을 취소하면 그 도면의 열린 작업 기록을 닫습니다(\"작업 멈춤\"으로 남음).").

확정 뒤 품목 하나를 취소하면(``foms/api/drawing/erp_orders_item_cancel.py``) 그 품목에 묶인 장이 확정 도면에서 빠져 판 · '내 공정' ·
'작업 중' 탭에서 카드가 사라진다. 그 장에 걸린 표시 줄은 열린 채 남아 표시 줄을 사람으로 세는 곳(관리자가 사람의 공장을 바꿀 때
"작업 중인 장이 n장")에 유령으로 셌고, 바뀐 기록은 시작만 있고 끝이 없었다.

닫는 법 · 글은 도면이 바뀌어 옛 줄을 닫을 때와 같다(:func:`~foms.services.production.restart_card.stopping` — 몫마다 그 사람 이름 · 표지
``stopped``, 사건 ``PRODUCTION_PART_MARKED`` ``action: 'done'`` · ``via: 'restart'`` → 바뀐 기록 "김재단 작업 멈춤", 답 196). 취소와 같은
tx(주문 행은 이미 잠겨 있다) · 표마다 쓰기 한 번(:func:`~foms.services.production.part_mark_write.flush_writes`). 다른 장 · 이미 끝낸 몫은
건드리지 않는다. 빠지는 장이 없으면 쿼리 0.
"""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional

from foms.services.datetime_kst import now_utc_naive
from foms.services.production import mark_crew as mc
from foms.services.production.part_mark_rules import ACTION_DONE
from foms.services.production.part_mark_write import flush_writes, plan_write
from foms.services.production.part_marks_query import order_marks
from foms.services.production.restart_card import VIA_RESTART, stopping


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


__all__ = ["stop_excluded_sheets"]
