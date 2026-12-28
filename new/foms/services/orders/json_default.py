"""``json.dumps(default=...)`` 에 넘기는 공용 변환 — 가벼운 모듈(표준 라이브러리만)."""
from __future__ import annotations

import datetime
import decimal
from typing import Any

__all__ = ["json_default"]


def json_default(obj: Any) -> str:
    """datetime/date/Decimal/bytes 등 비-JSON 값을 결정적 문자열로."""
    if isinstance(obj, (datetime.datetime, datetime.date)):
        return obj.isoformat()
    if isinstance(obj, decimal.Decimal):
        return format(obj, "f")
    if isinstance(obj, (bytes, bytearray)):
        return bytes(obj).hex()
    return str(obj)
