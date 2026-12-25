"""고치기 화면이 보낸 값을 읽어 주문에 적는다."""

import copy
import json
from typing import Any
from urllib.parse import urlparse

from flask import flash, g, jsonify, redirect, request, session, url_for
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_edit.service.ledger import _erp_sd_customer
from foms.services.audit_message_display import FIELD_LABELS as AUDIT_FIELD_LABELS
from foms.areas.order_rules.schemas.document import _ensure_dict
from foms.core.auth import get_user_by_id, log_access
from foms.services.erp_order_flags import is_erp_order_record
from foms.services.erp_sync_columns import sync_as_axis_column, sync_erp_flat_columns
from foms.services.order_geocode import apply_erp_order_site_address_to_sd
from foms.services.orders.construction_type import normalize_regional_construction_type
from foms.services.orders.item_construction_done import blocked_message
from foms.services.orders.items_construction_gate import items_gate_blocks_locked
from foms.services.orders.order_flag_permissions import can_toggle_order_flags
from foms.services.orders.state_axes import open_as_outranks_main_status_write
from foms.services.orders.status_constants import STATUS
from foms.services.orders.structured_diff import diff_structured


def _parse_order_options(order):
    """주문의 옵션 글(options)을 풀어 화면에 채울 값으로 만든다.

    Args:
        order: 주문 ORM 인스턴스.

    Returns:
        (option_type, online_options, direct_options) 묶음.
    """
    option_type = 'online'
    online_options = ""
    direct_options = {
        'product_name': '', 'standard': '', 'internal': '', 'color': '',
        'option_detail': '', 'handle': '', 'misc': '', 'quote': ''
    }

    _options_raw = getattr(order, 'options', None)
    if _options_raw:
        try:
            options_data = json.loads(str(_options_raw))
            if isinstance(options_data, dict):
                if 'option_type' in options_data:
                    option_type = options_data['option_type']
                    if option_type == 'direct' and 'details' in options_data:
                        for key in direct_options:
                            if key in options_data['details']:
                                direct_options[key] = options_data['details'][key]
                    elif option_type == 'online' and 'online_options_summary' in options_data:
                        online_options = options_data['online_options_summary']
                elif any(k in options_data for k in direct_options):
                    option_type = 'direct'
                    for key in direct_options:
                        if key in options_data:
                            direct_options[key] = options_data[key]
                elif any(k in options_data for k in ['제품명', '규격', '내부', '색상', '상세옵션', '손잡이', '기타', '견적내용']):
                    option_type = 'direct'
                    key_map = {'제품명': 'product_name', '규격': 'standard', '내부': 'internal', '색상': 'color',
                               '상세옵션': 'option_detail', '손잡이': 'handle', '기타': 'misc', '견적내용': 'quote'}
                    for k_kor, k_eng in key_map.items():
                        if k_kor in options_data:
                            direct_options[k_eng] = options_data[k_kor]
                else:
                    option_type = 'online'
                    online_options = str(_options_raw or "")
            else:
                option_type = 'online'
                online_options = str(_options_raw or "")
        except json.JSONDecodeError:
            option_type = 'online'
            online_options = str(_options_raw or "") if _options_raw else ""
    return option_type, online_options, direct_options


