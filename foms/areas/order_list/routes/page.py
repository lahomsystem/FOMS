"""주문 목록 화면의 주소."""

import copy

from flask import current_app, flash, make_response, redirect, render_template, request, session, url_for
from sqlalchemy import String, or_

from foms.areas.order_list.service.listing import HAPPY_CALL_BADGE_STAGES, _extract_orderer_from_options
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.auth.partner_scope import partner_mark_name
from foms.services.common.partner_order_filter import partner_filter_value, partner_order_clause
from foms.services.erp_dashboard_search import erp_order_dashboard_search_predicate
from foms.services.erp_display import erp_deposit_amount_from_structured, manager_display_name
from foms.services.gnav_contract import gnav_orders_layout_parent, wants_gnav_fragment
from foms.services.integrations.naver_commerce.constants import SOURCE_MARKER
from foms.services.order_display_utils import _ensure_dict, format_options_for_display
from foms.services.orders.status_constants import STATUS
from foms.services.post_auth_navigation import (
    _is_production_home_user_id,
    production_home_url,
    redirect_to_authenticated_home,
    should_use_erp_mobile_home,
)
from foms.services.request_utils import get_search_query_arg
from foms.web.auth import get_request_user
from models import Order


def _legacy_orders_list_redirect():
    """Legacy /orders/ path → desktop ``/`` or mobile ERP v2 ``/erp/dashboard``."""
    return redirect_to_authenticated_home(request, **request.args)


@login_required
def orders_index_alias():
    """Legacy /orders/ path → canonical 주문 목록 (mobile ERP v2 → /erp/dashboard)."""
    return _legacy_orders_list_redirect()


