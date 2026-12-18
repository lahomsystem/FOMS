"""Tablet split-view master list helpers (P1-05)."""

from __future__ import annotations

from typing import Any

from flask import has_request_context, request

from foms.services.auth.freelancer_menu import freelancer_menu_items
from foms.services.auth.freelancer_scope import could_be_freelancer, is_freelancer_user
from foms.services.common.erp_navigation_contract import (
    ERP_PRIMARY_NAV_PATHS,
    ERP_TAB_IDS,
)
from foms.services.erp_mobile_order_display import resolve_queue_card_schedule
from foms.services.production.nav_target import production_nav_href

# Rail labels/icons mirror the erp_mobile_shell.html nav catalog (short rail
# labels); the path/id ordering is the erp_navigation_contract SSOT (parallel
# ERP_PRIMARY_NAV_PATHS × ERP_TAB_IDS tuples). No policy is duplicated: this only
# adds presentation (label + Font Awesome icon) keyed by the contract tab id.
_RAIL_LABELS: dict[str, str] = {
    "dashboard": "대시보드",
    "measurement": "실측",
    "drawing_workbench": "도면",
    "production": "생산",
    "shipment": "출고",
    "as": "AS",
    "construction": "시공",
    "completion": "완료",
    "history": "이력",
}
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
}
# CONSTRUCTION team sees only these stages (mirrors erp_mobile_shell/erp_sub_nav
# _allowed_ids for CONSTRUCTION) and no calculator.
_CONSTRUCTION_RAIL_IDS: frozenset[str] = frozenset(
    {"shipment", "construction", "completion", "history"}
)
#: 생산팀 계정 태블릿 레일(2026-11-27 사장님 결정): 장갑 낀 손의 잘못 누름을 막으려 이 여섯만 보인다(차례는 계약 차례 그대로).
#: 완료는 2026-12-18 사장님 지시로 더했다. 빠진 화면은 주소로 열면 그대로 열린다 — 메뉴 칸만 숨긴다.
#: 폰 아래 메뉴 · 더보기 · PC 메뉴는 이 값을 쓰지 않는다.
_PRODUCTION_RAIL_IDS: frozenset[str] = frozenset(
    {"drawing_workbench", "production", "shipment", "as", "construction", "completion"}
)
#: 생산 탭의 모든 화면(보드 · 첫 화면 · 전체 화면 시트 · 인쇄)이 이 아래에 있다 — 레일 강조 판정 접두어.
_PRODUCTION_RAIL_PREFIX = "/erp/production"
_CALCULATOR_ITEM: dict[str, str] = {
    "id": "calculator",
    "label": "계산기",
    "icon": "fas fa-calculator",
    "href": "/wdcalculator",
}


def build_split_master_cards(orders: list[dict[str, Any]], *, active_order_id: int | None = None) -> list[dict[str, Any]]:
    """Build master pane card descriptors from dashboard order rows."""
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
                # detail_href = HTMX fragment body (split-shell.js swaps this into the
                # detail pane). edit_href = canonical full edit page — used as the card
                # <a href> so a full navigation / new tab / middle-click (or any HTMX
                # miss) lands on the styled page instead of a raw fragment document (W15).
                "detail_href": f"/api/foms/fragment/order/{oid}/edit?open=erp-order",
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

    Non-construction users get all nine ERP primary stages (dashboard→history,
    ordered per ``erp_navigation_contract``) plus the calculator; CONSTRUCTION-team
    users get only shipment/construction/completion/history and no calculator —
    reusing the same permission branch as erp_mobile_shell/erp_sub_nav.

    Args:
        user: Current user; needs a ``team`` attribute. ``None`` → full menu.
        active_id: Tab id to highlight as the current tab.

    Returns:
        Side-tab descriptors with ``id``/``label``/``icon``/``href``/``active``.
    """
    if _is_active_freelancer(user):
        # 켜진 프리랜서는 문지기가 여는 화면만(PC 메뉴와 같은 목록 — 판 화면 · 견적 계산기 · 내 수수료).
        return [
            {"id": it["id"], "label": it["label"], "icon": it["icon"], "href": it["href"],
             "active": _freelancer_item_active(it, active_id)}
            for it in freelancer_menu_items()
        ]
    construction = _is_construction_team(user)
    production_team = _is_production_team(user)
    items: list[dict[str, Any]] = []
    for path, tab_id in zip(ERP_PRIMARY_NAV_PATHS, ERP_TAB_IDS):
        if construction and tab_id not in _CONSTRUCTION_RAIL_IDS:
            continue
        if production_team and tab_id not in _PRODUCTION_RAIL_IDS:
            continue
        items.append(
            {
                "id": tab_id,
                "label": _RAIL_LABELS[tab_id],
                "icon": _RAIL_ICONS[tab_id],
                # 생산 칸(설계서 2026-11-21-production-pc-viewer §9-4): 누구든 첫 화면(2026-11-27 옛 보드 없앰).
                # PC 메뉴 · 폰 메뉴와 같은 한 함수.
                "href": production_nav_href(user) if tab_id == "production" else path,
                "active": tab_id == active_id,
            }
        )
    if not construction and not production_team:
        items.append({**_CALCULATOR_ITEM, "active": active_id == "calculator"})
    return items


def resolve_tablet_rail_active_id(path: str) -> str:
    """Resolve the active rail tab id for a request path (longest segment-prefix match).

    Matches ``path`` against ``ERP_PRIMARY_NAV_PATHS`` on segment boundaries (so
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
        The matching ``ERP_TAB_IDS`` entry, ``"calculator"`` for the calculator page,
        or ``""`` when nothing matches.
    """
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
    for nav_path, tab_id in zip(ERP_PRIMARY_NAV_PATHS, ERP_TAB_IDS):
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
    items = build_split_side_items(user, active_id=resolve_tablet_rail_active_id(path))
    for item in items:
        if item["id"] == "production":
            item["match"] = _PRODUCTION_RAIL_PREFIX
    return items
