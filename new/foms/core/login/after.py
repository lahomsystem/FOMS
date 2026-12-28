"""로그인한 뒤 갈 첫 화면을 고른다.

생산팀은 생산 홈으로, 새 휴대폰 화면을 쓰는 사람이 휴대폰으로 들어오면 휴대폰 홈으로, 나머지는 주문 목록으로 간다.
가려던 화면(``next``)이 있으면 그리로 보내되, 우리 사이트 밖으로는 보내지 않는다.
"""

from __future__ import annotations

from flask import Request, g, redirect, session, url_for
from werkzeug.wrappers import Response

from foms.core.db import get_db
from foms.services.feature_flags import prefers_mobile_wizard_client, wizard_new_order_enabled
from foms.services.orders.order_mutation_policy import normalize_team
from models import User

_BACKSLASH = chr(92)


def should_use_erp_mobile_home(user_id: int | None, request: Request) -> bool:
    """휴대폰 홈(``/erp/dashboard``)을 첫 화면으로 쓰는가. 새 휴대폰 화면을 쓰는 사람이 휴대폰이나 앱으로 들어왔을 때다."""
    if user_id is None or not wizard_new_order_enabled(user_id):
        return False
    if prefers_mobile_wizard_client(request):
        return True
    mobile_app = (request.args.get("mobile_app") or "").strip().lower()
    return mobile_app in {"1", "true", "yes"}


def is_production_home_user(user: object | None) -> bool:
    """생산 홈을 첫 화면으로 쓰는 사람인가. 생산팀이면서 협력사 계정이 아닌 사람이다. PC 로 들어와도 같다.

    프리랜서는 영업팀에만 있어 여기서 따로 거르지 않는다.
    """
    if user is None:
        return False
    if getattr(user, "partner_org_id", None) is not None:
        return False
    return normalize_team(getattr(user, "team", None)) == "PRODUCTION"


def _is_production_home_user_id(user_id: int | None) -> bool:
    """사람 번호로 묻는다. 이 요청이 이미 읽어 둔 사람이면 DB 를 다시 읽지 않는다."""
    if user_id is None:
        return False
    try:
        uid = int(user_id)
    except (TypeError, ValueError):
        return False
    current = getattr(g, "current_user", None)
    if current is not None and getattr(current, "id", None) == uid:
        return is_production_home_user(current)
    return is_production_home_user(get_db().get(User, uid))


def production_home_url(**url_kwargs: str) -> str:
    """생산 홈의 주소."""
    return url_for("erp_production_page.erp_production_home", **url_kwargs)


def authenticated_home_url(*, user_id: int | None, request: Request, **url_kwargs: str) -> str:
    """이 사람이 이 기기에서 처음 볼 화면의 주소. ``url_kwargs`` 는 주소 뒤에 붙는다."""
    if _is_production_home_user_id(user_id):
        return production_home_url(**url_kwargs)
    if should_use_erp_mobile_home(user_id, request):
        return url_for("erp_dashboard.erp_dashboard", **url_kwargs)
    return url_for("order_pages.index", **url_kwargs)


def is_legacy_home_path(path: str | None) -> bool:
    """옛 첫 화면(``/`` · ``/orders``)의 주소인가. 물음표 뒤와 끝의 빗금은 보지 않는다."""
    pathname = (path or "").split("?", 1)[0].rstrip("/") or "/"
    return pathname in ("/", "/orders")


def normalize_internal_next_url(raw_next: str | None, *, fallback: str) -> str:
    """가려던 주소가 우리 사이트 안이면 그대로, 아니면 ``fallback`` 을 준다."""
    if not raw_next:
        return fallback
    next_url = str(raw_next).strip()
    if not next_url or next_url.startswith("//") or not next_url.startswith("/"):
        return fallback
    # 브라우저는 거꾸로 된 빗금을 "/" 로 읽고 탭 · 줄바꿈은 지운다. "/" 다음에 이런 글자가 오면 "//남의주소" 가 되어
    # 다른 사이트로 나간다. werkzeug 는 그 글자를 머리글에 그대로 실어 보내므로 여기서 막는다.
    if _BACKSLASH in next_url or any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in next_url):
        return fallback
    return next_url


def resolve_post_login_redirect(raw_next: str | None, *, user_id: int, request: Request) -> str:
    """로그인하고 나서 갈 주소. 가려던 곳이 옛 첫 화면이면 그 사람의 첫 화면으로 바꿔 준다."""
    fallback = authenticated_home_url(user_id=user_id, request=request)
    next_url = normalize_internal_next_url(raw_next, fallback=fallback)
    if is_legacy_home_path(next_url):
        if _is_production_home_user_id(user_id):
            return production_home_url()
        if should_use_erp_mobile_home(user_id, request):
            return url_for("erp_dashboard.erp_dashboard")
    return next_url


def redirect_to_authenticated_home(
    request: Request, *, user_id: int | None = None, **url_kwargs: str
) -> Response:
    """첫 화면으로 보낸다. ``user_id`` 가 없으면 세션의 사람으로 고른다."""
    resolved_user_id = user_id
    if resolved_user_id is None:
        raw_uid = session.get("user_id")
        resolved_user_id = int(raw_uid) if raw_uid is not None else None
    return redirect(authenticated_home_url(user_id=resolved_user_id, request=request, **url_kwargs))
