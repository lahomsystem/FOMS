"""확정 도면 한 장 빼기의 규칙."""

from __future__ import annotations

import hashlib
import json


def _hashes(order_id: int, key: str, reason: str) -> tuple[str, str]:
    scope = hashlib.sha256(f"DRAWING_REMOVE_ONE:{order_id}:{key}".encode()).hexdigest()
    body = json.dumps({"key": key, "reason": reason}, sort_keys=True, ensure_ascii=False)
    return scope, hashlib.sha256(body.encode()).hexdigest()
