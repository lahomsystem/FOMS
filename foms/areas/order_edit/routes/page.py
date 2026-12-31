"""주문 고치기 화면의 주소."""

from flask import current_app, flash, jsonify, make_response, redirect, render_template, request, session, url_for

from foms.areas.order_edit.queries.orders import find_order, lock_order
from foms.areas.order_edit.routes.edit_form import (
    collect_edit_changes,
    log_and_respond_order_edit,
    read_edit_form_values,
)
from foms.areas.order_edit.service.change_words import describe_order_changes
from foms.areas.order_edit.service.edit_form import parse_order_options
from foms.areas.order_edit.service.save_edit import FORM_VALUES, FormEdit, save_form_edit
from foms.areas.order_edit.service.view_context import build_order_edit_get_context
from foms.areas.order_rules.service.construction_dates import all_construction_dates
from foms.areas.order_rules.service.construction_schedule import one_day_move_applies
from foms.areas.order_rules.service.deeplink import resolve_edit_return_back_endpoint
from foms.areas.order_rules.service.order_flags import is_erp_order_record
from foms.core.auth import get_request_user, login_required, role_required
from foms.core.cache import invalidate_dashboard_caches_after_delete_transition
from foms.core.db import get_db
from foms.core.jobs import enqueue_geocode_order_address
from foms.services.erp_permissions import can_edit_construction_schedule, can_edit_erp
from foms.services.orders.regional_missing_orders import (
    MISSING_ORDERS_EDIT_RETURN_URL,
    MISSING_ORDERS_RETURN_TO,
)
from foms.services.request_utils import get_preserved_filter_args, redirect_if_legacy_open_erp_beta


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def redirect_legacy_erp_order_detail(order_id):
    """채널톡에 남아 있는 옛 주문 주소를 지금의 주문 상세 화면으로 보낸다."""
    params = request.args.to_dict()
    params.pop("order_id", None)
    params['open'] = 'erp-order'
    return redirect(url_for('order_edit.edit_order', order_id=order_id, **params))


def _render_edit_order_get(order, return_to, regional_missing_return, construction_only):
    """주문 수정 화면(GET)을 그려 응답으로 돌려준다.

    Args:
        order: 주문.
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
    # 여러 날에 나눠 시공하는 주문이면 어느 날을 옮길지 화면에서 고르게 한다.
    construction_dates: list = []
    if construction_only:
        _cons_sd = getattr(order, 'structured_data', None)
        if one_day_move_applies(_cons_sd):
            construction_dates = all_construction_dates(_cons_sd)
    tpl = 'order_edit/edit_order.html'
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


def _render_failed_edit(order, options):
    """저장하다 오류가 났을 때 고치기 화면을 다시 그린다. options 는 저장하기 전에 풀어 둔 옵션 값이다."""
    option_type, online_options, direct_options = options
    return make_response(
        render_template(
            'order_edit/edit_order.html',
            order=order,
            option_type=option_type,
            online_options=online_options,
            direct_options=direct_options,
            mobile_shell_title=f'{order.customer_name} 고객님' if order.customer_name else '주문 수정',
            mobile_shell_show_back=True,
            mobile_shell_back_href=url_for('erp_dashboard.erp_order_mobile_detail', order_id=order.id),
            erp_sub_nav_active='dashboard',
        )
    )


def _clear_dashboard_caches():
    """현황 화면이 담아 둔 숫자를 비운다. 이 저장은 저절로 비워지지 않고, 어느 탭의 숫자든 바뀔 수 있다."""
    try:
        invalidate_dashboard_caches_after_delete_transition("order_edit_form")
    except Exception:
        current_app.logger.warning("post order edit dashboard cache invalidate failed", exc_info=True)


def _save_and_answer(db, order, order_id, regional_missing_return):
    """폼을 읽어 주문을 고치고, 저장한 뒤에 할 일까지 마친 답을 돌려준다."""
    values = dict(zip(FORM_VALUES, read_edit_form_values(order, db), strict=True))
    edit = FormEdit(values, *collect_edit_changes(order, **values))
    saved = save_form_edit(db, order, edit, request.form, session.get('user_id'))
    _clear_dashboard_caches()
    if 'address' in edit.changes or saved.site_address_changed:
        enqueue_geocode_order_address(order_id)
    return log_and_respond_order_edit(
        order_id, values['customer_name'], describe_order_changes(edit.changes), saved.change_set_id,
        saved.ledger_changes, regional_missing_return,
    )


def _answer_edit_post(db, order, order_id, regional_missing_return):
    """고친 값을 저장하고 답을 돌려준다. 값이 잘못됐으면 None 을 주고, 부른 쪽이 화면을 다시 그린다."""
    options = parse_order_options(order)
    from_script = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    try:
        return _save_and_answer(db, order, order_id, regional_missing_return)
    except ValueError:
        db.rollback()
        flash('입력 데이터 오류가 있습니다.', 'error')
        return jsonify({'status': 'error', 'message': '입력 데이터 오류'}) if from_script else None
    except Exception as error:
        db.rollback()
        current_app.logger.warning("order edit save failed", exc_info=True)
        flash(f'주문 수정 중 오류가 발생했습니다: {error}', 'error')
        if from_script:
            return jsonify({'status': 'error', 'message': '시스템 오류가 발생했습니다.'})
        return _render_failed_edit(order, options)


def _edit_right(order):
    """이 사람이 이 주문을 어디까지 고칠 수 있는지. (열 수 있는지, 시공일만 바꾸는 화면인지) 묶음을 준다.

    출고팀은 ERP 주문을 시공일과 시공 시간만 바꾸는 읽기 화면으로 연다.
    """
    if not is_erp_order_record(order):
        return True, False
    user = get_request_user(session['user_id'])
    if can_edit_erp(user):
        return True, False
    return request.method == 'GET' and can_edit_construction_schedule(user), True


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def edit_order(order_id):
    """주문 고치기 화면을 열고, 화면이 보낸 폼을 저장한다."""
    return_to = (request.args.get('return_to') or '').strip()
    regional_missing_return = MISSING_ORDERS_EDIT_RETURN_URL if return_to == MISSING_ORDERS_RETURN_TO else None
    if request.method == 'GET':
        moved = redirect_if_legacy_open_erp_beta('order_edit.edit_order', order_id=order_id)
        if moved is not None:
            return moved
    db = get_db()
    order = lock_order(db, order_id) if request.method == 'POST' else find_order(db, order_id)
    if not order:
        flash('주문을 찾을 수 없거나 이미 삭제되었습니다.', 'error')
        return redirect(url_for('order_pages.index'))
    allowed, construction_only = _edit_right(order)
    if not allowed:
        flash('ERP Order 주문 수정 권한이 없습니다. (관리자, CS, 영업팀만 가능)', 'error')
        return redirect(url_for('order_pages.index'))
    if request.method == 'POST':
        answer = _answer_edit_post(db, order, order_id, regional_missing_return)
        if answer is not None:
            return answer
    return _render_edit_order_get(order, return_to, regional_missing_return, construction_only)
