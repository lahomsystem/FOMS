"""실측 현황이 부르는 주소(날짜 요약 · 칸 고치기 · 날짜 없는 주문)."""

from __future__ import annotations

import logging
from typing import Any

from flask import jsonify, request, url_for

from foms.areas.measure.routes.headers import read_expected_versions, read_idempotency_key, with_headers
from foms.areas.measure.service.field_update import MEASUREMENT_UPDATE_FIELDS, FieldEdit, read_value, save_field
from foms.areas.measure.service.summary import upcoming_days
from foms.areas.measure.service.undated import build_measurement_undated_payload
from foms.core.auth import current_user, login_required, role_required
from foms.core.clock import get_today_kst
from foms.core.db import get_db
from foms.services.common.erp_mine_filter import erp_mine_only_from_request
from foms.services.erp_order_flags import is_erp_order_record
from foms.services.erp_permissions import erp_edit_required
from foms.services.orders.revision import RevisionError
from models import Order

__all__ = ["NEW_VIEWS"]

logger = logging.getLogger(__name__)


@login_required
def api_erp_measurement_summary():
    """오늘부터 두 주 동안 날짜마다의 실측 건수와 갈 곳."""
    user = current_user()
    panel_dates = upcoming_days(get_db(), get_today_kst(), user, erp_mine_only_from_request(request) and user)
    return jsonify({'success': True, 'panel_dates': panel_dates})


def _refused(message: str, status: int, **more: Any):
    return jsonify({'success': False, 'message': message, **more}), status


@login_required
@erp_edit_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def api_erp_measurement_update(order_id):
    """담당 · 연락처 · 주소 가운데 한 칸을 고친다."""
    db = get_db()
    order = db.query(Order).filter(Order.id == order_id, Order.active_filter()).first()
    if not order:
        return _refused('주문을 찾을 수 없습니다.', 404)
    if not is_erp_order_record(order):
        return _refused('ERP Order 주문만 수정할 수 있습니다.', 400)

    payload = request.get_json(silent=True) or {}
    field = payload.get('field')
    if not field:
        return _refused('필드명이 필요합니다.', 400)
    if field not in MEASUREMENT_UPDATE_FIELDS:
        return _refused(f'지원하지 않는 필드: {field}', 400)
    value = read_value(field, payload.get('value', ''))
    try:
        expected_versions = read_expected_versions(order_id)
    except ValueError:
        return _refused('If-Match 형식이 올바르지 않습니다.', 400)

    edit = FieldEdit(
        order_id=order_id, field=field, value=value, user_id=getattr(current_user(), 'id', None),
        expected_versions=expected_versions, idempotency_key=read_idempotency_key(),
    )
    try:
        outcome = save_field(db, order, edit)
    except RevisionError as error:
        db.rollback()
        return _refused(str(error), error.status_code, code=error.error_code)
    except Exception as error:  # noqa: BLE001 — 무엇이 잘못되든 되돌리고 화면이 읽을 수 있는 답을 준다
        db.rollback()
        logger.exception("[ERP_MEASUREMENT] 업데이트 오류: %s", error)
        return _refused("실측 내용을 저장하지 못했습니다. 잠시 뒤 다시 해 주세요.", 500)
    return with_headers(jsonify({'success': True, 'mutation_receipt': outcome.read_receipt_id}), outcome.headers)


@login_required
def api_erp_measurement_undated():
    """실측 날짜가 아직 없는 진행 중 주문. '추후통보'처럼 글로 적은 주문도 들어간다."""
    user = current_user()
    payload = build_measurement_undated_payload(
        get_db(),
        search_q=(request.args.get('q') or '').strip(),
        manager_filter=(request.args.get('manager_filter') or '').strip(),
        current_user=user,
        mine_filter_active=bool(erp_mine_only_from_request(request) and user),
    )
    payload['rows'] = [with_edit_url(row) for row in payload['rows']]
    return jsonify({'success': True, 'data': payload})


def with_edit_url(row: dict[str, Any]) -> dict[str, Any]:
    """목록 한 줄에 주문을 여는 주소를 붙인다."""
    edit_url = url_for(
        'order_edit.edit_order', order_id=row['id'], return_to='erp_measurement_dashboard', open='erp-order',
    )
    return {**row, 'edit_url': edit_url}


NEW_VIEWS = {
    "erp_measurement.api_erp_measurement_summary": api_erp_measurement_summary,
    "erp_measurement.api_erp_measurement_update": api_erp_measurement_update,
    "erp_measurement.api_erp_measurement_undated": api_erp_measurement_undated,
}
