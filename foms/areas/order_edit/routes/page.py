"""주문 고치기 화면의 주소."""

import uuid

from flask import current_app, flash, jsonify, make_response, redirect, render_template, request, session, url_for

from foms.areas.order_edit.routes.edit_form import (
    collect_edit_changes,
    log_and_respond_order_edit,
    read_edit_form_values,
)
from foms.areas.order_edit.service.change_words import describe_order_changes
from foms.areas.order_edit.service.edit_document import apply_edit_to_structured_data
from foms.areas.order_edit.service.edit_form import parse_order_options
from foms.areas.order_edit.service.ledger import (
    REGIONAL_CHECKLIST_FIELDS,
    checklist_ledger_changes,
    flat_change,
    flat_ledger_changes,
)
from foms.areas.order_edit.service.view_context import build_order_edit_get_context
from foms.core.auth import get_request_user, login_required, role_required
from foms.core.db import get_db
from foms.services.erp_order_deeplink import resolve_edit_return_back_endpoint
from foms.services.erp_order_flags import is_erp_order_record
from foms.services.erp_permissions import can_edit_construction_schedule, can_edit_erp
from foms.services.jobs.queue import enqueue_geocode_order_address
from foms.services.order_geocode import clear_order_geocode_coords, reset_order_geocode_on_address_change
from foms.services.orders.construction_dates import all_construction_dates
from foms.services.orders.construction_schedule import one_day_move_applies
from foms.services.orders.logistics_overlay import close_logistics_before_main
from foms.services.orders.order_field_change_writer import record_field_changes
from foms.services.orders.regional_missing_orders import MISSING_ORDERS_EDIT_RETURN_URL, MISSING_ORDERS_RETURN_TO
from foms.services.request_utils import get_preserved_filter_args, redirect_if_legacy_open_erp_beta
from models import Order


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def redirect_legacy_erp_order_detail(order_id):
    """Redirect legacy ChannelTalk order links to the actual ERP Order detail page."""
    params = request.args.to_dict()
    params.pop("order_id", None)
    params['open'] = 'erp-order'
    return redirect(url_for('order_edit.edit_order', order_id=order_id, **params))


