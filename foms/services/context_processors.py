"""Flask context processors and template filters."""

from __future__ import annotations

import json
import logging
import os
import time
from collections import namedtuple
from typing import Any

from flask import g, request, session, url_for

from foms.services.feature_flags import (
    env_bool, env_bool_or_mobile_v2,
    is_mobile_v2_shell,
    is_naver_workbench_enabled,
    resolve_shell_variant_cached,
    should_render_new_order_wizard,
    surface_gate_context,
    wizard_new_order_enabled,
)
from foms.services.asset_urls import asset_url, asset_version
from foms.services.datetime_kst import format_datetime_kst
from foms.services.integrations.naver_commerce.triage_count import get_triage_pending_count
from foms.services.common.ept_b7_profile import phase, template_mark
from foms.services.common.geocode_config import KAKAO_JS_API_KEY
from foms.services.common.release_watch import public_release_id
from foms.services.common.menu_choice import MENU_LABELS, visible_menu_ids_for_current_user
from foms.services.construction.as_tab_access import account_sees_as_tab
from foms.services.orders.order_flag_permissions import can_toggle_factory2_flag, can_toggle_order_flags
from foms.services.orders.order_as_owner_view import as_worker_kept_stages, order_as_owner_view
from foms.services.orders.remake_state import enabled as remake_enabled
from foms.web.auth import ROLES
from foms.services.orders.status_constants import BULK_ACTION_STATUS, STATUS
from foms.services.orders.team_labels import team_label
from foms.services.production.screen_flags import production_template_flags
from foms.persistence.main.db import get_db
from foms.persistence.main.models import User
from foms.services.erp_shipment_settings import load_erp_shipment_settings, orderer_select_options
from foms.services.menu_config import load_menu_config

__all__ = [
    "parse_json_string_filter",
    "parse_json_string",
    "inject_statuses",
    "inject_status_list",
    "utility_processor",
    "inject_menu",
    "inject_foms_flags",
    "inject_foms_stage_catalog",
    "register_context_processors",
]


# ADMIN "다른 사용자로 전환" 드롭다운 유저 목록 — 프로세스별 60s 캐시(매 렌더 전체 조회 제거).
# 목록은 거의 불변이라 최대 60s stale 은 안전하다.
_ADMIN_SWITCH_USERS_TTL_SEC = 60.0
_ADMIN_SWITCH_USERS_CACHE: dict[str, Any] = {"ts": 0.0, "users": []}

# 세션 밖(detached) lazy-load 회피용 경량 객체. 템플릿(layout_nav.html)이 참조하는
# u.id / u.name / u.username 3필드만 담는다. ORM User를 그대로 캐시하면 세션 만료 후
# 템플릿 접근 시 DetachedInstanceError가 나므로 반드시 이 형태로 변환해 캐시한다.
AdminSwitchUser = namedtuple("AdminSwitchUser", "id name username")


def _get_admin_switch_users(db: Any, current_user_id: Any) -> list[AdminSwitchUser]:
    """ADMIN 전환 드롭다운용 활성 유저 목록(자기 제외)을 캐시 경유로 반환한다.

    캐시는 자기 제외를 적용하지 않은 전체 활성 유저(모든 ADMIN 뷰어 공통)를 담아
    캐시 1개를 모든 관리자가 공유한다. 자기 제외(id != current_user_id)는 캐시 반환 후
    파이썬 필터로 적용해 뷰어별 캐시 분기를 없앤다. order_by(name)은 캐시 시점에 적용.

    Args:
        db: 활성 DB 세션.
        current_user_id: 결과에서 제외할 현재 사용자 id.

    Returns:
        detached-safe 경량 객체 리스트(id/name/username 접근 가능).
    """
    now = time.time()
    cache = _ADMIN_SWITCH_USERS_CACHE
    if now - cache["ts"] < _ADMIN_SWITCH_USERS_TTL_SEC:
        cached_users = cache["users"]
    else:
        rows = (
            db.query(User.id, User.name, User.username)
            .filter(User.is_active == True)  # noqa: E712 (SQL boolean, not Python identity)
            .order_by(User.name)
            .all()
        )
        cached_users = [AdminSwitchUser(r.id, r.name, r.username) for r in rows]
        cache["users"] = cached_users
        cache["ts"] = now
    return [u for u in cached_users if u.id != current_user_id]


