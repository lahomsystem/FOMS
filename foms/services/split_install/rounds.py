"""제품마다 시공일이 다른 주문을 시공일 차례로 나눈다. 첫 시공일이 같은 제품끼리 한 차수다. 조회하지 않는다."""

from __future__ import annotations

from typing import Any, NamedTuple, Optional

from foms.core.order_doc import read_doc
from foms.services.feature_flags import is_item_construction_done_enabled
from foms.services.orders.construction_dates import short_date_label
from foms.services.orders.drawing_confirm_partial import file_item_uids
from foms.services.orders.item_construction_done import ItemLine, item_lines
from foms.services.orders.item_no_drawing import is_no_drawing
from foms.services.orders.state_axes import read_main_stage
from foms.services.production.ship_dates import SHIP_BUILD, ship_dates
from foms.services.shipment.item_load import outsource_of

#: 시공이 다 끝난 단계. 마지막 방문은 제품마다 끝 표시를 남기지 않아도 끝난 것이다.
_FINISHED = frozenset({"CS", "COMPLETED"})


class Product(NamedTuple):
    """한 차수의 제품. ``ref`` 는 도면 줄의 ``item_uids`` 와 같은 값이고, ``is_outside`` 는 외주가 시공하는 제품이다."""

    ref: str
    name: str
    is_done: bool
    has_drawing: bool
    is_outside: bool


class Round(NamedTuple):
    """같은 날 시공을 시작하는 제품들과, 그 제품에만 이어진 도면. ``done_keys`` 는 이어진 제품이 모두 끝난 도면이다."""

    no: int
    day: str
    days: frozenset[str]
    products: tuple[Product, ...]
    keys: frozenset[str]
    done_keys: frozenset[str]

    @property
    def label(self) -> str:
        """화면에 적는 날짜. 예: ``1/6``"""
        return short_date_label(self.day)

    @property
    def is_done(self) -> bool:
        return all(product.is_done for product in self.products)

    @property
    def is_over(self) -> bool:
        """우리 기사님 몫이 모두 끝났나. 외주 제품은 시공 끝 표시가 남지 않아, 우리 몫이 하나라도 있으면 세지 않는다."""
        ours = [product for product in self.products if not product.is_outside] or self.products
        return all(product.is_done for product in ours)


def _is_on_build_day(order: Any, doc: dict[str, Any]) -> bool:
    """시공일에 싣는 주문인지. 상차일 하루에 모두 싣는 지방 주문은 나누지 않는다."""
    ship = ship_dates(doc, regional=bool(getattr(order, "is_regional", False)),
                      loading_date=getattr(order, "shipping_scheduled_date", None), partner_org_id=None, stage_code=None)
    return bool(ship) and ship[0][1] == SHIP_BUILD


def _lines_by_day(doc: dict[str, Any]) -> dict[str, list[ItemLine]]:
    by_day: dict[str, list[ItemLine]] = {}
    for line in item_lines(doc):
        if line.dates:
            by_day.setdefault(line.dates[0], []).append(line)
    return dict(sorted(by_day.items()))


def _with_ongoing(by_day: dict[str, list[ItemLine]], day: Optional[str]) -> dict[str, list[ItemLine]]:
    """앞날 시작해 ``day`` 에도 이어서 시공하는 제품을 그날 차수로 옮긴다. 그날 현장에서 할 일이 빠지지 않게 하려는 것이다."""
    started = [first for first, lines in by_day.items() if any(day in line.dates for line in lines)]
    if not started:
        return by_day
    ongoing = [line for first in started[:-1] for line in by_day[first] if day in line.dates and not line.is_done]
    left = {first: [line for line in lines if line not in ongoing] for first, lines in by_day.items()}
    return {**left, started[-1]: sorted([*ongoing, *by_day[started[-1]]], key=lambda line: line.index)}


def _file_refs(doc: dict[str, Any]) -> dict[str, set[str]]:
    """지금 도면의 key 마다 이어진 제품. 비었으면 어느 제품 도면인지 모르는 것이다."""
    files = [entry for entry in doc.get("drawing_current_files") or [] if isinstance(entry, dict) and entry.get("key")]
    return {str(entry["key"]): set(file_item_uids(doc, entry)) for entry in files}


def split_rounds(order: Any, day: Optional[str] = None) -> tuple[Round, ...]:
    """차수 목록(날 순). 분할시공이 아닌 주문은 빈 값이다.

    ``day`` 를 주면 여러 날 시공하는 제품을 그날 차수로 옮겨 센다. 앞 차수에 남은 제품이 없을 수 있다.
    """
    if not is_item_construction_done_enabled():
        return ()
    doc = read_doc(order.structured_data)
    by_day = _lines_by_day(doc)
    if len(by_day) < 2 or not _is_on_build_day(order, doc):
        return ()
    by_day = _with_ongoing(by_day, day)
    is_over = read_main_stage(order) in _FINISHED
    raw, file_refs, outside = doc["items"], _file_refs(doc), outsource_of(order)
    owner = {ref: first for first, lines in by_day.items() for line in lines for ref in (line.ref, line.uid) if ref}
    days_of = {key: {owner[ref] for ref in refs if ref in owner} for key, refs in file_refs.items()}
    left = {ref for lines in by_day.values() for line in lines if not (is_over or line.is_done) for ref in (line.ref, line.uid) if ref}
    return tuple(
        Round(no, first, frozenset(one for line in lines for one in line.dates),
              tuple(Product(line.ref, line.name, is_over or line.is_done, not is_no_drawing(raw[line.index]), line.ref in outside)
                    for line in lines),
              frozenset(key for key, days in days_of.items() if days == {first}),
              frozenset(key for key, days in days_of.items() if days == {first} and not file_refs[key] & left))
        for no, (first, lines) in enumerate(by_day.items(), 1))


def round_of(rounds: tuple[Round, ...], day: Optional[str]) -> Optional[Round]:
    """그날의 차수. 날을 주지 않으면 아직 안 끝난 첫 차수(모두 끝났으면 마지막)다. 그날 시공하는 제품이 없으면 ``None``."""
    if not day:
        return next((one for one in rounds if not one.is_over), rounds[-1] if rounds else None)
    started = [one for one in rounds if day in one.days]
    return started[-1] if started else None


def day_to_work(order: Any, today: str) -> Optional[str]:
    """보는 날이 따로 없는 목록이 이번으로 볼 시공일.

    오늘까지 온 마지막 시공일이다. 그날 일이 다 끝났으면 남은 차수의 다음 시공일이다.
    앞 차수에 끝 표시가 빠졌어도 오늘 할 차수를 가린다.
    """
    rounds = split_rounds(order)
    passed = max((day for one in rounds for day in one.days if day <= today), default=None)
    coming = min((day for one in rounds if not one.is_over for day in one.days if day > today), default=None)
    now = round_of(split_rounds(order, passed), passed) if passed else None
    return coming if coming and (now is None or now.is_over) else passed
