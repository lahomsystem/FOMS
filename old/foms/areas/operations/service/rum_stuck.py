"""휴대폰에서 밀어도 화면이 움직이지 않은 순간의 기록을 거른다."""

from __future__ import annotations

import re
from typing import Any

STUCK_METRIC = "STUCK"
_KEYS = frozenset({"html", "body", "hov", "bov", "ov", "under", "y", "max", "dy"})
_OVERFLOW_VALUES = frozenset({"visible", "hidden", "auto", "scroll", "clip", ""})
_NAME_RE = re.compile(r"^[\w\-#. :]*$")
_MAX_CLASS_LEN = 200
_MAX_NAME_LEN = 80
_MAX_OVERLAYS = 5
_MAX_PX = 1_000_000


def _name(value: Any, limit: int) -> str | None:
    if not isinstance(value, str) or len(value) > limit or not _NAME_RE.match(value):
        return None
    return value


def _px(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int) or abs(value) > _MAX_PX:
        return None
    return value


def validate_stuck(raw: Any) -> dict[str, Any] | None:
    """``stuck`` 묶음을 거른다. 하나라도 어긋나면 None 을 돌려준다."""
    if not isinstance(raw, dict) or set(raw) - _KEYS:
        return None
    out: dict[str, Any] = {}
    for key in ("html", "body"):
        out[key] = _name(raw.get(key, ""), _MAX_CLASS_LEN)
    out["under"] = _name(raw.get("under", ""), _MAX_NAME_LEN)
    for key in ("hov", "bov"):
        value = raw.get(key, "")
        out[key] = value if isinstance(value, str) and value in _OVERFLOW_VALUES else None
    for key in ("y", "max", "dy"):
        out[key] = _px(raw.get(key, 0))
    overlays = raw.get("ov", [])
    if not isinstance(overlays, list) or len(overlays) > _MAX_OVERLAYS:
        return None
    names = [_name(item, _MAX_NAME_LEN) for item in overlays]
    if any(value is None for value in out.values()) or any(n is None for n in names):
        return None
    out["ov"] = names
    return out
