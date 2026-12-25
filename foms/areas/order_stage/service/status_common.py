"""단계를 바꿀 때 함께 쓰는 작은 도구."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from foms.areas.order_rules.service.transition_commands import StageConflictError
from foms.areas.order_stage.service.admin_override import Answer


def _idempotency_key(header: str | None, body: dict[str, Any]) -> str | None:
    """같은 요청이 두 번 와도 한 번만 처리하게 하는 열쇠(≤64자). 없으면 None(중복을 거르지 않는다).

    Args:
        header: ``Idempotency-Key`` 머리글 값. 있으면 본문보다 먼저 쓴다.
        body: 요청 본문. 머리글이 비었을 때 ``idempotency_key`` 를 본다.
    """
    key = header or body.get("idempotency_key")
    key = str(key).strip() if key is not None else ""
    return key[:64] if key else None


def _scope_hash(command_id: str, order_id: int) -> str:
    """전이 scope 의 sha256 hex(receipt 저장용)."""
    return hashlib.sha256(f"{command_id}:{order_id}".encode("utf-8")).hexdigest()


def _request_hash(body: dict[str, Any]) -> str:
    """요청 payload 의 sha256 hex(same-key/different-hash 감지용)."""
    canonical = json.dumps(body, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _transition_error_response(exc: Exception) -> Answer:
    """단계 바꾸기 · 판 번호 예외를 ``(본문, 상태 번호)`` 로 바꾼다(단계가 어긋나면 INVALID_STAGE)."""
    code = (
        "INVALID_STAGE"
        if isinstance(exc, StageConflictError)
        else getattr(exc, "error_code", "TRANSITION_ERROR")
    )
    status = getattr(exc, "status_code", 409)
    return {"success": False, "code": code, "message": str(exc)}, status
