"""유상 · 무상을 정하는 주소."""

from typing import Any

from flask import jsonify, request, session

from foms.areas.as_visits.routes.answers import load_active_order
from foms.areas.as_visits.routes.log_save import refuse, save_document
from foms.areas.as_visits.routes.pieces import render_as_billing_badge, render_as_log_entry
from foms.areas.as_visits.schemas.policies import POLICY_AS_BILLING
from foms.areas.as_visits.service.billing import apply_billing_decision, read_billing_decision
from foms.areas.as_visits.service.billing_text import as_billing_state_text
from foms.areas.as_visits.service.save import audit_as, invalidate_shipment_asrec_caches
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.services.erp_permissions import erp_edit_required


@login_required
@erp_edit_required
def api_as_billing(order_id: int):
    """AS 무상/유상 판정 확정·전환. 전환 시 reason 필수."""
    db = get_db()
    order, err = load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json(silent=True) or {}
    try:
        # 입력 검증 실패는 400. 409는 낙관/무결성 전용(structured_data 로드 실패 등).
        new_type, reason = read_billing_decision(order.structured_data or {}, data)
    except ValueError as e:
        return refuse(str(e))

    user_id = session.get("user_id")
    user = get_user_by_id(user_id)
    captured: dict[str, Any] = {}
    failed = save_document(
        db, order_id, user_id=user_id, policy_id=POLICY_AS_BILLING, command_id="AS_BILLING", body=data,
        apply=lambda sd, _order: captured.update(apply_billing_decision(
            sd, data=data, new_type=new_type, reason=reason, user=user)),
    )
    if failed:
        return failed

    billing = captured["billing"]
    # 응답 html은 낙관적 DOM 삽입용(재조회 금지). 렌더는 commit 앞 — append/patch와 같은 이유.
    entry_html = render_as_log_entry(captured["entry"]) if captured.get("entry") else ""
    audit_as(order, "AS_BILLING_DECIDED", user_id, note=new_type,
              extra={"billing_type": new_type, "reason": reason or None})
    db.commit()
    invalidate_shipment_asrec_caches("api_as_billing", record_only=True)
    return jsonify({
        "success": True,
        "billing": billing,
        "html": entry_html,          # 타임라인 낙관적 삽입용(없으면 빈 문자열)
        "badge_html": render_as_billing_badge(billing),  # 상태 셀 배지 교체용
        "state_text": as_billing_state_text(billing),   # 헤더 현재 판정 표기
    })
