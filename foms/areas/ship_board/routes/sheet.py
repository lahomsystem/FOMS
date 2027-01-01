"""출고 옆 창(세부 창)의 주소."""

from flask import abort, g, make_response, render_template, request, url_for

from foms.areas.ship_board.queries.sheet import active_order
from foms.areas.ship_board.service.phone_sheet import phone_drawings
from foms.areas.ship_board.service.phone_split import sheet_split
from foms.areas.ship_board.service.readiness import (
    READY_MAKE,
    is_outsourced,
    ready_detail,
    ship_readiness,
)
from foms.areas.ship_board.service.rows import attach_shipment_row_kinds
from foms.areas.ship_board.service.tablet_sheet import (
    SheetDay,
    open_sheet_day,
    sheet_context,
)
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.common.erp_shell_http import apply_erp_shell_fragment_headers
from foms.services.erp_display import get_today_kst
from foms.services.erp_permissions import is_order_related_to_user
from foms.services.production.part_marks_query import order_marks
from foms.services.production_read_model import fetch_production_current_run_ids


def _sales_owner(order, user) -> bool:
    """보는 사람이 그 주문 영업인가 — 세부 창 '내가 할 일' 줄은 그 주문 영업에게만 보인다.

    영업팀(실측 포함) 사람이고 주문 영업 담당 판정(``is_order_related_to_user`` 영업 범위)에 맞을 때만. 쿼리 0.
    """
    team = str(getattr(user, 'team', '') or '').strip().upper()
    return team in ('SALES', 'MEASURE') and is_order_related_to_user(order, user, scope='sales')


def _sheet_ready_view(db, order, user, target_date: str, sheet_sep, run_ids: set | None = None) -> dict | None:
    """PC 오른쪽 세부 창 · 폰 세부 창 '준비' 칸 — 없으면 None.

    ``?face=pc``(pc-ship-sheet.js 가 붙인다) · ``?face=phone``(phone-ship-sheet.js)만 — 태블릿 서랍엔
    없다(쿼리도 없다). 제작 중 주문만 표를 더 읽는다: 공정 표시 줄 1 · 생산 회차 1(장 단위 "재단 3/5" ·
    회차 없으면 '제작 대기'). 폰은 생산 회차를 이미 읽어 ``run_ids`` 로 넘긴다(다시 묻지 않는다).
    """
    if request.args.get('face') not in ('pc', 'phone'):
        return None
    today = get_today_kst()
    ready = ship_readiness(order, day=target_date or None, today=today, outsourced=is_outsourced(sheet_sep))
    if ready is None:
        return None
    marks, has_run = [], False
    if ready['step'] == READY_MAKE:
        marks = order_marks(db, order.id)
        has_run = order.id in (run_ids if run_ids is not None else fetch_production_current_run_ids(db, [order]))
    return ready_detail(order, marks, has_run, today=today, ready=ready, day=target_date or None,
                        mine=_sales_owner(order, user))


@login_required
def erp_shipment_tablet_sheet(order_id):
    """출고 줄을 누르면 오른쪽(휴대폰은 아래)에 여는 창 하나.

    PC · 태블릿은 세부를 읽고 시공시간 · 현장 메모 · 상차를 고친다. 휴대폰(``?face=phone``)은 창 모양이 다르고
    ``part=drawings`` 면 도면 미리보기 조각만 준다. ``?date=`` 가 오면 그날 품목만, 없으면 주문의 첫 시공일을 본다.
    주문이 없으면 404 다.
    """
    db = get_db()
    user = getattr(g, 'current_user', None)
    order = active_order(db, order_id)
    if not order:
        abort(404)
    face = request.args.get('face')
    asked_date = (request.args.get('date') or '').strip()
    if face == 'phone' and request.args.get('part') == 'drawings':
        return _phone_drawings_response(db, order, user, asked_date[:10])
    day = open_sheet_day(db, order, user, face=face, asked_date=asked_date)
    return _sheet_response(db, day, sheet_context(db, day, link=url_for))


def _sheet_response(db, day: SheetDay, context: dict):
    """창을 그린다. 준비 칸은 다른 값을 다 만든 뒤에 읽는다(휴대폰은 앞에서 읽은 생산 회차를 다시 쓴다)."""
    phone = context['phone']
    ready_view = _sheet_ready_view(db, day.order, day.user, day.target_date, day.separate,
                                   run_ids=phone['run_ids'] if phone else None)
    response = make_response(render_template(
        'ship_board/phone_sheet.html' if day.on_phone else 'ship_board/side_sheet.html',
        **context, ready_view=ready_view,
    ))
    apply_erp_shell_fragment_headers(response, request)
    return response


def _phone_drawings_response(db, order, user, day):
    """폰 세부 창 [도면 n장]을 눌렀을 때 받는 도면 미리보기 조각 — 쿼리 1.

    시공팀은 그날(``day``) 내 품목 도면만 받는다."""
    attach_shipment_row_kinds([order], target_date=day or None)
    split = sheet_split(order, day, is_office=True)
    response = make_response(render_template('ship_board/phone_drawings.html', order=order, split=split,
                                             drawings=phone_drawings(db, order, user=user, day=day, split=split)))
    apply_erp_shell_fragment_headers(response, request)
    return response


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_shipment_page.erp_shipment_tablet_sheet": erp_shipment_tablet_sheet,
}