@login_required
def index():
    """메인 주문 목록 페이지."""
    _uid_raw = session.get('user_id')
    _uid = int(_uid_raw) if _uid_raw is not None else None
    if _is_production_home_user_id(_uid):
        # 생산팀 첫 화면(설계서 §12, D10·D12) — 기기 무관. 모바일 판정보다 앞.
        return redirect(production_home_url(**request.args))
    if should_use_erp_mobile_home(_uid, request):
        return redirect(url_for('erp_dashboard.erp_dashboard', **request.args))
    try:
        db = get_db()
        status_filter = request.args.get('status')
        if status_filter == 'MEASURED':  # 레거시 호환
            status_filter = 'MEASURE'
        region_filter = request.args.get('region')
        search_query = get_search_query_arg('search', 'q')
        effective_status_filter = None if search_query else status_filter
        effective_region_filter = None if search_query else region_filter
        page = request.args.get('page', 1, type=int)
        per_page = 100

        filterable_columns = [
            'id', 'received_date', 'received_time', 'customer_name', 'phone',
            'address', 'product', 'options', 'notes', 'status',
            'measurement_date', 'measurement_time', 'completion_date', 'manager_name', 'payment_amount'
        ]
        column_filters = {}
        for col in filterable_columns:
            filter_key = f'filter_{col}'
            if filter_key in request.args:
                column_filters[col] = request.args[filter_key]
        active_column_filters = {k: v for k, v in column_filters.items() if v}

        query = db.query(Order).filter(Order.active_filter(), partner_order_clause(partner_filter_value(request)))
        if effective_status_filter and effective_status_filter != 'ALL':
            query = query.filter(Order.status == effective_status_filter)
        if effective_region_filter == 'metro':
            query = query.filter(Order.is_regional == False)
        elif effective_region_filter == 'regional':
            query = query.filter(Order.is_regional == True)
        if search_query:
            search_term = f"%{search_query}%"
            query = query.filter(
                or_(
                    erp_order_dashboard_search_predicate(
                        search_term,
                        include_structured_data_blob=False,
                    ),
                    Order.received_date.like(search_term),
                    Order.received_time.like(search_term),
                    Order.options.like(search_term),
                    Order.notes.like(search_term),
                    Order.status.like(search_term),
                    Order.measurement_date.like(search_term),
                    Order.measurement_time.like(search_term),
                    Order.scheduled_date.like(search_term),
                    Order.completion_date.like(search_term)
                )
            )
        for column, filter_value in active_column_filters.items():
            if filter_value:
                filter_term = f"%{filter_value}%"
                if column == 'id':
                    query = query.filter(Order.id.cast(String).like(filter_term))
                elif column == 'payment_amount':
                    query = query.filter(Order.payment_amount.cast(String).like(filter_term))
                elif hasattr(Order, column):
                    query = query.filter(getattr(Order, column).like(filter_term))

        query = query.order_by(Order.id.desc())
        total_orders = query.count()
        orders_from_db = query.offset((page - 1) * per_page).limit(per_page).all()

        processed_orders = []
        for order_db_item in orders_from_db:
            order_display_data = copy.deepcopy(order_db_item)
            order_display_data.display_options = format_options_for_display(order_db_item.options)
            # 판정 축은 출처 하나다(structured_data['source']). naver_linked 는
            # 출처가 아니다 - 절대 쓰지 마라. is_erp_order 분기 밖에 둔다:
            # 안에 넣으면 ERP 플래그가 없는 네이버 행이 조용히 빠진다.
            _sd_all = _ensure_dict(order_db_item.structured_data) if order_db_item.structured_data else {}
            setattr(order_display_data, 'channel_source',
                    'NAVER' if _sd_all.get('source') == SOURCE_MARKER else None)
            setattr(order_display_data, 'partner_name', partner_mark_name(order_db_item, _sd_all))
            # 해피콜 상태(부재·콜백)는 비고 글과 따로 flags.happy_call 에 있다 — 목록 비고칸에 배지로 붙인다.
            # 접수·해피콜 단계에서만 쓰는 정보라 실측 단계부터는 숨긴다(값은 지우지 않는다).
            _flags_all = _sd_all.get('flags') if isinstance(_sd_all.get('flags'), dict) else {}
            _wf_all = _sd_all.get('workflow') if isinstance(_sd_all.get('workflow'), dict) else {}
            _stage_all = str(_wf_all.get('stage') or order_db_item.status or '').upper()
            setattr(order_display_data, 'happy_call',
                    (_flags_all.get('happy_call') or '') if _stage_all in HAPPY_CALL_BADGE_STAGES else '')
            if order_db_item.is_erp_order and order_db_item.structured_data:  # type: ignore
                sd = _ensure_dict(order_db_item.structured_data)
                customer_name = ((sd.get('parties') or {}).get('customer') or {}).get('name')
                if customer_name:
                    setattr(order_display_data, 'customer_name', customer_name)
                phone = ((sd.get('parties') or {}).get('customer') or {}).get('phone')
                if phone:
                    setattr(order_display_data, 'phone', phone)
                address = ((sd.get('site') or {}).get('address_full') or (sd.get('site') or {}).get('address_main'))
                if address:
                    setattr(order_display_data, 'address', address)
                items = sd.get('items') or []
                if items:
                    first_item = items[0]
                    product_name = first_item.get('product_name') or first_item.get('name')
                    if product_name:
                        setattr(order_display_data, 'product', f"{product_name} 외 {len(items) - 1}개" if len(items) > 1 else product_name)
                measurement_date = (((sd.get('schedule') or {}).get('measurement') or {}).get('date'))
                if measurement_date:
                    setattr(order_display_data, 'measurement_date', measurement_date)
                measurement_time = (((sd.get('schedule') or {}).get('measurement') or {}).get('time'))
                if measurement_time:
                    setattr(order_display_data, 'measurement_time', measurement_time)
                construction_date = (((sd.get('schedule') or {}).get('construction') or {}).get('date'))
                if construction_date:
                    setattr(order_display_data, 'scheduled_date', construction_date)
                manager_name = manager_display_name(sd.get('parties'))
                if manager_name:
                    setattr(order_display_data, 'manager_name', manager_name)
                orderer_name = ((sd.get('parties') or {}).get('orderer') or {}).get('name')
                if orderer_name:
                    setattr(order_display_data, 'orderer_name', str(orderer_name).strip())
                pa = erp_deposit_amount_from_structured(sd)
                if pa is not None:
                    setattr(order_display_data, 'payment_amount', pa)
            else:
                orderer_name = _extract_orderer_from_options(order_db_item.options)
                if orderer_name:
                    setattr(order_display_data, 'orderer_name', orderer_name)
            processed_orders.append(order_display_data)

        user = get_request_user(session['user_id']) if 'user_id' in session else None
        parent = gnav_orders_layout_parent()
        html = render_template(
            'orders/index.html',
            orders=processed_orders,
            status_list=STATUS,
            STATUS=STATUS,
            current_status=effective_status_filter,
            search_query=search_query,
            sort_column='id',
            sort_direction='desc',
            page=page,
            per_page=per_page,
            total_orders=total_orders,
            active_column_filters=column_filters,
            user=user,
            current_region=effective_region_filter,
            parent_template=parent,
        )
        resp = make_response(html)
        if wants_gnav_fragment():
            resp.headers['X-FOMS-GNAV-FRAGMENT'] = '1'
        return resp
    except UnicodeDecodeError as e:
        print(f"Index 페이지 로딩 중 인코딩 오류: {str(e)}")
        flash('데이터베이스 연결 중 인코딩 문제가 발생했습니다. 관리자에게 문의하세요.', 'error')
        parent = gnav_orders_layout_parent()
        html = render_template(
            'orders/index.html', orders=[], status_list=STATUS, STATUS=STATUS,
            current_status=None, search_query='', sort_column='id', sort_direction='desc',
            page=1, per_page=100, total_orders=0, active_column_filters={},
            user=None, current_region=None, parent_template=parent,
        )
        resp = make_response(html)
        if wants_gnav_fragment():
            resp.headers['X-FOMS-GNAV-FRAGMENT'] = '1'
        return resp
    except Exception as e:
        print(f"Index 페이지 로딩 중 오류: {str(e)}")
        try:
            current_app.logger.exception("Index 페이지 로딩 실패: %s", e)
        except Exception:
            pass  # failopen: intentional: 로거 호출 실패 무시 (이미 print로 관측)
        if 'user_id' in session:
            # 인증/세션 불일치 상태에서 / <-> /login 루프를 방지한다.
            session.clear()
        flash('페이지 로딩 중 오류가 발생했습니다. 다시 로그인해주세요.', 'error')
        return redirect(url_for('auth.login'))
