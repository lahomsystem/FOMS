"""restart_card.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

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

#: 카드 단추 글 — 사장님이 물음 글에서 본 글 그대로(답 98). '다시 시작'은 붙인 칸(큰 글자에서 "… —" / "다시 시작"으로 꺾임 — [같이 작업]과 같은 꼴).
RESTART_TEXT = "도면이 바뀌었어요 — 다시" + chr(0xA0) + "시작"

#: 옛 줄을 닫은 표시 이벤트의 ``via``(바뀐 기록에서 다시 시작으로 닫은 줄을 가린다).
VIA_RESTART = "restart"

#: 다시 시작으로 닫은 옛 줄 · 그 사건의 낱말 — 옛 판 글 "옛 도면 작업 멈춤(오재단)" · 바뀐 기록 "오재단 작업 멈춤"(사장님 2026-12-02 답 196).
STOP_WORD = "작업 멈춤"

#: 다시 시작이 닫기를 거는 쓰기 — 새 도면 [<파트> 시작] · [<파트> 같이 작업](늦게 누르면 서버가 시작 ↔ 같이 작업으로 넘긴다).
RESTART_ACTIONS: tuple[str, ...] = (ACTION_TAKE, ACTION_JOIN)


def _slot(entry: dict[str, Any], successor: str = "") -> str:
    """바뀐 도면 짝을 찾는 자리 — 시트 신원, 없으면 파일 이어받기 ``file:<옛 key>``(``part_board.replaced_info`` 와 같은 자리)."""
    return str(entry.get("sheet_id") or "") or (f"file:{successor}" if successor else "")


def old_held(order_id: int, entry: dict[str, Any], current_keys: Iterable[str], by_sheet: dict[tuple[int, str], list[Any]],
             part: str, user_id: Any, successor: str = "", *, anyone: bool = False) -> list[Any]:
    """같은 시트 옛 key 줄 가운데 그 파트 · 내 몫이 아직 작업 중인 줄(``anyone`` 이면 누구 몫이든 작업 중인 줄 — 답 195 ②).

    Args:
        order_id: 주문 id.
        entry: 지금 확정 도면 항목.
        current_keys: 그 주문 지금 확정 도면 key 들(옛 key 만 본다).
        by_sheet: :func:`~foms.services.production.part_board_ctx.index_marks` 의 시트 신원 사전.
        part: 파트 key.
        user_id: 보는(누른) 사람 id.
        successor: 파일 도면이 이어받은 옛 key(없으면 빈 글).
        anyone: 참이면 사람을 안 가린다(작업 중인 옛 줄 전부).

    Returns:
        표시 줄 목록(없으면 빈 목록).
    """
    slot = _slot(entry, successor)
    if not slot or (user_id is None and not anyone):
        return []
    keys = {str(k) for k in current_keys}
    return [row for row in by_sheet.get((int(order_id), slot), [])
            if str(row.part) == part and str(row.drawing_key) not in keys and str(row.state or "") == MARK_STATE_NEED
            and (anyone or mc.share_of(mc.crew_of(row), user_id) == mc.SHARE_HELD)]


def stands(mark: Any, user_id: Any, old: list[Any]) -> bool:
    """'다시 시작' 카드가 서는지 — 옛 줄 내 몫이 작업 중(``old``)이고 새 도면 줄이 미정 · 작업 중이며 내가 그 목록에 없다."""
    if not old:
        return False
    state = str(getattr(mark, "state", None) or MARK_STATE_NONE) if mark is not None else MARK_STATE_NONE
    return state in (MARK_STATE_NONE, MARK_STATE_NEED) and mc.share_of(mc.crew_of(mark), user_id) == mc.SHARE_NONE


def closing(order_id: int, rows: Iterable[Any], entry: dict[str, Any], current_keys: Iterable[str], part: str, user_id: int,
            user_name: Optional[str], now: datetime.datetime, successor: str = "", *,
            everyone: bool = False) -> list[tuple[Any, MarkDecision]]:
    """옛 줄 몫을 완료로 닫는 결정들 — ``[(옛 줄, 결정)]``. 같이 하던 사람이 남으면 줄은 작업 중, 모두 끝났으면 완료.

    Args:
        order_id: 주문 id.
        rows: 그 주문 표시 줄 전부(쓰기 몸통이 잠금 아래 이미 읽은 것).
        entry: 누른 새 도면 항목.
        current_keys: 그 주문 지금 확정 도면 key 들.
        part · user_id · user_name · now: 파트 · 누른 사람 · 쓰는 시각(UTC naive).
        successor: 파일 도면이 이어받은 옛 key.
        everyone: 거짓 = 누른 사람 몫만(새 도면 시작 · 같이 작업), 참 = 작업 중인 몫 전부(새 도면 그 파트가 끝남 — 답 195 ②).
            몫마다 완료 칸 이름은 그 몫 사람(누른 사람 몫은 ``user_name``) · 표지 ``stopped``(멈춤 — 답 196).
    """
    slot = _slot(entry, successor)
    same = [r for r in rows if (r.sheet_id and str(r.sheet_id) == slot) or f"file:{r.drawing_key}" == slot]
    return [(row, _stop(row, now, user_id, user_name, everyone=everyone))
            for row in old_held(order_id, entry, current_keys, {(int(order_id), slot): same}, part, user_id, successor,
                                anyone=everyone)]


def _stop(row: Any, now: datetime.datetime, user_id: Any = None, user_name: Optional[str] = None, *,
          everyone: bool = True) -> MarkDecision:
    """한 줄의 열린 몫을 멈춤으로 닫는 결정 — ``everyone`` 이면 열린 몫 전부, 아니면 ``user_id`` 몫만. 완료 칸 이름은 그 몫 사람
    (``user_id`` 몫은 ``user_name``) · 표지 ``stopped``(답 196). 같이 하던 사람이 남으면 줄은 작업 중, 모두 끝났으면 완료."""
    crew = mc.crew_of(row)
    for item in [m for m in crew if not mc.is_done(m) and (everyone or m.get("uid") == user_id)]:
        uid = item.get("uid")
        name = user_name if user_id is not None and uid == user_id else item.get("name")
        crew = mc.finish(crew, uid, by_uid=uid, by_name=name, now=now, stopped=True)
    summary = mc.summarize(crew) or {}
    return MarkDecision(DECISION_APPLY, target=summary.get("state") or MARK_STATE_NEED, action=ACTION_DONE, crew=tuple(crew))


def stopping(rows: Iterable[Any], keys: Iterable[str], now: datetime.datetime) -> list[tuple[Any, MarkDecision]]:
    """확정 도면에서 빠진 장(``keys``)의 작업 중 줄에서 열린 몫을 모두 닫는 결정들 — ``[(줄, 결정)]``.

    품목 취소(사장님 2026-12-02 답 230 ① "취소할 때 '작업 중' 표시 닫기" — 질문 창 설명 "품목을 취소하면 그 도면의 열린 작업 기록을
    닫습니다(\"작업 멈춤\"으로 남음).")가 쓴다. 닫는 법 · 표지는 :func:`closing` 의 ``everyone`` 과 같다(몫마다 그 사람 이름 · ``stopped``).
    이미 끝낸 몫 · 다른 장 · 작업 중이 아닌 줄은 건드리지 않는다. 쿼리 0 — 부르는 쪽이 잠금 아래 읽은 줄을 넘긴다.
    """
    wanted = {str(k) for k in keys}
    return [(row, _stop(row, now)) for row in rows
            if str(row.drawing_key) in wanted and str(row.state or "") == MARK_STATE_NEED
            and any(not mc.is_done(m) for m in mc.crew_of(row))]
