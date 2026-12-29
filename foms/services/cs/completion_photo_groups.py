"""완료 탭 — 공동 시공한 집의 시공 사진을 시공자마다 묶는다(묶는 규칙은 ``services/construction/photo_products``)."""
from __future__ import annotations

from typing import Any

from foms.services.construction.photo_products import Uploader
from foms.services.shipment.main_installers import main_names
from models import Order, User

__all__ = ["load_uploaders"]


def load_uploaders(db: Any, orders: list[Order], photos: dict[int, list]) -> dict[int, Uploader]:
    """공동 시공한 집의 시공 사진을 올린 사람. 그런 집이 없으면 DB 를 읽지 않는다."""
    ids = {att.user_id for order in orders if len(main_names(order.structured_data)) > 1
           for att in photos.get(order.id, []) if att.category == "construction" and att.user_id}
    if not ids:
        return {}
    rows = db.query(User.id, User.name, User.username, User.team).filter(User.id.in_(ids)).all()
    return {row.id: Uploader(row.name or row.username or "", row.username or "", row.team == "CONSTRUCTION")
            for row in rows}
