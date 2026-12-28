"""태블릿 나눠 보기의 목록 카드와 옆 메뉴 줄, 지금 탭 고르기."""

from __future__ import annotations

from typing import Any

from foms.areas.frame.menu import visible_menu_ids
from foms.areas.frame.menu_items import MENU_IDS, MENU_LABELS
from foms.areas.frame.nav_rules import ERP_PRIMARY_NAV_PATHS, ERP_TAB_IDS
from foms.services.auth.freelancer_menu import freelancer_menu_items
from foms.services.auth.freelancer_scope import could_be_freelancer, is_freelancer_user
from foms.services.erp_mobile_order_display import resolve_queue_card_schedule
from foms.services.production.nav_target import production_nav_href

# 옆 메뉴 그림은 폰 · PC 메뉴와 같은 것을 쓴다. 이름과 차례는 menu_items 가 정하고 여기서는 그림과 주소만 붙인다.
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
    "settlement": "fas fa-coins",
    "partner_statements": "fas fa-file-invoice",
}

#: 메뉴 줄마다의 주소. 탭 아홉 줄에 정산 · 협력사 명세서를 더한다.
_RAIL_PATHS: dict[str, str] = {
    **dict(zip(ERP_TAB_IDS, ERP_PRIMARY_NAV_PATHS)),
    "settlement": "/erp/settlement",
    "partner_statements": "/erp/partner-statements",
}

#: 생산 화면은 모두 이 주소 아래에 있다. 옆 메뉴에서 생산을 켤 때 쓴다.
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
    """대시보드 주문 줄로 왼쪽 목록 카드를 만든다(앞의 30건).

    ``can_open`` 이 거짓이면(주문 화면을 열 권한이 없으면) 옆 칸 주소를 비워 요약만 보여 준다.
    """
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
                # pane=1 이면 옆 칸에서 위 · 아래 메뉴와 알림을 뺀다. edit_href 는 새 탭에서 열 온전한 화면이다.
                "detail_href": f"/edit/{oid}?open=erp-order&pane=1" if can_open else "",
                "edit_href": f"/edit/{oid}?open=erp-order",
                "active": active_order_id is not None and oid == active_order_id,
            }
        )
    return cards


def _is_construction_team(user: Any) -> bool:
    """시공팀인가.

    메뉴 템플릿과 같게 팀 글자를 다듬지 않고 견준다. 관리자도 따로 빼지 않는다.
    """
    if user is None:
        return False
    return (getattr(user, "team", None) or "") == "CONSTRUCTION"


def _is_production_team(user: Any) -> bool:
    """생산팀 계정인가. 관리자와 협력사 계정은 아니라고 본다. 폰 메뉴 템플릿과 같은 판정이다."""
    if user is None:
        return False
    if (getattr(user, "role", None) or "") == "ADMIN":
        return False
    if getattr(user, "partner_org_id", None):
        return False
    return (getattr(user, "team", None) or "") == "PRODUCTION"


def _is_active_freelancer(user: Any, here: str | None) -> bool:
    """켜진 프리랜서인가. 요청 밖이거나 직원 · 영업팀이 아니면 설정을 읽지 않는다."""
    return here is not None and could_be_freelancer(user) and is_freelancer_user(user)


#: 프리랜서 메뉴 id 와 옆 메뉴 id 가 다른 것. 내 수수료는 메뉴 줄 밖이라 주소로 견준다.
_FREELANCER_RAIL_ALIASES = {"drawing": "drawing_workbench", "wdcalculator": "calculator"}


def _freelancer_item_active(item: dict[str, Any], active_id: str, here: str | None) -> bool:
    """프리랜서 메뉴 칸이 지금 화면인가."""
    if item["id"] == active_id or _FREELANCER_RAIL_ALIASES.get(item["id"]) == active_id:
        return True
    if item["id"] != "my_commission" or here is None:
        return False
    return here.rstrip("/") == str(item["href"]).rstrip("/")


