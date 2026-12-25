"""주문 등록 화면의 주소."""

import json
import uuid
from typing import Optional

from flask import current_app, flash, redirect, render_template, request, session, url_for

from foms.areas.order_new.service.create import OrderCreateError, create_order, resolve_order_owner
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.datetime_kst import get_today_kst, now_kst, now_utc_naive
from foms.services.feature_flags import should_render_new_order_wizard
from foms.services.orders.estimate_defaults import (
    ERP_DRAFT_PLACEHOLDER_CUSTOMER,
    ERP_DRAFT_PLACEHOLDER_PHONE,
    ERP_DRAFT_PLACEHOLDER_PRODUCT,
)
from foms.services.orders.structured_data_readers import (
    first_product_name_from_structured_data as _first_product_name_from_structured_data,
)
from foms.services.request_utils import redirect_if_legacy_open_erp_beta
from foms.web.auth import get_user_by_id, log_access, role_required
from models import User


def _form_owner_user_id(form) -> Optional[int]:
    """폼의 ``sales_owner_id`` (Admin/Manager 가 지정하는 SALES owner)를 int 로 파싱한다.

    Args:
        form: ``request.form`` MultiDict.

    Returns:
        지정 owner user_id, 없으면 None(STAFF self default 경로).

    Raises:
        OrderCreateError: 값이 있으나 정수가 아님.
    """
    raw = (form.get('sales_owner_id') or '').strip()
    if not raw:
        return None
    try:
        return int(raw)
    except (TypeError, ValueError) as exc:
        raise OrderCreateError('영업 담당자 지정이 올바르지 않습니다.') from exc


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def add_order():
    """주문 추가 페이지."""
    if request.method == 'GET':
        _legacy_open = redirect_if_legacy_open_erp_beta('order_pages.add_order')
        if _legacy_open is not None:
            return _legacy_open
    if request.method == 'POST':
        db = None
        try:
            db = get_db()
            create_mode = (request.form.get('create_mode') or 'LEGACY').upper().strip()

            if create_mode == 'ERP_ORDER':
                raw_text = (request.form.get('raw_order_text') or '').strip()
                structured_json = (request.form.get('structured_data_json') or '').strip()
                stage = (request.form.get('erp_stage') or 'RECEIVED').strip()
                owner_team = (request.form.get('erp_owner_team') or '').strip()
                urgent = bool(request.form.get('erp_urgent') == '1')
                urgent_reason = (request.form.get('erp_urgent_reason') or '').strip()
                meas_date = (request.form.get('erp_measurement_date') or '').strip()
                cons_date = (request.form.get('erp_construction_date') or '').strip()

                structured_data = {}
                if structured_json:
                    try:
                        parsed = json.loads(structured_json)
                        if isinstance(parsed, dict):
                            structured_data = parsed
                    except Exception as exc:
                        current_app.logger.warning("ERP Order structured_data_json parse failed: %s", exc, exc_info=True)
                        flash('ERP Order 데이터 형식이 올바르지 않습니다.', 'error')
                        return redirect(url_for('order_pages.add_order'))

                structured_data.setdefault('workflow', {})
                structured_data['workflow']['stage'] = stage or 'RECEIVED'
                structured_data['workflow']['stage_updated_at'] = now_utc_naive().isoformat()
                structured_data.setdefault('assignments', {})
                if owner_team:
                    structured_data['assignments']['owner_team'] = owner_team
                structured_data.setdefault('flags', {})
                if urgent:
                    structured_data['flags']['urgent'] = True
                    if urgent_reason:
                        structured_data['flags']['urgent_reason'] = urgent_reason
                structured_data.setdefault('schedule', {})
                if meas_date:
                    structured_data['schedule'].setdefault('measurement', {})
                    structured_data['schedule']['measurement']['date'] = meas_date
                if cons_date:
                    structured_data['schedule'].setdefault('construction', {})
                    structured_data['schedule']['construction']['date'] = cons_date

                cust_name = (((structured_data.get('parties') or {}).get('customer') or {}).get('name') or (request.form.get('erp_customer_name') or '')).strip()
                cust_phone = (((structured_data.get('parties') or {}).get('customer') or {}).get('phone') or (request.form.get('erp_customer_phone') or '')).strip()
                addr = (((structured_data.get('site') or {}).get('address_full') or (structured_data.get('site') or {}).get('address_main')) or (request.form.get('erp_address') or '')).strip()
                prod = (_first_product_name_from_structured_data(structured_data) or (request.form.get('erp_product') or '')).strip()

                missing = []
                if not cust_name or cust_name == ERP_DRAFT_PLACEHOLDER_CUSTOMER:
                    missing.append('고객명')
                if not cust_phone or cust_phone == ERP_DRAFT_PLACEHOLDER_PHONE:
                    missing.append('전화번호')
                if not addr or addr == '-':
                    missing.append('주소')
                if not prod or prod == ERP_DRAFT_PLACEHOLDER_PRODUCT:
                    missing.append('제품명')
                if missing:
                    flash(f"필수 항목을 입력해주세요: {', '.join(missing)}", 'error')
                    return redirect(url_for('order_pages.add_order'))

                actor = get_user_by_id(session.get('user_id'))
                owner_user_id = resolve_order_owner(
                    db, actor=actor,
                    requested_owner_user_id=_form_owner_user_id(request.form),
                )
                create_order(
                    db,
                    actor_user_id=actor.id,
                    owner_user_id=owner_user_id,
                    order_fields=dict(
                        received_date=request.form.get('received_date') or get_today_kst().strftime('%Y-%m-%d'),
                        received_time=request.form.get('received_time') or now_kst().strftime('%H:%M'),
                        customer_name=cust_name, phone=cust_phone, address=addr, product=prod,
                        options=None, notes=request.form.get('notes') or None, status='RECEIVED',
                        raw_order_text=raw_text, structured_confidence=None,
                    ),
                    structured_data=structured_data,
                    is_erp_order=True,
                )
                db.commit()
                flash('ERP Order 주문이 성공적으로 추가되었습니다.', 'success')
                return redirect(url_for('order_pages.index'))

            required_fields = ['customer_name', 'phone', 'address', 'product']
            for field in required_fields:
                if not request.form.get(field):
                    flash(f'{field} 필드는 필수입니다.', 'error')
                    return redirect(url_for('order_pages.add_order'))

            option_type = request.form.get('option_type')
            if option_type == 'direct':
                options_data = json.dumps({
                    'product_name': request.form.get('direct_product_name'),
                    'standard': request.form.get('direct_standard'),
                    'internal': request.form.get('direct_internal'),
                    'color': request.form.get('direct_color'),
                    'option_detail': request.form.get('direct_option_detail'),
                    'handle': request.form.get('direct_handle'),
                    'misc': request.form.get('direct_misc'),
                    'quote': request.form.get('direct_quote')
                }, ensure_ascii=False)
            else:
                options_data = request.form.get('options_online')

            payment_amount_str = (request.form.get('payment_amount') or '').replace(',', '')
            try:
                payment_amount = int(payment_amount_str) if payment_amount_str else 0
            except ValueError:
                flash('결제금액은 숫자만 입력해주세요.', 'error')
                return render_template('orders/add_order.html', today=get_today_kst().strftime('%Y-%m-%d'), current_time=now_kst().strftime('%H:%M'))

            is_regional_val = 'is_regional' in request.form
            is_self_measurement_val = 'is_self_measurement' in request.form
            is_cabinet_val = 'is_cabinet' in request.form
            measurement_completed_val = regional_sales_order_upload_val = regional_blueprint_sent_val = regional_order_upload_val = False
            construction_type_val = None
            if is_regional_val:
                measurement_completed_val = 'measurement_completed' in request.form
                regional_sales_order_upload_val = 'regional_sales_order_upload' in request.form
                regional_blueprint_sent_val = 'regional_blueprint_sent' in request.form
                regional_order_upload_val = 'regional_order_upload' in request.form
                construction_type_val = request.form.get('construction_type')

            actor = get_user_by_id(session.get('user_id'))
            owner_user_id = resolve_order_owner(
                db, actor=actor,
                requested_owner_user_id=_form_owner_user_id(request.form),
            )
            new_order = create_order(
                db,
                actor_user_id=actor.id,
                owner_user_id=owner_user_id,
                order_fields=dict(
                    received_date=request.form.get('received_date'),
                    received_time=request.form.get('received_time'),
                    customer_name=request.form.get('customer_name'),
                    phone=request.form.get('phone'),
                    address=request.form.get('address'),
                    product=request.form.get('product'),
                    options=options_data,
                    notes=request.form.get('notes'),
                    status=request.form.get('status', 'RECEIVED'),
                    measurement_date=request.form.get('measurement_date'),
                    measurement_time=request.form.get('measurement_time'),
                    completion_date=request.form.get('completion_date'),
                    manager_name=request.form.get('manager_name'),
                    payment_amount=payment_amount,
                    scheduled_date=request.form.get('scheduled_date'),
                    as_received_date=request.form.get('as_received_date'),
                    as_completed_date=request.form.get('as_completed_date'),
                    is_regional=is_regional_val,
                    is_self_measurement=is_self_measurement_val,
                    is_cabinet=is_cabinet_val,
                    cabinet_status='RECEIVED' if is_cabinet_val else None,
                    measurement_completed=measurement_completed_val,
                    regional_sales_order_upload=regional_sales_order_upload_val,
                    regional_blueprint_sent=regional_blueprint_sent_val,
                    regional_order_upload=regional_order_upload_val,
                    construction_type=construction_type_val,
                ),
                is_erp_order=False,
            )
            order_id_for_log = new_order.id
            customer_name_for_log = new_order.customer_name
            user_name_for_log = actor.name if actor else "Unknown user"
            db.commit()
            log_access(f"주문 #{order_id_for_log} ({customer_name_for_log}) 추가 - 담당자: {user_name_for_log}", session.get('user_id'))
            flash('주문이 성공적으로 추가되었습니다.', 'success')
            return redirect(url_for('order_pages.index'))

        except Exception as e:
            if db is not None:
                db.rollback()
            flash(f'오류가 발생했습니다: {str(e)}', 'error')
            return redirect(url_for('order_pages.add_order'))

    today = get_today_kst().strftime('%Y-%m-%d')
    current_time = now_kst().strftime('%H:%M')
    _uid_raw = session.get('user_id')
    _uid = int(_uid_raw) if _uid_raw is not None else None
    # 모바일 v2 코호트·FAB·휴대폰 UA만 wizard; PC 브라우저는 데스크톱 add_order 탭.
    if should_render_new_order_wizard(_uid, request):
        draft_key = (request.args.get('key') or '').strip() or f"new.{uuid.uuid4().hex[:16]}"
        try:
            initial_step = max(1, min(4, int(request.args.get('step') or 1)))
        except (TypeError, ValueError):
            initial_step = 1
        # 담당 드롭다운: 영업담당 = 영업팀(SALES) + 관리자(ADMIN), 시공담당 = 시공팀(CONSTRUCTION).
        wizard_sales_staff = []
        wizard_construction_staff = []
        try:
            _rows = (
                get_db()
                .query(User.name, User.team, User.role)
                .filter(User.is_active.is_(True))
                .order_by(User.name)
                .all()
            )
            _seen_sales = set()
            _seen_cons = set()
            for _name, _team, _role in _rows:
                _nm = (_name or '').strip()
                if not _nm:
                    continue
                if (_team == 'SALES' or _role == 'ADMIN') and _nm not in _seen_sales:
                    _seen_sales.add(_nm)
                    wizard_sales_staff.append(_nm)
                if _team == 'CONSTRUCTION' and _nm not in _seen_cons:
                    _seen_cons.add(_nm)
                    wizard_construction_staff.append(_nm)
        except Exception:
            wizard_sales_staff = []
            wizard_construction_staff = []
        return render_template(
            'orders/wizard/wizard_shell.html',
            today=today,
            current_time=current_time,
            draft_key=draft_key,
            initial_step=initial_step,
            wizard_sales_staff=wizard_sales_staff,
            wizard_construction_staff=wizard_construction_staff,
        )
    return render_template('orders/add_order.html', today=today, current_time=current_time)
