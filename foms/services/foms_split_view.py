"""Tablet split-view master list helpers (P1-05)."""

from __future__ import annotations

from typing import Any

from flask import has_request_context, request

from foms.core.area import uses_new
from foms.services.auth.freelancer_menu import freelancer_menu_items
from foms.services.auth.freelancer_scope import could_be_freelancer, is_freelancer_user
from foms.services.common.erp_navigation_contract import (
    ERP_PRIMARY_NAV_PATHS,
    ERP_TAB_IDS,
)
from foms.services.common.menu_choice import MENU_IDS, MENU_LABELS, visible_menu_ids
from foms.services.erp_mobile_order_display import resolve_queue_card_schedule
from foms.services.production.nav_target import production_nav_href

# Rail icons mirror the erp_mobile_shell.html / erp_sub_nav.html nav catalog; the path/id ordering of the nine
# stages is the erp_navigation_contract SSOT (parallel ERP_PRIMARY_NAV_PATHS × ERP_TAB_IDS tuples). Labels and the
# eleven-row order (nine stages + 정산 · 협력사 명세서) come from ``menu_choice`` (설계서 2026-12-20-team-menu-choice
# 3절) — this module only adds presentation (Font Awesome icon + href) keyed by the menu id.
_RAIL_ICONS: dict[str, str] = {
    "dashboard": "fas fa-layer-group",
    "measurement": "fas fa-ruler-combined",
    "drawing_workbench": "fas fa-drafting-compass",
    "production": "fas fa-industry",
    "shipment": "fas fa-truck-loading",
    "as": "fas fa-wrench",
    "construction": "fas fa-hammer",
    "completion": "fas fa-clipboard-check",
    "history": "fas fa-history",
    # 정산 · 협력사 명세서 — 폰 더보기(erp_mobile_shell.html) · PC 둘째 줄(erp_sub_nav.html)이 쓰는 그림 그대로.
    "settlement": "fas fa-coins",
    "partner_statements": "fas fa-file-invoice",
}
#: 계약 경로(아홉 줄) + 정산 · 협력사 명세서 주소(라우트 ``/erp/settlement`` · ``/erp/partner-statements``).
_RAIL_PATHS: dict[str, str] = {
    **dict(zip(ERP_TAB_IDS, ERP_PRIMARY_NAV_PATHS)),
    "settlement": "/erp/settlement",
    "partner_statements": "/erp/partner-statements",
}
#: 생산 탭의 모든 화면(보드 · 첫 화면 · 전체 화면 시트 · 인쇄)이 이 아래에 있다 — 레일 강조 판정 접두어.
_PRODUCTION_RAIL_PREFIX = "/erp/production"
_CALCULATOR_ITEM: dict[str, str] = {
    "id": "calculator",
    "label": "계산기",
    "icon": "fas fa-calculator",
    "href": "/wdcalculator",
}


def build_split_master_cards(
    orders: list[dict[str, Any]], *, active_order_id: int | None = None, can_open: bool = True,
) -> list[dict[str, Any]]:
    """Build master pane card descriptors from dashboard order rows.

    ``can_open`` 이 거짓이면(주문 화면을 열 권한이 없는 사용자) 옆 칸 주소를 비워, 옆 칸에 요약만 보여 준다.
    """
    if uses_new("frame"):
        from foms.areas.frame import split_view
        return split_view.build_split_master_cards(orders, active_order_id=active_order_id, can_open=can_open)
    cards: list[dict[str, Any]] = []
    for row in orders[:30]:
        oid = int(row.get("id") or 0)
        if not oid:
            continue
        stage = str(row.get("stage_badge_label") or row.get("stage") or "")
        schedule = resolve_queue_card_schedule(
            stage=row.get("stage"),
            stage_code=row.get("stage_code"),
            measurement_date=row.get("measurement_date"),
            construction_date=row.get("construction_date"),
        )
        schedule_label = str(schedule.get("label") or "")
        schedule_value = str(schedule.get("value") or "")
        cards.append(
            {
                "order_id": oid,
                "title": str(row.get("customer_name") or f"#{oid}"),
                "stage": stage,
                "meta": stage,
                "subtitle": str(row.get("product_subtitle") or ""),
                "schedule_label": schedule_label,
                "schedule_value": schedule_value,
                "phone": str(row.get("phone") or "-"),
                "address": str(row.get("address") or "-"),
                "manager": str(row.get("manager_name") or "-"),
                # 옆 칸(iframe)에 여는 주문 화면. pane=1 이면 위 · 아래 메뉴와 알림을 뺀다(orders/layout.html).
                # edit_href 는 새 탭 · 가운데 클릭으로 열 때의 온전한 화면이다.
                "detail_href": f"/edit/{oid}?open=erp-order&pane=1" if can_open else "",
                "edit_href": f"/edit/{oid}?open=erp-order",
                "active": active_order_id is not None and oid == active_order_id,
            }
        )
    return cards


