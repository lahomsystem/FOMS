"""Environment-backed feature flags and cohort rollout helpers."""

from __future__ import annotations

import os
import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from werkzeug.wrappers import Request

__all__ = [
    "env_bool",
    "env_bool_or_mobile_v2",
    "env_id_list",
    "is_cohort_all",
    "is_drawing_board_b4_enabled",
    "is_enabled_for_user",
    "is_item_construction_done_enabled",
    "is_mobile_v2_shell",
    "is_naver_workbench_enabled",
    "prefers_mobile_wizard_client",
    "resolve_shell_variant",
    "resolve_shell_variant_cached",
    "should_render_new_order_wizard",
    "surface_gate_context",
    "wants_desktop_queue_surfaces",
    "wants_mobile_width_surfaces",
    "wants_wide_only_surfaces",
    "wants_wide_viewport_surfaces",
    "wizard_new_order_enabled",
]

_MOBILE_UA_RE = re.compile(
    r"(android|webos|iphone|ipod|blackberry|iemobile|opera mini|mobile)",
    re.IGNORECASE,
)

_TRUTHY = frozenset({"true", "1", "yes", "y", "on"})
_COHORT_ALL_TOKENS = frozenset({"all", "*"})


def env_bool(key: str, default: bool = False) -> bool:
    """Return whether an environment variable is truthy.

    Args:
        key: Environment variable name.
        default: Value used when ``key`` is unset.

    Returns:
        True when the normalized env value is one of true/1/yes/y/on.
    """
    raw = os.getenv(key, str(default))
    return raw.strip().lower() in _TRUTHY


def env_bool_or_mobile_v2(key: str, *, mobile_v2_active: bool = False) -> bool:
    """Return explicit env flag, or mobile v2 cohort when env is unset.

    P0-02~04 gap patch: cohort users see thumbnails without extra ops flags.
    Explicit ``false`` / ``0`` still disables rollout.

    Args:
        key: Environment variable name (e.g. ``FOMS_V3_DRAWING_THUMB_ENABLED``).
        mobile_v2_active: Whether ERP mobile v2 shell is active for the user.

    Returns:
        Parsed env value when set; otherwise ``mobile_v2_active``.
    """
    raw = os.getenv(key)
    if raw is None or not raw.strip():
        return mobile_v2_active
    return raw.strip().lower() in _TRUTHY


def env_id_list(key: str) -> set[int]:
    """Parse a comma-separated list of integer user ids from the environment.

    Args:
        key: Environment variable name.

    Returns:
        Set of parsed integer ids; non-numeric tokens are ignored.
    """
    raw = os.getenv(key, "")
    return {int(part) for part in raw.split(",") if part.strip().isdigit()}


def is_cohort_all(key: str) -> bool:
    """Return whether a cohort env value requests rollout to all users.

    Recognizes comma-separated tokens ``all``, ``*``, or ``ALL`` (case-insensitive
    for ``all``). Numeric ids in the same value are ignored when an all-token is
    present.

    Args:
        key: Environment variable name (e.g. ``FOMS_V3_SHELL_COHORT``).

    Returns:
        True when any comma-separated token is an all-rollout sentinel.
    """
    raw = os.getenv(key, "")
    for part in raw.split(","):
        if part.strip().lower() in _COHORT_ALL_TOKENS:
            return True
    return False


def is_enabled_for_user(
    flag: str,
    user_id: int | None = None,
    cohort_key: str | None = None,
) -> bool:
    """Check whether a flag is enabled for a specific user via cohort whitelist.

    Global flag must be truthy. Cohort may be a numeric id list, the sentinel
    ``all`` / ``*`` / ``ALL`` (case-insensitive for ``all``), or empty. When the
    cohort env is empty, the flag is treated as disabled even if the global
    switch is on.

    Args:
        flag: Flag name, with or without the ``_ENABLED`` suffix.
        user_id: Current user id, or None when unauthenticated.
        cohort_key: Optional env var name for the cohort id list. When omitted,
            ``{base}_COHORT`` is derived from ``flag``.

    Returns:
        True when the flag is on, ``user_id`` is set, and either the cohort env
        contains an all-rollout token or ``user_id`` is in the parsed id list.
    """
    enabled_key = flag if flag.endswith("_ENABLED") else f"{flag}_ENABLED"
    if not env_bool(enabled_key):
        return False
    base = flag[:-8] if flag.endswith("_ENABLED") else flag
    ck = cohort_key or f"{base}_COHORT"
    if is_cohort_all(ck):
        return user_id is not None
    cohort = env_id_list(ck)
    if not cohort:
        return False
    return user_id is not None and user_id in cohort


#: 기기 포인터 쿠키 이름과 값 — 부트(layout_head.html 인라인 + ``static/js/runtime/foms-pointer-hint-boot.js``)가 심는다.
POINTER_COOKIE = "foms_ptr"
_POINTER_VALUES = frozenset({"fine", "coarse"})


