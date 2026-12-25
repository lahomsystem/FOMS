"""잡혀 있는 시공 · 실측 · AS 일정. 시공일이 지났는데 안 끝난 주문은 따로 모은다."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence

from foms.areas.my_tasks.queries.mine import MineOrder
from foms.areas.my_tasks.schemas import AsDrawing, ScheduleKind, ScheduleRow, Tag
from foms.areas.my_tasks.service.days import next_day
from foms.areas.my_tasks.service.gather import Gathered
from foms.areas.my_tasks.service.row_text import as_text, items_text
from foms.areas.my_tasks.service.stages import before_done, before_drawing
from foms.areas.my_tasks.service.tags import build_tags
from foms.services.feature_flags import is_item_construction_done_enabled
from foms.services.orders.item_construction_done import is_split_order, remaining_lines
from foms.services.orders.sales_delivery_link import read_link

__all__ = ["overdue", "schedule"]

#: 같은 날에 서는 차례.
_KINDS: tuple[ScheduleKind, ...] = ("construction", "measurement", "as")


def schedule(
    got: Gathered, as_drawings: Sequence[AsDrawing], left: Mapping[int, int]
) -> list[ScheduleRow]:
    """오늘부터 날짜순. 같은 날은 시공 · 실측 · AS 차례이고, 그 안에서는 주문 번호 순이다.

    Args:
        left: 주문마다 남은 잔금(원).
    """
    unchecked = {row["id"] for row in as_drawings}
    rows = []
    for one in got.mine:
        for kind, day, item in _plans(got, one.id):
            tags: list[Tag] = []
            if kind == "construction":
                tags = build_tags(got, one, day, left.get(one.id, 0))
            elif kind == "as" and one.id in unchecked:
                tags = [("warn", "AS 도면 확인 전")]
            rows.append(_row(got, one.id, kind, day, item, tags))
    return sorted(rows, key=lambda row: (row["date"], _KINDS.index(row["kind"]), row["id"]))


def overdue(got: Gathered, left: Mapping[int, int]) -> list[ScheduleRow]:
    """시공일이 지났는데 시공이 안 끝난 주문. 최근에 지난 것부터 서고, 줄의 날짜는 마지막으로 지난 시공일이다."""
    rows = []
    for one in got.mine:
        day = _missed_day(got, one) if before_drawing(one) or before_done(one) else ""
        if day:
            tags = build_tags(got, one, day, left.get(one.id, 0))
            rows.append(_row(got, one.id, "construction", day, items_text(got, one.id), tags))
    return sorted(rows, key=lambda row: (row["date"], row["id"]), reverse=True)


def _missed_day(got: Gathered, one: MineOrder) -> str:
    """못 끝내고 지나간 시공일. 갈 날이 또 있으면 빈 글이다.

    제품마다 시공일이 다른 주문은 갈 날이 또 있어도, 날이 지난 제품에 '시공 끝' 표시가 없으면 못 끝낸 것이다.
    """
    days, today = got.days[one.id].construction, got.today.isoformat()
    if not days or days[-1] < today:
        return days[-1] if days else ""
    doc = got.orders[one.id].structured_data
    if not is_item_construction_done_enabled() or not is_split_order(doc):
        return ""
    missed = (line.last_date or "" for line in remaining_lines(doc))
    return max((day for day in missed if day in days and day < today), default="")


def _row(
    got: Gathered, order_id: int, kind: ScheduleKind, day: str, item: str, tags: list[Tag]
) -> ScheduleRow:
    words = got.words[order_id]
    return ScheduleRow(
        date=day,
        kind=kind,
        id=order_id,
        name=words.name,
        phone=words.phone,
        item=item,
        address=words.address,
        tags=tags,
    )


def _plans(got: Gathered, order_id: int) -> Iterator[tuple[ScheduleKind, str, str]]:
    """이 주문의 (종류, 날짜, 줄에 적을 글).

    영업이 전하러 가는 날은 가장 가까운 하루만 적는다. 그날 시공팀도 가면 시공팀 줄만 남긴다.
    """
    days, today = got.days[order_id], got.today.isoformat()
    for day in _coming(days.construction, today):
        yield "construction", day, items_text(got, order_id)
    for day in _coming(days.measurement, today):
        yield "measurement", day, items_text(got, order_id)
    visits = _coming(days.visits, today)
    for day in visits:
        yield "as", day, as_text(got, order_id)
    handed = next_day(days.delivery, today)
    if handed and handed not in visits:
        yield "as", handed, _delivery_text(got, order_id)


def _coming(days: Sequence[str], today: str) -> list[str]:
    return [day for day in days if day >= today]


def _delivery_text(got: Gathered, order_id: int) -> str:
    """다른 사람이 전하러 가면 누가 가는지도 적는다."""
    link = read_link(got.orders[order_id].structured_data) or {}
    goes = str(link.get("ref_manager") or "").strip()
    me = str(got.user.name or "").strip()
    return f"영업 전달 · 담당 {goes}" if goes and goes.lower() != me.lower() else "영업 전달"