def _is_construction_team(user: Any) -> bool:
    """Return whether the user belongs to the CONSTRUCTION team (rail scoping).

    Byte-identical to the ``(current_user.team or '') == 'CONSTRUCTION'`` gate in
    erp_sub_nav.html / erp_mobile_shell.html — no ``.strip()`` (the templates do not
    strip either), so a whitespace-padded ``team`` is classified the same way on both
    the rail and the mobile nav, keeping the two in exact lockstep (no ADMIN
    exception — same as those templates).
    """
    if user is None:
        return False
    return (getattr(user, "team", None) or "") == "CONSTRUCTION"


def _is_production_team(user: Any) -> bool:
    """생산팀 계정(협력사 아님 · 관리자 아님)인지 — erp_mobile_shell.html 의 ``_production_team`` 과 같은 판정.

    관리자(ADMIN)는 팀이 무엇이든 전체 레일을 그대로 본다.
    """
    if user is None:
        return False
    if (getattr(user, "role", None) or "") == "ADMIN":
        return False
    if getattr(user, "partner_org_id", None):
        return False
    return (getattr(user, "team", None) or "") == "PRODUCTION"


def _is_active_freelancer(user: Any) -> bool:
    """켜진 프리랜서인지(FCOMM-01 겹 5 메뉴). 요청 밖(순수 함수 시험)이거나 직원 · 영업팀이 아니면 설정을 읽지 않는다."""
    return has_request_context() and could_be_freelancer(user) and is_freelancer_user(user)


#: 프리랜서 메뉴 id → 레일 판정 id(:func:`resolve_tablet_rail_active_id` 가 돌려주는 값). 이름이 달라 도면 · 견적 계산기에서
#: 레일 강조가 빠졌다(11-08 점검). 내 수수료는 ERP 경로 계약 밖이라 주소로 본다.
_FREELANCER_RAIL_ALIASES = {"drawing": "drawing_workbench", "wdcalculator": "calculator"}


def _freelancer_item_active(item: dict[str, Any], active_id: str) -> bool:
    """프리랜서 레일 칸이 지금 화면인지."""
    if item["id"] == active_id or _FREELANCER_RAIL_ALIASES.get(item["id"]) == active_id:
        return True
    if item["id"] != "my_commission" or not has_request_context():
        return False
    return (request.path or "").rstrip("/") == str(item["href"]).rstrip("/")


def build_split_side_items(user: Any = None, *, active_id: str = "dashboard") -> list[dict[str, Any]]:
    """Build permission-scoped side-rail items for the tablet split shell.

    어느 줄이 보이는지는 팀 · 사람별 메뉴 판정 하나(:func:`menu_choice.visible_menu_ids`)가 정한다 — 폰 · PC 메뉴와 같은 함수다.
    줄 차례는 그 함수가 주는 정본 차례(대시보드 → 이력 → 정산 → 협력사 명세서)이고, 계산기는 열한 줄 밖이라 지금 조건 그대로
    (시공팀 · 생산팀 계정에는 없음)다. 사용자가 ``None`` 이거나 협력사 계정이면 판정 함수 밖이라 아홉 줄 전부.

    Args:
        user: Current user. ``None`` → full menu.
        active_id: Tab id to highlight as the current tab.

    Returns:
        Side-tab descriptors with ``id``/``label``/``icon``/``href``/``active``.
    """
    if uses_new("frame"):
        from foms.areas.frame import split_view
        return split_view.build_split_side_items(
            user, active_id=active_id, here=request.path if has_request_context() else None,
        )
    if _is_active_freelancer(user):
        # 켜진 프리랜서는 문지기가 여는 화면만(PC 메뉴와 같은 목록 — 판 화면 · 견적 계산기 · 내 수수료).
        return [
            {"id": it["id"], "label": it["label"], "icon": it["icon"], "href": it["href"],
             "active": _freelancer_item_active(it, active_id)}
            for it in freelancer_menu_items()
        ]
    visible = visible_menu_ids(user)
    menu_ids = ERP_TAB_IDS if visible is None else visible
    items: list[dict[str, Any]] = []
    for menu_id in MENU_IDS:
        if menu_id not in menu_ids:
            continue
        items.append(
            {
                "id": menu_id,
                "label": MENU_LABELS[menu_id],
                "icon": _RAIL_ICONS[menu_id],
                # 생산 칸(설계서 2026-11-21-production-pc-viewer §9-4): 누구든 첫 화면(2026-11-27 옛 보드 없앰).
                # PC 메뉴 · 폰 메뉴와 같은 한 함수.
                "href": production_nav_href(user) if menu_id == "production" else _RAIL_PATHS[menu_id],
                "active": menu_id == active_id,
            }
        )
    if not _is_construction_team(user) and not _is_production_team(user):
        items.append({**_CALCULATOR_ITEM, "active": active_id == "calculator"})
    return items