def _apply_edit_to_structured_data(order, measurement_date, measurement_time, scheduled_date, customer_name, phone):
    """ERP 주문이면 폼 값을 structured_data 에 맞추고, 아니면 AS 축 컬럼만 맞춘다.

    Args:
        order: 주문 ORM 인스턴스.
        measurement_date: 실측일.
        measurement_time: 실측 시간.
        scheduled_date: 시공 예정일.
        customer_name: 고객명.
        phone: 전화번호.

    Returns:
        (현장주소 JSONB 가 바뀌었는지, 원장에 실을 sd 변경 목록) 묶음.
    """
    # ERP Order: 실측일/시공일 JSONB 반영 + Order.address ↔ site 주소 정합(AS·목록은 site 우선 표시)
    site_address_jsonb_changed = False
    # AUDIT-GAP-01(갈래 1): 이 폼의 실측일·시공일·현장주소는 sd 를 고친다. 그 변경은
    # PUT /structured 와 **같은 경로**(schedule.measurement.date 등)로 원장에 실어야
    # 감사 화면 필터가 두 저장 경로를 한 벌로 잡는다(평면 컬럼명으로 적으면 2벌이 된다).
    # 비ERP 주문은 sd 를 안 고치므로 자동으로 빈 결과다.
    sd_ledger_changes: list[dict[str, Any]] = []
    _sd = getattr(order, 'structured_data', None)
    # structured_data가 빈 dict여도 실측/시공·site 정합이 필요함 (and _sd는 {}에서 falsy로 전체 스킵됨)
    if is_erp_order_record(order) and _sd is not None:
        sd = _ensure_dict(_sd)
        if isinstance(sd, dict):
            audit_old_sd = copy.deepcopy(sd)
            schedule = sd.setdefault('schedule', {})
            measurement = schedule.setdefault('measurement', {})
            measurement['date'] = measurement_date or ''
            measurement['time'] = measurement_time or ''
            if getattr(order, 'status', None) not in ('AS_RECEIVED', 'AS_COMPLETED'):
                construction = schedule.setdefault('construction', {})
                construction['date'] = scheduled_date or ''
            # AUDIT-GAP-01(갈래 2, 2026-09-02): 고객명·전화도 sd 쌍둥이를 함께
            # 고친다. 위 _LEDGER_FLAT_PATHS 주석은 이 두 값이 "sd diff 로 이미
            # 원장에 실린다"고 적어 두었지만, 실제로는 이 폼이 sd ``parties`` 를
            # 건드리지 않아 **전화 변경이 원장에 아무 흔적도 남기지 않았다**.
            # 게다가 flat 만 새 값이 되어 정본(sd)과 어긋나고, 그 어긋남은 방향을
            # 알 수 없는 채로 쌓인다(운영 48건이 그 상태다 —
            # docs/incidents/2026-09-01-naver-triage-auto-match-miss.md 부록 A).
            parties = sd.setdefault('parties', {})
            if not isinstance(parties, dict):
                parties = {}
                sd['parties'] = parties
            customer_sd = parties.setdefault('customer', {})
            if not isinstance(customer_sd, dict):
                customer_sd = {}
                parties['customer'] = customer_sd
            # 빈 칸으로 정본을 지우지 않는다 — 값이 들어왔을 때만 고친다.
            if customer_name:
                customer_sd['name'] = customer_name
            if phone:
                customer_sd['phone'] = phone

            flat_addr = (getattr(order, 'address', None) or '').strip()
            site_address_jsonb_changed = apply_erp_order_site_address_to_sd(sd, flat_addr)
            setattr(order, 'structured_data', copy.deepcopy(sd))
            flag_modified(order, 'structured_data')
            sync_erp_flat_columns(order, sd)
            # 원장에는 전량을 싣는다(상한은 화면용 detail 에만 거는 값이다).
            sd_ledger_changes = diff_structured(audit_old_sd, sd, max_changes=-1).changes
    else:
        # AS 축은 ERP 여부와 직교한다(AS-AXIS-01). 위 게이트 안에서만 동기화하던 동안
        # 비ERP 주문을 이 폼으로 'AS접수' 로 바꾸면 status 만 바뀌고 투영 컬럼은 NULL 로
        # 남아 AS 대시보드에서 빠졌다(2026-09-08 운영 #846 — drift-audit-daily 매일 red).
        sync_as_axis_column(order, _sd if isinstance(_sd, dict) else {})
    return site_address_jsonb_changed, sd_ledger_changes


