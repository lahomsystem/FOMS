"""전체 화면 작업 시트 — 도면과 고객 · 만들 것 · 공정 · 불량 · 단추."""

from __future__ import annotations

import datetime
from typing import Any

from flask import g, render_template, request

from foms.areas.production_base.service.part_access import (
    VIEW_PART,
    part_account_parts,
    part_view_mode,
)
from foms.areas.production_base.service.pc_view import pc_due, production_screen_flags
from foms.areas.production_base.service.production_sheet_view import (
    build_production_sheet_view,
)
from foms.areas.production_base.service.screen_lang import bind_production_lang
from foms.areas.production_base.service.ship_dates import ship_fields, wish_text
from foms.areas.production_floor.routes.home_ask import require_home_user
from foms.areas.production_floor.routes.home_flow import (
    PARTS_TAB_MODES,
    tablet_part_surface,
)
from foms.areas.production_floor.routes.home_order import home_order_or_404
from foms.areas.production_steps.service.orders import PRODUCTION_DEFECT_REASONS
from foms.core.auth import login_required
from foms.core.clock import get_today_kst
from foms.core.db import get_db
from foms.services.feature_flags import wants_wide_only_surfaces
from models import Order


def _sheet_drawing_link(user) -> dict | None:
    """공정 보기 줄을 누르면 갈 도면 카드 화면. 도면 카드를 그리는 태블릿이 아니면 None(줄은 글만 보인다).

    관리자 · 반장 · 읽기 전용은 모든 파트 줄에서, 파트 계정은 내 파트 줄에서만 간다.
    """
    if not (tablet_part_surface(user) and wants_wide_only_surfaces()):
        return None
    mode = part_view_mode(user)
    if mode in PARTS_TAB_MODES:
        return {'tab': 'parts', 'parts': None}
    return {'tab': 'parts', 'parts': list(part_account_parts(user))} if mode == VIEW_PART else None


def _sheet_ship(order: Order, sheet: dict[str, Any], today: datetime.date) -> dict[str, Any]:
    """머리에 적을 출고 칸. AS 주문은 첫 화면의 AS 줄과 같은 날, 날짜를 나눈 주문은 지금 볼 차수의 날이다."""
    ship = {**ship_fields(order, today), **sheet['as_day_fields']}
    head_day = sheet['head_day']
    if head_day:
        only = datetime.date.fromisoformat(head_day)
        ship.update(ship_due=only, build_day=only, date_group={'day': head_day})
    return ship


@login_required
def erp_production_sheet_page(order_id: int):
    """전체 화면 작업 시트. 볼 수 없는 사람은 403, 읽을 수 없는 주문은 404."""
    db = get_db()
    user = require_home_user()
    order = home_order_or_404(db, order_id, user)
    flags = production_screen_flags(user, request)
    lang = bind_production_lang(g, user)
    sheet = build_production_sheet_view(db, order, user, full=True, notes=True, lang=lang, day=request.args.get('day'))
    today = get_today_kst()
    ship = _sheet_ship(order, sheet, today)
    due = None
    if flags['pc_view']:
        due = pc_due({'construction_date': order.erp_construction_date, 'structured_data': order.structured_data or {},
                      **ship}, today)
    return render_template(
        'production_floor/sheet.html',
        order=sheet,
        is_admin=bool(user and user.role == 'ADMIN'),
        defect_reasons=PRODUCTION_DEFECT_REASONS,
        pc_sheet_due=due,
        sheet_wish=wish_text(ship['ship_mark'], lang=lang),
        sheet_dw_link=_sheet_drawing_link(user) if sheet.get('step_lines') else None,
        **flags,
    )


#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {"erp_production_page.erp_production_sheet_page": erp_production_sheet_page}
