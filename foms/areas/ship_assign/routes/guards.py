"""출고를 고치는 주소들이 함께 쓰는 문지기와 요청 읽기."""

from __future__ import annotations

from typing import Any

from flask import g, jsonify, request, session

from foms.core.auth import get_user_by_id
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy


def shipment_edit_gate() -> tuple[Any, Any]:
    """시공팀을 막고, 그다음 출고 배정을 고칠 수 있는 사람인지 본다.

    요청 앞단의 가드가 꺼진 자리(시험 등)에서도 막히도록 요청 본문을 읽기 전에 부른다.

    Returns:
        ``(user, None)`` 통과, 또는 ``(None, 거절 답)``(로그인 안 함 401 · 시공팀이나 권한 없음 403).
    """
    if getattr(getattr(g, "current_user", None), "team", None) == "CONSTRUCTION":
        return None, (jsonify({"success": False, "message": "시공팀은 출고 데이터를 수정할 수 없습니다."}), 403)
    user = get_user_by_id(session.get("user_id"))
    decision = evaluate_policy(POLICY_REGISTRY["SHIPMENT_ASSIGN"], user)
    if not decision.allowed:
        return None, (jsonify({
            "success": False, "data": None,
            "error": decision.reason, "message": decision.reason, "code": decision.code,
        }), decision.status)
    return user, None


def expected_version(payload: Any) -> int | None:
    """화면이 보고 있던 판 번호. ``If-Match`` 헤더를 먼저, 없으면 본문 ``settings_version`` 을 본다. 숫자가 아니면 None."""
    raw = (request.headers.get("If-Match") or "").strip().strip('"')
    if not raw and isinstance(payload, dict) and payload.get("settings_version") is not None:
        raw = str(payload.get("settings_version")).strip()
    if not raw:
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None