def _read_edit_form_values(order, db):
    """주문 수정 폼에서 칸 값을 읽는다(안 보낸 칸은 주문의 현재 값을 쓴다).

    Args:
        order: 주문 ORM 인스턴스.
        db: DB 세션.

    Returns:
        (received_date, received_time, customer_name, phone, address, product, notes, status,
        measurement_date, measurement_time, completion_date, manager_name, scheduled_date,
        as_received_date, as_completed_date, shipping_scheduled_date, options_data_json_to_save) 묶음.
    """
    _o = order  # local ref for getattr defaults
    received_date = request.form.get('received_date', getattr(_o, 'received_date', None) or '')
    received_time = request.form.get('received_time', getattr(_o, 'received_time', None) or '')
    # 폼이 그 칸을 안 보냈을 때의 기본값은 **정본(sd)** 이 먼저다. flat 컬럼을
    # 기본값으로 쓰면, 어긋나 있는 주문(운영 130건)에서 부분 저장 한 번이 옛 값을
    # 정본 쪽으로 되돌려 쓴다 — 화면에 보이지도 않은 값이 정본을 덮는 셈이다.
    _sd_customer = _erp_sd_customer(_o)
    customer_name = request.form.get(
        'customer_name',
        (_sd_customer.get('name') or '').strip() or (getattr(_o, 'customer_name', None) or ''),
    )
    phone = request.form.get(
        'phone',
        (_sd_customer.get('phone') or '').strip() or (getattr(_o, 'phone', None) or ''),
    )
    address = request.form.get('address', getattr(_o, 'address', None) or '')
    product = request.form.get('product', getattr(_o, 'product', None) or '')
    notes = request.form.get('notes', getattr(_o, 'notes', None) or '')
    status = request.form.get('status', getattr(_o, 'status', None) or '')
    # 열린 AS 는 본 흐름 목표 쓰기를 이긴다(STATE-AS-01) — 이 폼은 단계를 안 옮기므로 상태 글을 그대로 둔다.
    if status != (getattr(_o, 'status', None) or '') and open_as_outranks_main_status_write(_o, status):
        status = getattr(_o, 'status', None) or ''
        flash('AS 접수 중인 주문이라 주문 상태는 그대로 두었습니다. AS 표시는 그대로 남습니다.', 'info')
    # 남은 제품 문지기(제품마다 '시공 끝' 2단계 7절) — CS · 완료로 바꾸는 상태 글만 두고 나머지 칸은 저장한다.
    # 행을 잠근 최신 값 · 지금 단계로 판정한다(이미 CS · 완료면 쉰다 — 검수 E2-1 · E2-5).
    if status != (getattr(_o, 'status', None) or '') and items_gate_blocks_locked(db, _o, status):
        status = getattr(_o, 'status', None) or ''
        flash(f"{blocked_message(getattr(_o, 'structured_data', None))}. 주문 상태는 그대로 두고 나머지만 저장했어요.", 'warning')
    measurement_date = request.form.get('measurement_date', getattr(_o, 'measurement_date', None) or '')
    measurement_time = request.form.get('measurement_time', getattr(_o, 'measurement_time', None) or '')
    completion_date = request.form.get('completion_date', getattr(_o, 'completion_date', None) or '')
    manager_name = request.form.get('manager_name', getattr(_o, 'manager_name', None) or '')
    scheduled_date = request.form.get('scheduled_date', getattr(_o, 'scheduled_date', None) or '')
    as_received_date = request.form.get('as_received_date', getattr(_o, 'as_received_date', None) or '')
    as_completed_date = request.form.get('as_completed_date', getattr(_o, 'as_completed_date', None) or '')
    shipping_scheduled_date = request.form.get('shipping_scheduled_date', getattr(_o, 'shipping_scheduled_date', None) or '')

    options_data_json_to_save = getattr(order, 'options', None)
    if 'option_type' in request.form:
        ct = request.form.get('option_type')
        if ct == 'direct':
            options_data_json_to_save = json.dumps({
                "option_type": "direct",
                "details": {
                    'product_name': request.form.get('direct_product_name', ''),
                    'standard': request.form.get('direct_standard', ''),
                    'internal': request.form.get('direct_internal', ''),
                    'color': request.form.get('direct_color', ''),
                    'option_detail': request.form.get('direct_option_detail', ''),
                    'handle': request.form.get('direct_handle', ''),
                    'misc': request.form.get('direct_misc', ''),
                    'quote': request.form.get('direct_quote', '')
                }
            }, ensure_ascii=False)
        else:
            options_data_json_to_save = json.dumps({
                "option_type": "online",
                "online_options_summary": request.form.get('options_online', '')
            }, ensure_ascii=False)
    return (
        received_date, received_time, customer_name, phone, address, product, notes, status,
        measurement_date, measurement_time, completion_date, manager_name, scheduled_date,
        as_received_date, as_completed_date, shipping_scheduled_date, options_data_json_to_save,
    )


