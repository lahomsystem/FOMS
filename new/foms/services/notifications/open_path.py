"""알림 여는 길 주소 한 줄 — 다른 알림 모듈을 하나도 가져오지 않는 맨 아래 모듈.

``link_target`` 이 협력사 알림 · 카카오 모듈을 거쳐 ``push_sender`` 를 다시 부르는 고리가 있어, 폰 알림을 만드는
쪽(``push_sender``)이 이 주소만 필요할 때는 여기서 가져간다. ``link_target`` 이 같은 이름으로 다시 내보낸다.
"""
from __future__ import annotations


def open_path(notification_id: int) -> str:
    """폰 알림 · 알림 창이 싣는 여는 길."""
    return f"/erp/notifications/{int(notification_id)}/open"


#: 알림으로 그 주문을 짚으러 온 길 표시. 이 표시와 ``focus_order``(생산 첫 화면은 ``order``)가 함께 있으면 협력사 거르기(30일 쿠키)가
#: 그 주문을 걸러 내지 않는다(2026-12-19 사장님 '알림일 때만 그 주문을 보임'). 검색 등 다른 길은 그대로 거른다.
ALERT_ENTRY_PARAM = "from_alert"


#: 생산 첫 화면은 그 주문을 ``order=`` 로 짚는다(foms/services/production/nav_target.py) — 이 주소도 알림 길로 본다(12-19 판정).
PRODUCTION_HOME_PATH = "/erp/production/home"


def _focus_param(url: str) -> str:
    """주소가 그 주문을 짚는 인자 이름(``focus_order`` · 생산 첫 화면이면 ``order``). 없으면 빈 글."""
    path, _, query = url.partition("#")[0].partition("?")
    names = {part.split("=", 1)[0] for part in query.split("&") if "=" in part}
    if "focus_order" in names:
        return "focus_order"
    if path == PRODUCTION_HOME_PATH and "order" in names:
        return "order"
    return ""


def mark_alert_entry(url: str) -> str:
    """그 주문을 짚는 알림 주소(``focus_order=`` · 생산 첫 화면 ``order=``)에 알림 표시를 붙인다. 그 밖의 주소는 그대로."""
    if not url or not _focus_param(url) or f"{ALERT_ENTRY_PARAM}=" in url:
        return url
    base, sep, frag = url.partition("#")
    return f"{base}{'&' if '?' in base else '?'}{ALERT_ENTRY_PARAM}=1{sep}{frag}"


def is_alert_entry(args) -> bool:
    """요청 인자가 알림으로 그 주문을 짚으러 온 길인지(표시와 함께 ``focus_order`` 나 ``order`` 가 있다)."""
    if args.get(ALERT_ENTRY_PARAM) != "1":
        return False
    return any((args.get(name) or "").strip() for name in ("focus_order", "order"))
