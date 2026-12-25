"""finish_offer.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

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
    """검수 파트 계정인지(반장 · 관리자 아님 — 그 둘은 작업 시트 주문 전체 단추가 늘 있다)."""
    return part_view_mode(user) == VIEW_PART and PART_INSPECT in part_account_parts(user)


def steps_all_done(sd: Any, marks: Iterable[Any], *, factory: Optional[int] = None) -> bool:
    """일을 막는 공정(재단 · 조립 · 검수 — 엣지는 보기만)이 실제로 모두 완료인지(카드 · 손 체크 섞여도 된다). 아무 공정도 안 끝난 주문은 거짓."""
    marks = list(marks)
    return all(part_done(sd, marks, part, factory=factory) for part in WORK_PART_KEYS)


def card_finish(sd: Any, marks: Iterable[Any], user: Any, *, order_id: int,
                groups: Optional[list[DateGroup]] = None) -> Optional[dict[str, Any]]:
    """검수 카드에 [제작 완료] · [N공장 제작 완료]를 보일지 — 보이면 창 재료, 아니면 None.

    Returns:
        한 공장 주문 = ``{order_id, factory: None, sheets, run: "제작 완료"}`` (``sheets`` = 창 글 "도면 N장이 모두 완료됐어요").
        섞인 주문 = :func:`~foms.services.production.factory_home.factory_offer` + ``run: "2공장 제작 완료"``(공장 완료 API 로 보낸다).
        나눔 주문(설계서 2026-12-17 §8-2)에서 주문 통째로는 아직이고 앞 날 묶음이 다 끝났으면 ``{…, date, run: "12/16 제작 완료"}``
        (날짜 완료 API 로 보낸다). 마지막 날 묶음만 남으면 지금처럼 주문 통째 [제작 완료]다. ``groups`` = 지방 상차일까지 본
        묶음(:func:`~foms.services.production.date_groups.order_date_groups` — 날짜 완료 API 와 같은 판정, 없으면 날짜 묻기 없음).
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
    """나눔 주문의 앞 날 묶음 [12/16 제작 완료] 재료 — 나눔이 아니거나 끝난 앞 날 묶음이 없으면 None(지금 그대로)."""
    day = ready_day(sd, marks, groups=groups)
    group = group_for_day(sd, day, groups=groups) if day else None
    if group is None:
        return None
    label = f"{int(day[5:7])}/{int(day[8:10])}"
    return {"order_id": order_id, "factory": None, "date": day, "sheets": len(group.need_keys), "run": f"{label} 제작 완료"}