def pointer_hint(request: "Request | None" = None) -> str:
    """``foms_ptr`` 쿠키를 읽는 **한 곳** — ``'coarse'``(터치 기기) · ``'fine'``(마우스 PC) · ``''``(모름).

    ``''`` 의 뜻은 모든 판정에서 같다 — **"아직 모른다"**(첫 요청 · 쿠키 차단 · 이상한 값). 그래서
    (1) 터치에서만 보이는 표면은 그린다(CSS 가 마우스에서 끈다 — 느릴 뿐 화면이 비지 않는다, :func:`wants_coarse_pointer_surfaces`),
    (2) 터치 기기임이 확인돼야 하는 것(생산 쓰기 단추, ``pc_view.production_screen_flags``)은 그리지 않고 PC 꼴도 아니다 —
    대신 표식을 남겨 부트가 쿠키를 심은 뒤 터치 기기면 한 번 다시 받는다(``write_omitted_marker.html``).
    즉 "모름"은 마우스 PC 로도 터치 기기로도 확정하지 않는다(2026-11-22 — 두 읽기가 따로 놀던 것을 하나로).

    Args:
        request: Flask/Werkzeug request(``cookies`` 를 가진 것) 또는 None(활성 request context 사용, 없으면 모름).

    Returns:
        ``'coarse'`` · ``'fine'`` · ``''``.
    """
    req = request
    if req is None:
        from flask import has_request_context
        from flask import request as flask_request

        if not has_request_context():
            return ""
        req = flask_request
    cookies = getattr(req, "cookies", None) or {}
    value = cookies.get(POINTER_COOKIE)
    return value if value in _POINTER_VALUES else ""


def wants_coarse_pointer_surfaces(request: "Request | None" = None) -> bool:
    """터치 전용(``pointer: coarse``) 표면을 이 요청에 렌더해야 하는지 판정한다.

    ``foms_ptr`` 쿠키는 pre-paint 부트(layout_head.html 인라인 + SSOT 사본
    ``static/js/runtime/foms-pointer-hint-boot.js``)가 ``matchMedia('(pointer: coarse)')``
    결과로 심는다. 마우스 기기(``fine``)에서는 시공 태블릿 작업 모드처럼 coarse 전용
    미디어쿼리로만 표시되는 표면이 **구조적으로 표시 불가능**하므로 렌더를 생략한다
    (스테이징 실측 241.8KB = 시공 fragment 의 32.4%).

    안전 폴백: 쿠키 미설정(첫 요청·쿠키 차단)이나 미지의 값이면 True — 즉 현행대로
    전부 렌더한다. 판정을 못 할 때 화면이 비는 대신 느려지기만 하도록 기울인다
    ("모름"의 뜻은 :func:`pointer_hint` 한 곳).

    뷰포트 폭 기반 표면(모바일 셸 ``max-width: 991.98px``)에는 쓰면 안 된다. 그쪽은
    PC 창을 좁히는 것만으로 필요해지는데 pointer 값은 그대로라 오판한다.

    Args:
        request: Flask/Werkzeug request 또는 None(활성 request context 사용).

    Returns:
        coarse 전용 표면을 렌더해야 하면 True.
    """
    return pointer_hint(request) != "fine"


#: 광폭 전용 표면이 처음 나타나는 브레이크포인트(px). 물리 화면의 긴 변이 이 값
#: 미만인 기기는 어떤 방향으로도 해당 미디어쿼리에 도달할 수 없다.
WIDE_SURFACE_MIN_PX: int = 992


def wants_wide_only_surfaces(request: "Request | None" = None) -> bool:
    """``min-width: 992px`` 전용 표면을 이 요청에 렌더해야 하는지 판정한다.

    ``foms_scr`` 쿠키는 pre-paint 부트(layout_head.html 인라인 + SSOT 사본
    ``static/js/runtime/foms-screen-hint-boot.js``)가 ``max(screen.width,
    screen.height)``로 심는다. 긴 변이 992 미만인 기기(=폰)는 세로든 가로든
    ``min-width: 992px`` 미디어쿼리에 **구조적으로 도달할 수 없으므로**, 그 조건에서만
    보이는 데스크톱 작업 큐를 보내는 것은 순수 낭비다(스테이징 실측 주문 280.0KB ·
    시공 127.8KB · 생산 119.6KB).

    ``screen``은 기기 고정 특성이다 — 창 크기 조절로 바뀌지 않고, 회전하면 width/height
    가 서로 바뀔 뿐 최댓값은 그대로다. 그래서 :func:`wants_coarse_pointer_surfaces` 와
    같은 계열의 안전한 판정이며, 뷰포트(``innerWidth``) 기반 판정과 달리 값이 낡지 않는다.

    **768 기준 표면에는 쓰면 안 된다.** AS 데스크톱 표(``d-md-block``)는 폰 가로
    (예: 844px)에서 실제로 표시되므로 이 게이트로 스킵하면 화면이 빈다(실측 확인).

    안전 폴백: 쿠키 미설정(첫 요청·쿠키 차단)·숫자 아님·음수/0 이면 True — 현행대로
    전부 렌더한다. 판정을 못 할 때 화면이 비는 대신 느려지기만 하도록 기울인다.

    Args:
        request: Flask/Werkzeug request 또는 None(활성 request context 사용).

    Returns:
        광폭 전용 표면을 렌더해야 하면 True.
    """
    req = request
    if req is None:
        from flask import has_request_context
        from flask import request as flask_request

        if not has_request_context():
            return True
        req = flask_request
    cookies = getattr(req, "cookies", None)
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


