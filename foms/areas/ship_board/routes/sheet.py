"""출고 옆 창(세부 창)의 주소."""

from flask import abort, g, make_response, render_template, request

from foms.areas.ship_assign.service.change_alerts import collect_shipment_change_alerts
from foms.areas.ship_assign.service.item_load import item_load_lines, load_places
from foms.areas.ship_assign.service.load_view import day_load_lines
from foms.areas.ship_assign.service.order_days import (
    _get_order_construction_date,
    _normalize_worker_name,
    is_as_order,
    order_spec_units,
    visible_items_for_dates,
)
from foms.areas.ship_assign.service.separate_install import (
    KIND_LABELS,
    as_row_view,
    judge_order,
    row_names_sd,
    separate_map,
)
from foms.areas.ship_board.service.phone_sheet import (
    phone_assign_view,
    phone_drawings,
    phone_sheet_context,
)
from foms.areas.ship_board.service.readiness import (
    READY_MAKE,
    is_outsourced,
    ready_detail,
    ship_readiness,
)
from foms.areas.ship_board.service.rows import (
    attach_shipment_row_kinds,
    shipment_item_factory,
    shipment_load_text,
)
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.common.erp_shell_http import apply_erp_shell_fragment_headers
from foms.services.erp_display import (
    _ensure_dict,
    apply_erp_display_fields_to_orders,
    get_today_kst,
)
from foms.services.erp_permissions import (
    can_edit_erp,
    can_edit_shipment,
    is_order_related_to_user,
)
from foms.services.erp_shipment_settings import load_erp_shipment_settings
from foms.services.orders.as_content_text import (
    current_as_content_text as shipment_as_content_text,
)
from foms.services.orders.schedule_row_kind import row_is_as
from foms.services.production.part_marks_query import order_marks
from foms.services.production_read_model import fetch_production_current_run_ids
from models import Order


def _sales_owner(order, user) -> bool:
    """보는 사람이 그 주문 영업인가 — 세부 창 '내가 할 일' 줄(설계서 2026-12-03-mobile-shipment §4.1 "그 주문 영업에게만").

    영업팀(실측 포함) 사람이고 주문 영업 담당 판정(``is_order_related_to_user`` 영업 범위)에 맞을 때만. 쿼리 0.
    """
    team = str(getattr(user, 'team', '') or '').strip().upper()
    return team in ('SALES', 'MEASURE') and is_order_related_to_user(order, user, scope='sales')


