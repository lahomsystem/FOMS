"""시공 폰과 출고 폰에 보일 제작 완료 사진을 만든다."""

from __future__ import annotations

from typing import Any, Iterable, Optional

from sqlalchemy.orm import load_only

from foms.areas.production_base.service import inspect_photos as ip
from foms.areas.production_base.service.order_card import is_order_entry
from foms.areas.production_base.service.part_color import linked_items
from foms.areas.split_install.service.view import SplitView
from foms.services.construction.my_drawings import other_people_drawing_keys
from models import Order

_NONE: dict[str, Any] = {"count": 0, "groups": [], "aside": [], "viewer": []}


def _hides(user: Any) -> bool:
    """남의 도면을 가리고 보여 줄 사람인지 — 관리자가 아닌 시공팀."""
    return (bool(user) and str(getattr(user, "role", "") or "").upper() != "ADMIN"
            and str(getattr(user, "team", "") or "").upper() == "CONSTRUCTION")


def field_view(order: Any, rows: Iterable[Any], *, user: Any, day: str, product: str = "",
               split: Optional[SplitView] = None) -> dict[str, Any]:
    """주문 하나의 사진 칸 ``{count, groups, aside, viewer}``. ``groups`` 는 도면마다의 사진, ``viewer`` 는 크게 보기에서 넘겨 볼 모든 사진이다.

    ``rows`` 는 이 주문의 사진 줄, ``day`` 는 보는 날(모르면 빈 글이고 가리지 않는다), ``product`` 는 도면이 어느 품목인지 모를 때
    적을 글이다. ``split`` 은 분할시공 주문의 이번 차수다. 주면 다른 차수 도면의 사진을 ``aside`` 로 빼고 ``count`` 에서 뺀다.
    """
    rows = list(rows)
    if not rows:
        return dict(_NONE)
    sd = order.structured_data if isinstance(getattr(order, "structured_data", None), dict) else {}
    entries = ip.current_entries(sd)
    elsewhere = split.elsewhere if split else frozenset()
    hidden = other_people_drawing_keys(order, user, day, entries) if day and _hides(user) else set()
    found = ip.drawing_groups(sd, rows, hidden - elsewhere)
    groups = [g for g in found if g["key"] not in elsewhere]
    aside = [g for g in found if g["key"] in elsewhere]
    names = {e["key"]: "" if is_order_entry(e) else " + ".join(dict.fromkeys(linked_items(sd, e)[1])) for e in entries}
    title = f"{(getattr(order, 'customer_name', None) or '').strip() or '-'} #{order.id}"
    viewer = [{"url": p["url"], "mid": p["mid"], "by": p["by"], "at": p["at"], "title": title,
               "sub": " · ".join(t for t in (g["label"], names.get(g["key"]) or product) if t)}
              for g in [*groups, *aside] for p in g["photos"]]
    return {"count": sum(len(g["photos"]) for g in groups), "groups": groups, "aside": aside, "viewer": viewer}


def attach_card_photos(db: Any, cards: list[dict[str, Any]], rows: list[Any], user: Any) -> None:
    """시공 폰 카드에 사진 칸 ``insp`` 를 단다. ``rows`` 는 카드를 만든 그날 줄(``order`` · ``day``)이다."""
    found = ip.rows_by_order(db, [r.order.id for r in rows])
    by_id = {r.order.id: r for r in rows if r.order.id in found}
    for card in cards:
        row = by_id.get(card.get("id"))
        card["insp"] = field_view(row.order, found[row.order.id], user=user, day=str(row.day or ""),
                                  product=card.get("product") or "", split=card.get("split")) if row else dict(_NONE)


def attach_row_counts(db: Any, ship_phone: dict[str, Any], user: Any, day: Optional[str]) -> None:
    """출고 폰 목록 줄에 검수 사진 수 ``photos`` 를 단다.

    ``day`` 는 세부 창을 여는 날과 같아야 목록과 세부 창의 사진 수가 같다. '내 주문'과 검색 줄은 줄마다 든 날을 쓴다.
    """
    lines = [(r, r.get("day") or "") for d in ship_phone.get("days") or [] for r in d.get("rows") or []]
    lines += [(r, day or "") for g in (ship_phone.get("day") or {}).get("groups") or [] for r in g.get("rows") or []]
    with db.no_autoflush:
        found = ip.rows_by_order(db, [r["id"] for r, _day in lines])
        orders = {o.id: o for o in db.query(Order).options(load_only(
            Order.id, Order.customer_name, Order.structured_data, Order.is_erp_order, Order.scheduled_date))
                  .filter(Order.id.in_(sorted(found)))} if found else {}
        for row, row_day in lines:
            order = orders.get(row["id"])
            row["photos"] = (field_view(order, found[order.id], user=user, day=str(row_day), split=row.get("split"))["count"]
                             if order else 0)