def wants_mobile_width_surfaces(request: "Request | None" = None) -> bool:
    """뷰포트 폭 기반 모바일 v2 대시보드 표면을 이 요청에 렌더해야 하는지 판정한다.

    대상은 ``.foms-mobile-v2-dashboard``·``.foms-drawing-mobile-dashboard`` 처럼 광폭에서
    ``foms-mobile-v2-surfaces-hide.css`` 가 ``display:none !important`` 로 끄는 표면이다. 그
    은닉 조건은 ``(min-width: 992px)`` 이면서 ``landscape`` · ``pointer: fine`` · ``pointer: none``
    중 하나다. 이 판정은 그 조건이 **쿠키로 확인될 때만** False 를 낸다:

    - 마우스(``foms_ptr=fine``) + 지금 창이 992 이상(``foms_vw`` 가 ``wide`` 또는 ``tall``).
    - 터치(``foms_ptr=coarse``) + 지금 창이 992 이상 **가로**(``foms_vw=wide``) — 태블릿 가로
      (2026-11-14, 원장 §29: 태블릿 가로가 폰 표면을 통째로 받아 숨기고 있었다). 992 이상
      **세로** 터치(``tall``, 큰 태블릿 세로)는 은닉 식에 안 걸려 표면을 실제로 보여 준다.

    왜 쿠키 둘이 다 필요한가:

    - ``foms_ptr`` (기기 고정)만으로는 안 된다. PC 창을 992 아래로 좁히면 같은 마우스 기기에서도
      모바일 표면이 필요해진다(:func:`wants_coarse_pointer_surfaces` 문서의 금지 사유).
    - ``foms_vw`` (지금 창 구간 ``narrow``/``wide``/``tall``)만으로도 안 된다. 폭 992 이상 **세로
      터치**(``tall``)는 은닉 조건에 안 걸려 모바일 표면을 실제로 보여 준다.

    ``foms_vw`` 는 pre-paint 부트(layout_head.html 인라인 + SSOT 사본
    ``static/js/runtime/foms-viewport-hint-boot.js``)가 ``matchMedia('(min-width: 992px)')`` 와
    ``matchMedia('(orientation: portrait)')`` 로 심는다 — 992 미만 ``narrow``, 992 이상 가로
    ``wide``, 992 이상 세로 ``tall``. 창이 폭 경계를 넘거나 방향이 바뀔 때마다 다시 쓴다. 창 폭은 기기 고정 특성이 아니라 값이 낡을 수
    있으므로 **되돌리는 길**이 짝으로 있다 — 이 판정으로 생략된 자리에는
    ``data-foms-mobile-surface-omitted`` 표식이 남고, 창이 좁아져 표면이 보여야 하는데 표식이
    있으면 ``static/js/runtime/erp-shell.js`` 가 지금 화면을 다시 받아 온다.

    안전 폴백: 쿠키가 하나라도 없거나(첫 요청·쿠키 차단) 미지의 값이면 True — 현행대로
    전부 렌더한다. 판정을 못 할 때 화면이 비는 대신 느려지기만 하도록 기울인다.

    Args:
        request: Flask/Werkzeug request 또는 None(활성 request context 사용).

    Returns:
        모바일 폭 표면을 렌더해야 하면 True. 광폭 마우스 PC · 태블릿 가로로 확인될 때만 False.
    """
    req = request
    if req is None:
        from flask import has_request_context
        from flask import request as flask_request

        if not has_request_context():
            return True
        req = flask_request
    cookies = getattr(req, "cookies", None)
    if cookies is None:
        return True
    pointer = cookies.get("foms_ptr")
    viewport = cookies.get("foms_vw")
    if pointer == "fine" and viewport in ("wide", "tall"):
        return False
    return not (pointer == "coarse" and viewport == "wide")


