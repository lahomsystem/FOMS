"""출고 일정판의 넓은 화면(태블릿 하루치 출고표 · PC 표의 카드와 묶음 머리)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from foms.areas.ship_board.service.day_sheet import build_tablet_day_sheet, pc_card_rows
from foms.areas.ship_board.service.page_panel import CrewSettings
from foms.areas.ship_board.service.page_rows import RowsPart
from foms.areas.ship_board.service.team_groups import _compute_shipment_team_group_meta
from foms.services.erp_shipment_settings import normalize_separate_installers


@dataclass(frozen=True)
class TabletPart:
    """넓은 화면의 자료. 휴대폰이면 모두 비어 있다.

    Attributes:
        sheet: 태블릿 하루치 출고표.
        cards: PC 표의 줄을 출고표와 같은 묶음 차례로 세운 것.
        group_meta: PC 표의 팀 묶음 머리(합계 · 남은 자수).
    """

    sheet: dict[str, Any] | None = None
    cards: list[Any] = field(default_factory=list)
    group_meta: dict[str, Any] = field(default_factory=dict)


def build_tablet(rows: RowsPart, crew: CrewSettings, day: str | None) -> TabletPart:
    """이미 뽑은 줄과 설정으로 넓은 화면의 자료를 만든다(쿼리 없음).

    Args:
        rows: 표에 설 줄.
        crew: 출고 설정의 시공자.
        day: 하루 보기의 그날. 기간 보기면 None.
    """
    if rows.omit_pc_table:
        return TabletPart()
    sheet = build_tablet_day_sheet(
        rows.rows, crew.workers, day, as_technicians=crew.raw.get('as_technicians'), separate=True,
        separate_installers=normalize_separate_installers(crew.raw.get('separate_installers')))
    return TabletPart(sheet=sheet, cards=pc_card_rows(sheet),
                      group_meta=_compute_shipment_team_group_meta(rows.rows, crew.workers, sheet))
