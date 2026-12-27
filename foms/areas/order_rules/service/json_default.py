"""날짜 같은 값을 글자로 바꿔 담는다."""

from __future__ import annotations

import datetime
import decimal
from typing import Any


def json_default(obj: Any) -> str:
    """JSON 에 넣을 수 없는 값(날짜 · Decimal · bytes 등)을 늘 같은 글로 바꾼다."""
    if isinstance(obj, (datetime.datetime, datetime.date)):
        return obj.isoformat()
    if isinstance(obj, decimal.Decimal):
        return format(obj, "f")
    if isinstance(obj, (bytes, bytearray)):
        return bytes(obj).hex()
    return str(obj)
