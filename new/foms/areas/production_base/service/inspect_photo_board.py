"""작업판의 검수 카드에 실을 제작 완료 사진을 읽어 준다."""

from __future__ import annotations

from typing import Any, Iterable, Optional

from foms.areas.production_base.service import inspect_photos as ip
from foms.areas.production_base.service.part_access import is_part_admin
from foms.areas.production_base.service.part_constants import PART_INSPECT
from foms.services.orders.drawing_factory import sheet_factory


class BoardPhotos:
    """작업판을 한 번 그릴 때 쓰는 사진 묶음. 처음 물을 때 한꺼번에 읽는다."""

    def __init__(self, db: Any, user: Any, rows: Iterable[dict[str, Any]]):
        self._db, self._user = db, user
        self._ids = [int(row["id"]) for row in rows]
        self._by_order: Optional[dict[int, list[Any]]] = None
        self._by_key: dict[int, dict[str, list[dict[str, Any]]]] = {}

    def _photos(self, order_id: int, sd: Any, key: str) -> list[dict[str, Any]]:
        if self._by_order is None:
            self._by_order = ip.rows_by_order(self._db, self._ids)
        if order_id not in self._by_key:
            self._by_key[order_id] = ip.views_by_key(sd, self._by_order.get(order_id, ()))
        return self._by_key[order_id].get(key, [])

    def card(self, row: dict[str, Any], entry: dict[str, Any], part: str) -> Optional[dict[str, Any]]:
        """카드 한 장의 사진 칸 ``{photos, made, can_add, admin}``. 검수 카드가 아니면 None.

        ``can_add`` 는 사람 · 공장 · 제작 완료만 본다. 검수를 시작했는지는 화면이 카드 상태(``data-state``)로 함께 본다.
        """
        if part != PART_INSPECT:
            return None
        sd, key = row.get("structured_data") or {}, entry["key"]
        factory = sheet_factory(sd, entry)
        made = row.get("home_view") != "prod" or ip.sheet_made(sd, key, factory)
        return {"photos": self._photos(int(row["id"]), sd, key), "made": made,
                "can_add": not made and ip.is_inspector(self._user, factory), "admin": is_part_admin(self._user)}
