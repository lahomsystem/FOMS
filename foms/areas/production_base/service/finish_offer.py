"""검수 카드에 [제작 완료] 단추를 보일지, 누르면 뜰 창에 무엇을 쓸지 정한다."""

from __future__ import annotations

from typing import Any, Iterable, Optional

from foms.areas.production_base.service.date_groups import (
    DateGroup,
    group_for_day,
    ready_day,
)
from foms.areas.production_base.service.factory_home import (
    factory_finished,
    factory_offer,
)
from foms.areas.production_base.service.part_access import (
    VIEW_PART,
    can_finish_factory,
    part_account_parts,
    part_view_mode,
)
from foms.areas.production_base.service.part_constants import (
    PART_INSPECT,
    WORK_PART_KEYS,
)
from foms.areas.production_base.service.part_progress import part_done, sheet_keys
from foms.services.orders.drawing_factory import (
    factory_done_entry,
    has_second_factory,
    present_factories,
)


def is_inspect_account(user: Any) -> bool:
    """검수 파트 계정인지. 반장과 관리자는 작업 시트에 주문 전체 단추가 늘 있어 여기서 뺀다."""
    return part_view_mode(user) == VIEW_PART and PART_INSPECT in part_account_parts(user)


def steps_all_done(sd: Any, marks: Iterable[Any], *, factory: Optional[int] = None) -> bool:
    """일을 막는 공정(재단 · 조립 · 검수)이 모두 끝났는지. 아무 공정도 안 끝난 주문은 거짓이다."""
    marks = list(marks)
    return all(part_done(sd, marks, part, factory=factory) for part in WORK_PART_KEYS)


def card_finish(sd: Any, marks: Iterable[Any], user: Any, *, order_id: int,
                groups: Optional[list[DateGroup]] = None) -> Optional[dict[str, Any]]:
    """검수 카드에 보일 완료 단추의 창 재료. 보이지 않으면 None.

    한 공장 주문은 주문 전체 완료, 두 공장이 섞인 주문은 그 공장
    완료(:func:`~foms.areas.production_base.service.factory_home.factory_offer`),
    날짜를 나눈 주문에서 앞 날 묶음만 끝났으면 그날 완료를 준다. 마지막 날 묶음만 남으면 주문 전체 완료다.
    ``groups`` 는 지방 상차일까지 살핀 날짜 묶음이고, 없으면 날짜 완료를 묻지 않는다.
    """
    if not is_inspect_account(user):
        return None
    marks = list(marks)
    if has_second_factory(sd):
        for factory in present_factories(sd):
            if factory_done_entry(sd, factory) is None and can_finish_factory(user, factory) and factory_finished(sd, marks, factory):
                offer = factory_offer(sd, marks, factory, order_id=order_id)
                return {**offer, "run": f"{offer['label']} 제작 완료"}
        return None
    if not steps_all_done(sd, marks):
        return _date_offer(sd, marks, order_id, groups or [])
    return {"order_id": order_id, "factory": None, "sheets": len(sheet_keys(sd, marks)) or 1, "run": "제작 완료"}


def _date_offer(sd: Any, marks: list[Any], order_id: int, groups: list[DateGroup]) -> Optional[dict[str, Any]]:
    """날짜를 나눈 주문에서 다 끝난 앞 날 묶음의 완료 단추 재료. 없으면 None."""
    day = ready_day(sd, marks, groups=groups)
    group = group_for_day(sd, day, groups=groups) if day else None
    if group is None:
        return None
    label = f"{int(day[5:7])}/{int(day[8:10])}"
    return {"order_id": order_id, "factory": None, "date": day, "sheets": len(group.need_keys), "run": f"{label} 제작 완료"}
