"""확정 도면이 없는 생산 주문을 '주문 카드' 한 장으로 다룬다."""

from __future__ import annotations

from typing import Any, Iterable

from foms.areas.production_base.service.part_constants import ORDER_CARD_KEY
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files

#: 첫 화면 행(``build_production_home``)의 생산 단계 값.
_PROD_VIEW = "prod"


def order_entry() -> dict[str, Any]:
    """도면 없는 주문의 가짜 도면 항목. 확정 도면 항목과 같은 칸에 표지 ``order_card`` 를 더했다.

    ``sheet_id`` 가 없어 바뀐 도면 잇기 · 도면별 막힘 · 2공장 표에 걸리지 않고 1공장 도면으로 본다.
    """
    return {"key": ORDER_CARD_KEY, "sheet_id": None, "filename": "", "view_url": "", "order_card": True}


def is_order_key(key: Any) -> bool:
    """주문 카드의 key 인지."""
    return key == ORDER_CARD_KEY


def is_order_entry(entry: Any) -> bool:
    """가짜 도면 항목(:func:`order_entry`)인지."""
    return isinstance(entry, dict) and entry.get("key") == ORDER_CARD_KEY


def card_files(sd: Any, *, production: bool) -> list[dict[str, Any]]:
    """카드로 그릴 도면들. 생산 단계인데 확정 도면이 없으면 주문 카드 하나."""
    files = resolve_final_drawing_files(sd if isinstance(sd, dict) else {})
    return files or ([order_entry()] if production else [])


def row_files(row: dict[str, Any]) -> list[dict[str, Any]]:
    """첫 화면 행의 카드로 그릴 도면들. 생산 단계 행만 주문 카드를 받는다."""
    return card_files(row.get("structured_data") or {}, production=row.get("home_view") == _PROD_VIEW)


def row_keys(row: dict[str, Any]) -> set[str]:
    """첫 화면 행의 지금 도면 key 들."""
    return {str(entry["key"]) for entry in row_files(row)}


def alarm_numbers(sd: Any) -> dict[str, Any]:
    """현장 알람이 읽는 ``{도면 key: 도면 번호}``. 도면이 없으면 ``{'@order': None}`` 으로 주어 주문 카드 작업자도 알람을 받게 한다."""
    keys = [entry["key"] for entry in resolve_final_drawing_files(sd if isinstance(sd, dict) else {})]
    return {key: no for no, key in enumerate(keys, 1)} if keys else {ORDER_CARD_KEY: None}


def has_order_rows(marks: Iterable[Any]) -> bool:
    """표시 줄에 주문 카드(``@order``) 줄이 있는지. 상태는 보지 않는다."""
    return any(getattr(m, "drawing_key", None) == ORDER_CARD_KEY for m in marks)
