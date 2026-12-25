"""제작 완료를 취소할 때 고른 도면의 검수만 미정으로 돌리고, 나머지 완료는 그대로 남긴다."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.service.marks_undo import Undo, undo_drawings
from foms.areas.production_base.service.part_constants import PART_INSPECT
from foms.areas.production_base.service.rework_sheets import (
    ReworkPick,
    ReworkRefusal,
    read_pick,
)

#: 표시 이벤트의 ``action`` 값과 공정 칸 이벤트의 ``trigger`` 값. 기록에만 쓰고, 도면 쓰기 API 는 이 값을 받지 않는다.
ACTION_UNCOMPLETE = "uncomplete"
TRIGGER_UNCOMPLETE = "uncomplete"

#: 미정으로 돌리는 공정.
UNDO_PARTS: tuple[str, ...] = (PART_INSPECT,)


def wants_pick(body: Any) -> bool:
    """요청 본문에 고른 도면(``keys``)이 있는지. 없거나 빈 목록이면 주문 전체의 완료를 취소한다."""
    return isinstance(body, dict) and isinstance(body.get("keys"), list) and bool(body.get("keys"))


def read_uncomplete_pick(user: Any, sd: Any, body: Any) -> ReworkPick:
    """고른 도면을 :func:`read_pick` 으로 검사한다.

    Raises:
        ReworkRefusal: 확정 도면이 없는 주문(400), 지금 확정 도면이 아님(409), 다른 공장 도면(403).
    """
    pick = read_pick(user, sd, {"keys": body.get("keys")})
    if not pick.entries:
        raise ReworkRefusal(409, "DRAWING_NOT_CURRENT", "도면이 없는 주문이에요. 화면을 다시 열어 주세요.")
    return pick


def apply_uncomplete_pick(db: Any, order: Any, sd: dict[str, Any], pick: ReworkPick, user: Any) -> None:
    """고른 도면의 검수를 미정으로 돌린다. 표시 줄과 이벤트는 DB 에 쓰고, 공정 칸과 공장 완료 표시는 ``sd`` 를 바로 고친다.

    ``sd`` 를 주문에 다시 넣는 일은 부르는 쪽이 한다.
    """
    undo_drawings(db, order, sd, Undo(entries=pick.entries, factories=pick.factories, parts=UNDO_PARTS,
                                      action=ACTION_UNCOMPLETE, trigger=TRIGGER_UNCOMPLETE), user)