def _render_edit_order_get(order, return_to, regional_missing_return, construction_only):
    """주문 수정 화면(GET)을 그려 응답으로 돌려준다.

    Args:
        order: 주문 ORM 인스턴스.
        return_to: 돌아갈 화면 표시(빈 문자열 가능).
        regional_missing_return: 지방 누락 목록으로 돌아갈 주소(없으면 None).
        construction_only: 시공일만 바꾸는 읽기 화면이면 True.

    Returns:
        렌더된 응답.
    """
    preserved_args = get_preserved_filter_args(request.args)
    ctx = build_order_edit_get_context(order, user=get_request_user(session.get("user_id")))
    if regional_missing_return:
        mobile_shell_back_href = regional_missing_return
    elif return_to:
        mobile_shell_back_href = url_for(resolve_edit_return_back_endpoint(return_to))
    else:
        mobile_shell_back_href = url_for(
            'erp_dashboard.erp_order_mobile_detail', order_id=order.id
        )
    # 출고팀 시공일 바꾸기 — 나눠 시공하는 주문이면 화면이 "어느 날을 옮길까요" 를 고르게 한다(설계서 2026-11-21 8절).
    construction_dates: list = []
    if construction_only:
        _cons_sd = getattr(order, 'structured_data', None)
        if one_day_move_applies(_cons_sd):
            construction_dates = all_construction_dates(_cons_sd)
    tpl = 'orders/edit_order.html'
    response = make_response(
        render_template(
            tpl,
            preserved_args=preserved_args,
            mobile_shell_title='주문 수정',
            mobile_shell_show_back=True,
            mobile_shell_back_href=mobile_shell_back_href,
            regional_missing_return=regional_missing_return,
            erp_sub_nav_active='dashboard',
            erp_construction_only=construction_only,
            erp_construction_dates=construction_dates,
            **ctx,
        )
    )
    return response


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def edit_order(order_id):
    """주문 수정 페이지."""
    return_to = (request.args.get('return_to') or '').strip()
    regional_missing_return = MISSING_ORDERS_EDIT_RETURN_URL if return_to == MISSING_ORDERS_RETURN_TO else None
    if request.method == 'GET':
        _legacy_open = redirect_if_legacy_open_erp_beta('order_edit.edit_order', order_id=order_id)
        if _legacy_open is not None:
            return _legacy_open
    db = get_db()
    order = db.query(Order).filter(Order.id == order_id, Order.not_deleted_filter()).first()

    if not order:
        flash('주문을 찾을 수 없거나 이미 삭제되었습니다.', 'error')
        return redirect(url_for('order_pages.index'))

    # 출고팀은 ERP 주문을 시공일 · 시공시간만 바꾸는 읽기 화면으로 연다(설계서 2026-11-04-shipment-partner-request-board §2.3-b).
    construction_only = False
    if is_erp_order_record(order):
        user = get_request_user(session['user_id'])
        if not can_edit_erp(user):
            if request.method != 'GET' or not can_edit_construction_schedule(user):
                flash('ERP Order 주문 수정 권한이 없습니다. (관리자, CS, 영업팀만 가능)', 'error')
                return redirect(url_for('order_pages.index'))
            construction_only = True

    option_type, online_options, direct_options = parse_order_options(order)

    if request.method == 'POST':
        try:
            (
                received_date, received_time, customer_name, phone, address, product, notes, status,
                measurement_date, measurement_time, completion_date, manager_name, scheduled_date,
                as_received_date, as_completed_date, shipping_scheduled_date, options_data_json_to_save,
            ) = read_edit_form_values(order, db)

            _od = lambda a, d=None: getattr(order, a, d)
            (
                changes, is_regional_new, is_self_measurement_new, construction_type_new, new_payment_amount,
            ) = collect_edit_changes(
                order,
                received_date=received_date, received_time=received_time, customer_name=customer_name,
                phone=phone, address=address, product=product, notes=notes, status=status,
                measurement_date=measurement_date, measurement_time=measurement_time,
                completion_date=completion_date, manager_name=manager_name, scheduled_date=scheduled_date,
                as_received_date=as_received_date, as_completed_date=as_completed_date,
                shipping_scheduled_date=shipping_scheduled_date,
                options_data_json_to_save=options_data_json_to_save,
            )

            if 'status' in changes:
                # 본 단계로 바꿀 때는 물류 표시를 먼저 정식 전환으로 닫는다 — 남기면 '설치예정'이 되살아난다(2026-12-21).
                close_logistics_before_main(db, order, status, actor_id=session.get('user_id'))
            setattr(order, 'received_date', received_date)
            setattr(order, 'received_time', received_time)
            setattr(order, 'customer_name', customer_name)
            setattr(order, 'phone', phone)
            if 'address' in changes:
                reset_order_geocode_on_address_change(order, address)
            else:
                setattr(order, 'address', address)
            setattr(order, 'product', product)
            setattr(order, 'options', options_data_json_to_save)
            setattr(order, 'notes', notes)
            setattr(order, 'status', status)
            setattr(order, 'measurement_date', measurement_date)
            setattr(order, 'measurement_time', measurement_time)
            setattr(order, 'completion_date', completion_date)
            setattr(order, 'manager_name', manager_name)
            setattr(order, 'scheduled_date', scheduled_date)
            setattr(order, 'as_received_date', as_received_date)
            setattr(order, 'as_completed_date', as_completed_date)
            setattr(order, 'shipping_scheduled_date', shipping_scheduled_date)
            setattr(order, 'payment_amount', new_payment_amount)
            setattr(order, 'is_regional', is_regional_new)
            setattr(order, 'is_self_measurement', is_self_measurement_new)
            is_cabinet_new = 'is_cabinet' in request.form
            if bool(_od('is_cabinet', False)) != is_cabinet_new: changes['is_cabinet'] = {'old': _od('is_cabinet'), 'new': is_cabinet_new}
            setattr(order, 'is_cabinet', is_cabinet_new)
            # AUDIT-GAP-01: 수납장 체크는 cabinet_status 를 **파생 변경**한다('RECEIVED'↔None).
            # is_cabinet 만 원장에 남기면 그 파생이 무기록으로 남는다 — 쓰기 직전 값을 떠 둔다.
            cabinet_status_before = getattr(order, 'cabinet_status', None)
            if is_cabinet_new and not getattr(order, 'cabinet_status', None):
                setattr(order, 'cabinet_status', 'RECEIVED')
            elif not is_cabinet_new:
                setattr(order, 'cabinet_status', None)
            setattr(order, 'construction_type', construction_type_new)
            site_address_jsonb_changed, sd_ledger_changes = apply_edit_to_structured_data(
                order, measurement_date, measurement_time, scheduled_date, customer_name, phone,
            )
            if site_address_jsonb_changed and 'address' not in changes:
                clear_order_geocode_coords(order)
            # AUDIT-GAP-01: 체크리스트 6종은 changes dict 에 안 담기고 setattr 만 된다 —
            # 쓰기 직전 값을 떠야 before/after 가 남는다(비지방 주문은 루프 자체가 안 돈다).
            checklist_before = {
                field: bool(getattr(order, field, False))
                for field in REGIONAL_CHECKLIST_FIELDS
            }
            if bool(getattr(order, 'is_regional', False)):
                for f in REGIONAL_CHECKLIST_FIELDS:
                    setattr(order, f, f in request.form)

            # AUDIT-GAP-01: 원장 행은 저장과 **같은 트랜잭션**에 싣는다(아래 commit 이 함께 커밋).
            # record_field_changes 는 이미 fail-open 이라 여기서 다시 감싸지 않는다.
            change_set_id = str(uuid.uuid4())
            ledger_changes = list(sd_ledger_changes)
            ledger_changes.extend(flat_ledger_changes(changes))
            cabinet_status_change = flat_change(
                'cabinet_status', cabinet_status_before, getattr(order, 'cabinet_status', None)
            )
            if cabinet_status_change:
                ledger_changes.append(cabinet_status_change)
            ledger_changes.extend(checklist_ledger_changes(order, checklist_before))
            record_field_changes(
                db, ledger_changes,
                order_id=int(order_id),
                actor_user_id=session.get('user_id'),
                change_set_id=change_set_id,
            )
            db.commit()

            # MUT-CACHE-01: 이 폼 저장은 canonical mutation 엔진을 경유하지 않으므로
            # after_commit 자동 무효화가 걸리지 않는다. 상태·일정·완료일을 한 번에 바꾸는
            # 경로라 어느 탭 숫자판이든 흔들 수 있어 broad 로 비운다(저빈도 경로).
            try:
                from foms.services.common.dashboard_cache import (
                    invalidate_dashboard_caches_after_delete_transition,
                )

                invalidate_dashboard_caches_after_delete_transition("order_edit_form")
            except Exception:
                current_app.logger.warning(
                    "post order edit dashboard cache invalidate failed", exc_info=True
                )

            if 'address' in changes or site_address_jsonb_changed:
                enqueue_geocode_order_address(order_id)

            change_descriptions = describe_order_changes(changes)

            return log_and_respond_order_edit(
                order_id, customer_name, change_descriptions, change_set_id, ledger_changes,
                regional_missing_return,
            )
        except ValueError:
            db.rollback()
            flash('입력 데이터 오류가 있습니다.', 'error')
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return jsonify({'status': 'error', 'message': '입력 데이터 오류'})
        except Exception as e:
            db.rollback()
            flash(f'주문 수정 중 오류가 발생했습니다: {str(e)}', 'error')
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return jsonify({'status': 'error', 'message': '시스템 오류가 발생했습니다.'})
            tpl_err = 'orders/edit_order.html'
            resp_err = make_response(
                render_template(
                    tpl_err,
                    order=order,
                    option_type=option_type,
                    online_options=online_options,
                    direct_options=direct_options,
                    mobile_shell_title=(
                        f'{order.customer_name} 고객님'
                        if order.customer_name else '주문 수정'
                    ),
                    mobile_shell_show_back=True,
                    mobile_shell_back_href=url_for(
                        'erp_dashboard.erp_order_mobile_detail', order_id=order.id
                    ),
                    erp_sub_nav_active='dashboard',
                )
            )
            return resp_err

    return _render_edit_order_get(order, return_to, regional_missing_return, construction_only)
