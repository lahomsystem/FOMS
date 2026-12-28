"""상태 쓰기 api 가 함께 쓰는 요청 도우미(idempotency key · scope/request hash · 전이 오류 응답).

``status.py`` 와 ``status_logistics.py`` 가 서로 늦게 불러오지 않게 따로 뺐다(2026-12-21).
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from flask import jsonify, request

from foms.services.orders.order_transition_service import StageConflictError


def _idempotency_key(body: dict[str, Any]) -> str | None:
    """요청 idempotency key(헤더 우선, body fallback, ≤64자). 없으면 None(중복제거 안 함)."""
    key = request.headers.get("Idempotency-Key") or body.get("idempotency_key")
    key = str(key).strip() if key is not None else ""
    return key[:64] if key else None


def _scope_hash(command_id: str, order_id: int) -> str:
    """전이 scope 의 sha256 hex(receipt 저장용)."""
    return hashlib.sha256(f"{command_id}:{order_id}".encode("utf-8")).hexdigest()


def _request_hash(body: dict[str, Any]) -> str:
    """요청 payload 의 sha256 hex(same-key/different-hash 감지용)."""
    canonical = json.dumps(body, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _transition_error_response(exc: Exception):
    """전이 엔진/REV helper 예외를 route JSON 오류로 매핑(stage 불일치는 INVALID_STAGE)."""
    code = (
        "INVALID_STAGE"
        if isinstance(exc, StageConflictError)
        else getattr(exc, "error_code", "TRANSITION_ERROR")
    )
    status = getattr(exc, "status_code", 409)
    return jsonify({"success": False, "code": code, "message": str(exc)}), status
