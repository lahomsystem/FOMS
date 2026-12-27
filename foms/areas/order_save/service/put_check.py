"""주문 문서를 통째로 저장하기 전에 요청을 살핀다. 여기서 막히면 주문 줄을 잠그지 않는다."""

from __future__ import annotations

import datetime
from typing import Any, Optional

from foms.areas.order_rules.service.construction_type import normalize_regional_construction_type
from foms.areas.order_rules.service.flag_permissions import (
    can_toggle_factory2_flag,
    can_toggle_order_flags,
)
from foms.areas.order_save.schemas.put import PutCaller, PutForm
from foms.areas.order_save.schemas.save import logger
from foms.areas.order_save.service.flat_columns import ISO_DATE_RE, find_denied_flag_paths
from foms.areas.order_save.service.preserve import (
    missing_required_structured_fields,
    structured_measurement_date,
)
from foms.services.audit_writer import record_access_denied

Answer = tuple[dict[str, Any], int]


def read_form(payload: Any) -> PutForm:
    """본문에서 저장할 값을 꺼낸다."""
    return PutForm(
        payload=payload,
        structured_data=payload.get('structured_data'),
        raw_order_text=payload.get('raw_order_text'),
        schema_version=payload.get('structured_schema_version', 1),
        confidence=payload.get('structured_confidence'),
        received_date=payload.get('received_date'),
        received_time=payload.get('received_time'),
        notes=payload.get('notes'),
        is_self_measurement=payload.get('is_self_measurement'),
        is_regional=payload.get('is_regional'),
        construction_type=payload.get('construction_type'),
        # 협력사 지방주문 상차일. 칸이 없으면 그대로 두고 빈 글은 지우기다.
        shipping_scheduled_date=payload.get('shipping_scheduled_date'),
    )


def check_form(order: Any, order_id: int, form: PutForm, caller: PutCaller) -> Optional[Answer]:
    """저장해도 되는지 살핀다. 안 되면 돌려줄 답을, 되면 None 을 준다."""
    refusal = _clean_shipping_date(form)
    if refusal is not None:
        return refusal
    _lock_flags_without_permission(order, order_id, form, caller)
    form.now = datetime.datetime.now()
    sd = form.structured_data
    workflow = (sd or {}).get('workflow') if isinstance(sd, dict) else None
    form.requested_stage = str((workflow or {}).get('stage') or '').strip() if isinstance(workflow, dict) else ''
    form.had_measurement_date = bool(structured_measurement_date(
        order.structured_data if isinstance(order.structured_data, dict) else {}
    ))
    return (
        _check_document(order_id, form)
        or _decide_regional(order, form)
        or _read_version_headers(order_id, form, caller)
    )


def _clean_shipping_date(form: PutForm) -> Optional[Answer]:
    if form.shipping_scheduled_date is None:
        return None
    form.shipping_scheduled_date = str(form.shipping_scheduled_date).strip()
    if form.shipping_scheduled_date and not ISO_DATE_RE.match(form.shipping_scheduled_date):
        return {'success': False, 'message': '상차일 형식이 올바르지 않습니다(YYYY-MM-DD).'}, 400
    return None


def _lock_flags_without_permission(order: Any, order_id: int, form: PutForm, caller: PutCaller) -> None:
    """권한 없는 사람이 보낸 계약 · 지방주문 표시는 막지 않고 못 본 척한다.

    이 주소는 저장 단추 말고도 견적 미리보기 · 알림톡 발송이 함께 쓴다. 403 으로 막으면
    권한 없는 사람의 보통 저장까지 통째로 막힌다. 지방주문 구분은 체크박스와 함께 잠근다.
    """
    flags_editable = can_toggle_order_flags(caller.user)
    form.factory2_editable = can_toggle_factory2_flag(caller.user)
    if flags_editable and form.factory2_editable:
        return
    denied_flag_paths = find_denied_flag_paths(
        order,
        form.payload,
        regional_locked=not flags_editable,
        factory2_locked=not form.factory2_editable,
    )
    if not flags_editable:
        form.is_regional = None
        form.construction_type = None
    if denied_flag_paths:
        record_access_denied(
            f"권한 없는 주문 플래그 변경 시도(주문 {order_id}): {', '.join(denied_flag_paths)}",
            user_id=caller.user_id,
            ip=caller.ip,
            endpoint=caller.endpoint,
            action='order-flag:ORDER_FLAG_FORBIDDEN',
            structured_action='ACCESS_DENIED',
            detail={
                'endpoint': caller.endpoint,
                'reason': 'ORDER_FLAG_FORBIDDEN',
                'order_id': int(order_id),
                'paths': denied_flag_paths,
            },
        )