def wants_desktop_queue_surfaces(request: "Request | None" = None) -> bool:
    """PC 작업 큐처럼 **태블릿 가로에서 CSS 가 끄는** 데스크톱 표면을 렌더해야 하는지 판정한다.

    대상(태블릿 화면이 대신하는 PC 표면): 주문 PC 작업 목록(``.erp-dashboard-workqueue``) ·
    시공 PC 작업 큐(``.foms-construction-legacy-queue``) ·
    실측 PC 표(``.erp-measurement-desktop-shell``). 은닉 규칙은 모두
    ``body.erp-mobile-v2-layout`` 아래 ``(min-width: 992px) and (orientation: landscape) and
    (pointer: coarse)`` 한 식이다(foms-tablet-landscape.css · foms-tablet-construction.css ·
    foms-tablet-measurement.css). 그래서 템플릿은 반드시
    ``erp_mobile_v2_enabled`` 와 함께 쓴다(코호트 밖은 은닉 CSS 자체가 없다).

    이 판정은 ``foms_ptr=coarse`` **그리고** ``foms_vw=wide``(992 이상 가로)일 때만 False 다 —
    은닉 식과 같은 세 조건이다. 같은 조건에서 :func:`wants_mobile_width_surfaces` 도 False 라
    대시보드에는 모바일 표면 생략 표식(``data-foms-mobile-surface-omitted``)이 늘 함께 남는다.
    태블릿을 세로로 돌리면 은닉 식이 풀리고 ``erp-shell.js`` 가 그 표식을 보고 지금 화면을 다시
    받는다 — 그때 쿠키는 ``narrow``/``tall`` 이라 이 표면도 다시 그려진다(되돌림 길 공유).

    예외: ``X-FOMS-PC-TABLE`` 머리글이 오면 태블릿 가로여도 True — 실측 [이미지 저장]이 찍을 PC 표를
    누를 때만 따로 받는다(image-export-table.js).

    안전 폴백: 쿠키가 하나라도 없거나 미지의 값이면 True — 현행대로 전부 렌더한다.

    Args:
        request: Flask/Werkzeug request 또는 None(활성 request context 사용).

    Returns:
        데스크톱 작업 큐 표면을 렌더해야 하면 True. 태블릿 가로로 확인될 때만 False.
    """
    req = request
    if req is None:
        from flask import has_request_context
        from flask import request as flask_request

        if not has_request_context():
            return True
        req = flask_request
    cookies = getattr(req, "cookies", None)
    if cookies is None:
        return True
    if (getattr(req, "headers", None) or {}).get("X-FOMS-PC-TABLE") == "1":
        return True
    return not (cookies.get("foms_ptr") == "coarse" and cookies.get("foms_vw") == "wide")


def wants_wide_viewport_surfaces(request: "Request | None" = None) -> bool:
    """폰(터치 + 992 미만 창)에서 CSS 가 끄는 **넓은 창 표면**을 이 요청에 렌더해야 하는지 판정한다.

    :func:`wants_desktop_queue_surfaces` 의 폰 쪽 짝이다(2026-11-16, 원장 §29 다음 일). 대상 둘:

    - 태블릿 가로 화면(시공 작업 모드 · 생산 칸반 · 실측 split · 도면 작업실 · 출고 하루치 표 ·
      AS 대조 · 주문 태블릿 큐) — base ``display:none`` 이고 표시는
      ``(min-width: 992px) and (orientation: landscape) and (pointer: coarse)`` 한 식뿐이다.
    - 모바일 셸이 끄는 PC 표면(주문 머리 · 프로세스 맵 · 실측 펼친 줄 · 도면 PC 표 · 주문 split) —
      ``body.erp-mobile-v2-layout`` 아래 ``(max-width: 991.98px)`` 에서 ``display:none``
      (foms-shell.css · layout_head.html 임계 CSS · Bootstrap ``d-lg-block``). 그래서 템플릿은
      반드시 ``erp_mobile_v2_enabled`` 와 함께 쓴다.

    둘 다 **창 폭 992 미만**이면 포인터와 무관하게 안 보인다. 그래도 ``foms_ptr=coarse`` **그리고**
    ``foms_vw=narrow`` 일 때만 False 다 — 마우스 PC 는 좁힌 창이라도 지금 출력 그대로 둔다(되돌림 길이
    덜 도는 쪽, 바이트 대조 범위 밖으로 넓히지 않는다).

    창 폭은 낡을 수 있다(폴더블 펼침 · 화면 분할 · 작은 태블릿 세로→가로). 그래서 되돌리는 길이 짝으로
    있다 — 생략한 자리에 ``data-foms-wide-surface-omitted`` 표식(wide_surface_omitted_marker.html)을
    남기고, 창이 992 이상이 됐는데 표식이 있으면 ``static/js/runtime/foms-wide-surface-recover.js`` 가
    지금 화면을 다시 받는다(그때 쿠키는 ``wide``/``tall`` 이라 표면이 돌아온다).

    안전 폴백: 쿠키가 하나라도 없거나 미지의 값이면 True — 현행대로 전부 렌더한다.

    Args:
        request: Flask/Werkzeug request 또는 None(활성 request context 사용).

    Returns:
        넓은 창 표면을 렌더해야 하면 True. 폰(터치 + 좁은 창)으로 확인될 때만 False.
    """
    req = request
    if req is None:
        from flask import has_request_context
        from flask import request as flask_request

        if not has_request_context():
            return True
        req = flask_request
    cookies = getattr(req, "cookies", None)
    if cookies is None:
        return True
    return not (cookies.get("foms_ptr") == "coarse" and cookies.get("foms_vw") == "narrow")


