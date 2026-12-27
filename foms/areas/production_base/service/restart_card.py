"""바뀐 도면의 '다시 시작' 카드를 세울지 정하고, 옛 도면에 열려 있는 작업 기록을 멈춤으로 닫는다."""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional

from foms.areas.production_base.service import mark_crew as mc
from foms.areas.production_base.service.part_constants import (
    MARK_STATE_NEED,
    MARK_STATE_NONE,
)
from foms.areas.production_base.service.part_mark_rules import (
    ACTION_DONE,
    ACTION_JOIN,
    ACTION_TAKE,
    DECISION_APPLY,
    MarkDecision,
)

#: 카드 단추 글. '다시'와 '시작'은 줄이 바뀌어도 떨어지지 않게 붙는 빈칸으로 잇는다.
RESTART_TEXT = "도면이 바뀌었어요 — 다시" + chr(0xA0) + "시작"

#: 여기서 닫은 줄의 이벤트에 적는 ``via``. 바뀐 기록이 사람이 직접 끝낸 줄과 가른다.
VIA_RESTART = "restart"

#: 여기서 닫은 줄을 화면에서 부르는 말. 끝낸 것이 아니라 멈춘 것이라 '완료'라고 적지 않는다.
STOP_WORD = "작업 멈춤"

#: 새 도면에서 누르면 옛 줄도 닫는 동작. 늦게 누르면 서버가 시작과 같이 작업을 서로 바꾸므로 둘 다 둔다.
RESTART_ACTIONS: tuple[str, ...] = (ACTION_TAKE, ACTION_JOIN)


def _slot(entry: dict[str, Any], successor: str = "") -> str:
    """옛 도면을 찾는 자리. 시트 신원이고, 없으면 이어받은 옛 key 로 만든 ``file:<옛 key>`` 다. ``part_board.replaced_info`` 와 같다."""
    return str(entry.get("sheet_id") or "") or (f"file:{successor}" if successor else "")


def old_held(order_id: int, entry: dict[str, Any], current_keys: Iterable[str], by_sheet: dict[tuple[int, str], list[Any]],
             part: str, user_id: Any, successor: str = "", *, anyone: bool = False) -> list[Any]:
    """같은 시트의 옛 도면에서 그 공정의 내 몫이 아직 작업 중인 줄. 없으면 빈 목록.

    Args:
        order_id: 주문 id.
        entry: 지금 확정 도면 항목.
        current_keys: 그 주문의 지금 확정 도면 key. 이 key 의 줄은 뺀다.
        by_sheet: :func:`~foms.areas.production_base.service.part_board_ctx.index_marks` 가 만든 시트 신원 사전.
        part: 공정 key.
        user_id: 보거나 누른 사람 id.
        successor: 직접 올린 파일 도면이 이어받은 옛 key. 없으면 빈 글.
        anyone: 참이면 누구 몫이든 작업 중인 줄을 모두 준다.
    """
    slot = _slot(entry, successor)
    if not slot or (user_id is None and not anyone):
        return []
    keys = {str(k) for k in current_keys}
    return [row for row in by_sheet.get((int(order_id), slot), [])
            if str(row.part) == part and str(row.drawing_key) not in keys and str(row.state or "") == MARK_STATE_NEED
            and (anyone or mc.share_of(mc.crew_of(row), user_id) == mc.SHARE_HELD)]


def stands(mark: Any, user_id: Any, old: list[Any]) -> bool:
    """'다시 시작' 카드를 세울지. 옛 도면에 내 몫이 작업 중이고, 새 도면은 미정이거나 작업 중이며 내가 아직 안 들어갔을 때다."""
    if not old:
        return False
    state = str(getattr(mark, "state", None) or MARK_STATE_NONE) if mark is not None else MARK_STATE_NONE
    return state in (MARK_STATE_NONE, MARK_STATE_NEED) and mc.share_of(mc.crew_of(mark), user_id) == mc.SHARE_NONE


def closing(order_id: int, rows: Iterable[Any], entry: dict[str, Any], current_keys: Iterable[str], part: str, user_id: int,
            user_name: Optional[str], now: datetime.datetime, successor: str = "", *,
            everyone: bool = False) -> list[tuple[Any, MarkDecision]]:
    """옛 도면 줄에서 열린 몫을 닫는 결정들 ``[(옛 줄, 결정)]``.

    Args:
        order_id: 주문 id.
        rows: 그 주문의 표시 줄 전부. 부르는 쪽이 잠근 뒤 읽은 것이어야 한다.
        entry: 누른 새 도면 항목.
        current_keys: 그 주문의 지금 확정 도면 key.
        part: 공정 key.
        user_id: 누른 사람 id.
        user_name: 누른 사람 이름.
        now: 쓰는 시각(UTC naive).
        successor: 직접 올린 파일 도면이 이어받은 옛 key.
        everyone: 거짓이면 누른 사람 몫만, 참이면 작업 중인 몫을 모두 닫는다. 새 도면에서 그 공정이 끝났을 때 참이다.
    """
    slot = _slot(entry, successor)
    same = [r for r in rows if (r.sheet_id and str(r.sheet_id) == slot) or f"file:{r.drawing_key}" == slot]
    return [(row, _stop(row, now, user_id, user_name, everyone=everyone))
            for row in old_held(order_id, entry, current_keys, {(int(order_id), slot): same}, part, user_id, successor,
                                anyone=everyone)]


def _stop(row: Any, now: datetime.datetime, user_id: Any = None, user_name: Optional[str] = None, *,
          everyone: bool = True) -> MarkDecision:
    """한 줄의 열린 몫을 멈춤(``stopped``)으로 닫는 결정. ``everyone`` 이 거짓이면 ``user_id`` 몫만 닫는다.

    완료 칸에는 누른 사람이 아니라 그 몫의 사람 이름을 적는다. 열린 몫이 남으면 줄은 작업 중이고, 모두 닫히면 완료다.
    """
    crew = mc.crew_of(row)
    for item in [m for m in crew if not mc.is_done(m) and (everyone or m.get("uid") == user_id)]:
        uid = item.get("uid")
        name = user_name if user_id is not None and uid == user_id else item.get("name")
        crew = mc.finish(crew, uid, by_uid=uid, by_name=name, now=now, stopped=True)
    summary = mc.summarize(crew) or {}
    return MarkDecision(DECISION_APPLY, target=summary.get("state") or MARK_STATE_NEED, action=ACTION_DONE, crew=tuple(crew))


def stopping(rows: Iterable[Any], keys: Iterable[str], now: datetime.datetime) -> list[tuple[Any, MarkDecision]]:
    """품목을 취소해 확정 도면에서 빠진 도면(``keys``)의 열린 몫을 모두 닫는 결정들 ``[(줄, 결정)]``.

    닫는 법은 :func:`closing` 의 ``everyone`` 과 같다. 이미 끝낸 몫과 작업 중이 아닌 줄은 건드리지 않는다. 쿼리하지 않으므로 부르는
    쪽이 잠근 뒤 읽은 줄을 넘긴다.
    """
    wanted = {str(k) for k in keys}
    return [(row, _stop(row, now)) for row in rows
            if str(row.drawing_key) in wanted and str(row.state or "") == MARK_STATE_NEED
            and any(not mc.is_done(m) for m in mc.crew_of(row))]