def parse_json_string_filter(value: Any) -> Any:
    """Template filter: parse JSON-like strings, fallback to {} on failure."""
    if not value:
        return {}
    if isinstance(value, dict):
        return value
    try:
        return json.loads(value)
    except (ValueError, TypeError):
        return {}


def parse_json_string(json_string: str | None) -> Any | None:
    """Template helper: parse json_string, fallback to None on failure."""
    if not json_string:
        return None
    try:
        return json.loads(json_string)
    except json.JSONDecodeError:
        return None


def inject_statuses() -> dict[str, Any]:
    """Inject status constants."""
    return {
        "ALL_STATUS": STATUS,
        "BULK_ACTION_STATUS": BULK_ACTION_STATUS,
    }


def _current_shell_variant() -> str:
    """현재 요청 사용자의 shell variant를 요청당 1회 캐시로 반환한다.

    ``g.current_user``에서 uid를 파생해 :func:`resolve_shell_variant_cached`에
    위임한다. 3개 injector가 공유하는 단일 진입점으로, 요청당 env 파싱을
    1회로 줄여 중복 계산을 제거한다.

    Returns:
        ``"legacy"`` 또는 ``"v2"``.
    """
    current_user = getattr(g, "current_user", None)
    uid = current_user.id if current_user else None
    return resolve_shell_variant_cached(uid)


class LazyBadgeCount:
    """템플릿이 **실제로 쓸 때만** 세는 뱃지 숫자.

    왜 필요한가: 이 값은 컨텍스트 프로세서가 넣으므로 ``render_template`` 마다 계산됐는데,
    정작 뱃지를 그리는 건 ``layout_nav.html`` · ``orders/index.html`` ·
    ``admin/naver_ingest.html`` 셋뿐이다. ERP 셸의 **프래그먼트 응답**(``?view=fragment``)은
    레이아웃을 안 싣는데도 같은 값을 계산하고 버렸다 — 탭 전환이 곧 프래그먼트 요청이라
    "탭 왕복이 느리다"는 신고의 한 축이었다.

    실측(2026-09-11 스테이징, claude_master, 워크벤치 코호트 안, 콜드):

    ==================================  ==========  =========  ================
    응답                                 render_ms   nvbadge    layout_nav 렌더
    ==================================  ==========  =========  ================
    ``/erp/dashboard``                       423.0      382ms   예(뱃지 156)
    ``/erp/dashboard?view=fragment``         590.2      552ms   **아니오**
    ==================================  ==========  =========  ================

    즉 프래그먼트는 552ms 를 **쓰지도 않을 값**에 썼다. 지연 평가하면 그 요청의 비용이
    0 이 되고, 뱃지를 실제로 그리는 전체 문서는 동작·숫자가 그대로다.

    세는 **정의는 건드리지 않는다** — ``get_triage_pending_count`` 를 그대로 부른다.
    모집단 정의를 SQL COUNT 로 옮기는 길은 계약상 막혀 있다(``triage_count.py``
    ``_workbench_group_count`` docstring: 취소 표식 JSONB·발주확인 전 집 때문에 SQL 술어로는
    같은 수가 안 나온다, nav 67 · 탭 45 불일치 전례).

    Jinja 가 쓰는 통로(``{% if x %}`` → ``__bool__``, ``{{ x }}`` → ``__str__``)와 파이썬
    쪽 통상 통로를 모두 덮는다. 계산은 1회만 하고 결과를 붙든다(같은 렌더에서 여러 번
    써도 한 번).
    """

    __slots__ = ("_compute", "_value", "_done")

    def __init__(self, compute: Any) -> None:
        self._compute = compute
        self._value = 0
        self._done = False

    def _get(self) -> int:
        if not self._done:
            # phase 계측은 실제 계산 시점에 걸어야 헤더가 진실을 말한다 —
            # 지연 평가 뒤에도 nvbadge 가 0 이면 "안 썼다"는 뜻이 된다.
            with phase("nvbadge"):
                self._value = self._compute()
            self._done = True
        return self._value

    def __int__(self) -> int:
        return self._get()

    def __index__(self) -> int:
        return self._get()

    def __bool__(self) -> bool:
        return bool(self._get())

    def __str__(self) -> str:
        return str(self._get())

    def __repr__(self) -> str:
        return repr(self._get())

    def __format__(self, spec: str) -> str:
        return format(self._get(), spec)

    def __eq__(self, other: Any) -> bool:
        return self._get() == other

    def __hash__(self) -> int:
        return hash(self._get())