def surface_gate_context() -> dict[str, bool]:
    """템플릿 표면 게이트 5종을 한 번에 낸다(``inject_status_list`` 가 펼쳐 싣는다).

    - ``coarse_pointer_surfaces``: 마우스 기기면 False(터치 전용 표면 생략).
    - ``wide_only_surfaces``: 화면 긴 변 < 992(폰)면 False(광폭 전용 표면 생략).
    - ``mobile_width_surfaces``: 광폭 마우스 PC · 태블릿 가로면 False(CSS 가 끄는 모바일 v2 표면 생략).
    - ``desktop_queue_surfaces``: 태블릿 가로만 False(태블릿 화면이 대신하는 PC 작업 큐 생략).
    - ``wide_viewport_surfaces``: 폰(터치 + 992 미만 창)만 False(태블릿 가로 화면 · 모바일 셸이 끄는 PC 표면 생략).

    뒤의 셋은 창 폭·방향에 따라 바뀌므로 프래그먼트 버전 키(fragment_revalidation._surface_hint_material)가
    같은 판정을 재료로 쓴다. 템플릿에서 뒤의 둘은 ``erp_mobile_v2_enabled`` 와 함께 쓴다(코호트 밖은 은닉 CSS 가 없다).
    모두 쿠키만 읽는다(쿼리 0).

    Returns:
        템플릿 변수 이름 → 판정값.
    """
    return {
        "coarse_pointer_surfaces": wants_coarse_pointer_surfaces(),
        "wide_only_surfaces": wants_wide_only_surfaces(),
        "mobile_width_surfaces": wants_mobile_width_surfaces(),
        "desktop_queue_surfaces": wants_desktop_queue_surfaces(),
        "wide_viewport_surfaces": wants_wide_viewport_surfaces(),
    }


def resolve_shell_variant(user_id: int | None) -> str:
    """활성 ERP 셸 variant(``legacy``/``v2``)를 단일 기준으로 판정한다.

    모바일 v2 코호트 자격이 있으면 ``v2``, 없으면 ``legacy``다.

    예전에는 여기에 3번째 값 ``v3``(Field OS 셸)가 있었고 ``foms_shell_pref`` 쿠키로
    v2↔v3 를 오갔다. v3 셸은 2026-09-28 에 통째로 지웠다 — 이제 그 쿠키는 읽지 않으므로
    옛 쿠키(``foms_shell_pref=v3``)가 남은 기기도 v2 셸을 받는다.

    코호트 env 이름 ``FOMS_V3_SHELL_COHORT`` 는 역사적 이름일 뿐 **v2 모바일 코호트 키**다.
    Railway 환경변수가 이 이름으로 걸려 있으므로 v3 삭제와 무관하게 바꾸지 않는다.

    Args:
        user_id: 현재 사용자 id(미인증 시 None).

    Returns:
        ``"legacy"`` 또는 ``"v2"``.
    """
    if is_enabled_for_user(
        "ERP_MOBILE_V2_ENABLED", user_id, cohort_key="FOMS_V3_SHELL_COHORT"
    ):
        return "v2"
    return "legacy"


def is_naver_workbench_enabled(user_id: int | None) -> bool:
    """네이버 수집 워크벤치(UI 개편 본체) 자격 판정 — 2단계 게이트.

    기본 off 다. 꺼져 있으면 기존 트리아지 화면이 그대로 뜬다.

    게이트를 두는 이유는 롤백만이 아니다. 네이버 계약 테스트 79건 중 22건이 정확
    마크업을 물고 있어, 개편을 그 위에 바로 얹으면 그것들이 전부 빨개진다 — 그러면
    개편 도중 들어오는 **다른** 회귀를 감지하지 못한다. off 경로를 green 으로 남긴다.

    쿠키 토글은 두지 않는다(관리자 화면이라 코호트만으로 충분하고, 표면을 늘리지 않는다).

    Args:
        user_id: 현재 사용자 id(미인증 시 None).

    Returns:
        워크벤치를 보여줄 자격이 있으면 True.
    """
    return is_enabled_for_user(
        "FOMS_NAVER_WORKBENCH_ENABLED", user_id, cohort_key="FOMS_NAVER_WORKBENCH_COHORT"
    )


