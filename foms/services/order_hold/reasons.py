"""단계마다 고르는 보류 까닭과, 그 까닭을 다시 확인할 팀."""

from __future__ import annotations

from typing import Any, NamedTuple, Optional

from foms.core.order_doc import read_doc
from foms.services.orders.as_axis_read import AS_OPEN_VALUES, read_as_status
from foms.services.orders.state_axes import read_main_stage
from foms.services.orders.team_labels import TEAM_LABELS
from foms.services.partners.orders import partner_stage_label

AS_STAGE = "AS"
SALES = "SALES"
TEAM_NAMES = {code: TEAM_LABELS[code] for code in ("CS", SALES, "DRAWING", "PRODUCTION", "CONSTRUCTION")}
STAGE_NAMES = {"RECEIVED": "주문접수", "MEASURE": "실측", "DRAWING": "도면", "CONFIRM": "고객컨펌", "PRODUCTION": "생산",
               "CONSTRUCTION": "시공", "CS": "CS", AS_STAGE: "AS처리"}
STAGE_TEAMS = {"RECEIVED": "CS", "MEASURE": SALES, "DRAWING": "DRAWING", "CONFIRM": SALES, "PRODUCTION": "PRODUCTION",
               "CONSTRUCTION": "CONSTRUCTION", "CS": "CS", AS_STAGE: "CS"}
SHIPMENT = "SHIPMENT"


class Reason(NamedTuple):
    """까닭 하나. ``clears_date`` 면 시공일도 미정으로 바꾸도록 골라 준다."""

    text: str
    team: str
    clears_date: bool = False


STAFF_REASONS: dict[str, tuple[Reason, ...]] = {
    "RECEIVED": (Reason("고객이 날짜를 못 정함", "CS"), Reason("현장 공사가 안 끝남", "CS"), Reason("고객과 연락이 안 됨", "CS")),
    "MEASURE": (Reason("현장 공사가 안 끝남", "CS"), Reason("고객이 실측을 미룸", "CS"), Reason("다시 실측해야 함", SALES)),
    "DRAWING": (Reason("색상 · 자재를 못 정함", SALES), Reason("실측 치수 다시 확인", SALES), Reason("제품을 바꾸는 중", SALES)),
    "CONFIRM": (Reason("고객 답을 기다림", SALES), Reason("금액을 다시 상의함", SALES), Reason("고객이 시공을 미룸", SALES, True)),
    "PRODUCTION": (Reason("자재가 안 들어옴", "PRODUCTION"), Reason("도면을 다시 확인", "DRAWING"),
                   Reason("고객이 시공을 미룸", SALES, True)),
    "CONSTRUCTION": (Reason("현장이 준비 안 됨", SALES, True), Reason("제품이 빠지거나 파손됨", "PRODUCTION"),
                     Reason("고객이 시공을 미룸", SALES, True)),
    "CS": (Reason("잔금 확인을 기다림", SALES), Reason("고객 불편을 확인 중", "CS"), Reason("추가 시공이 남음", "CONSTRUCTION")),
    AS_STAGE: (Reason("부품을 기다림", "PRODUCTION"), Reason("고객이 방문을 미룸", "CS"), Reason("유상 · 무상을 상의 중", "CS")),
}
#: 협력사 화면의 단계 이름마다 고르는 까닭. 여기 없는 단계(완료)는 협력사가 보류하지 못한다.
PARTNER_REASONS: dict[str, tuple[str, ...]] = {
    "실측 예정": ("고객이 날짜를 못 정함", "현장 공사가 안 끝남", "고객과 연락이 안 됨"),
    "도면 작업 중": ("색상 · 자재를 못 정함", "제품을 바꾸는 중", "고객이 시공을 미룸"),
    "도면 확인 대기": ("고객 답을 기다림", "색상 · 자재를 못 정함", "고객이 시공을 미룸"),
    "생산 중": ("고객이 시공을 미룸", "제품을 바꿔야 함", "현장 공사가 안 끝남"),
    "시공 예정": ("현장이 준비 안 됨", "고객이 시공을 미룸", "고객과 연락이 안 됨"),
    "AS 진행 중": ("고객이 방문을 미룸", "고객과 연락이 안 됨"),
}


def stage_of(order: Any) -> Optional[str]:
    """보류할 단계. AS 가 열려 있으면 AS, 단계를 알 수 없는 옛 주문은 주문접수로 본다. 완료한 주문이면 None 이다."""
    if read_as_status(order) in AS_OPEN_VALUES:
        return AS_STAGE
    stage = read_main_stage(order) or "RECEIVED"
    return stage if stage in STAGE_NAMES else None


def team_to_tell(team: str, order: Any) -> str:
    """알림을 받을 팀. 시공팀은 알림을 받지 않아 출고팀이, 협력사 주문은 우리 영업팀이 맡지 않아 CS팀이 받는다."""
    if team == "CONSTRUCTION":
        return SHIPMENT
    return "CS" if team == SALES and order.partner_org_id else team


def stage_team(order: Any, stage: Optional[str] = None) -> str:
    """주문의 단계를 맡아 알림을 받을 팀."""
    return team_to_tell(STAGE_TEAMS[stage or stage_of(order) or "CS"], order)


def partner_stage(order: Any) -> str:
    """협력사 화면에 보이는 단계 이름."""
    drawing = read_doc(order.structured_data).get("drawing_status")
    return partner_stage_label(read_main_stage(order), read_as_status(order), drawing == "CONFIRMED", drawing == "TRANSFERRED")


def can_hold(order: Any, is_partner: bool) -> bool:
    """지금 단계에서 보류할 수 있는지."""
    return partner_stage(order) in PARTNER_REASONS if is_partner else stage_of(order) is not None
