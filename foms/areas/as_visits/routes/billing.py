"""유상 · 무상을 정하는 주소."""

from typing import Any

from flask import jsonify, request, session

from foms.areas.as_visits.routes.answers import _as_error_response, _load_active_order, _run_sd_mutation
from foms.areas.as_visits.routes.pieces import _as_billing_state_text, _render_as_billing_badge, _render_as_log_entry
from foms.areas.as_visits.schemas.policies import POLICY_AS_BILLING
from foms.areas.as_visits.service.billing import _AS_BILLING_TYPES, _apply_billing_decision, _coerce_billing_amount
from foms.areas.as_visits.service.save import _audit_as, _invalidate_shipment_asrec_caches
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.services.erp_permissions import erp_edit_required


@login_required
@erp_edit_required
def api_as_billing(order_id: int):
    """AS 무상/유상 판정 확정·전환. 전환 시 reason 필수."""
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json(silent=True) or {}
    # 확정 API는 관대한 폴백(_coerce_billing_type의 free 강등)을 쓰지 않는다.
    # 오타 하나가 조용히 "무상 확정"으로 굳으면 매출 판정이 바뀐다.
    new_type = str(data.get("type") or "").strip().lower()
    if new_type not in _AS_BILLING_TYPES:
        return jsonify({
            "success": False,
            "message": f"판정 유형이 올바르지 않습니다. ({'/'.join(_AS_BILLING_TYPES)} 중 하나)",
        }), 400
    reason = str(data.get("reason") or "").strip()
    prev = ((order.structured_data or {}).get("shipment") or {}).get("as_billing")
    prev = prev if isinstance(prev, dict) else {}
    if prev.get("confirmed") is True and str(prev.get("type") or "free") != new_type and not reason:
        return jsonify({"success": False, "message": "판정 전환 시 사유는 필수입니다."}), 400
    if new_type == "paid" and "amount" in data:
        try:
            # 입력 검증 실패는 400. 409는 낙관/무결성 전용(structured_data 로드 실패 등).
            _coerce_billing_amount(data["amount"])
        except ValueError as e:
            return jsonify({"success": False, "message": str(e)}), 400

    user_id = session.get("user_id")
    user = get_user_by_id(user_id)
    captured: dict[str, Any] = {}

    try:
        _run_sd_mutation(
            db, order_id=order_id, actor_user_id=user_id, policy_id=POLICY_AS_BILLING,
            command_id="AS_BILLING", body=data,
            apply=lambda sd, _order: captured.update(_apply_billing_decision(
                sd, data=data, new_type=new_type, reason=reason, user=user)),
        )
    except Exception as exc:  # noqa: BLE001
        return _as_error_response(db, exc)

    billing = captured["billing"]
    # 응답 html은 낙관적 DOM 삽입용(재조회 금지). 렌더는 commit 앞 — append/patch와 같은 이유.
    entry_html = _render_as_log_entry(captured["entry"]) if captured.get("entry") else ""
    _audit_as(order, "AS_BILLING_DECIDED", user_id, note=new_type,
              extra={"billing_type": new_type, "reason": reason or None})
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_billing", record_only=True)
    return jsonify({
        "success": True,
        "billing": billing,
        "html": entry_html,          # 타임라인 낙관적 삽입용(없으면 빈 문자열)
        "badge_html": _render_as_billing_badge(billing),  # 상태 셀 배지 교체용
        "state_text": _as_billing_state_text(billing),    # 헤더 현재 판정 표기
    })