def inject_status_list() -> dict[str, Any]:
    """Inject status lists and current-user context into templates."""
    display_status = {k: v for k, v in STATUS.items() if k != "DELETED"}
    bulk_action_status = {k: v for k, v in STATUS.items() if k != "DELETED"}
    current_user = getattr(g, "current_user", None)

    admin_switch_users: list[AdminSwitchUser] = []
    impersonating_from_id = session.get("impersonating_from")
    # 수집 확인 대기 뱃지: 트리아지 화면을 쓸 수 있는 역할(T14-A 전 직원 개방)에만 계산.
    # VIEWER 는 화면 접근이 막혀 있으므로 쿼리를 내지 않는다. 30초 전역 캐시라
    # 역할이 늘어도 nav 렌더 비용은 그대로다.
    # 모집단은 **그 사람이 링크를 눌렀을 때 볼 목록**과 같아야 한다 — 워크벤치 v3 게이트가
    # 켜졌으면 처리 탭 목록(확인 큐 ∪ 발주확인 전), 아니면 옛 확인 대기 큐(v3 계약 §6).
    naver_triage_pending: Any = 0
    if current_user:
        db = get_db()
        if current_user.role == "ADMIN":
            admin_switch_users = _get_admin_switch_users(db, current_user.id)
        if current_user.role in ("ADMIN", "MANAGER", "STAFF"):
            # 이 뱃지는 **모든 페이지 렌더**에 실린다. 워크벤치 v3 게이트가 켜지면
            # 모집단이 COUNT 1회에서 처리 탭 목록 전체(조회 4~6회 + 스냅샷 JSONB 파싱
            # 수백 건)로 바뀐다 — 코호트를 넓히기 전에 **추정이 아니라 실측**이 있어야
            # 한다(2026-08-24 승격 게이트 1). 30초 캐시 히트는 0ms 로 찍히므로 캐시
            # 미스(콜드) 표본만 골라낼 수 있다. 진단 전용이라 응답을 깨지 않는다.
            #
            # 계산은 **템플릿이 값을 쓸 때까지 미룬다**(:class:`LazyBadgeCount`). 뱃지를
            # 그리는 템플릿은 셋뿐인데 프래그먼트 응답은 레이아웃을 안 싣고도 이 값을
            # 계산하고 버렸다(스테이징 콜드 552ms). phase 계측도 실제 계산 시점으로 따라간다.
            naver_triage_pending = LazyBadgeCount(
                lambda _db=db, _uid=current_user.id: get_triage_pending_count(
                    _db, workbench=is_naver_workbench_enabled(_uid)))

    erp_order_enabled = env_bool("ERP_ORDER_ENABLED", default=True)
    shell_variant = _current_shell_variant()
    erp_mobile_v2_enabled = is_mobile_v2_shell(shell_variant)
    use_direct_upload_env = env_bool("USE_DIRECT_UPLOAD", default=True)
    try:
        from foms.services.storage import get_storage

        storage = get_storage()
        use_direct_upload = use_direct_upload_env and storage.storage_type in ("r2", "s3")
    except Exception:
        use_direct_upload = False

    return {
        "STATUS": display_status,
        "BULK_ACTION_STATUS": bulk_action_status,
        "ALL_STATUS": STATUS,
        "ROLES": ROLES,
        "current_user": current_user,
        "admin_switch_users": admin_switch_users,
        "impersonating_from_id": impersonating_from_id,
        "naver_triage_pending": naver_triage_pending,
        "erp_order_enabled": erp_order_enabled,
        # ORDER-FLAG-01: 체크박스 활성 여부 — 서버 게이트와 같은 판정(라홈시스템은 영업도).
        "can_toggle_order_flags": can_toggle_order_flags(current_user),
        "can_toggle_factory2_flag": can_toggle_factory2_flag(current_user),
        "erp_mobile_v2_enabled": erp_mobile_v2_enabled,
        # 표면 게이트 5종(터치 전용 · 광폭 전용 · 모바일 폭 · 데스크톱 큐 · 넓은 창) — 정본 feature_flags.surface_gate_context.
        # 창 폭·방향에 따라 바뀌므로 프래그먼트 버전 키가 같은 판정을 재료로 쓴다(fragment_revalidation._surface_hint_material).
        **surface_gate_context(),
        "shell_variant": shell_variant,
        "use_direct_upload": use_direct_upload,
    }