def _sheet_ready_view(db, order, user, target_date: str, sheet_sep, run_ids: set | None = None) -> dict | None:
    """PC 오른쪽 세부 창 · 폰 세부 창 '준비' 칸(설계서 2026-12-03-mobile-shipment-my-schedule §4.1 · §4.4) — 없으면 None.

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
    """태블릿 가로 출고 탭의 줄 누름 세부정보 서랍 fragment (단건, 설계서 §14.3 P14-4).

    줄을 누르면 tablet-side-sheet.js 가 이 URL 을 오른쪽 시트에 넣는다. 세부(전화 · 주소 전체 ·
    품목 전부 · 메모 · AS 정보)를 읽는 곳 + 시공시간 · 현장 메모를 고치는 곳이다. 시공자는 표의
    이름판이 정하므로 여기서는 읽기만(팀 고르기 · 잔여 계산 없음). 저장은 JS 가
    /api/erp/shipment/update/<id> 로 construction_time · site_extra 만 보낸다. ``?date=`` 가
    오면 그날 품목만, 없으면 주문 첫 시공일 기준. 주문 미존재 시 404.
    """
    db = get_db()
    current_user = getattr(g, 'current_user', None)
    order = db.query(Order).filter(Order.id == order_id, Order.active_filter()).first()
    if not order:
        abort(404)
    # 폰 세부 창(설계서 2026-12-03-mobile-shipment-my-schedule §4.1 · ③) — face=phone 만. 그 밖은 태블릿 서랍.
    phone_face = request.args.get('face') == 'phone'
    if phone_face and request.args.get('part') == 'drawings':
        return _phone_drawings_response(db, order, current_user, (request.args.get('date') or '').strip()[:10])

    order.structured_data = _ensure_dict(order.structured_data)  # type: ignore[assignment]
    apply_erp_display_fields_to_orders([order])

    # 시공일 변경 스트립(T5) — 단건이라 배치 1쿼리가 곧 1행 조회다(생산 시트 선례와 동형).
    # 대시보드와 같은 개인 윈도 판정을 쓰므로 목록 배지와 시트 스트립이 절대 어긋나지 않는다.
    order.shipment_change_alerts = (
        (collect_shipment_change_alerts(db, [order], getattr(current_user, 'id', None)).get(order.id) or {})
        .get('alerts') or []
    )
    # 시공팀은 ack API 가 403 이라 확인 버튼을 내지 않는다(목록 행과 같은 판정식).
    sheet_can_ack = bool(can_edit_erp(current_user)) and getattr(current_user, 'team', None) != 'CONSTRUCTION'

    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    shipment = sd.get('shipment') or {}
    memo_parts = []
    for value in (shipment.get('site_extra') or []):
        text_value = (
            str(value.get('text') or '').strip()
            if isinstance(value, dict) else str(value or '').strip()
        )
        if text_value:
            memo_parts.append(text_value)

    construction_date_raw = _get_order_construction_date(order) or ''
    date_arg = (request.args.get('date') or '').strip()
    target_date = date_arg if (len(date_arg) == 10 and date_arg[4] == '-' and date_arg[7] == '-') else (
        construction_date_raw.split(',')[0].strip() if construction_date_raw else ''
    )
    # 전화 걸기 링크는 첫 번호의 숫자만(여러 번호가 '/'로 이어진 경우가 있다).
    first_phone = str(order.phone or '').replace(',', '/').split('/')[0]
    construction_plan = _ensure_dict(_ensure_dict(sd.get('schedule')).get('construction'))
    # 서랍 머리(AS · 'AS 방문')는 그날 줄 종류를 따른다. AS 정보 칸은 AS 상태 주문이면 늘 싣는다(시공 줄로 열어도 읽게).
    attach_shipment_row_kinds([order], target_date=target_date or None)
    # 시공자 글 — 시공 줄은 본 시공자, AS 줄은 지금 시공자 칸(설계서 2026-12-15-as-main-installer-and-as-pay §2.3).
    current_workers = [
        str(w).strip() for w in ((row_names_sd(order).get('shipment') or {}).get('construction_workers') or [])
        if str(w or '').strip()
    ]
    # 품목 칸 머리 "품목 n개 · 자수 16.0 (우리 9.0 · 별도 7.0)" — 그날 품목 자수(예전엔 주문 전체 자수였다), 별도 이름뿐인 품목이
    # 있으면 우리 · 별도 몫을 붙인다(설계서 2026-12-03-separate-install-count §8.1). 판정은 표와 같은 함수(쿼리 0, 설정은 요청당 한 번).
    sheet_items = visible_items_for_dates(order, target_date=target_date or None)
    sheet_units = order_spec_units(order, target_date=target_date or None)
    sheet_settings = load_erp_shipment_settings()
    sheet_sep_map = separate_map(sheet_settings)
    sheet_sep = judge_order(order, target_date or None, sheet_sep_map, items=sheet_items, as_row=row_is_as(order))
    if phone_face and row_is_as(order):
        sheet_sep = as_row_view(sheet_sep)  # 폰 세부 창 머리 배지 — 목록 줄과 같은 AS 줄 판정(종류 배지만)
    # 세부 창 품목 [별도 시공] 켜기는 걷어냈다(제품별 시공자 답 1 — 품목마다 시공자가 대신한다, §8.4). 품목마다 사람이 갈린 주문은
    # 품목 줄 끝에 그 품목 시공자(별도 이름은 종류 배지, 빈 품목은 '미정')를 읽기만으로 보인다 — 고치는 곳은 표의 시공자 칸.
    sep_units = sheet_sep.separate_units if sheet_sep.split_units else 0.0
    units_note = (f"(우리 {sheet_units - sep_units:.1f} · 별도 {sep_units:.1f})"
                  if sep_units > 0 and not row_is_as(order) else '')
    item_workers = None
    if sheet_sep.split and not row_is_as(order) and len(sheet_sep.item_names) == len(sheet_items):
        kinds = [[sheet_sep_map.get(_normalize_worker_name(name), '') for name in names] for names in sheet_sep.item_names]
        item_workers = [[(name, kind, KIND_LABELS.get(kind, '')) for name, kind in zip(names, row)]
                        for names, row in zip(sheet_sep.item_names, kinds)]
    phone = None
    if phone_face:
        phone = phone_sheet_context(
            db, order, current_user, target_date=target_date, settings=sheet_settings, sheet_sep=sheet_sep,
            is_as=row_is_as(order), today=get_today_kst(), items=sheet_items,
            # 주문 수정 링크 — 목록과 같은 판정(주문 편집 팀, 시공팀 제외).
            can_edit_order=bool(can_edit_erp(current_user)) and getattr(current_user, 'team', None) != 'CONSTRUCTION',
        )

    # 상차지 — 주문 줄과 같은 값(load_places · load_refs). AS 줄 · 제품 없는 주문은 빈 목록. 이미 읽은 structured_data 만 본다(쿼리 0).
    sheet_load_places = [] if row_is_as(order) else load_places(order)
    sheet_load_refs = [ln['ref'] for ln in item_load_lines(order)] if sheet_load_places else []
    order.load_places = sheet_load_places
    order.load_refs = sheet_load_refs
    # 상차 칸(PC · 태블릿 세부 창) — 그날 나가는 제품만(표와 같은 ``day_load_lines``). 고칠 권한은 표의 단추와 같다(출고 수정 권한 · 프리랜서 아님).
    # 위 판정 길에서 structured_data 가 새 사본으로 바뀔 수 있어 — 품목 참조는 지금 사본에서 다시 골라 붙인다(객체 동일성으로 맞춘다).
    order.shipment_visible_items = visible_items_for_dates(order, target_date=target_date or None)
    sheet_load_lines = day_load_lines(order)

    response = make_response(render_template(
        'shipment/partials/shipment_phone_sheet.html' if phone_face else 'shipment/partials/tablet_sheet.html',
        phone=phone,
        load_places=sheet_load_places,
        load_refs=sheet_load_refs,
        load_lines=sheet_load_lines,
        load_edit=bool(can_edit_shipment(current_user)) and not is_list_freelancer(current_user),
        load_size='pc' if request.args.get('face') == 'pc' else 'tab',
        # 세부 창 [시공자 고르기] — 지정 권한이 없으면 None(이름판 자료는 화면 쪽 data-ship-people 이 싣는다).
        phone_assign=(phone_assign_view(order, sheet_items, sheet_sep, sheet_sep_map, current_user, is_as=row_is_as(order))
                      if phone_face else None),
        order=order,
        customer_name=order.customer_name or '-',
        units=f"{sheet_units:.1f}",
        units_note=units_note,
        # 남은 자수에서 빼는 자수(우리 품목만) — 별도 이름뿐인 품목이 있는 줄의 품목 칸 아래 줄(sep_units > 0 일 때만).
        our_units=f"{max(sheet_units - sep_units, 0.0):.1f}" if sep_units > 0 else '',
        # 품목마다 사람이 갈린 주문 — 품목마다 [(이름, 별도 종류 열쇠, 배지 글)], 그 밖 None(제품별 시공자 §8.4).
        item_workers=item_workers,
        phone_digits=''.join(ch for ch in first_phone if ch.isdigit()),
        items=sheet_items,
        workers=current_workers,
        construction_time=str(shipment.get('construction_time') or ''),
        plan_time=str(construction_plan.get('time') or '').strip(),
        site_memo=' / '.join(memo_parts),
        construction_note=str(_ensure_dict(sd.get('notes')).get('construction_note') or '').strip(),
        construction_date=target_date,
        is_as=row_is_as(order),
        has_as_info=is_as_order(order),
        as_content=shipment_as_content_text(sd) if is_as_order(order) else '',
        sheet_can_ack=sheet_can_ack,
        # 시간 · 메모 입력 · [저장] — 저장 API 문지기와 같은 함수(D31, 영업팀 · 시공팀은 보기만).
        can_edit_shipment=can_edit_shipment(current_user),
        # 머리 상차 줄(설계서 2026-11-23 §4-15) — 2공장 장이 섞인 주문만, 그 밖 None(지금 머리 그대로). 쿼리 0.
        load_text=shipment_load_text(sd, order),
        # 제품 줄 칩(시안 2) — 품목 줄마다 {공장: 장수}, 2공장 장이 없거나 AS 면 None(지금 시트 그대로). 쿼리 0.
        item_factory=shipment_item_factory(order, sd, sheet_items),
        # PC 세부 창 '준비' 칸(face=pc) — 태블릿 서랍은 None.
        ready_view=_sheet_ready_view(db, order, current_user, target_date, sheet_sep,
                                     run_ids=phone['run_ids'] if phone else None),
    ))
    apply_erp_shell_fragment_headers(response, request)
    return response


def _phone_drawings_response(db, order, user, day):
    """폰 세부 창 [도면 n장]을 눌렀을 때 받는 도면 미리보기 조각(설계서 §4.2 '누를 때 불러옴') — 쿼리 1.

    시공팀은 그날(``day``) 내 품목 도면만(사장님 2026-12-14 "도면을 열면 여전히 도면이 다보여")."""
    response = make_response(render_template('shipment/partials/shipment_phone_drawings.html',
                                             order=order, drawings=phone_drawings(db, order, user=user, day=day)))
    apply_erp_shell_fragment_headers(response, request)
    return response


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_shipment_page.erp_shipment_tablet_sheet": erp_shipment_tablet_sheet,
}
