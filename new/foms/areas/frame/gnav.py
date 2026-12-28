"""주문 목록 · 휴지통 화면이 온전한 틀을 이어받을지, 둘째 줄 메뉴용 조각 틀을 이어받을지 고른다."""

from __future__ import annotations

from typing import Optional

_GNAV_SWAP_SHELL = "orders/gnav_swap_shell.html"
_ORDERS_LAYOUT = "orders/layout.html"


def wants_gnav_fragment(header: Optional[str], view: Optional[str]) -> bool:
    """온전한 화면이 아니라 둘째 줄 메뉴용 조각을 달라고 했는가.

    ``header`` 는 ``X-FOMS-GNAV`` 머리글, ``view`` 는 주소의 ``view`` 값이다.
    """
    return (header or "").strip() == "1" or (view or "").strip() == "nav-fragment"


def gnav_orders_layout_parent(wants_fragment: bool) -> str:
    """이어받을 바탕 템플릿."""
    return _GNAV_SWAP_SHELL if wants_fragment else _ORDERS_LAYOUT
