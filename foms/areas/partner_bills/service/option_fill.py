"""옵션이 빈 협력사 주문에 옵션을 채운다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.partner_admin.service.price_list import active_price_list
from foms.areas.partner_bills.queries.option_fill import _filled
from foms.areas.partner_bills.service.statements import ship_date
from foms.areas.partner_portal.service.item_options import ItemOptionsError, clean_item_options, pick_lists
from foms.areas.partner_portal.service.view import build_partner_order_view
from foms.services.auth.partner_scope import partner_approved
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.drawing_confirm_partial import is_item_cancelled
from foms.services.orders.erp_policy_constants import STAGE_NAME_TO_CODE
from foms.services.orders.revision import lock_order_row
from models import Order, OrderItemOption, PartnerOrg, PartnerPriceList

# 협력사 "이대로 만들어 주세요"가 지난 단계 — 여기서는 CS 가 채운 값이 곧 확정본이다.
CONFIRMED_STAGES = ("PRODUCTION", "CONSTRUCTION", "CS", "COMPLETED")
_STAGE_TEXT = {code: name for name, code in STAGE_NAME_TO_CODE.items()}
_TEXT_KEYS = (("internal", "내부"), ("color", "색상"), ("option_detail", "옵션"), ("handle", "손잡이"), ("misc", "기타"))


def _stage(order: Order) -> str:
    return str(order.erp_stage_code or "").strip().upper()


def _already_confirmed(order: Order) -> bool:
    """협력사가 제작을 요청했는가. 최종 도면을 기다리는 고객컨펌 단계도 이미 요청한 것이다."""
    stage = _stage(order)
    return stage in CONFIRMED_STAGES or (stage == "CONFIRM" and partner_approved(order.structured_data))


def _items(order: Order) -> list[tuple[int, dict[str, Any]]]:
    """(번호, 품목) — 취소 품목 · 모양이 깨진 줄은 뺀다(번호는 주문 화면과 같게 전체 순서)."""
    return [(no, it) for no, it in enumerate((order.structured_data or {}).get("items") or [], start=1)
            if isinstance(it, dict) and not is_item_cancelled(it)]


def fill_rows(db) -> list[dict[str, Any]]:
    """옵션 채울 주문 — 단가표가 있는 협력사의 주문 가운데 옵션 줄이 없는 품목이 남은 것(출고일 가까운 순)."""
    org_ids = [oid for (oid,) in db.query(PartnerPriceList.partner_org_id).filter(
        PartnerPriceList.status == "ACTIVE").all()]
    if not org_ids:
        return []
    orders = db.query(Order).filter(Order.active_filter(), Order.partner_org_id.in_(org_ids)).all()
    filled = _filled(db, [o.id for o in orders])
    names = {o.id: o.name for o in db.query(PartnerOrg).filter(PartnerOrg.id.in_(org_ids)).all()}
    rows = []
    for order in orders:
        items = _items(order)
        missing = [it for _no, it in items if (order.id, str(it.get("uid") or "")) not in filled]
        if not missing:
            continue
        on_date = ship_date(order)
        stage = _stage(order)
        rows.append({"order_id": order.id, "customer_name": build_partner_order_view(order)["customer_name"],
                     "org_name": names.get(order.partner_org_id, ""), "stage": _STAGE_TEXT.get(stage, stage),
                     "date": on_date.isoformat() if on_date else "", "items": len(items), "missing": len(missing),
                     "confirmed": _already_confirmed(order)})
    rows.sort(key=lambda r: (r["date"] == "", r["date"], r["order_id"]))
    return rows


def _spec(item: dict[str, Any]) -> str:
    rows = [r for r in item.get("spec_rows") or [] if isinstance(r, dict)]
    parts = ["*".join(str(r.get(k) or "").strip() for k in ("spec_width", "spec_depth", "spec_height")
                      if str(r.get(k) or "").strip()) for r in rows]
    return " / ".join(p for p in parts if p)


def fill_view(db, order: Order) -> dict[str, Any]:
    """한 주문 채우기 화면 — 품목마다 예전 글 칸 · 고를 목록(이름만). 단가표가 없으면 오류."""
    price_list = active_price_list(db, order.partner_org_id)
    if price_list is None:
        raise ItemOptionsError("이 협력사 단가표가 없습니다. 관리 화면에서 단가표를 먼저 저장해 주세요.")
    lists = pick_lists(price_list.sheet)
    product_names = {name for group in lists["products"] for name in group["items"]}
    filled = _filled(db, [order.id])
    items = []
    for no, item in _items(order):
        uid = str(item.get("uid") or "")
        title = str(item.get("product_name") or "")
        items.append({"uid": uid, "no": no, "title": title, "spec": _spec(item),
                      "quantity": str(item.get("quantity") or ""),
                      "texts": [[label, str(item.get(key) or "").strip()] for key, label in _TEXT_KEYS
                                if str(item.get(key) or "").strip()],
                      "base": title if title in product_names else "", "filled": (order.id, uid) in filled})
    stage = _stage(order)
    return {"order_id": order.id, "customer_name": build_partner_order_view(order)["customer_name"],
            "stage": _STAGE_TEXT.get(stage, stage), "confirmed": _already_confirmed(order),
            "products": lists["products"], "tree": lists["tree"], "catalog": lists["options"], "items": items}


def _targets(db, order: Order, raw: dict[Any, Any]) -> list[tuple[int, dict[str, Any]]]:
    """옵션이 빈 품목. 하나도 없거나, 이미 채운 품목이 섞여 왔으면 오류."""
    filled = _filled(db, [order.id])
    targets = [(no, item) for no, item in _items(order) if (order.id, str(item.get("uid") or "")) not in filled]
    if not targets:
        raise ItemOptionsError("옵션을 채울 품목이 없습니다. 그사이 다른 사람이 채웠을 수 있으니 목록을 새로 열어 주세요.")
    stray = set(map(str, raw)) - {str(item.get("uid") or "") for _no, item in targets}
    if stray:
        raise ItemOptionsError("이미 옵션이 있는 품목이 섞여 있습니다. 화면을 새로 열어 주세요.")
    return targets


def _plan_one(no: int, uid: str, entry: Any, sheet: dict[str, Any], confirmed: bool) -> dict[str, Any]:
    """품목 하나에 넣을 옵션을 검사한다."""
    if not uid or not isinstance(entry, dict):
        raise ItemOptionsError(f"항목 {no} 옵션을 골라 주세요. 없으면 \"옵션 없음\"을 고르면 됩니다.")
    options = clean_item_options(entry, str(entry.get("base") or "").strip(), sheet, no=no)
    if options["base_key"] is None:
        raise ItemOptionsError(f"항목 {no}: 단가표 제품을 골라 주세요.")
    if confirmed and options["state"] == "later":
        raise ItemOptionsError(f"항목 {no}: 도면이 이미 확정된 주문이라 \"상담 후 정함\"은 고를 수 없습니다.")
    return options


def _write(db, order_id: int, planned: list[tuple[str, dict[str, Any]]], stages: tuple[str, ...], price_list_id: int,
           user_id: Optional[int]) -> None:
    now = now_utc_naive()
    for uid, options in planned:
        for stage in stages:
            row = (db.query(OrderItemOption).filter(OrderItemOption.order_id == order_id, OrderItemOption.item_uid == uid,
                                                     OrderItemOption.stage == stage).first()
                   or OrderItemOption(order_id=order_id, item_uid=uid, stage=stage))
            row.state, row.base_key = options["state"], options["base_key"]
            row.lines, row.customs, row.changes = list(options["lines"]), list(options["customs"]), []
            row.price_list_id, row.updated_by, row.updated_at = price_list_id, user_id, now
            db.add(row)
    db.flush()


def fill_options(db, order_id: int, raw: Any, user_id: Optional[int]) -> dict[str, Any]:
    """옵션 채우기 저장(커밋은 부르는 쪽). ``raw`` = ``{품목 uid: {base, state, lines, customs}}`` — 비어 있는 품목 모두.

    ``base`` = 단가표 제품 고르는 이름(제품명 ▾ 목록). 돌려주는 값은 감사 기록용 ``{items, stages, confirmed}``.
    """
    order = lock_order_row(db, order_id)
    if order is None or not order.partner_org_id:
        raise ItemOptionsError("주문을 찾을 수 없습니다.")
    price_list = active_price_list(db, order.partner_org_id)
    if price_list is None:
        raise ItemOptionsError("이 협력사 단가표가 없습니다. 관리 화면에서 단가표를 먼저 저장해 주세요.")
    raw = raw if isinstance(raw, dict) else {}
    targets = _targets(db, order, raw)
    confirmed = _already_confirmed(order)
    planned = []
    for no, item in targets:
        uid = str(item.get("uid") or "")
        planned.append((uid, _plan_one(no, uid, raw.get(uid), price_list.sheet, confirmed)))
    stages = ("PARTNER", "CURRENT", "CONFIRMED") if confirmed else ("PARTNER", "CURRENT")
    _write(db, order.id, planned, stages, price_list.id, user_id)
    return {"order": order, "items": len(planned), "stages": list(stages), "confirmed": confirmed}
