"""보는 사람의 공장과 도면의 공장을 견줘, 남의 공장 도면을 막고 어떻게 보일지 정한다."""

from __future__ import annotations

from typing import Any, Iterable, Optional

from foms.areas.production_base.service import mark_crew as mc
from foms.areas.production_base.service.factory_constants import (
    DEFAULT_FACTORY,
    FACTORIES,
    FACTORY_2,
    factory_label,
    normalize_factory,
)
from foms.areas.production_base.service.part_access import (
    VIEW_ADMIN,
    VIEW_SUB,
    can_write_sheet,
    part_view_mode,
    user_factory,
    writable_factories,
)
from foms.areas.production_base.service.part_constants import (
    PRODUCTION_PART_LABELS,
    basic_word,
)
from foms.areas.production_base.service.part_mark_gates import Gate
from foms.areas.production_base.service.part_mark_rules import ACTION_RELEASE
from foms.services.orders.drawing_factory import (
    has_second_factory,
    present_factories,
    sheet_factory,
)

OTHER_FACTORY = "OTHER_FACTORY"


def other_factory_note(factory: Any) -> str:
    """남의 공장 카드를 누르면 뜨는 글("2공장에서 작업하는 도면이에요.")."""
    return f"{factory_label(factory)}에서 작업하는 도면이에요."


def other_factory_message(factory: Any) -> str:
    """쓰기 거절(403 ``OTHER_FACTORY``) 글. 오래 열어 둔 화면은 옮겨 간 도면을 아직 내 것으로 보이므로 다시 받으라는 안내를 붙인다."""
    return f"{other_factory_note(factory)} [다시 받기]를 눌러 주세요."


def factory_gate(user: Any, sd: Any, entry: dict[str, Any], *, action: str, row: Any = None) -> Optional[Gate]:
    """남의 공장 도면 쓰기를 403 으로 막는다. 관리자는 두 공장, 파트 계정과 반장은 자기 공장만 쓸 수 있다.

    ``row`` 는 그 도면 · 그 파트의 표시 줄이다. 내가 작업 중인 도면이 다른 공장으로 옮겨 갔을 때 시작 취소는 할 수 있게 둔다.
    """
    factory = sheet_factory(sd, entry)
    if can_write_sheet(user, factory):
        return None
    me = getattr(user, "id", None)
    if action == ACTION_RELEASE and row is not None and mc.find(mc.crew_of(row), me) is not None:
        return None
    return Gate(403, OTHER_FACTORY, other_factory_message(factory), {"factory": factory})


def order_factory_gate(user: Any, sd: Any) -> Optional[Gate]:
    """주문의 도면이 모두 남의 공장 것이면 공정 칸 쓰기를 403 으로 막는다. 내 공장 도면이 하나라도 있거나 도면이 없으면 None."""
    present = present_factories(sd)
    if not present or any(can_write_sheet(user, f) for f in present):
        return None
    return Gate(403, OTHER_FACTORY, other_factory_message(present[0]), {"factory": present[0]})


def order_elsewhere(user: Any, sd: Any) -> Optional[dict[str, str]]:
    """'내 공정' 줄과 작업판의 [<공정> 완료] 자리에 넣을 막힘 글. 판정은 :func:`order_factory_gate` 와 같다."""
    gate = order_factory_gate(user, sd)
    if gate is None:
        return None
    factory = gate.extra["factory"]
    return {"kind": "elsewhere", "text": elsewhere_chip(factory), "why": other_factory_note(factory), "code": OTHER_FACTORY}


def steps_factory_note(user: Any, sd: Any) -> Optional[str]:
    """도면이 모두 남의 공장인 주문에서 공정 칸을 읽기 전용으로 두는 까닭 글(아니면 None).

    누른 뒤에 거절되지 않도록 공정 API(:func:`order_factory_gate`)와 같은 판정을 화면에서 먼저 본다. 관리자는 두 공장을 보므로 늘
    None 이고, 공정 칸을 못 쓰는 다른 계정은 ``steps_lock`` 이 먼저 막는다.
    """
    if part_view_mode(user) != VIEW_SUB:
        return None
    gate = order_factory_gate(user, sd)
    return other_factory_note(gate.extra["factory"]) if gate is not None else None


