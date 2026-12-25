"""order_card.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any, Iterable

from foms.areas.production_base.service.part_constants import ORDER_CARD_KEY
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files

#: 판 행(``build_production_home``)의 생산 단계 보기 키.
_PROD_VIEW = "prod"


def order_entry() -> dict[str, Any]:
    """가짜 도면 항목 — 확정 도면 항목(``resolve_final_drawing_files`` 한 줄)과 같은 칸 + 표지 ``order_card``.

    ``sheet_id`` 가 없어 바뀐 도면 짝 · 도면별 막힘 · 2공장 표에 안 걸린다(1공장 장). 파일이 아니라 그림 · 크게 보기가 없다.
    """
    return {"key": ORDER_CARD_KEY, "sheet_id": None, "filename": "", "view_url": "", "order_card": True}


def is_order_key(key: Any) -> bool:
    """주문 카드 key 인지."""
    return key == ORDER_CARD_KEY


def is_order_entry(entry: Any) -> bool:
    """가짜 도면 항목(:func:`order_entry`)인지."""
    return isinstance(entry, dict) and entry.get("key") == ORDER_CARD_KEY


def card_files(sd: Any, *, production: bool) -> list[dict[str, Any]]:
    """카드로 그릴 장 — 확정 도면 항목들, 생산 단계인데 0장이면 가짜 항목 한 장(주문 카드)."""
    files = resolve_final_drawing_files(sd if isinstance(sd, dict) else {})
    return files or ([order_entry()] if production else [])


def row_files(row: dict[str, Any]) -> list[dict[str, Any]]:
    """첫 화면 행의 카드 장(:func:`card_files`) — 생산 단계 행(``home_view == 'prod'``)만 주문 카드를 받는다."""
    return card_files(row.get("structured_data") or {}, production=row.get("home_view") == _PROD_VIEW)


def row_keys(row: dict[str, Any]) -> set[str]:
    """첫 화면 행의 지금 장 key 들(:func:`row_files`) — 아침 칩이 '지금 장' 줄만 세는 데 쓴다."""
    return {str(entry["key"]) for entry in row_files(row)}


def alarm_numbers(sd: Any) -> dict[str, Any]:
    """현장 알람이 읽는 ``{장 key: 도면 번호}`` — 확정 도면이 0장이면 ``{'@order': None}``(번호 없음 — 주문 카드 작업자도 받는다)."""
    keys = [entry["key"] for entry in resolve_final_drawing_files(sd if isinstance(sd, dict) else {})]
    return {key: no for no, key in enumerate(keys, 1)} if keys else {ORDER_CARD_KEY: None}


def has_order_rows(marks: Iterable[Any]) -> bool:
    """그 주문 표시 줄에 ``@order`` 줄이 있는지(상태 무관)."""
    return any(getattr(m, "drawing_key", None) == ORDER_CARD_KEY for m in marks)
