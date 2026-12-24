"""Internal order views: partner preference, SQL scope and lazy header menu."""
from __future__ import annotations

from typing import Any

from flask import g, has_app_context, request, url_for
from sqlalchemy import true

from db import get_db
from foms.services.notifications.open_path import is_alert_entry
from models import Order, PartnerOrg

PARTNER_FILTER_KEY = "partner_org"
PARTNER_FILTER_COOKIE = "foms_partner_org"
#: 협력사 거르기를 먹는 화면. 생산 첫 화면(/erp/production/home)은 2026-11-21 더함 — 읽기 모델이 같은 거르기 인자를 받는다
#: (설계서 2026-11-21-production-pc-viewer §9-11). 옛 생산 보드는 2026-11-27 없앴다(뺌).
#: JS 사본: static/js/foms/partner-order-filter.js(같이 고친다 — 내용 해시 핀이라 손 핀 없음).
PARTNER_FILTER_PATHS = frozenset({
    "/", "/erp/dashboard", "/erp/dashboard/", "/erp/measurement", "/erp/drawing-workbench",
    "/erp/production/home", "/erp/shipment", "/erp/as", "/erp/construction/dashboard",
    "/erp/completion", "/erp/settlement", "/erp/history/",
})


def is_partner_filter_off_for(user: Any) -> bool:
    """시공팀은 협력사 거르기를 쓰지 않는다 — 머리 단추를 숨기고 폰에 남은 선택(쿠키)도 무시한다.

    시공팀 폰에서 악수 단추로 협력사를 한 번 고르면 30일 쿠키가 남아, 시공팀 화면(출고 '내 주문' 등)이
    "앞으로 2주 동안 내 주문 출고가 없어요"로 비었다(운영 2026-12-14). 시공팀 화면에는 지금 거르기 표시도
    없어 스스로 풀 길이 없었다. 관리자가 그 계정으로 바꿔 들어가면 관리자 폰에는 쿠키가 없어 멀쩡해 보였다.
    """
    return str(getattr(user, "team", "") or "").upper() == "CONSTRUCTION"


def partner_filter_value(req: Any) -> str:
    """Resolve query before cookie; return empty, all, a positive ID or -1 (invalid).

    시공팀은 쿠키를 보지 않는다(:func:`is_partner_filter_off_for`) — 주소에 적힌 값만 쓴다.
    """
    user = getattr(g, "current_user", None) if has_app_context() else None
    if is_partner_filter_off_for(user) or is_alert_entry(req.args):  # 알림으로 그 주문을 짚으러 오면 쿠키를 쉰다
        return partner_query_value(req)
    return _normalize(req.args.get(PARTNER_FILTER_KEY, req.cookies.get(PARTNER_FILTER_COOKIE, "")))


def partner_query_value(req: Any) -> str:
    """Like :func:`partner_filter_value` but ignores the cookie — for screens that show no filter control."""
    return _normalize(req.args.get(PARTNER_FILTER_KEY, ""))


def _normalize(value: Any) -> str:
    raw = str(value).strip()
    if raw in ("", "all"):
        return raw
    try:
        value = int(raw)
    except ValueError:
        return "-1"
    return str(value) if 0 < value <= 2147483647 else "-1"


def partner_order_clause(value: str) -> Any:
    """Return the partner FK predicate for a normalized selection (empty means all orders)."""
    if not value:
        return true()
    if value == "all":
        return Order.partner_org_id.isnot(None)
    return Order.partner_org_id == int(value)


def partner_filter_args(req: Any) -> dict[str, str]:
    """Return explicit navigation arguments, including an explicit preference opt-out."""
    value = partner_filter_value(req)
    return {PARTNER_FILTER_KEY: value} if value or PARTNER_FILTER_KEY in req.args else {}


def persist_partner_filter(response: Any) -> Any:
    """Persist an explicit preference after an authenticated successful supported GET."""
    user = getattr(g, "current_user", None)
    if (request.method != "GET" or request.path not in PARTNER_FILTER_PATHS
            or PARTNER_FILTER_KEY not in request.args or not user
            or str(getattr(user, "role", "")).upper() == "PARTNER"
            or not 200 <= response.status_code < 400):
        return response
    value = partner_filter_value(request)
    response.set_cookie(PARTNER_FILTER_COOKIE, value, max_age=2592000 if value else 0,
                        httponly=True, secure=request.is_secure, samesite="Lax", path="/")
    return response


def partner_filter_menu() -> dict[str, Any]:
    """Load the small organization menu only when a full authenticated header renders."""
    cached = getattr(g, "_partner_filter_menu", None)
    if cached is not None:
        return cached
    selected = partner_filter_value(request)
    orgs = get_db().query(PartnerOrg.id, PartnerOrg.name).order_by(PartnerOrg.name).all()
    choices = [("", "전체 주문"), ("all", "협력사 전체")]
    choices.extend((str(org.id), org.name) for org in orgs)
    label = dict(choices).get(selected, "없는 협력사")
    supported = request.path in PARTNER_FILTER_PATHS
    endpoint = request.endpoint if supported else "erp_dashboard.erp_dashboard"
    args = request.args.to_dict() if supported else {}
    for key in ("page", "order", "focus_order", "view", "foms_shell", "mobile_chunk", "from_history", "from_dashboard"):
        args.pop(key, None)
    items = []
    for value, name in choices:
        href = url_for(endpoint, **{**args, PARTNER_FILTER_KEY: value})
        items.append({"value": value, "name": name, "href": href, "selected": value == selected})
    g._partner_filter_menu = {"active": bool(selected), "label": label, "items": items}
    return g._partner_filter_menu


def partner_filter_current() -> str:
    """Read the current company for fragment chrome without loading organization names."""
    return partner_filter_value(request)


def inject_partner_filter() -> dict[str, Any]:
    """Expose the lazy menu without reading inputs or querying on fragment responses."""
    return {
        "partner_filter_menu": partner_filter_menu,
        "partner_filter_current": partner_filter_current,
        "partner_filter_off_for": is_partner_filter_off_for,
    }
