"""시공기사님 폰(출고 탭 · 시공 탭)에 보일 최종 검수 사진(설계서 2026-12-23 최종 검수 사진).

보기만 한다. 두 탭이 같은 묶음 · 같은 장수를 쓰도록 여기서 한 번에 만든다. 시공팀에게는 도면과 똑같이 그날 남이 맡은 도면의
사진을 가린다(:func:`~foms.services.construction.my_drawings.other_people_drawing_keys`) — 목록의 장수도 가린 뒤에 센다.
"""

from __future__ import annotations

from typing import Any, Iterable, Optional

from sqlalchemy.orm import load_only

from foms.areas.split_install.service.view import SplitView
from foms.services.construction.my_drawings import other_people_drawing_keys
from foms.services.production import inspect_photos as ip
from foms.services.production.order_card import is_order_entry
from foms.services.production.part_color import linked_items
from models import Order

_NONE: dict[str, Any] = {"count": 0, "groups": [], "aside": [], "viewer": []}


def _hides(user: Any) -> bool:
    """남의 도면을 가리는 사람인지 — 시공팀(관리자 뺌)."""
    return (bool(user) and str(getattr(user, "role", "") or "").upper() != "ADMIN"
            and str(getattr(user, "team", "") or "").upper() == "CONSTRUCTION")


def field_view(order: Any, rows: Iterable[Any], *, user: Any, day: str, product: str = "",
               split: Optional[SplitView] = None) -> dict[str, Any]:
    """주문 하나의 사진 칸 — ``{count, groups, aside, viewer}``. 쿼리 0.

    Args:
        order: 주문(``structured_data`` 를 읽기만 한다).
        rows: 이 주문의 사진 줄(:func:`~foms.services.production.inspect_photos.rows_by_order` 한 칸).
        user: 보는 사람.
        day: 보는 날('YYYY-MM-DD', 모르면 빈 글 — 가리지 않는다).
        product: 도면이 어느 품목인지 모를 때 적을 품목 글.
        split: 분할시공 주문의 이번 차수. 주면 다른 차수 도면의 사진을 ``aside`` 로 빼고 ``count`` 에서 뺀다(시공팀도 접어서 본다).

    Returns:
        ``groups`` = 도면마다 사진(``drawing_groups``), ``aside`` = 접어 둘 다른 차수의 도면, ``viewer`` = 크게 보기에 넘길 사진
        (``groups`` 다음에 ``aside`` 를 이어서).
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
    """시공 폰 카드에 ``insp``(:func:`field_view`)를 단다. 쿼리 1번. ``rows`` = 카드를 만든 그날 줄(``order`` · ``day``)."""
    found = ip.rows_by_order(db, [r.order.id for r in rows])
    by_id = {r.order.id: r for r in rows if r.order.id in found}
    for card in cards:
        row = by_id.get(card.get("id"))
        card["insp"] = field_view(row.order, found[row.order.id], user=user, day=str(row.day or ""),
                                  product=card.get("product") or "", split=card.get("split")) if row else dict(_NONE)


def attach_row_counts(db: Any, ship_phone: dict[str, Any], user: Any, day: Optional[str]) -> None:
    """출고 폰 목록 줄에 검수 사진 장수 ``photos`` 를 단다. 쿼리 1번(사진 있는 주문이 있으면 2번).

    ``day`` 는 하루 출고표의 줄이 세부 창을 여는 날(기간 주소도 같은 값이라 목록과 세부 창의 장수가 같다). '내 주문' · 검색 줄은 줄마다 든 날을 쓴다.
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


__all__ = ["attach_card_photos", "attach_row_counts", "field_view"]