def elsewhere_chip(factory: Any) -> str:
    """남의 공장 칩 글("2공장 작업")."""
    return f"{factory_label(factory)} 작업"


def board_factory(user: Any, requested: Any = None) -> int:
    """작업판에서 볼 공장. 관리자는 고른 공장(없거나 모르는 값이면 계정 값 또는 1공장), 그 밖은 계정 공장(비면 1공장)."""
    if part_view_mode(user) == VIEW_ADMIN:
        try:
            picked = normalize_factory(requested)
        except ValueError:
            picked = None
        if picked is not None:
            return picked
    return user_factory(user)


def home_factory(user: Any) -> Optional[int]:
    """첫 화면 줄을 공장으로 묶어 볼 사람의 공장. 한 공장만 쓰는 계정이면 그 공장, 두 공장을 합쳐 보면 None."""
    mine = writable_factories(user)
    return mine[0] if len(mine) == 1 else None


def viewer_first(sd: Any, entries: Iterable[dict[str, Any]], user: Any) -> list[dict[str, Any]]:
    """한 주문의 도면을 보는 사람 공장 것부터 놓는다. 같은 공장 안의 차례는 그대로고, 두 공장을 합쳐 보면 바꾸지 않는다."""
    rows = list(entries)
    mine = home_factory(user) if user is not None else None
    if mine is None:
        return rows
    return sorted(rows, key=lambda entry: sheet_factory(sd, entry) != mine)


def scene_on(sds: Iterable[Any], viewer: Optional[int]) -> bool:
    """2공장 화면을 켤지. 보는 공장이 2공장이거나, 읽은 주문에 2공장 도면이 하나라도 있으면 켠다."""
    return viewer == FACTORY_2 or any(has_second_factory(sd) for sd in sds)


def other_factories(viewer: int) -> tuple[int, ...]:
    """보는 공장이 아닌 공장들(화면 순서)."""
    return tuple(f for f in FACTORIES if f != (viewer if viewer in FACTORIES else DEFAULT_FACTORY))


def elsewhere_head(factory: int, count: int) -> str:
    """남의 공장 카드 묶음 머리("2공장 작업 4장")."""
    return f"{factory_label(factory)} 작업 {count}장"


def elsewhere_line(part: str, state: str, *, picked: Optional[str], done: Optional[str],
                   hand: Optional[dict[str, Any]] = None) -> str:
    """남의 공장 카드에 놓을 한 줄 — 누가 작업 중인지, 누가 완료했는지, 담당이 누구인지.

    ``state`` 는 카드 상태(none · need · basic · done · hand), ``picked`` · ``done`` 은 작업하는 사람과 완료한 사람의 이름 줄,
    ``hand`` 는 손으로 체크한 공정 칸(:func:`~foms.areas.production_base.service.part_card_state.hand_cell`)이다.
    """
    if state == "hand" and hand:
        return str(hand["text"])
    if state == "need":
        return f"{picked} 작업 중" if picked else "작업 중"
    if state in ("done", "basic"):
        head = f"{PRODUCTION_PART_LABELS[part]} 완료" if state == "done" else basic_word(part)
        return f"{head} · {done}" if done else head
    return "미정"


def elsewhere_info(card: dict[str, Any], part: str, factory: int, row: Any = None) -> dict[str, str]:
    """남의 공장 카드의 칩 · 한 줄 글 · 누르면 뜨는 글.

    칩은 "2공장"으로만 쓴다. 바로 뒤에 "… 작업 중"이 와서 겹말이 되기 때문이다. ``row`` 를 주면 작업하는 사람을 모두 적고,
    안 주면 카드의 이름 칸 하나만 쓴다.
    """
    crew = mc.crew_of(row) if row is not None else []
    picked = mc.name_line(mc.names(crew)) or card.get("picked_by_name")
    done = mc.name_line(mc.done_names(crew)) or card.get("done_by_name")
    return {"factory": str(factory), "chip": factory_label(factory),
            "text": elsewhere_line(part, card["state"], picked=picked, done=done, hand=card.get("hand")),
            "why": other_factory_note(factory)}
