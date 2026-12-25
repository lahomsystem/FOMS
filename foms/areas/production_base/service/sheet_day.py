"""날짜를 나눠 시공하는 주문의 작업 시트에서 고른 날의 도면과 품목만 남긴다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.production_base.service.date_complete import day_label
from foms.areas.production_base.service.date_groups import DateGroup
from foms.services.orders.construction_dates import split_date_text
from foms.services.orders.item_construction_done import order_construction_dates


def apply_sheet_day(sheet: dict[str, Any], groups: list[DateGroup], day: Any) -> Optional[DateGroup]:
    """시트에 날짜 단추(``day_tabs``)를 싣고, 고른 날이 있으면 그날 도면만 남긴다. 고른 날이 없으면 None.

    날짜를 나누지 않은 주문과 AS 주문에는 단추를 싣지 않는다.

    Args:
        sheet: 전체 화면 시트의 값. 제자리에서 고치므로 ``drawing_files`` 를 다 채운 뒤에 부른다.
        groups: 이 주문의 날짜 묶음. 나누지 않았으면 빈 목록.
        day: 주소의 ``day``(``YYYY-MM-DD``). 없으면 None.
    """
    if not groups or sheet.get("is_as"):
        return None
    files = sheet["drawing_files"]
    picked = next((group for group in groups if group.day == day), None)
    sheet["day_tabs"] = [{"day": group.day, "label": day_label(group.day), "on": group is picked,
                          "count": sum(1 for f in files if f["key"] in group.keys)} for group in groups]
    if picked is not None:
        sheet["day_total"] = sum(1 for f in files if f["kind"] == "image")  # 거르기 전 그림 수. "도면 3 / 3" 의 뒤 숫자다
        sheet["drawing_files"] = [f for f in files if f["key"] in picked.keys]
    return picked


def items_on_day(sd: Any, items: list[Any], groups: list[DateGroup], picked: DateGroup) -> list[Any]:
    """고른 날에 만들 품목만 남긴다. 다른 묶음 날의 품목을 빼는 식이라, 날을 모르는 품목은 모든 날에 남는다.

    Args:
        sd: 주문 ``structured_data``. 품목에 날이 없으면 주문 시공일로 본다.
        items: 거를 품목. 취소한 품목 목록도 받는다.
        groups: 이 주문의 날짜 묶음.
        picked: 고른 날의 묶음.
    """
    others = {group.day for group in groups} - {picked.day}
    fallback = order_construction_dates(sd)
    return [it for it in items if ((split_date_text(it.get("construction_date")) or fallback or [None])[0]) not in others]
