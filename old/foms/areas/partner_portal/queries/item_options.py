"""제품과 옵션 고르기 — DB 읽고 쓰기."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.partner_portal.schemas.item_options import ItemOptionsError
from foms.services.datetime_kst import now_utc_naive
from models import OrderItemOption


def save_partner_options(db, order_id: int, items: list[dict[str, Any]], parsed: list[dict[str, Any]],
                         price_list_id: int, user_id: Optional[int]) -> None:
    """협력사 원문(PARTNER)과 지금 값(CURRENT)을 품목 uid 마다 쓴다. 이제 없는 품목의 PARTNER · CURRENT 줄은 지운다."""
    uids = [str(item.get("uid") or "") for item in items]
    if not all(uids):
        raise ItemOptionsError("옵션을 저장하지 못했습니다. 화면을 새로고침한 뒤 다시 저장해 주세요.")
    rows = {(r.item_uid, r.stage): r for r in db.query(OrderItemOption)
            .filter(OrderItemOption.order_id == order_id, OrderItemOption.stage.in_(("PARTNER", "CURRENT"))).all()}
    now = now_utc_naive()
    for uid, options in zip(uids, parsed):
        for stage in ("PARTNER", "CURRENT"):
            row = rows.pop((uid, stage), None) or OrderItemOption(order_id=order_id, item_uid=uid, stage=stage)
            row.state, row.base_key = options["state"], options["base_key"]
            row.lines, row.customs, row.changes = list(options["lines"]), list(options["customs"]), []
            row.price_list_id, row.updated_by, row.updated_at = price_list_id, user_id, now
            db.add(row)
    for row in rows.values():
        db.delete(row)
    db.flush()


def current_options(db, order_id: int) -> dict[str, dict[str, Any]]:
    """품목 uid → 지금 옵션(CURRENT) ``{state, lines, customs}`` — 품목 고치기 화면이 칸을 채운다."""
    rows = db.query(OrderItemOption).filter(OrderItemOption.order_id == order_id,
                                            OrderItemOption.stage == "CURRENT").all()
    return {r.item_uid: {"state": r.state, "lines": list(r.lines or []), "customs": list(r.customs or [])} for r in rows}


def _option_rows(db, order_id: int) -> dict[tuple[str, str], OrderItemOption]:
    rows = db.query(OrderItemOption).filter(OrderItemOption.order_id == order_id).all()
    return {(r.item_uid, r.stage): r for r in rows}