def is_naver_partial_claim_enabled(user_id: int | None) -> bool:
    """네이버 워크벤치 취소·반품의 **상품주문 일부 선택**(NVCLAIM-PARTIAL-01) 자격 판정.

    기본 off 다. 꺼져 있으면 오늘 모달(집 전체 취소·반품)이 그대로 뜨고, 라우트는
    ``product_order_ids`` 목록을 받으면 403 으로 튕긴다 — 켜기 전에는 어떤 경로로도
    일부 선택이 네이버로 나가지 않는다. **롤백 = 이 게이트를 끄는 것**이다.

    라우트 3곳이 **같은 게이트**를 본다: 취소·반품 라우트의 목록 인자
    (``product_order_ids``)와 미리보기 라우트(``claim-plan``). 한쪽만 열면 열린 화면이
    403/404 를 받는다(워크벤치 게이트와 같은 규율). 코호트는 워크벤치 게이트 안에서
    더 좁게 잡는다 — 실호출 전 스테이징 측정 계정 1명만 켜는 용도다.

    Args:
        user_id: 현재 사용자 id(미인증 시 None).

    Returns:
        일부 선택 UI·라우트를 열 자격이 있으면 True.
    """
    return is_enabled_for_user(
        "FOMS_NAVER_PARTIAL_CLAIM_ENABLED", user_id,
        cohort_key="FOMS_NAVER_PARTIAL_CLAIM_COHORT",
    )


def is_ship_phone_v2_enabled(user_id: int | None) -> bool:
    """출고 화면 새 판(폰 내 주문 일정표 · PC 출고표 '준비' 칸) 자격 — 설계서 2026-12-03-mobile-shipment-my-schedule §5.

    기본 off. ``FOMS_SHIP_PHONE_V2_ENABLED`` 가 참이고 사람 번호가 ``FOMS_SHIP_PHONE_V2_COHORT``(쉼표 목록 · ``all``)에 있을 때만
    켜진다(Railway web 서비스 값). 꺼져 있으면 출고 화면 · 세부 창이 지금과 같다(읽기 쿼리도 지금 그대로).

    Args:
        user_id: 현재 사용자 id(미인증 시 None).

    Returns:
        새 판을 보여 줄 사람이면 True.
    """
    return is_enabled_for_user("FOMS_SHIP_PHONE_V2_ENABLED", user_id, cohort_key="FOMS_SHIP_PHONE_V2_COHORT")


def is_drawing_board_b4_enabled(user_id: int | None) -> bool:
    """도면 작업실 PC 첫 화면 새 판(가로 모니터 날짜 판 B4) 자격 — 사람별 스위치 ``drawing_board_b4``.

    기본 off. ``FOMS_DRAWING_BOARD_B4_ENABLED`` 가 참이고 사람 번호가 ``FOMS_DRAWING_BOARD_B4_COHORT``(쉼표 목록 · ``all``)에
    있을 때만 켜진다(Railway web 서비스 값). 꺼져 있으면 도면 작업실 화면 · 읽기 쿼리가 지금과 같다.

    Args:
        user_id: 현재 사용자 id(미인증 시 None).

    Returns:
        새 판을 보여 줄 사람이면 True.
    """
    return is_enabled_for_user("FOMS_DRAWING_BOARD_B4_ENABLED", user_id, cohort_key="FOMS_DRAWING_BOARD_B4_COHORT")


def is_naver_bulk_dispatch_enabled() -> bool:
    """네이버 **일괄 발송처리 실행**이 켜져 있나 (NAVER-BULKDISPATCH-01 T4).

    **코호트를 쓰지 않는다 — 전역 킬스위치 하나뿐이다.** 워크벤치 게이트
    (:func:`is_naver_workbench_enabled`)는 user-id 코호트라, 그걸 재사용하면 코호트 밖
    실측 담당자에게 실행 라우트가 403 이 된다. 진입점이 두 곳(워크벤치·실측 대시보드)인
    기능에서 한쪽을 조용히 죽이는 게이트는 쓸 수 없다.

    누가 누를 수 있는지는 **롤**이 정한다(ADMIN·MANAGER). 이 스위치의 일은 "기능 자체를
    당장 끌 수 있는가" 하나다 — 되돌릴 수 없는 조작이라 그 손잡이가 필요하다.

    기본값은 **꺼짐**이다. 켜려면 Railway 에 ``FOMS_NAVER_BULK_DISPATCH_ENABLED=1``.

    Returns:
        켜져 있으면 True.
    """
    return env_bool("FOMS_NAVER_BULK_DISPATCH_ENABLED")