def resolve_tablet_rail_active_id(path: str) -> str:
    """Resolve the active rail tab id for a request path (longest segment-prefix match).

    Matches ``path`` against ``_RAIL_PATHS`` (``ERP_PRIMARY_NAV_PATHS`` + 정산 · 협력사 명세서) on segment boundaries (so
    ``/erp/measurement/42`` maps to ``measurement`` but a hypothetical ``/erp/ashley``
    does NOT falsely match ``/erp/as``) and returns the id of the longest matching
    prefix. The calculator lives OUTSIDE the ERP nav contract (at ``/wdcalculator``),
    so it is mapped explicitly to ``"calculator"`` — matching the ``_CALCULATOR_ITEM``
    href — so the global rail highlights 계산기 on that page. No match → empty string so
    the global rail renders with no highlighted tab rather than a false ``dashboard``
    highlight.

    Args:
        path: Current request path (e.g. ``request.path``).

    Returns:
        The matching rail tab id (``ERP_TAB_IDS`` entry, ``settlement`` or
        ``partner_statements``), ``"calculator"`` for the calculator page,
        or ``""`` when nothing matches.
    """
    if uses_new("frame"):
        from foms.areas.frame import split_view
        return split_view.resolve_tablet_rail_active_id(path)
    normalized = (path or "").rstrip("/")
    # Calculator is not an ERP_PRIMARY_NAV_PATHS entry; map it explicitly (segment
    # boundary so /wdcalculatorx does not falsely match).
    if normalized == "/wdcalculator" or normalized.startswith("/wdcalculator/"):
        return "calculator"
    # 생산 첫 화면 · 전체 화면 시트(/erp/production/home · /sheet/<id>)는 계약 경로(보드) 밖이라
    # 접두어 표에 안 걸린다(D19). /erp/production 아래는 전부 생산 탭이고 다른 탭 경로와 겹치지 않는다.
    if normalized == _PRODUCTION_RAIL_PREFIX or normalized.startswith(_PRODUCTION_RAIL_PREFIX + "/"):
        return "production"
    best_id = ""
    best_len = -1
    for tab_id, nav_path in _RAIL_PATHS.items():  # 아홉 줄 + 정산 · 협력사 명세서(레일 칸이 있는 열한 줄 전부)
        prefix = nav_path.rstrip("/")
        if normalized == prefix or normalized.startswith(prefix + "/"):
            if len(prefix) > best_len:
                best_len = len(prefix)
                best_id = tab_id
    return best_id


def build_tablet_rail_items(user: Any = None, path: str = "") -> list[dict[str, Any]]:
    """Build tablet-landscape global rail items for a request path (T2 rail).

    Thin wrapper over :func:`build_split_side_items` that derives the active tab id
    from ``path`` (:func:`resolve_tablet_rail_active_id`) so the global rail highlights
    the current ERP surface. Reuses the exact permission scoping + label/icon catalog
    of the split-shell rail — no navigation policy is duplicated.

    Args:
        user: Current user; needs a ``team`` attribute. ``None`` → full menu.
        path: Current request path used to resolve the active tab.

    D19(2026-11-10): 생산 첫 화면을 볼 수 있는 사람이면 생산 단추가 첫 화면(``/erp/production/home``)으로 간다 —
    옛 보드는 첫 화면 제목 줄 [보드] 단추로. 못 보는 사람은 보드 그대로(켜진 프리랜서도 보드 — 문지기 허용 목록).
    2026-11-21(설계서 production-pc-viewer §9-4)부터 그 주소 판정은 :func:`build_split_side_items` 가 사람마다 한다
    (split 셸 레일도 같은 답). 생산 칸에는 ``match``(강조 접두어)를 실어 tablet-rail-nav.js 가 조각 이동 뒤에도 보드 ·
    첫 화면 모두를 생산으로 강조하게 한다.

    Returns:
        Rail item descriptors (``id``/``label``/``icon``/``href``/``active``; 생산 칸은 ``match`` 도).
    """
    if uses_new("frame"):
        from foms.areas.frame import split_view
        return split_view.build_tablet_rail_items(user, path, here=request.path if has_request_context() else None)
    items = build_split_side_items(user, active_id=resolve_tablet_rail_active_id(path))
    for item in items:
        if item["id"] == "production":
            item["match"] = _PRODUCTION_RAIL_PREFIX
    return items
