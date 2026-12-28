"""검수 파트 계정의 제작 완료 길 — 도면 카드 [제작 완료] · 작업 시트 [제작 완료](사장님 2026-11-29 답 63 "두 곳 다", UI 다시 평가 R1 ·
운영 시뮬 걸림 ①).

검수 마지막 장 창에서 [검수 완료]만 고르거나 "제작 완료할까요?"에서 [나중에]를 누르면 검수 직원에게 그 주문을 제작 완료할 길이 없었다
(작업 시트 주문 전체 단추는 반장 · 관리자만 — 답 46, 완료 카드는 [검수 완료 취소]만). 서버 문은 이미 검수 파트 계정을 받는다
(:func:`~foms.services.production.part_access.can_complete_order` · 공장 완료 ``factory_complete``). 여기는 **보이기만** 정한다.

* 보이는 때 = 공정 넷(재단 · 엣지 · 조립 · 검수)이 **실제로** 다 끝난 주문(:func:`~foms.services.production.part_progress.part_done`
  — 공정 칸을 하나도 안 켠 0/4 주문은 아니다). 섞인 주문(2공장)은 내 공장 장이 다 끝났고 내 공장 완료 표지가 아직일 때
  [N공장 제작 완료](자기 공장만 — :func:`~foms.services.production.part_access.can_finish_factory`).
* 생산 단계 · 보류 아님 · 도면 고치는 중 아님은 부르는 쪽(판 맥락 — 행 ``home_view`` · 주문 막힘)이 본다.

순수 계산 · 쿼리 0(이미 읽은 주문 JSON · 표시 줄).
"""

from __future__ import annotations

from typing import Any, Iterable, Optional

from foms.services.orders.drawing_factory import factory_done_entry, has_second_factory, present_factories
from foms.services.production.date_groups import DateGroup, group_for_day, ready_day
from foms.services.production.factory_home import factory_finished, factory_offer
from foms.services.production.part_access import VIEW_PART, can_finish_factory, part_account_parts, part_view_mode
from foms.services.production.part_constants import PART_INSPECT, WORK_PART_KEYS
from foms.services.production.part_progress import part_done, sheet_keys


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


__all__ = ["card_finish", "is_inspect_account", "steps_all_done"]