logger = logging.getLogger(__name__)


def manager_name_options() -> list[str]:
    """담당자 입력 칸의 후보 목록 — 출고설정 실측담당자 이름(표시 순서대로).

    주문 담당자는 자유 입력이라 표기가 조금만 달라도 안내 문자의 담당자 연락처가
    대표번호로 떨어진다(:func:`foms.api.share._settings_manager_phone` 이 이름 일치로
    번호를 찾는다). 후보를 띄워 주면 대부분은 고르고, 목록에 없는 사람은 그대로 직접
    칠 수 있다 — datalist 라 값 자체는 제약하지 않는다.

    호출한 템플릿에서만 설정을 읽으므로 다른 화면 렌더 비용은 늘지 않는다.

    Returns:
        중복 없는 담당자 이름 목록. 설정을 못 읽으면 빈 목록(입력은 그대로 동작).
    """
    try:
        settings = load_erp_shipment_settings() or {}
    except Exception:
        logger.warning('담당자 후보 목록 조회 실패 — 빈 목록으로 렌더한다', exc_info=True)
        return []
    entries = settings.get("measurement_manager") or []
    names: list[str] = []
    seen: set[str] = set()
    for entry in sorted(
        (e for e in entries if isinstance(e, dict)),
        key=lambda e: (e.get("sort_order", 999), str(e.get("name") or "")),
    ):
        name = str(entry.get("name") or "").strip()
        if name and name not in seen:
            seen.add(name)
            names.append(name)
    return names


def utility_processor() -> dict[str, Any]:
    """Inject small template utility helpers."""
    return {
        "parse_json_string": parse_json_string,
        "foms_manager_name_options": manager_name_options,
        "foms_orderer_select_options": orderer_select_options,
        "foms_order_as_owner_view": order_as_owner_view,
        "foms_as_worker_kept_stages": as_worker_kept_stages,
    }


#: 시공팀 PC 위 메뉴에 오를 수 있는 주문 탭의 주소(시공팀이 고를 수 없는 줄은 판정 함수가 이미 걸러 이 표에 없다).
_CONSTRUCTION_TOP_ENDPOINTS = {
    "production": "erp_production_page.erp_production_home",
    "shipment": "erp_shipment_page.erp_shipment_dashboard",
    "as": "erp_as_page.erp_as_dashboard",
    "construction": "erp_construction_page.erp_construction_dashboard",
    "completion": "erp_completion_page.erp_completion_dashboard",
}


def inject_menu() -> dict[str, Any]:
    """Inject menu config; the construction team's order tabs come from visible_menu_ids (MENUCHOICE-01)."""
    menu = load_menu_config()
    if isinstance(menu, dict):
        user = getattr(g, "current_user", None)
        if user and getattr(user, "team", None) == "CONSTRUCTION":
            menu = dict(menu)
            ids = [i for i in (visible_menu_ids_for_current_user() or ()) if i in _CONSTRUCTION_TOP_ENDPOINTS]
            ids.sort(key=lambda i: i == "as")  # AS 는 맨 끝에 둔다(켜는 날 차례 불변; 안정 정렬)
            menu["main_menu"] = [{"id": i, "name": MENU_LABELS[i], "url": url_for(_CONSTRUCTION_TOP_ENDPOINTS[i])} for i in ids]
    return {"menu": menu}


