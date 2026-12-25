"""sheet_day.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.production_base.service.date_complete import day_label
from foms.areas.production_base.service.date_groups import DateGroup
from foms.services.orders.construction_dates import split_date_text
from foms.services.orders.item_construction_done import order_construction_dates


def apply_sheet_day(sheet: dict[str, Any], groups: list[DateGroup], day: Any) -> Optional[DateGroup]:
    """시트 뷰 모델에 날짜 단추(``day_tabs``)를 싣고, 고른 날이 있으면 ``drawing_files`` 를 그 날 도면만 남긴다.

    Args:
        sheet: 전체 화면 시트 뷰 모델(제자리에서 고친다 — ``drawing_files`` 는 펜 기록까지 붙은 뒤).
        groups: 이 주문의 날짜 묶음(나눔이 아니면 빈 목록).
        day: 주소의 ``day``(ISO 날짜 글, 없으면 None).

    Returns:
        고른 날의 묶음 — 고르지 않았으면 None.
    """
    if not groups or sheet.get("is_as"):
        return None
    files = sheet["drawing_files"]
    picked = next((group for group in groups if group.day == day), None)
    sheet["day_tabs"] = [{"day": group.day, "label": day_label(group.day), "on": group is picked,
                          "count": sum(1 for f in files if f["key"] in group.keys)} for group in groups]
    if picked is not None:
        sheet["day_total"] = sum(1 for f in files if f["kind"] == "image")  # 거르기 전 그림 수 — "도면 3 / 3" 의 뒤 숫자
        sheet["drawing_files"] = [f for f in files if f["key"] in picked.keys]
    return picked


def items_on_day(sd: Any, items: list[Any], groups: list[DateGroup], picked: DateGroup) -> list[Any]:
    """그 날 만들 품목만("만들 것"도 그날만 — 사장님 2026-12-24). 날이 다른 묶음 날인 품목을 뺀다. 날을 모르는 품목은 모든 날에 남는다.

    Args:
        sd: 주문 ``structured_data``(품목 날이 비면 주문 시공일을 물려받는다 — 묶음 정하기와 같은 규칙).
        items: 거를 품목(취소 품목 목록도 받는다).
        groups: 이 주문의 날짜 묶음. picked: 고른 날의 묶음.
    """
    others = {group.day for group in groups} - {picked.day}
    fallback = order_construction_dates(sd)
    return [it for it in items if ((split_date_text(it.get("construction_date")) or fallback or [None])[0]) not in others]
