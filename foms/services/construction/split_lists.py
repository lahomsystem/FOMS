"""시공 목록과 태블릿 작업 화면의 줄에 분할시공 표시를 붙인다. PC 와 태블릿이 함께 쓴다. 조회하지 않는다."""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional

from foms.services.construction.split_visit import keys_by_view, round_drawings
from foms.services.datetime_kst import get_today_kst
from foms.services.orders.item_construction_view import SPLIT_PRODUCTION_STAGE_TEXT
from foms.services.orders.schedule_row_kind import ROW_DAY_ATTR, row_is_as
from foms.services.split_install.rounds import day_to_work
from foms.services.split_install.view import SplitView, split_install

_ON_SITE = ("시공대기", "시공중")


def _round_drawing_text(split: SplitView, order: Any, today: datetime.date) -> Optional[dict[str, Any]]:
    """``이번 도면 1장`` 과 전달한 날. 이번 차수 도면이 바뀌었으면 ``도면 바뀜`` 글을 그대로 둔다. 도면이 없는 집은 ``None``."""
    seen = round_drawings(order, split, today=today)
    if seen is None or seen.glance["changed"]:
        return seen and {**seen.glance, "short": seen.glance["text"]}
    short = f"이번 도면 {seen.count}장" if seen.count else "이번 도면 없음"
    date = seen.glance["date"]
    return {**seen.glance, "short": short, "text": f"{short} · {date}" if date and seen.count else short}


def attach_first_split(sections: Iterable[dict], orders: dict[int, Any]) -> bool:
    """태블릿 첫 화면의 줄에 그날 차수를 단다. ``orders`` 는 주문 번호마다의 주문이다. 하나라도 달았으면 참."""
    today, found = get_today_kst(), False
    for row in (row for section in sections for group in section["groups"] for row in group["rows"]):
        order = orders[row["id"]]
        split = None if row["as_visit"] else split_install(order, row["day"])
        row["split"] = split
        if split is None:
            continue
        found = True
        drawings = _round_drawing_text(split, order, today)
        if drawings:
            row.update(drawing_text=drawings["short"], drawing_changed=drawings["changed"])
    return found


def _stage_text(row: dict, split: SplitView) -> str:
    """단계 배지의 글. 남은 차수는 옆의 분할 배지가 말한다."""
    if row.get("stage") not in _ON_SITE or row.get("stage_text") == SPLIT_PRODUCTION_STAGE_TEXT:
        return row.get("stage_text") or row.get("stage") or ""
    return f"{split.now.no}차 시공 끝" if split.now.is_over else row["stage"]


def _arranged(items: list[dict], split: SplitView, order: Any) -> list[dict]:
    """도면을 이번 차수, 다른 차수의 차례로 세운다. 이번 차수 도면이 하나도 없으면 접을 것도 없다."""
    keys = keys_by_view(order)
    marked = [{**one, "key": keys.get(one["view"], ""), "is_other": keys.get(one["view"]) in split.elsewhere} for one in items]
    if all(one["is_other"] for one in marked):
        return [{**one, "is_other": False} for one in marked]
    return sorted(marked, key=lambda one: one["is_other"])


def attach_list_split(rows: Iterable[dict], orders: Iterable[Any]) -> None:
    """PC 목록과 태블릿 작업 화면의 줄에 차수를 단다. 도면 그림을 붙인 뒤에 부른다.

    ``split_stage`` 는 단계 배지의 글이다. 그날 줄이 아니면(PC 목록 · 찾기) 오늘 할 차수를 이번으로 본다.
    """
    by_id, today = {order.id: order for order in orders}, get_today_kst()
    for row in rows:
        order = by_id.get(row["id"])
        if order is None or row_is_as(order):
            continue
        split = split_install(order, getattr(order, ROW_DAY_ATTR, None) or day_to_work(order, today.isoformat()))
        if split is None:
            continue
        row.update(split=split, split_stage=_stage_text(row, split))
        row["attachment_preview_items"] = _arranged(row.get("attachment_preview_items") or [], split, order)
        drawings = _round_drawing_text(split, order, today)
        if drawings:
            row["drawing_glance"] = drawings