def inject_as_installer() -> dict[str, Any]:
    """AS 담당 기사님인지(ASINST-01) — 폰 아래 탭 · PC 메뉴에 AS 를 더할지 템플릿이 이 값 하나만 본다(쿼리 0)."""
    return {"is_as_installer": account_sees_as_tab(getattr(g, "current_user", None))}


def inject_foms_flags() -> dict[str, Any]:
    """Inject v1.1 design feature flags for template cohort rollout."""
    current_user = getattr(g, "current_user", None)
    uid = current_user.id if current_user else None
    shell_variant = _current_shell_variant()
    mobile_v2 = is_mobile_v2_shell(shell_variant)
    split_flag = env_bool_or_mobile_v2(
        "FOMS_TABLET_SPLIT_VIEW_ENABLED",
        mobile_v2_active=mobile_v2,
    )
    show_new_order_wizard = (
        request.endpoint == "order_pages.add_order"
        and should_render_new_order_wizard(uid, request)
    )
    return {
        "flag_mobile_v2": mobile_v2,
        "shell_variant": shell_variant,
        "flag_tokens_v2": env_bool("FOMS_DESIGN_TOKENS_V2_ENABLED", True),
        # wizard draft/API 활성(코호트·전역 플래그). 실제 /add 렌더·chrome 숨김은 show_new_order_wizard.
        "flag_wizard": wizard_new_order_enabled(uid),
        "show_new_order_wizard": show_new_order_wizard,
        "flag_inline": env_bool("FOMS_INLINE_EDIT_ENABLED"),
        # 현장 스펙 피커(ERP order 항목 ▾ 선택 UI + 저장 스냅샷). 기본 on,
        # 비활성화하려면 FOMS_ERP_SPEC_PICKER_ENABLED=false.
        # (2026-08-04 자동 가격계산 제거로 개명 — 구 FOMS_ERP_SPEC_CALC_ENABLED는
        #  기존 배포 환경변수 호환을 위해 fallback으로만 읽는다.)
        "flag_spec_picker": env_bool(
            "FOMS_ERP_SPEC_PICKER_ENABLED",
            env_bool("FOMS_ERP_SPEC_CALC_ENABLED", True),
        ),
        "flag_split_view": split_flag,
        # split 셸 마크업은 v2 셸 전용: 그 스타일(foms-split-view.css 기본 은닉 포함)이
        # v2 전용 surfaces 번들(layout_head shell_variant=='v2' 게이트)로만 로드된다.
        "foms_split_enabled": mobile_v2 and split_flag,
        "flag_rum_baseline": env_bool("FOMS_RUM_BASELINE_ENABLED", True),
        "flag_offline_sw": env_bool("FOMS_OFFLINE_SW_ENABLED"),
        "flag_bottom_nav_htmx": env_bool("FOMS_BOTTOM_NAV_HTMX_ENABLED"),
        # 재시공(장 하나만 다시 만들기) 스위치 FOMS_REMAKE_ENABLED — 꺼지면 기사님 [재시공 접수] 단추 · 시트가 아예 없다.
        "flag_remake": remake_enabled(),
        **production_template_flags(),  # 생산 화면 스위치(flag_floor_alarm 현장 알람 · flag_pen_record 펜 기록 — 기본 꺼짐, 거짓이면 새 마크업 0)
        # 고객 공유 모달 카톡 공유(Kakao JS SDK v2) 키. 공유 전용 앱을 분리하면
        # KAKAO_SHARE_JS_KEY 로 덮어쓰고, 기본은 지도와 같은 앱 키(스펙 §5 사용자
        # 확인 대기 — 도메인 등록 전에는 SDK init 이 실패하고 버튼이 비활성으로 표면화).
        "foms_kakao_share_js_key": os.environ.get("KAKAO_SHARE_JS_KEY", "")
        or KAKAO_JS_API_KEY,
    }


_FOMS_STAGE_CATALOG: list[dict[str, str]] | None = None