def _collect_edit_changes(
    order, *, received_date, received_time, customer_name, phone, address, product, notes, status,
    measurement_date, measurement_time, completion_date, manager_name, scheduled_date,
    as_received_date, as_completed_date, shipping_scheduled_date, options_data_json_to_save,
):
    """폼 값과 주문의 현재 값을 견주어 바뀐 칸을 모은다(쓰기 전에 부른다).

    지방주문 시공 구분 · 결제금액이 잘못되면 안내 글을 띄우고 ValueError 를 올린다.

    Args:
        order: 주문 ORM 인스턴스.
        received_date 외: 폼에서 읽은 칸 값(`_read_edit_form_values` 가 돌려준 값).

    Returns:
        (changes, is_regional_new, is_self_measurement_new, construction_type_new,
        new_payment_amount) 묶음.
    """
    changes = {}
    _od = lambda a, d=None: getattr(order, a, d)
    if _od('received_date') != received_date: changes['received_date'] = {'old': _od('received_date'), 'new': received_date}
    if _od('received_time') != received_time: changes['received_time'] = {'old': _od('received_time'), 'new': received_time}
    if _od('customer_name') != customer_name: changes['customer_name'] = {'old': _od('customer_name'), 'new': customer_name}
    if _od('phone') != phone: changes['phone'] = {'old': _od('phone'), 'new': phone}
    if _od('address') != address: changes['address'] = {'old': _od('address'), 'new': address}
    if _od('product') != product: changes['product'] = {'old': _od('product'), 'new': product}
    if _od('options') != options_data_json_to_save: changes['options'] = {'old': _od('options'), 'new': options_data_json_to_save}
    if _od('notes') != notes: changes['notes'] = {'old': _od('notes'), 'new': notes}
    if _od('status') != status: changes['status'] = {'old': _od('status'), 'new': status}
    if _od('measurement_date') != measurement_date: changes['measurement_date'] = {'old': _od('measurement_date'), 'new': measurement_date}
    if _od('measurement_time') != measurement_time: changes['measurement_time'] = {'old': _od('measurement_time'), 'new': measurement_time}
    if _od('completion_date') != completion_date: changes['completion_date'] = {'old': _od('completion_date'), 'new': completion_date}
    if _od('manager_name') != manager_name: changes['manager_name'] = {'old': _od('manager_name'), 'new': manager_name}
    if _od('scheduled_date') != scheduled_date: changes['scheduled_date'] = {'old': _od('scheduled_date'), 'new': scheduled_date}
    if _od('as_received_date') != as_received_date: changes['as_received_date'] = {'old': _od('as_received_date'), 'new': as_received_date}
    if _od('as_completed_date') != as_completed_date: changes['as_completed_date'] = {'old': _od('as_completed_date'), 'new': as_completed_date}
    if _od('shipping_scheduled_date') != shipping_scheduled_date: changes['shipping_scheduled_date'] = {'old': _od('shipping_scheduled_date'), 'new': shipping_scheduled_date}
    # ORDER-FLAG-01: 지방주문은 CS(라홈팀/하우드팀)·관리자만 바꾼다. 체크박스를
    # 비활성으로 렌더하므로 폼에 안 실려 오는데, 미전송을 '해제'로 읽으면 저장 한
    # 번에 지방 대시보드에서 주문이 사라진다 — 무권한이면 기존값을 그대로 쓴다.
    flags_editable = can_toggle_order_flags(getattr(g, 'current_user', None))
    is_regional_new = ('is_regional' in request.form) if flags_editable else bool(_od('is_regional', False))
    if bool(_od('is_regional', False)) != is_regional_new: changes['is_regional'] = {'old': _od('is_regional'), 'new': is_regional_new}
    is_self_measurement_new = 'is_self_measurement' in request.form
    if bool(_od('is_self_measurement', False)) != is_self_measurement_new: changes['is_self_measurement'] = {'old': _od('is_self_measurement'), 'new': is_self_measurement_new}
    measurement_completed_new = 'measurement_completed' in request.form
    if bool(_od('measurement_completed', False)) != measurement_completed_new: changes['measurement_completed'] = {'old': _od('measurement_completed'), 'new': measurement_completed_new}
    construction_type_raw = (
        request.form.get('construction_type', _od('construction_type'))
        if flags_editable else _od('construction_type')
    )
    construction_type_new = (
        normalize_regional_construction_type(construction_type_raw)
        if is_regional_new
        else None
    )
    if is_regional_new and str(construction_type_raw or '').strip() and not construction_type_new:
        flash('시공 구분은 하우드 시공 또는 협력사 시공만 가능합니다.', 'error')
        raise ValueError("Invalid construction_type")
    if is_regional_new and not construction_type_new:
        flash('지방주문 구분(하우드/협력사)을 선택해주세요.', 'error')
        raise ValueError("Missing construction_type")
    if _od('construction_type') != construction_type_new: changes['construction_type'] = {'old': _od('construction_type'), 'new': construction_type_new}
    new_payment_amount = getattr(order, 'payment_amount', 0) or 0
    if 'payment_amount' in request.form:
        pa_str = request.form.get('payment_amount', '').replace(',', '')
        if pa_str:
            try:
                new_payment_amount = int(pa_str)
            except ValueError:
                flash('결제금액은 숫자만 입력해주세요.', 'error')
                raise ValueError("Invalid payment amount")
        else:
            new_payment_amount = 0
    if _od('payment_amount') != new_payment_amount: changes['payment_amount'] = {'old': _od('payment_amount'), 'new': new_payment_amount}
    return changes, is_regional_new, is_self_measurement_new, construction_type_new, new_payment_amount


