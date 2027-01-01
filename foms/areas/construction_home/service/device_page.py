"""태블릿 가로 화면과 휴대폰 화면에만 있는 값."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any

from foms.areas.construction_home.queries.list_scope import only_order
from foms.areas.construction_home.schemas.days import DayRow, parse_day
from foms.areas.construction_home.schemas.page import PageAsk
from foms.areas.construction_home.service.as_visit_done import build_as_done_view
from foms.areas.construction_home.service.done_photos import build_done_photos
from foms.areas.construction_home.service.phone_home import AFTER_PHOTOS_REQUIRED, build_day_cards, build_phone_home
from foms.areas.construction_home.service.split_visit import arrange_drawings, attach_split, keep_other_rounds
from foms.areas.construction_home.service.tablet_first import build_tablet_first
from foms.areas.construction_home.service.tablet_view import build_detail, build_undated, day_row_kinds, resolve_focus_day
from foms.areas.construction_home.service.undo_screen import attach_undo, failed_today
from foms.services.install_checklist.views import attach_lists
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.common.ept_b7_profile import phase
from foms.services.construction.as_visit_drawings import attach_as_drawings
from foms.services.construction.my_drawings import other_people_drawing_views
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_permissions import can_act_construction
from foms.services.installer_pay.home_card import home_pay_card
from foms.services.orders.schedule_row_kind import as_hides_main_flow, is_as_status
from foms.services.partners.schedule_request import pending_request_ids_by_date
from foms.services.production.inspect_photo_field import attach_card_photos


def build_tablet(db: Any, ask: PageAsk, mode: str, orders: Sequence[Any]) -> dict[str, Any]:
    """태블릿 가로 화면의 값. ``detail`` 이 있으면 목록을 그 안의 집으로 바꿔 그린다."""
    tablet: dict[str, Any] = {"mode": mode}
    scope = {"user": ask.user, "mine_only": ask.mine_only, "partner_org": ask.partner_org}
    asked = {"date_arg": ask.day, "worker_arg": ask.worker}
    if mode == "first":
        with phase("tablet_first"):
            tablet["first"] = build_tablet_first(db, **scope, selected=ask.day, worker=ask.worker,
                                                 is_freelancer=is_list_freelancer(ask.user))
    elif mode == "detail" and orders:
        with phase("tablet_detail"):
            tablet["detail"] = build_detail(db, focus=orders[0], **scope, **asked)
    elif mode == "undated":
        tablet["detail"] = build_undated(db, **scope, **asked)
    return tablet


def build_phone(db: Any, ask: PageAsk, mode: str, orders: Sequence[Any]) -> dict[str, Any]:
    """휴대폰 화면의 값."""
    phone: dict[str, Any] = {"mode": mode, "hide_fab": bool(ask.filters.is_construction)}
    if mode == "home":
        phone.update(_home_parts(db, ask))
    elif mode == "site" and orders:
        with phase("phone_site"):
            phone.update(_site_parts(db, ask, orders[0]))
    return phone


def _home_parts(db: Any, ask: PageAsk) -> dict[str, Any]:
    """첫 화면 — 그날 카드, 오늘 시공하지 못한 집, 시공비 카드."""
    with phase("phone_home"):
        home = build_phone_home(db, user=ask.user, mine_only=ask.mine_only, partner_org=ask.partner_org, selected=ask.day)
    parts: dict[str, Any] = {"home": home}
    if home["is_today"]:  # 다른 날로 옮긴 집도 잘못 눌렀으면 취소할 수 있게 보여 준다
        parts["failed_today"] = failed_today(db, ask.user, get_today_kst(), [card["id"] for card in home["cards"]])
    parts["pay_card"] = home_pay_card(db, ask.user)
    return parts


def _site_parts(db: Any, ask: PageAsk, order: Any) -> dict[str, Any]:
    """현장 상세 — 집 카드와 AS 처리 값 또는 올린 사진, 시공팀에게 감출 도면."""
    user = ask.user
    site = _phone_site(db, order, ask.day, user)
    parts: dict[str, Any] = {"site": site}
    if not site:
        return parts
    # 떠 있는 + 단추가 아래쪽 단추나 글을 가리는 화면에서는 감춘다.
    if site.get("as_visit"):
        site["as_done"] = build_as_done_view(order, user, get_today_kst().isoformat(), can_act=can_act_construction(user), db=db)
        parts["hide_fab"] = True
    elif site.get("phase") == "done":
        site["done_photos"] = build_done_photos(db, order)
        parts["hide_fab"] = True
    elif site.get("split_wait"):  # 떠 있는 + 단추가 시작하는 날 글을 가린다
        parts["hide_fab"] = True
    if getattr(user, "team", None) == "CONSTRUCTION":  # 시공팀은 그날 맡은 품목의 도면만 본다
        hidden = other_people_drawing_views(order, user, site.get("day") or "")
        parts["site_hidden_views"] = keep_other_rounds(site, order, hidden)
    return parts


def _phone_site(db: Any, focus: Any, date_arg: Any, user: Any = None) -> dict | None:
    """현장 상세 카드 하나. 첫 화면 카드와 같은 길로 만든다.

    날짜가 없는 옛 주소는 그 집 시공일로 연다. 단계가 빈 글인 주문은 None 이고 옛 목록의 빈 화면으로 간다.
    """
    day = parse_day(date_arg) or resolve_focus_day(db, focus.id, is_as=as_hides_main_flow(focus),
                                                   as_status=is_as_status(focus)) or ""
    # 시공인지 AS 방문인지는 그날 일정 줄로 정한다. 줄이 없을 때만 주문 상태를 본다.
    kinds = day_row_kinds(db, focus.id, day)
    has_cons, has_as = kinds if kinds else (not as_hides_main_flow(focus), as_hides_main_flow(focus))
    wish = bool(day) and not kinds and has_cons and pending_request_ids_by_date(only_order(db, focus.id), [day]).get(focus.id) == day
    row = DayRow(focus, day, has_cons=has_cons, has_as=has_as, is_wish=wish)
    site = build_day_cards([row], day=day)[0]
    attach_split(db, [site], [row], user=user, day=day, today=get_today_kst(), photos_needed=AFTER_PHOTOS_REQUIRED)
    attach_undo([site], [focus], user, get_today_kst())
    attach_as_drawings(db, [site], [row])
    attach_card_photos(db, [site], [row], user)
    attach_lists([site], [focus], user, day)
    site["day"] = day
    return site if site.get("stage") else None


def list_site_drawings(phone: dict[str, Any], rows: Iterable[dict[str, Any]], order: Any) -> list[dict[str, Any]]:
    """현장 상세의 도면 탭에 보일 그림. AS 도면이 맨 앞이다."""
    site, hidden = phone["site"], phone.get("site_hidden_views") or set()
    shown = next((row for row in rows if row.get("id") == site["id"]), {})
    return arrange_drawings(site, order, list(site.get("as_drawings") or []) + [
        {"url": it["view"], "thumb": it["thumb"], "title": it["label"]}
        for it in (shown.get("attachment_preview_items") or []) if it["view"] not in hidden])