def is_naver_return_reject_enabled() -> bool:
    """네이버 **반품 거부**가 켜져 있나 (T8-S3).

    **env 기본값은 꺼짐, 운영은 켜져 있다.** 2026-09-01 에 규격이 확인돼
    ``client.reject_return_product_order`` 가 열렸다(설계서 §2, 공개 문서 원문). 그전까지
    이 스위치가 닫고 있던 것은 "화면은 다 있는데 네이버로 나가는 한 줄만 비어 있는" 상태였다
    — 그 상태로 버튼이 보이면 담당자가 눌러 놓고 안 나간 줄 모른다.

    **운영은 2026-09-01 에 켰다**(web 재배포 ``09aeca29``). 남은 것은 관리자가 화면에서
    상용구 문장을 확정하는 일뿐이다 — 코드 5종은 아무도 저장하지 않았을 때의 기본값이다.

    **이 스위치는 web 전용이다.** 읽는 곳은 ``foms/web/admin/naver_ingest.py`` 두 곳
    (pane 재진술·라우트 가드)뿐이고, 워커의 ``run_naver_fulfillment_task`` 는 게이트를 보지
    않는다(큐에 들어온 일은 이미 라우트가 통과시킨 것이다). **``WORKER`` 에 변수를 넣거나
    재배포하지 마라** — worker 는 1 대라 재배포가 큐를 전면 정지시킨다.

    켤 때: 변수만 넣으면 **안 켜진다**. 실행 중 프로세스는 옛 env 를 들기 때문에, 재배포한
    컨테이너의 부팅 시각이 변수 등록보다 뒤라는 것을 확인한 뒤에만 "켜졌다"고 말한다.

    **거부는 불가역이고 문장이 구매자에게 그대로 간다.** 그래서 남은 관문은 상용구 문장
    확정이다 — 코드 기본 5종은 **법률 검토를 거친 문안이 아니다**(설계서 §7 Q1).

    코호트를 쓰지 않는 이유는 일괄 발송처리와 같다 — 이 스위치의 일은 "기능 자체를 당장
    끌 수 있는가" 하나이고, 누가 누를 수 있는지는 **롤**(ADMIN·MANAGER)이 정한다.

    Returns:
        켜져 있으면 True.
    """
    return env_bool("FOMS_NAVER_RETURN_REJECT_ENABLED")


def is_naver_cancel_approve_enabled() -> bool:
    """네이버 **취소 요청 승인**이 켜져 있나 (T9-G1).

    **기본값은 꺼짐.** 켜려면 Railway ``web`` 에 ``FOMS_NAVER_CANCEL_APPROVE_ENABLED=1``.

    **승인하면 환불이 확정되고 되돌리는 엔드포인트가 없다.** 취소를 **거절**하는 API 는
    아예 존재하지 않는다(철회는 구매자만 한다) — 잘못 눌러도 되돌릴 곳이 없다. 그래서
    반품 승인과 **게이트를 따로 판다**: 진짜 클레임 1건에서 이쪽을 먼저 켜 성공을 확인한
    뒤에 반품 승인을 켠다. 하나로 묶으면 첫 실호출이 두 배선의 동시 검증이 되어, 실패했을
    때 어느 쪽이 틀렸는지 안 갈린다.

    **이 스위치는 web 전용이다.** 읽는 곳은 ``foms/web/admin/naver_ingest.py`` 두 곳
    (pane 재진술·라우트 가드)뿐이고, 워커의 ``run_naver_fulfillment_task`` 는 게이트를 보지
    않는다(큐에 들어온 일은 이미 라우트가 통과시킨 것이다). **``WORKER`` 에 변수를 넣거나
    재배포하지 마라** — worker 는 1 대라 재배포가 큐를 전면 정지시킨다.

    켤 때: 변수만 넣으면 **안 켜진다**. 실행 중 프로세스는 옛 env 를 들기 때문에, 재배포한
    컨테이너의 부팅 시각이 변수 등록보다 뒤라는 것을 확인한 뒤에만 "켜졌다"고 말한다.

    코호트를 쓰지 않는 이유는 반품 거부와 같다 — 이 스위치의 일은 "기능 자체를 당장 끌 수
    있는가" 하나이고, 누가 누를 수 있는지는 **롤**(ADMIN·MANAGER)이 정한다.

    Returns:
        켜져 있으면 True.
    """
    return env_bool("FOMS_NAVER_CANCEL_APPROVE_ENABLED")


def is_naver_return_approve_enabled() -> bool:
    """네이버 **반품 승인 독립 버튼**이 켜져 있나 (T9-G2).

    **기본값은 꺼짐.** 켜려면 Railway ``web`` 에 ``FOMS_NAVER_RETURN_APPROVE_ENABLED=1``.

    **이 스위치는 독립 버튼만 연다.** 반품 접수 모달의 ``승인까지 한 번에`` 체크박스
    (T8-S2, 운영 배포 완료)는 이 게이트와 **무관하게** 지금처럼 동작한다 — 이미 나가 있는
    경로를 이 작업이 끄지 않는다.

    독립 버튼이 필요한 이유는 비대칭이다: 고객이 먼저 낸 반품 앞에서 화면이 내주는 불가역
    버튼이 ``반품 거부`` 하나뿐이었다. 승인 버튼이 없어서 담당자가 거부를 누르게 되는
    구조를 방치할 수 없다.

    web 전용·worker 무변경·부팅 시각 확인 규율은 :func:`is_naver_cancel_approve_enabled`
    와 같다.

    Returns:
        켜져 있으면 True.
    """
    return env_bool("FOMS_NAVER_RETURN_APPROVE_ENABLED")


def is_mobile_v2_shell(variant: str) -> bool:
    """shell variant가 모바일 v2 셸인지 판정한다.

    기존 ``erp_mobile_v2_enabled`` / ``flag_mobile_v2`` boolean의 파생 계약이다.
    ``variant == "v2"``는
    ``is_enabled_for_user("ERP_MOBILE_V2_ENABLED", uid, "FOMS_V3_SHELL_COHORT")``
    값과 100% 동일하다.

    Args:
        variant: :func:`resolve_shell_variant` 반환값.

    Returns:
        v2 셸이 활성이면 True.
    """
    return variant == "v2"