def _describe_order_changes(changes):
    """바뀐 칸을 사람이 읽는 글(`라벨: 전 ⇒ 후`) 목록으로 만든다.

    Args:
        changes: 칸 이름 → {'old', 'new'} 딕셔너리.

    Returns:
        변경 설명 글 목록.
    """
    # 라벨 사전 SSOT: foms/services/audit_message_display.FIELD_LABELS.
    # (여기 지역 dict 로 두던 시절, 다른 저장 경로는 영문 필드명을 그대로 기록했다.)
    field_labels = AUDIT_FIELD_LABELS
    change_descriptions = []
    for field, values in changes.items():
        if field not in field_labels:
            continue
        old_val = values.get('old', '') or '없음'
        new_val = values.get('new', '') or '없음'
        if field == 'options':
            try:
                old_json = json.loads(old_val) if old_val != '없음' and old_val else None
                new_json = json.loads(new_val) if new_val != '없음' and new_val else None
                if old_json and new_json:
                    oot = old_json.get('option_type', '')
                    not_ = new_json.get('option_type', '')
                    if oot != not_:
                        old_display = (old_json.get('online_options_summary') or (old_json.get('details') or {}).get('product_name') or '옵션') if oot == 'online' else ((old_json.get('details') or {}).get('product_name') or '옵션')
                        new_display = (new_json.get('online_options_summary') or (new_json.get('details') or {}).get('product_name') or '옵션') if not_ == 'online' else ((new_json.get('details') or {}).get('product_name') or '옵션')
                    elif oot == 'online':
                        if old_json.get('online_options_summary') == new_json.get('online_options_summary'):
                            continue
                        old_display = old_json.get('online_options_summary', '') or '없음'
                        new_display = new_json.get('online_options_summary', '') or '없음'
                    elif oot == 'direct':
                        od, nd = old_json.get('details', {}), new_json.get('details', {})
                        if (od.get('product_name') or '') + (od.get('color') or '') == (nd.get('product_name') or '') + (nd.get('color') or ''):
                            continue
                        old_display = od.get('product_name') or od.get('color') or '옵션'
                        new_display = nd.get('product_name') or nd.get('color') or '옵션'
                    else:
                        continue
                elif not old_json and not new_json:
                    continue
                else:
                    old_display = '없음' if not old_json else (old_json.get('online_options_summary') or (old_json.get('details') or {}).get('product_name') or '옵션')
                    new_display = '없음' if not new_json else (new_json.get('online_options_summary') or (new_json.get('details') or {}).get('product_name') or '옵션')
            except Exception:
                if (old_val or '').strip() == (new_val or '').strip():
                    continue
                old_display, new_display = old_val, new_val
        else:
            old_display = str(old_val).strip() if old_val != '없음' else '없음'
            new_display = str(new_val).strip() if new_val != '없음' else '없음'
            if old_display == new_display:
                continue
            if field == 'status':
                old_display = STATUS.get(old_display, old_display)
                new_display = STATUS.get(new_display, new_display)
        change_descriptions.append(f"{field_labels[field]}: {old_display} ⇒ {new_display}")
    return change_descriptions


