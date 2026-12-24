"""공장 태블릿 재시공 칩 · 카드 자료(설계서 ``docs/specs/2026-12-16-remake-one-item_SPEC.md`` §6 공장 태블릿 · 시안 FactoryTablet 17-43줄).

공장이 볼 건 = 도면이 공장으로 넘어온 재시공(``TO_FACTORY``)과 만들고 있는 재시공(``MAKING``)뿐이다. 접수 · 도면 고치는 중은 아직
공장 일이 아니고, 제작 완료(``MADE``)는 출고 몫이다.

읽기: 평면 칸 ``orders.remake_status`` 부분 색인으로 주문 한 번(쿼리 1) + 사진이 있을 때만 첨부 한 번(``in_(ids)`` 묶음, 쿼리 +1).
주문마다 다시 읽지 않는다(N+1 없음). 스위치 ``FOMS_REMAKE_ENABLED`` 가 꺼지면 쿼리 0, 템플릿 값 None(화면이 지금과 같다).
"""
from __future__ import annotations

from typing import Any, Optional

from models import Order, OrderAttachment
from foms.services.auth.freelancer_lists import freelancer_mine_sql_filter
from foms.services.common.partner_order_filter import partner_order_clause
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.files.list_thumb import list_thumb_url, mid_thumb_url
from foms.services.orders import remake_state as rs
from foms.services.production.home_scope import production_home_mine_only
from foms.services.production.lang import KO, t

__all__ = ["FACTORY_STATUSES", "REASON_WORDS", "remake_cards", "remake_screen"]

#: 공장 화면에 보이는 상태(차례 = 화면 순서와 무관, 조건용).
FACTORY_STATUSES: tuple[str, ...] = (rs.TO_FACTORY, rs.MAKING)
#: 기사님이 고른 까닭(도면팀이 바꿨으면 그 값) → 화면 글.
REASON_WORDS: dict[str, str] = {"make": "제작 잘못", "drawing": "도면 잘못", "measure": "실측 잘못", "unknown": "모름"}
#: 한 화면에 그리는 카드 상한(재시공은 몇 건뿐 — 만일을 위한 울타리).
CARD_CAP = 30
#: 카드 하나에 싣는 사진 수(시안은 두 장 칸).
PHOTO_CAP = 4

_VIEW_PREFIX = "/api/files/view/"


def _dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _md(day: Optional[str]) -> str:
    """'2026-12-19' → '12/19'(없으면 '')."""
    try:
        _y, m, d = str(day or "").split("-")
        return f"{int(m)}/{int(d)}"
    except ValueError:
        return ""


def _items(cycle: dict) -> list[dict[str, str]]:
    out = []
    for item in cycle.get("items") or []:
        if isinstance(item, dict):
            spec = " × ".join(p.strip() for p in str(item.get("spec") or "").split(" x ") if p.strip())
            out.append({"name": str(item.get("name") or "").strip(), "spec": spec})
    return out


def _drawing(sd: dict) -> Optional[dict[str, Any]]:
    """확정 도면 첫 장(크게 보기 주소 · 중간 그림) + 장 수 — 없으면 None."""
    files = resolve_final_drawing_files(sd)
    if not files:
        return None
    key = files[0]["key"]
    view = _VIEW_PREFIX + key
    return {"view_url": view, "img_url": mid_thumb_url(key) or view, "count": len(files)}


def _photos(db: Any, ids: list[int]) -> dict[int, dict[str, str]]:
    """첨부 번호 → 사진 주소(한 번에 읽기)."""
    if not ids:
        return {}
    rows = (db.query(OrderAttachment.id, OrderAttachment.order_id, OrderAttachment.storage_key)
            .filter(OrderAttachment.id.in_(sorted(set(ids)))).all())
    out = {}
    for att_id, order_id, key in rows:
        key = (key or "").strip()
        if key:
            view = _VIEW_PREFIX + key
            out[int(att_id)] = {"order_id": int(order_id), "thumb_url": list_thumb_url(key) or view, "view_url": view}
    return out


def _card(order: Order, cycle: dict, photos: dict[int, dict[str, str]], lang: str) -> dict[str, Any]:
    sd = _dict(order.structured_data)
    reason = cycle.get("decided_reason") or cycle.get("reason") or ""
    pics = [photos[int(p)] for p in cycle.get("photo_ids") or []
            if str(p).isdigit() and int(p) in photos and photos[int(p)]["order_id"] == order.id][:PHOTO_CAP]
    customer = str(_dict(_dict(sd.get("parties")).get("customer")).get("name") or order.customer_name or "").strip()
    return {
        "order_id": order.id,
        "no": int(cycle.get("no") or rs.cycle_no(sd, cycle.get("cycle_id"))),
        "status": cycle.get("status"),
        "customer": customer or "-",
        "product": str(order.product or "").strip(),
        "items": _items(cycle),
        "reason": t(REASON_WORDS[reason], lang) if reason in REASON_WORDS else "",
        "note": str(cycle.get("note") or "").strip(),
        "photos": pics,
        "drawing": _drawing(sd),
        "visit_md": _md(rs.visit_date(cycle)),
    }


def remake_cards(db: Any, user: Any, *, partner_org: str = "", lang: str = KO) -> list[dict[str, Any]]:
    """공장이 볼 재시공 카드(오래된 접수 먼저). 쿼리 1(+ 사진이 있으면 1)."""
    query = (db.query(Order).filter(Order.remake_status.in_(FACTORY_STATUSES), Order.not_deleted_filter()))
    if production_home_mine_only(user):
        query = query.filter(*freelancer_mine_sql_filter(user))  # 켜진 프리랜서 = 내 주문만(첫 화면 행과 같은 조건)
    if partner_org:
        query = query.filter(partner_order_clause(partner_org))
    pairs = []
    for order in query.order_by(Order.id.asc()).limit(CARD_CAP).all():
        cycle = rs.open_cycle(order.structured_data)
        if cycle is not None and cycle.get("status") in FACTORY_STATUSES:
            pairs.append((order, cycle))
    ids = [int(p) for _o, c in pairs for p in c.get("photo_ids") or [] if str(p).isdigit()]
    photos = _photos(db, ids)
    return [_card(order, cycle, photos, lang) for order, cycle in pairs]


def remake_screen(db: Any, user: Any, *, partner_org: str, can_act: bool, pc_view: bool,
                  lang: str = KO) -> dict[str, Any]:
    """생산 첫 화면 템플릿 값 ``remake_tab`` — 스위치 꺼짐 None(쿼리 0), 켬이면 ``{count, cards, can_make}``.

    ``can_make`` = 쓰기 단추를 그리는 태블릿(``can_act``)이고 PC 가 아닐 때 — PC 는 보기 전용(시안 메모).
    칩은 ``count`` 가 1 이상일 때만 그린다(설계서 §7-1).
    """
    if not rs.enabled():
        return {"remake_tab": None}
    cards = remake_cards(db, user, partner_org=partner_org, lang=lang)
    return {"remake_tab": {"count": len(cards), "cards": cards, "can_make": bool(can_act and not pc_view)}}