def _check_document(order_id: int, form: PutForm) -> Optional[Answer]:
    """문서의 꼴과 꼭 채울 칸."""
    structured_data = form.structured_data
    if structured_data is not None and not isinstance(structured_data, dict):
        return {'success': False, 'message': 'structured_data는 JSON 객체여야 합니다.'}, 400
    if structured_data is not None:
        missing = missing_required_structured_fields(structured_data)
        if missing:
            logger.warning(f"[ERP_ORDER] 필수값 누락 저장 차단 order_id={order_id}: {missing}")
            return {'success': False, 'message': f"필수 항목을 입력해주세요: {', '.join(missing)}"}, 400
    return None


def _decide_regional(order: Any, form: PutForm) -> Optional[Answer]:
    """지방주문 표시와 구분을 어떻게 쓸지 정한다. 쓰는 것은 주문 줄을 잠근 뒤에 한다."""
    if form.is_regional is not None:
        return _regional_with_checkbox(form)
    if form.construction_type is not None:
        return _regional_type_only(order, form)
    return None


def _regional_with_checkbox(form: PutForm) -> Optional[Answer]:
    is_regional_flag = bool(form.is_regional)
    normalized = normalize_regional_construction_type(form.construction_type)
    if str(form.construction_type or '').strip() and not normalized:
        return {'success': False, 'message': '지방주문 구분은 하우드 또는 협력사만 가능합니다.'}, 400
    if is_regional_flag and not normalized:
        return {'success': False, 'message': '지방주문 구분(하우드/협력사)을 선택해주세요.'}, 400
    form.regional_set = (is_regional_flag, normalized if is_regional_flag else None)
    return None


def _regional_type_only(order: Any, form: PutForm) -> Optional[Answer]:
    normalized = normalize_regional_construction_type(form.construction_type)
    if str(form.construction_type or '').strip() and not normalized:
        return {'success': False, 'message': '지방주문 구분은 하우드 또는 협력사만 가능합니다.'}, 400
    if not getattr(order, 'is_regional', False) and normalized:
        return {'success': False, 'message': '비지방 주문에는 지방주문 구분을 저장할 수 없습니다.'}, 400
    if getattr(order, 'is_regional', False) and not normalized:
        return {'success': False, 'message': '지방주문 구분(하우드/협력사)을 선택해주세요.'}, 400
    form.regional_set = ('__ct_only__', normalized or None)
    return None


def _read_version_headers(order_id: int, form: PutForm, caller: PutCaller) -> Optional[Answer]:
    """판 번호와, 같은 요청이 또 온 것을 알아볼 열쇠. 판 번호가 숫자가 아니면 넘기지 않고 400 으로 답한다."""
    if_match_raw = (caller.if_match or '').strip().strip('"')
    if if_match_raw:
        try:
            form.expected_versions = {order_id: int(if_match_raw)}
        except ValueError:
            return {'success': False, 'message': 'If-Match 형식이 올바르지 않습니다.'}, 400
    else:
        # 판 번호를 꼭 받게 하기 전에 막힐 저장이 얼마나 되는지 세려는 기록(본문 · 개인 정보는 싣지 않는다).
        logger.info(
            "[IF-MATCH-MISSING] order=%s user=%s ua=%s",
            order_id, caller.user_id, (caller.user_agent or '')[:60],
        )
    form.idempotency_key = (caller.idempotency_key or '').strip() or None
    return None
