"""단계를 바꿀 때 함께 쓰는 작은 도구."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from foms.areas.order_rules.service.transition_commands import StageConflictError
from foms.areas.order_stage.service.admin_override import Answer


def idempotency_key_of(header: str | None, body: dict[str, Any]) -> str | None:
    """같은 요청이 두 번 와도 한 번만 처리하게 하는 열쇠(≤64자). 없으면 None(중복을 거르지 않는다).

    Args:
        header: ``Idempotency-Key`` 머리글 값. 있으면 본문보다 먼저 쓴다.
        body: 요청 본문. 머리글이 비었을 때 ``idempotency_key`` 를 본다.
    """
    key = header or body.get("idempotency_key")
    key = str(key).strip() if key is not None else ""
    return key[:64] if key else None


def scope_hash_of(command_id: str, order_id: int) -> str:
    """어느 주문에 어떤 명령을 내렸는지 줄인 값. 같은 요청이 또 왔는지 가릴 때 쓴다."""
    return hashlib.sha256(f"{command_id}:{order_id}".encode("utf-8")).hexdigest()


def request_hash_of(body: dict[str, Any]) -> str:
    """요청 본문을 줄인 값. 같은 열쇠로 다른 내용이 왔는지 가릴 때 쓴다."""
    canonical = json.dumps(body, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def transition_error_response(exc: Exception) -> Answer:
    """단계 바꾸기 · 판 번호 예외를 ``(본문, 상태 번호)`` 로 바꾼다(단계가 어긋나면 INVALID_STAGE)."""
    code = (
        "INVALID_STAGE"
        if isinstance(exc, StageConflictError)
        else getattr(exc, "error_code", "TRANSITION_ERROR")
    )
    status = getattr(exc, "status_code", 409)
    return {"success": False, "code": code, "message": str(exc)}, status
