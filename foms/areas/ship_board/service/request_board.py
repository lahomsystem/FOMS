"""협력사 요청 판에 보일 줄을 만든다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.ship_assign.service.order_days import order_spec_units
from foms.services.orders.drawing_factory_items import factory_tag
from foms.services.orders.team_labels import team_label
from foms.services.partners.schedule_request import recent_partner_schedule_changes
from models import Order


def _tag_of(order: Any) -> str:
    """주문 JSON 에서 공장 꼬리표(``drawing_factory_items.factory_tag``) — 이미 읽은 주문만 본다(쿼리 0)."""
    sd = getattr(order, "structured_data", None)
    return factory_tag(sd) if isinstance(sd, dict) else ""


def pending_units(db, order_ids: set[int], tags: dict[int, str] | None = None) -> dict[int, float]:
    """주문 번호별 자수(W/300 합) — 판 밖 확정 대기 건만 따로 읽을 때. 몇 건이라 주문째 읽는다.

    ``tags`` 를 넘기면 같은 주문에서 공장 꼬리표도 채운다(새 쿼리 없음 — 이 쿼리가 이미 주문째 읽는다).
    """
    if not order_ids:
        return {}
    orders = db.query(Order).filter(Order.id.in_(sorted(order_ids))).all()
    if tags is not None:
        tags.update({int(o.id): _tag_of(o) for o in orders})
    return {int(o.id): round(order_spec_units(o), 1) for o in orders}


BOARD_DAYS = 14
DOW = ("월", "화", "수", "목", "금", "토", "일")

#: 남은 자수가 이보다 적으면 빨강 · "거의 찼어요"(목업 E안).
TIGHT_UNITS = 15

#: 판 아래 기록에 처음 보이는 줄 수(나머지는 [더 보기]).
HISTORY_SHOWN = 6
_KST = datetime.timedelta(hours=9)


def _md_dow(day: str) -> str:
    try:
        d = datetime.date.fromisoformat(day)
    except (TypeError, ValueError):
        return ""
    return f"{day[5:]} ({DOW[d.weekday()]})"


def _board_span(today: datetime.date) -> tuple[str, str]:
    """판이 보여 주는 첫날(내일)과 마지막 날."""
    return ((today + datetime.timedelta(days=1)).isoformat(),
            (today + datetime.timedelta(days=BOARD_DAYS)).isoformat())


def _request_chips(db, pending: list[dict[str, Any]], partner_pending: list[tuple[Any, str]],
                   single_partner: str) -> list[dict[str, Any]]:
    """요청마다 자수와 공장 꼬리표를 붙인 칩. 이미 읽은 주문을 먼저 쓰고 거기 없는 주문만 한 번에 읽는다."""
    units = {int(o.id): round(order_spec_units(o, target_date=day), 1) for o, day in partner_pending}
    tags = {int(o.id): _tag_of(o) for o, _day in partner_pending}
    units.update(pending_units(db, {p["id"] for p in pending if p["id"] not in units}, tags))
    return [{**p, "units": units.get(p["id"], 0.0), "label_partner": "" if single_partner else p["partner_name"],
             "factory_tag": tags.get(p["id"], "")} for p in pending]


def _day_cell(panel_day: dict[str, Any], tomorrow: str, chips: list[dict[str, Any]]) -> dict[str, Any]:
    """판의 하루 칸 — 남은 자수와 찬 만큼(0~100), 그날을 바란 칩."""
    day = panel_day.get("date") or ""
    total = float(panel_day.get("total_capacity") or 0)
    used = float(panel_day.get("used_capacity") or 0)
    remaining = round(total - used, 1)
    return {
        "date": day, "label": _md_dow(day), "is_tomorrow": day == tomorrow,
        "is_off": bool(panel_day.get("is_weekend") or panel_day.get("is_holiday")),
        "is_holiday": bool(panel_day.get("is_holiday")),
        "remaining": remaining, "tight": remaining < TIGHT_UNITS,
        "fill": int(max(0, min(100, (used / total * 100) if total > 0 else 0))),
        "items": [chip for chip in chips if chip["date"] == day],
    }


def _history_line(change: dict[str, Any]) -> dict[str, Any]:
    """'최근 정한 기록' 한 줄에 보일 글을 붙인다. ``moved`` 는 처음 정하면서 희망일과 다른 날을 고른 것이다."""
    at = change["at"] + _KST if isinstance(change["at"], datetime.datetime) else None
    hope, before, after = change["hope"], change["before"], change["after"]
    team = f"({team_label(change['actor_team'])})" if change["actor_team"] else ""
    return {
        **change, "at_text": at.strftime("%m-%d %H:%M") if at else "",
        "hope_text": _md_dow(hope), "after_text": _md_dow(after), "before_text": _md_dow(before),
        "moved": bool(hope) and bool(after) and not before and hope != after,
        "actor": " ".join(part for part in (change["actor_name"], team) if part),
    }


def build_request_board(
    db,
    pending: list[dict[str, Any]],
    partner_pending: list[tuple[Any, str]],
    remaining_panel_dates: list[dict[str, Any]],
    today: datetime.date,
) -> dict[str, Any]:
    """판 자료 ``{days, later, single_partner, history, history_more, count}``. pending 은 ``shipment_pending_requests``."""
    partners = {p["partner_name"] for p in pending if p["partner_name"]}
    single = next(iter(partners)) if len(partners) == 1 else ""
    chips = _request_chips(db, pending, partner_pending, single)
    first, last = _board_span(today)
    later = [chip for chip in chips if not (chip["date"] and first <= chip["date"] <= last)]
    days = [_day_cell(item, first, chips) for item in remaining_panel_dates if first <= (item.get("date") or "") <= last]
    history = [_history_line(change) for change in recent_partner_schedule_changes(db)]
    return {
        "count": len(pending), "days": days, "later": later, "single_partner": single,
        "history": history[:HISTORY_SHOWN], "history_more": history[HISTORY_SHOWN:],
        "earliest": next((d for d in days if d["items"]), None),
        "tight_units": TIGHT_UNITS,
        # 칩에 2공장 꼬리표가 하나라도 있으면 공장 칩 모양을 싣는다(없으면 판 조각 바이트 그대로).
        "has_factory_tag": any(p["factory_tag"] for p in [*later, *(c for d in days for c in d["items"])]),
    }
