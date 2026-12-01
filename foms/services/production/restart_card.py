"""'다시 시작' 카드 — 도면이 바뀌어도 작업하던 장이 '내 공정'에서 말없이 빠지지 않게(사장님 2026-12-01 답 98 · 104, rereview-1129b R3).

도면팀이 장을 고쳐 다시 보내면 새 key 라 표시 줄이 없고(``models.ProductionPartMark`` — "옛 key 줄은 이력으로 남는다"), 옛 key 줄은
작업 중 그대로 남는다. '내 공정'(:mod:`~foms.services.production.my_steps`) · 위 탭 숫자(``part_board_ctx.held_counts``)는 지금 확정 도면
key 로만 줄을 찾으므로 그 장이 빠졌고, 옛 줄은 닫히지 않아 [수정 제작] 뒤 "옛 도면으로 재단 중(…)"이 되살아났다.

* 카드가 서는 때(:func:`stands`): 같은 시트(마법사 시트 신원 — 없으면 파일 이어받기 ``drawing_fix.file_successor``)의 옛 key 줄 가운데
  **내 몫이 아직 작업 중**인 줄이 있고, 새 도면 줄이 미정 · 작업 중이며 내가 그 목록에 없을 때. 새 도면을 이미 시작했거나(보통 내 작업
  카드) 누가 끝냈으면 서지 않는다. 파트 계정 '내 공정'에만 선다 — 날짜 판 · 반장 · 관리자 · PC · 폰은 그대로(그 전까지 "옛 도면으로 재단
  중(오재단)"이 누가 하던 일인지 보인다).
* 누르면(몸 ``restart: true`` — [<파트> 시작] · [<파트> 같이 작업]과 같은 쓰기, :func:`closing`) 새 도면이 내 작업이 되고 같은 tx 에서 옛
  줄의 **내 몫만** 완료로 닫는다(답 104 "다시 시작하면 옛 기록 닫기"). 새 열 · 새 JSON 구조 없이 사람 목록의 완료 칸(``mark_crew.finish``)
  과 표시 이벤트(``action: 'done'`` · ``via: 'restart'``)로 적는다. 같이 하던 사람 몫은 그 사람이 자기 카드를 누를 때 닫힌다.

순수 계산 · 쿼리 0 — 부르는 쪽이 이미 읽은 표시 줄을 넘긴다.
"""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional

from foms.services.production import mark_crew as mc
from foms.services.production.part_constants import MARK_STATE_NEED, MARK_STATE_NONE
from foms.services.production.part_mark_rules import ACTION_DONE, ACTION_JOIN, ACTION_TAKE, DECISION_APPLY, MarkDecision

#: 카드 단추 글 — 사장님이 물음 글에서 본 글 그대로(답 98). '다시 시작'은 붙인 칸(큰 글자에서 "… —" / "다시 시작"으로 꺾임 — [같이 작업]과 같은 꼴).
RESTART_TEXT = "도면이 바뀌었어요 — 다시" + chr(0xA0) + "시작"
#: 옛 줄을 닫은 표시 이벤트의 ``via``(바뀐 기록에서 다시 시작으로 닫은 줄을 가린다).
VIA_RESTART = "restart"
#: 다시 시작이 닫기를 거는 쓰기 — 새 도면 [<파트> 시작] · [<파트> 같이 작업](늦게 누르면 서버가 시작 ↔ 같이 작업으로 넘긴다).
RESTART_ACTIONS: tuple[str, ...] = (ACTION_TAKE, ACTION_JOIN)


def _slot(entry: dict[str, Any], successor: str = "") -> str:
    """바뀐 도면 짝을 찾는 자리 — 시트 신원, 없으면 파일 이어받기 ``file:<옛 key>``(``part_board.replaced_info`` 와 같은 자리)."""
    return str(entry.get("sheet_id") or "") or (f"file:{successor}" if successor else "")


def old_held(order_id: int, entry: dict[str, Any], current_keys: Iterable[str], by_sheet: dict[tuple[int, str], list[Any]],
             part: str, user_id: Any, successor: str = "") -> list[Any]:
    """같은 시트 옛 key 줄 가운데 그 파트 · 내 몫이 아직 작업 중인 줄.

    Args:
        order_id: 주문 id.
        entry: 지금 확정 도면 항목.
        current_keys: 그 주문 지금 확정 도면 key 들(옛 key 만 본다).
        by_sheet: :func:`~foms.services.production.part_board_ctx.index_marks` 의 시트 신원 사전.
        part: 파트 key.
        user_id: 보는(누른) 사람 id.
        successor: 파일 도면이 이어받은 옛 key(없으면 빈 글).

    Returns:
        표시 줄 목록(없으면 빈 목록).
    """
    slot = _slot(entry, successor)
    if not slot or user_id is None:
        return []
    keys = {str(k) for k in current_keys}
    return [row for row in by_sheet.get((int(order_id), slot), [])
            if str(row.part) == part and str(row.drawing_key) not in keys and str(row.state or "") == MARK_STATE_NEED
            and mc.share_of(mc.crew_of(row), user_id) == mc.SHARE_HELD]


def stands(mark: Any, user_id: Any, old: list[Any]) -> bool:
    """'다시 시작' 카드가 서는지 — 옛 줄 내 몫이 작업 중(``old``)이고 새 도면 줄이 미정 · 작업 중이며 내가 그 목록에 없다."""
    if not old:
        return False
    state = str(getattr(mark, "state", None) or MARK_STATE_NONE) if mark is not None else MARK_STATE_NONE
    return state in (MARK_STATE_NONE, MARK_STATE_NEED) and mc.share_of(mc.crew_of(mark), user_id) == mc.SHARE_NONE


def closing(order_id: int, rows: Iterable[Any], entry: dict[str, Any], current_keys: Iterable[str], part: str, user_id: int,
            user_name: Optional[str], now: datetime.datetime, successor: str = "") -> list[tuple[Any, MarkDecision]]:
    """누른 사람의 옛 줄 몫을 완료로 닫는 결정들 — ``[(옛 줄, 결정)]``. 같이 하던 사람이 남으면 줄은 작업 중, 모두 끝났으면 완료.

    Args:
        order_id: 주문 id.
        rows: 그 주문 표시 줄 전부(쓰기 몸통이 잠금 아래 이미 읽은 것).
        entry: 누른 새 도면 항목.
        current_keys: 그 주문 지금 확정 도면 key 들.
        part · user_id · user_name · now: 파트 · 누른 사람 · 쓰는 시각(UTC naive).
        successor: 파일 도면이 이어받은 옛 key.
    """
    slot = _slot(entry, successor)
    same = [r for r in rows if (r.sheet_id and str(r.sheet_id) == slot) or f"file:{r.drawing_key}" == slot]
    out = []
    for row in old_held(order_id, entry, current_keys, {(int(order_id), slot): same}, part, user_id, successor):
        crew = mc.finish(mc.crew_of(row), user_id, by_uid=user_id, by_name=user_name, now=now)
        summary = mc.summarize(crew) or {}
        out.append((row, MarkDecision(DECISION_APPLY, target=summary.get("state") or MARK_STATE_NEED, action=ACTION_DONE,
                                      crew=tuple(crew))))
    return out


__all__ = ["RESTART_ACTIONS", "RESTART_TEXT", "VIA_RESTART", "closing", "old_held", "stands"]
