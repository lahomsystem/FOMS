"""브라우저가 보낸 쿠키와 이름을 보고 이 기기에 무엇을 그릴지 정한다.

화면은 폰 · 태블릿 · PC 용을 한 벌에 담아 CSS 로 숨기는데, 어차피 숨길 것까지 보내면 느리다. 그래서 숨길 것이
분명할 때만 뺀다. 쿠키가 없거나 모르는 값이면 다 보낸다. 느릴 뿐 화면이 비지는 않는다.

쿠키 셋은 머리글 템플릿(``partials/shared/layout_head.html`` · ``frame/head/device_hints.html``)에 적힌 스크립트가
화면을 그리기 전에 심고, 심은 값은 다음 요청부터 온다. ``static/js/runtime/foms-*-hint-boot.js`` 는 그 스크립트와
견주려고 둔 사본이라 화면에 싣지 않는다.

- ``foms_ptr``: ``fine``(마우스) · ``coarse``(터치). 기기마다 정해져 있다.
- ``foms_scr``: 화면 긴 변의 px. 기기마다 정해져 있다.
- ``foms_vw``: 지금 창. 992px 보다 좁으면 ``narrow``, 넓으면 가로 ``wide`` · 세로 ``tall``. 창을 바꾸면 달라지므로,
  이 값을 보고 뺀 자리에는 템플릿이 표식을 남기고 창이 바뀌면 브라우저가 화면을 다시 받는다.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from flask import has_request_context
from flask import request as flask_request

from foms.core.flags.switches import wizard_new_order_enabled

if TYPE_CHECKING:
    from werkzeug.wrappers import Request

__all__ = [
    "POINTER_COOKIE",
    "WIDE_SURFACE_MIN_PX",
    "pointer_hint",
    "prefers_mobile_wizard_client",
    "should_render_new_order_wizard",
    "surface_gate_context",
    "wants_coarse_pointer_surfaces",
    "wants_desktop_queue_surfaces",
    "wants_mobile_width_surfaces",
    "wants_wide_only_surfaces",
    "wants_wide_viewport_surfaces",
]

_MOBILE_UA_RE = re.compile(
    r"(android|webos|iphone|ipod|blackberry|iemobile|opera mini|mobile)",
    re.IGNORECASE,
)

POINTER_COOKIE = "foms_ptr"
_POINTER_VALUES = frozenset({"fine", "coarse"})

#: 넓은 화면용 CSS 가 켜지는 너비(px).
WIDE_SURFACE_MIN_PX: int = 992


def _given_or_current(request: Request | None) -> Request | None:
    """받은 요청, 없으면 지금 처리하는 요청. 요청 밖(뒤에서 도는 일)이면 None."""
    if request is not None:
        return request
    return flask_request if has_request_context() else None


def pointer_hint(request: Request | None = None) -> str:
    """마우스 기기면 ``'fine'``, 터치 기기면 ``'coarse'``, 아직 모르면 ``''``.

    모를 때는 어느 쪽으로도 여기지 않는다. 터치용 화면은 그려 두고, 터치 기기에만 보일 단추(생산 쓰기 등)는
    빼 두었다가 쿠키가 심어지면 브라우저가 다시 받는다.
    """
    cookies = getattr(_given_or_current(request), "cookies", None) or {}
    value = cookies.get(POINTER_COOKIE)
    return value if value in _POINTER_VALUES else ""


def wants_coarse_pointer_surfaces(request: Request | None = None) -> bool:
    """터치 기기에서만 보이는 화면을 보내야 하는가. 마우스 기기가 분명할 때만 뺀다.

    창 너비로 숨기는 화면에는 쓰지 않는다. PC 창을 좁히면 필요해지는데 이 값은 그대로다.
    """
    return pointer_hint(request) != "fine"


def wants_wide_only_surfaces(request: Request | None = None) -> bool:
    """992px 이상에서만 보이는 화면을 보내야 하는가. 긴 변이 그보다 짧은 기기(폰)면 뺀다.

    폰은 돌려도 992px 에 닿지 못한다. 768px 부터 보이는 화면에는 쓰지 않는다. 폰을 가로로 들면 실제로 보인다.
    """
    cookies = getattr(_given_or_current(request), "cookies", None)
    if cookies is None:
        return True
    raw = cookies.get("foms_scr")
    if not raw:
        return True
    try:
        longest_px = int(raw)
    except (TypeError, ValueError):
        return True
    if longest_px <= 0:
        return True
    return longest_px >= WIDE_SURFACE_MIN_PX


def wants_mobile_width_surfaces(request: Request | None = None) -> bool:
    """모바일 대시보드를 보내야 하는가. 넓은 창의 PC 와 가로로 든 태블릿이면 뺀다.

    세로로 든 큰 태블릿(``coarse`` · ``tall``)은 모바일 화면을 실제로 보므로 보낸다.
    숨기는 규칙은 ``foms-mobile-v2-surfaces-hide.css`` 에 있다. 그 조건을 고치면 여기도 함께 고친다. 어긋나면 보여야 할
    화면이 빈다.
    """
    cookies = getattr(_given_or_current(request), "cookies", None)
    if cookies is None:
        return True
    pointer = cookies.get("foms_ptr")
    viewport = cookies.get("foms_vw")
    if pointer == "fine" and viewport in ("wide", "tall"):
        return False
    return not (pointer == "coarse" and viewport == "wide")


def wants_desktop_queue_surfaces(request: Request | None = None) -> bool:
    """PC 작업 목록을 보내야 하는가. 가로로 든 태블릿은 태블릿 화면이 대신하므로 뺀다.

    빼는 때가 :func:`wants_mobile_width_surfaces` 의 태블릿 쪽과 같아서 표식을 따로 남기지 않는다. 태블릿을 세로로
    돌리면 그쪽 표식을 보고 화면을 다시 받을 때 이 목록도 함께 돌아온다. 한쪽 조건만 바꾸면 돌아오지 않는다.
    ``X-FOMS-PC-TABLE: 1`` 이 오면 태블릿에도 보낸다. 실측 [이미지 저장]이 PC 표를 찍으려고 따로 받는다.
    모바일 새 화면을 쓰는 사람에게만 숨기는 CSS 가 있으니, 템플릿은 ``erp_mobile_v2_enabled`` 와 함께 쓴다.
    """
    req = _given_or_current(request)
    cookies = getattr(req, "cookies", None)
    if cookies is None:
        return True
    if (getattr(req, "headers", None) or {}).get("X-FOMS-PC-TABLE") == "1":
        return True
    return not (cookies.get("foms_ptr") == "coarse" and cookies.get("foms_vw") == "wide")


def wants_wide_viewport_surfaces(request: Request | None = None) -> bool:
    """넓은 창에서만 보이는 태블릿 · PC 화면을 보내야 하는가. 창이 좁은 터치 기기(폰)면 뺀다.

    마우스 PC 는 창을 좁혀도 그대로 보낸다. 창을 다시 넓힐 때 화면을 새로 받지 않게 하려는 것이다.
    템플릿은 ``erp_mobile_v2_enabled`` 와 함께 쓴다.
    """
    cookies = getattr(_given_or_current(request), "cookies", None)
    if cookies is None:
        return True
    return not (cookies.get("foms_ptr") == "coarse" and cookies.get("foms_vw") == "narrow")


def surface_gate_context() -> dict[str, bool]:
    """템플릿이 이름으로 읽는 다섯 가지 답. 열쇠는 템플릿에 적힌 이름이다.

    여기에 답을 더할 때는 ``fragment_revalidation`` 이 조각 버전을 만드는 재료에도 손으로 더해야 한다. 빠뜨리면
    기기가 달라져도 브라우저가 옛 조각을 그대로 쓴다.
    """
    return {
        "coarse_pointer_surfaces": wants_coarse_pointer_surfaces(),
        "wide_only_surfaces": wants_wide_only_surfaces(),
        "mobile_width_surfaces": wants_mobile_width_surfaces(),
        "desktop_queue_surfaces": wants_desktop_queue_surfaces(),
        "wide_viewport_surfaces": wants_wide_viewport_surfaces(),
    }


def prefers_mobile_wizard_client(request: Request) -> bool:
    """단계별 주문 등록이 어울리는 기기(폰)인가. 주소에 ``?wizard=1`` 이 있으면 PC 도 참."""
    wizard_arg = (request.args.get("wizard") or "").strip().lower()
    if wizard_arg in {"1", "true", "yes"}:
        return True
    sec_mobile = (request.headers.get("Sec-CH-UA-Mobile") or "").strip()
    if sec_mobile == "?1":
        return True
    ua = request.headers.get("User-Agent") or ""
    return _MOBILE_UA_RE.search(ua) is not None


def should_render_new_order_wizard(
    user_id: int | None,
    request: Request,
) -> bool:
    """주문 등록 화면을 단계별로 그릴 것인가. 쓸 수 있는 사람이면서 기기가 어울려야 한다."""
    if not wizard_new_order_enabled(user_id):
        return False
    return prefers_mobile_wizard_client(request)
