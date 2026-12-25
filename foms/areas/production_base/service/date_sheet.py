"""date_sheet.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any, Iterable, Optional

from foms.areas.production_base.service.date_complete import _left_message, day_label
from foms.areas.production_base.service.date_groups import (
    DateGroup,
    date_done_map,
    group_complete_state,
)
from foms.areas.production_base.service.part_access import can_revert_completed


def date_sheet_view(sd: Any, marks: Iterable[Any], user: Any, *, stage_label: str,
                    groups: list[DateGroup]) -> Optional[dict[str, Any]]:
    """``{'buttons': [{day, done, label, ready, why}]}`` — 나눔 주문이 아니면 None, 제작중이 아니면 단추 없는 dict.

    ``groups`` = 지방 상차일까지 본 묶음(:func:`~foms.services.production.date_groups.order_date_groups` — 날짜 완료 API 와 같은 판정).
    """
    if not groups:
        return None
    view: dict[str, Any] = {"buttons": []}
    if stage_label != "제작중":
        return view
    marks = list(marks)
    alive = date_done_map(sd, groups=groups)
    revert = can_revert_completed(user)
    for group in groups:
        label = day_label(group.day)
        if alive.get(group.day):
            if revert:
                view["buttons"].append({"day": group.day, "done": False, "label": f"{label} 완료 취소", "ready": True, "why": ""})
            continue
        state = group_complete_state(sd, marks, group)
        view["buttons"].append({"day": group.day, "done": True, "label": f"{label} 제작 완료", "ready": bool(state["ready"]),
                                "why": "" if state["ready"] else _left_message(group.day, state)})
    return view