def resolve_shell_variant_cached(user_id: int | None) -> str:
    """요청 스코프(flask.g)에 user_id별 1회 캐시된 shell variant를 반환한다.

    context_processor 3 injector와 뷰가 한 요청 안에서
    :func:`resolve_shell_variant`(env 파싱)를 중복 호출하지 않도록
    요청당 user_id마다 1회만 계산한다. request context가 없으면(백그라운드
    작업·단위 테스트) 캐시 없이 직접 위임한다.

    Args:
        user_id: 현재 사용자 id(미인증 시 None).

    Returns:
        ``"legacy"`` 또는 ``"v2"``.
    """
    from flask import g, has_request_context

    if not has_request_context():
        return resolve_shell_variant(user_id)
    cache = getattr(g, "_foms_shell_variant_cache", None)
    if cache is None:
        cache = {}
        g._foms_shell_variant_cache = cache
    if user_id not in cache:
        cache[user_id] = resolve_shell_variant(user_id)
    return cache[user_id]


def wizard_new_order_enabled(user_id: int | None = None) -> bool:
    """주문 생성 wizard(모바일 4단계) 기능 활성 여부.

    전역 ``FOMS_WIZARD_NEW_ORDER_ENABLED`` 플래그가 켜져 있거나, 사용자가 ERP
    모바일 v2 코호트에 속하면 wizard API·draft 경로를 활성화한다.
    실제 ``/add`` 렌더는 :func:`should_render_new_order_wizard`가 모바일
    클라이언트 여부까지 함께 판정한다.

    Args:
        user_id: 현재 사용자 id(미인증 시 None).

    Returns:
        wizard 기능을 켜야 하면 True.
    """
    if env_bool("FOMS_WIZARD_NEW_ORDER_ENABLED"):
        return True
    return is_enabled_for_user(
        "ERP_MOBILE_V2_ENABLED", user_id, cohort_key="FOMS_V3_SHELL_COHORT"
    )


def prefers_mobile_wizard_client(request: Request) -> bool:
    """모바일 new-order wizard 셸을 노출해야 하는 클라이언트인지 판정.

    모바일 v2 FAB·휴대폰 브라우저는 wizard로, PC 브라우저는 데스크톱
    ``add_order`` 탭 UI로 분기하기 위한 단일 기준이다.

    Args:
        request: 현재 Flask/Werkzeug request.

    Returns:
        wizard 셸을 렌더해야 하면 True.
    """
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
    """``/add`` GET에서 wizard 셸을 렌더할지 여부.

    Args:
        user_id: 현재 사용자 id(미인증 시 None).
        request: 현재 Flask/Werkzeug request.

    Returns:
        wizard 셸을 렌더해야 하면 True.
    """
    if not wizard_new_order_enabled(user_id):
        return False
    return prefers_mobile_wizard_client(request)


def is_item_construction_done_enabled() -> bool:
    """제품마다 '시공 끝' 표시(한 주문 여러 시공일 2단계)가 켜져 있나.

    **기본값은 켜짐**(2026-11-21 사장님 결정 — 운영에도 바로 켠다). 문제가 생기면
    ``FOMS_ITEM_CONSTRUCTION_DONE_ENABLED=0`` 으로 끈다. 끄면 완료 창 체크 · 생산 단계 시공 기록 ·
    CS · 완료 문지기 · 시공일 "어느 날을 어느 날로" 옮기기가 모두 지금 전과 같아진다.
    전이 엔진이 이 판정을 읽으므로 web · WORKER 등 서비스마다 같은 값을 둔다.
    설계: ``docs/specs/2026-11-21-item-construction-done_SPEC.md``.
    """
    return env_bool("FOMS_ITEM_CONSTRUCTION_DONE_ENABLED", default=True)


def is_production_date_split_enabled() -> bool:
    """생산 탭에서 한 주문을 제품 시공일별로 나눠 보이고 날짜마다 완료할 수 있게 하나.

    **기본값은 켜짐**(2026-12-16 사장님 승인). 문제가 생기면 ``FOMS_PRODUCTION_DATE_SPLIT_ENABLED=0`` 으로 끈다.
    끄면 생산 탭 · 작업 시트 · 밤 자동 넘김이 모두 지금 전처럼 주문 한 건으로 움직이고, 이미 적어 둔 날짜 완료 표시는 무시한다.
    밤 자동 넘김도 이 값을 읽으므로 web · WORKER · FOMS-cron · SIDEFX 에 같은 값을 둔다.
    설계: ``docs/specs/2026-12-17-split-date-production_SPEC.md``.
    """
    return env_bool("FOMS_PRODUCTION_DATE_SPLIT_ENABLED", default=True)