def _foms_stage_catalog() -> list[dict[str, str]]:
    """8단계 워크플로 카탈로그(code+label, 진행 순서)를 1회 빌드 후 캐시해 반환한다.

    순서·표시명 SSOT 는 :data:`foms.services.order_timeline_v3.STAGE_SEQUENCE`
    (RECEIVED→MEASURE→…→COMPLETED). 태블릿 사이드 시트 파이프라인이 소비하며, JS 에
    단계 목록을 하드코딩하지 않도록 서버에서 data-* 속성으로 내려보낸다. 상수라 모듈
    수명 내 1회만 빌드한다(요청마다 재계산 없음).

    Returns:
        ``[{"code": <표준 코드>, "label": <한글 표시명>}, ...]`` 8원소.
    """
    global _FOMS_STAGE_CATALOG
    if _FOMS_STAGE_CATALOG is None:
        # Lazy import: order_timeline_v3 는 datetime_kst 만 끌어와 경량이지만, bootstrap
        # import 순서 리스크를 원천 차단하려 요청 시점(첫 렌더)에 로드한다.
        from foms.services.order_timeline_v3 import STAGE_SEQUENCE

        _FOMS_STAGE_CATALOG = [
            {"code": code, "label": label} for code, label, _slug in STAGE_SEQUENCE
        ]
    return _FOMS_STAGE_CATALOG


def inject_foms_stage_catalog() -> dict[str, Any]:
    """Inject the 8-stage workflow catalog for the tablet side-sheet pipeline.

    Returns the cached ``foms_stage_catalog`` list (no query, no per-request compute);
    templates serialize it via ``|tojson`` into ``data-foms-stage-catalog``.
    """
    return {"foms_stage_catalog": _foms_stage_catalog()}


def _tablet_rail_items() -> list[dict[str, Any]]:
    """Lazy rail-item provider bound to the current request (Jinja global body).

    Reads the request-scoped user (``g.current_user``) and ``request.path`` at call
    time so the tablet rail partial computes items only when it actually renders
    (non-/erp and non-tablet pages never invoke it). Delegates all navigation policy
    to :func:`foms.services.foms_split_view.build_tablet_rail_items`.

    Returns:
        Rail item descriptors for the current request.
    """
    # Lazy import: foms_split_view pulls the erp_display/erp_policy chain, which is not
    # yet initialized when context_processors is imported during early app bootstrap
    # (circular import). Importing here (request time) breaks the cycle — same pattern
    # as the canonical lazy storage import in inject_status_list.
    from foms.services.foms_split_view import build_tablet_rail_items

    current_user = getattr(g, "current_user", None)
    return build_tablet_rail_items(current_user, request.path)


def inject_tablet_rail_helper() -> dict[str, Any]:
    """Expose ``foms_tablet_rail_items`` as a lazy Jinja global (T2 tablet rail).

    Returns the callable itself (not its computed result) so the tablet rail partial
    invokes it only when rendered; pages that never include the partial pay no cost.

    Returns:
        Mapping with the ``foms_tablet_rail_items`` template callable.
    """
    return {"foms_tablet_rail_items": _tablet_rail_items}


def register_context_processors(app) -> None:
    """Register all template filters and context processors on the Flask app."""
    app.jinja_env.globals.update(mark=template_mark, asset_url=asset_url)  # mark=계측 전용 · asset_url=내용 해시 ?v=
    app.jinja_env.globals.update(asset_version=asset_version)  # 상대 주소로 부르는 화면은 지문만 쓴다
    # 이 문서를 그린 릴리스(STALE-TAB-01) — layout_scripts.html 의 새 화면 감시가 서버 값과 견준다.
    app.jinja_env.globals.update(foms_release_id=public_release_id)
    app.jinja_env.globals.update(foms_visible_menu_ids=visible_menu_ids_for_current_user)  # MENUCHOICE-01 보이는 메뉴(템플릿은 다음 단위부터)
    app.add_template_filter(parse_json_string_filter, "parse_json_string")
    app.add_template_filter(format_datetime_kst, "format_datetime_kst")
    app.add_template_filter(team_label, "team_label")
    app.context_processor(inject_statuses)
    app.context_processor(inject_status_list)
    app.context_processor(utility_processor)
    app.context_processor(inject_menu)
    app.context_processor(inject_as_installer)
    app.context_processor(inject_foms_flags)
    app.context_processor(inject_foms_stage_catalog)
    app.context_processor(inject_tablet_rail_helper)
