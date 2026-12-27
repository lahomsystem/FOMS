"""'작업 중' 탭. 누가 어느 도면을 작업 중인지 파트 · 사람으로 묶고, 아무도 안 고른 도면은 '미정'으로 센다.

DB 는 읽지 않는다. 표시 줄과 판 맥락은 부르는 쪽이 만들어 넘긴다.
"""

from __future__ import annotations

import datetime
from itertools import product
from typing import Any, Callable, Optional

from foms.areas.production_base.service import mark_crew as mc
from foms.areas.production_base.service import part_board as pb
from foms.areas.production_base.service.part_board_ctx import for_part
from foms.areas.production_base.service.part_constants import (
    MARK_STATE_NEED,
    MARK_STATE_NONE,
    PRODUCTION_PART_LABELS,
    WORK_PART_KEYS,
)
from foms.areas.production_floor.service.my_steps import (
    Sheet,
    sheets_in_order,
    strip_key,
)

#: 파트 칩 '전체' 열쇠 · 글.
CREW_ALL = "all"
CREW_ALL_LABEL = "전체"


def crew_part(requested: Any) -> str:
    """주소 ``?part=`` → 고른 파트 key 또는 ``all``(모르는 값 · 없음)."""
    text = str(requested or "").strip().lower()
    return text if text in WORK_PART_KEYS else CREW_ALL


def _card(sheet: Sheet, ctx: dict[str, Any], part: str, today: datetime.date) -> dict[str, Any]:
    """카드 한 장. 시공일 순으로 세우므로 엣지 카드도 "같은 색 N장" 묶음은 없고 색 이름표만 붙는다."""
    card = pb.build_card(sheet.row, sheet.entry, sheet.position, ctx["slots"], ctx)
    card.update(part=part, part_label=PRODUCTION_PART_LABELS[part], day_key=strip_key(sheet.row, today, str(sheet.entry["key"])))
    return card


def _picked_by(sheet: Sheet, ctx: dict[str, Any], part: str) -> Optional[list[dict[str, Any]]]:
    """이 장 · 이 파트에서 아직 작업 중인 사람들. 아무도 안 골랐으면(미정) None, 다 끝냈으면 빈 목록."""
    oid = int(sheet.row["id"])
    mark = ctx["slots"].get((oid, str(sheet.entry["key"]), part))
    state = str(getattr(mark, "state", None) or MARK_STATE_NONE)
    if state == MARK_STATE_NONE and not (ctx["hands"].get(oid) or {}).get(part):
        return None
    return [m for m in mc.crew_of(mark) if not mc.is_done(m)] if state == MARK_STATE_NEED else []


class _People:
    """사람 묶음. 같은 이름이라도 사람이 다르면 따로 묶는다."""

    def __init__(self) -> None:
        self._groups: dict[tuple[int, str, int], dict[str, Any]] = {}

    def add(self, part: str, members: list[dict[str, Any]], card: dict[str, Any]) -> None:
        """같이 작업하는 장이면 아직 안 끝낸 사람 모두의 묶음에 같은 카드를 넣는다."""
        for member in members:
            name, uid = str(member.get("name") or "").strip(), member.get("uid")
            group = self._groups.setdefault((WORK_PART_KEYS.index(part), name, uid if isinstance(uid, int) else -1),
                                            {"name": name, "part": part, "part_label": PRODUCTION_PART_LABELS[part], "cards": []})
            group["cards"].append(card)

    def in_order(self) -> list[dict[str, Any]]:
        """파트 · 이름 · 사람 번호 순."""
        return [self._groups[key] for key in sorted(self._groups)]


def _part_chips(href: Callable[[str], str]) -> list[dict[str, str]]:
    return [{"key": CREW_ALL, "label": CREW_ALL_LABEL, "href": href(CREW_ALL)},
            *({"key": p, "label": PRODUCTION_PART_LABELS[p], "href": href(p)} for p in WORK_PART_KEYS)]


def build_crew(user: Any, rows: list[dict[str, Any]], ctx: dict[str, Any], *, part: Any, today: datetime.date,
               href: Callable[[str], str], cap: Optional[int] = None) -> dict[str, Any]:
    """'작업 중' 탭 재료.

    Args:
        user: 보는 사람(반장 · 관리자 · 읽기 전용).
        rows: 카드를 만들 줄(``part_board_ctx.card_rows``).
        ctx: 그 줄로 만든 판 맥락(``part_board_ctx.board_ctx``).
        part: 주소 ``?part=``(:func:`crew_part` 로 읽는다).
        today: KST 오늘.
        href: 파트 칩 주소 만들기(파트 열쇠 또는 ``all`` → 주소).
        cap: 카드 상한(없으면 판과 같다).

    Returns:
        ``{part, parts: [{key, label, href}], people: [{name, part, part_label, cards}], hidden,
        none: {counts: {파트: n}, cards: [카드] 또는 None, hidden}}``. ``hidden`` 은 상한에 밀린 장 수, ``none`` 은 미정.
    """
    cap = pb.PART_BOARD_CARD_CAP if cap is None else cap
    picked = crew_part(part)
    part_ctx = {p: for_part(ctx, user, p) for p in WORK_PART_KEYS}
    people = _People()
    unpicked: dict[str, list[Sheet]] = {p: [] for p in WORK_PART_KEYS}
    built = hidden = 0
    for sheet, p in product(sheets_in_order(rows, ctx), WORK_PART_KEYS):
        members = _picked_by(sheet, ctx, p)
        if members is None:
            unpicked[p].append(sheet)
        elif not members or picked not in (CREW_ALL, p):
            continue
        elif built >= cap:
            hidden += 1
        else:
            built += 1
            people.add(p, members, _card(sheet, part_ctx[p], p, today))
    none = {"counts": {p: len(sheets) for p, sheets in unpicked.items()}, "cards": None, "hidden": 0}
    if picked != CREW_ALL:
        none["cards"] = [_card(sheet, part_ctx[picked], picked, today) for sheet in unpicked[picked][:cap]]
        none["hidden"] = max(0, len(unpicked[picked]) - cap)
    return {"part": picked, "parts": _part_chips(href), "people": people.in_order(), "hidden": hidden, "none": none}