def build_split_side_items(
    user: Any = None, *, active_id: str = "dashboard", here: str | None = None,
) -> list[dict[str, Any]]:
    """태블릿 옆 메뉴 줄을 만든다.

    보이는 줄은 :func:`visible_menu_ids` 가 정한다(폰 · PC 메뉴와 같은 함수). 사용자가 없거나 협력사 계정이면 탭 아홉 줄 전부다.
    계산기는 메뉴 줄 밖이라 시공팀 · 생산팀 계정에만 빼고 붙인다.

    Args:
        user: 지금 사용자. ``None`` 이면 아홉 줄 전부.
        active_id: 지금 화면으로 켤 메뉴 id.
        here: 지금 요청의 주소. 요청 밖이면 ``None`` 이고, 그때는 프리랜서도 직원 메뉴를 받는다.

    Returns:
        ``id``/``label``/``icon``/``href``/``active`` 를 담은 줄들.
    """
    if _is_active_freelancer(user, here):
        # 프리랜서는 열 수 있는 화면만 보인다. PC 메뉴와 같은 목록이다.
        return [
            {"id": it["id"], "label": it["label"], "icon": it["icon"], "href": it["href"],
             "active": _freelancer_item_active(it, active_id, here)}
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
                # 생산은 PC · 폰 메뉴와 같은 함수가 주소를 정한다.
                "href": production_nav_href(user) if menu_id == "production" else _RAIL_PATHS[menu_id],
                "active": menu_id == active_id,
            }
        )
    if not _is_construction_team(user) and not _is_production_team(user):
        items.append({**_CALCULATOR_ITEM, "active": active_id == "calculator"})
    return items


def resolve_tablet_rail_active_id(path: str) -> str:
    """주소를 보고 옆 메뉴에서 켤 줄을 고른다.

    주소 토막 단위로 가장 길게 맞는 줄을 고른다(``/erp/ashley`` 는 ``/erp/as`` 가 아니다).
    맞는 줄이 없으면 아무것도 켜지 않는다.

    Args:
        path: 지금 주소(``request.path``).

    Returns:
        메뉴 id, 계산기 화면이면 ``"calculator"``, 없으면 ``""``.
    """
    normalized = (path or "").rstrip("/")
    # 계산기는 메뉴 줄 주소 밖이라 따로 본다.
    if normalized == "/wdcalculator" or normalized.startswith("/wdcalculator/"):
        return "calculator"
    # 생산 첫 화면과 작업 시트는 메뉴 줄 주소 밖이라 앞부분으로 본다.
    if normalized == _PRODUCTION_RAIL_PREFIX or normalized.startswith(_PRODUCTION_RAIL_PREFIX + "/"):
        return "production"
    best_id = ""
    best_len = -1
    for tab_id, nav_path in _RAIL_PATHS.items():
        prefix = nav_path.rstrip("/")
        if normalized == prefix or normalized.startswith(prefix + "/"):
            if len(prefix) > best_len:
                best_len = len(prefix)
                best_id = tab_id
    return best_id


def build_tablet_rail_items(
    user: Any = None, path: str = "", *, here: str | None = None,
) -> list[dict[str, Any]]:
    """가로로 든 태블릿의 옆 메뉴 줄을 지금 주소에 맞춰 만든다.

    생산 줄에는 ``match`` 를 실어, 화면 조각만 갈아 끼운 뒤에도 생산 화면이면 계속 켜 두게 한다.

    Args:
        user: 지금 사용자. ``None`` 이면 아홉 줄 전부.
        path: 켤 줄을 고를 주소.
        here: 지금 요청의 주소. 요청 밖이면 ``None``.

    Returns:
        ``id``/``label``/``icon``/``href``/``active`` 를 담은 줄들(생산 줄은 ``match`` 도).
    """
    items = build_split_side_items(user, active_id=resolve_tablet_rail_active_id(path), here=here)
    for item in items:
        if item["id"] == "production":
            item["match"] = _PRODUCTION_RAIL_PREFIX
    return items
