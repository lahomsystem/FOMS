"""작업 시트의 날짜 단추 — 나눠 시공 주문의 [12/16 제작 완료] · [12/16 완료 취소](설계서 2026-12-17-split-date-production §8-5 · §13).

나눔 주문(:func:`~foms.services.production.date_groups.date_groups` 가 둘 이상)이고 제작중 단계일 때만 단추 재료를 낸다. 나눔이
아니면 None 이라 시트는 지금 [제작 완료] 단추 그대로다(음성 대조군 §5). 쿼리 0 — 부르는 쪽이 넘긴 ``marks`` 만 쓴다.

* 아직 안 끝난 날: [12/16 제작 완료] — 그 날 완료에 드는 도면(``need_keys``)의 공정이 다 끝나야 파랗다. 아니면 회색 + 까닭
  ("12/16 제품에 미완료가 있어요 — 재단 1장 · …", 날짜 완료 API 거절 글과 같은 함수).
* 끝난 날(표지가 살아 있음): [12/16 완료 취소] — 반장 · 관리자만(사장님 2026-12-16 §13-1, API 403 과 같은 함수).
"""

from __future__ import annotations

from typing import Any, Iterable, Optional

from foms.services.production.date_complete import _left_message, day_label
from foms.services.production.date_groups import DateGroup, date_done_map, group_complete_state
from foms.services.production.part_access import can_revert_completed

__all__ = ["date_sheet_view"]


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