def _log_and_respond_order_edit(
    order_id, customer_name, change_descriptions, change_set_id, ledger_changes, regional_missing_return,
):
    """주문 수정 저장 뒤 접근 로그를 남기고 요청에 맞는 응답을 돌려준다.

    Args:
        order_id: 주문 번호.
        customer_name: 고객명.
        change_descriptions: 변경 설명 글 목록.
        change_set_id: 원장 묶음 id.
        ledger_changes: 원장에 실은 변경 목록.
        regional_missing_return: 지방 누락 목록으로 돌아갈 주소(없으면 None).

    Returns:
        JSON 또는 리다이렉트 응답.
    """
    u = get_user_by_id(session['user_id'])
    uname = u.name if u else "Unknown user"
    prefix = f"주문 #{order_id} ({customer_name}) 수정 - 담당자: {uname} (ID: {session.get('user_id')})"
    log_message = f"{prefix} | 변경내용: {'; '.join(change_descriptions)}" if change_descriptions else f"{prefix} | 변경내용 없음"
    # AUDIT-GAP-01: 한글 자유문장은 사람이 읽는 용도로 그대로 두고, SQL 로 물을 수 있는
    # 구조화 컬럼을 **추가**한다. detail['change_set'] 이 위 원장 행과 잇는 유일한 열쇠다
    # (관리자 감사 화면이 detail->>'change_set' 으로 조인한다).
    log_access(
        log_message, session.get('user_id'),
        action='ORDER_FIELD_UPDATED', target_type='order', target_id=int(order_id),
        detail={
            'change_set': change_set_id,
            'change_count': len(ledger_changes),
            'source': 'order_edit_form',
        },
    )
    flash('주문이 성공적으로 수정되었습니다.', 'success')
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({'status': 'success'})
    if regional_missing_return:
        return redirect(regional_missing_return)
    referrer = request.form.get('referrer')
    if referrer:
        if urlparse(referrer).netloc == request.host:
            return redirect(referrer)
    return redirect(url_for('order_pages.index'))
