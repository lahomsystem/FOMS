"""같은 요청을 두 번 받지 않게 요청의 지문을 만든다."""

import hashlib
import json
from typing import Any


def _scope_hash(command_id: str, order_id: int) -> str:
    """전이 scope 의 sha256 hex(REV-00 receipt 저장용)."""
    return hashlib.sha256(f"{command_id}:{order_id}".encode("utf-8")).hexdigest()


def _request_hash(body: dict[str, Any]) -> str:
    """요청 payload 의 sha256 hex(same-key/different-hash 감지용)."""
    canonical = json.dumps(body, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
