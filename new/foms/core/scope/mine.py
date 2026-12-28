"""내 것만 보기 조건을 만든다."""

from __future__ import annotations

from typing import Any

from foms.core.scope.freelancer_lists import current_user_is_list_freelancer

ERP_MINE_ONLY_COOKIE = "erp_mine_only"


def _cookie_mine_active(request: Any) -> bool:
    """Return True when the global mine-only preference cookie is set."""
    return (request.cookies.get(ERP_MINE_ONLY_COOKIE) or "").strip() == "1"


def focus_order_requested(request: Any) -> bool:
    """알림 · 검색에서 그 주문 하나를 짚으러 온 길(``?focus_order=``)인지.

    이 길에서는 '내 작업만'(쿠키 · ``?mine=1``)이 그 주문을 걸러 내지 않는다. 걸러 내면 눌러도 보이는 줄이 없다.
    협력사 거르기는 알림에서 온 길(``from_alert=1``)일 때만 쉰다(``partner_order_filter.partner_filter_value``).
    시공팀과 프리랜서에게 늘 걸리는 거르기는 이 길에서도 그대로다.
    """
    return bool((request.args.get("focus_order") or "").strip())


def erp_mine_only_from_request(request: Any, *, force: bool = False) -> bool:
    """Resolve list/dashboard mine filter from ``?mine=`` or cookie.

    Explicit ``?mine=`` (including empty) wins over the cookie so a page can
    opt out without clearing the global preference. 켜진 프리랜서는 끌 수 없다(늘 True).
    """
    if force or current_user_is_list_freelancer():
        return True
    if focus_order_requested(request):
        return False
    if "mine" in request.args:
        return (request.args.get("mine") or "").strip() == "1"
    return _cookie_mine_active(request)


def erp_tower_mine_from_request(request: Any) -> bool:
    """Orders dashboard control-tower mine toggle (``tower_mine`` + cookie). 켜진 프리랜서는 늘 True."""
    if request.args.get("tower_mine") == "1" or current_user_is_list_freelancer():
        return True
    if "tower_mine" in request.args:
        return False
    return _cookie_mine_active(request)


def erp_mine_only_for_construction(request: Any, user: Any) -> bool:
    """Construction team always sees own orders; others use global mine filter."""
    is_construction = bool(user and getattr(user, "team", None) == "CONSTRUCTION")
    return is_construction or erp_mine_only_from_request(request)
