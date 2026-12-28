"""RUM 'STUCK' 기록 — 폰에서 손가락으로 밀었는데 화면이 안 움직인 순간의 모습(사장님 2026-12-14 '위아래 스크롤 안됨').

`static/js/foms/scroll-stuck-probe.js` 가 보내는 `stuck` 묶음을 엄격히 걸러 로그 한 줄로 남길 모양만 돌려준다.
사람 · 주문 정보는 받지 않는다 — 잠금 표시(class) · overflow 값 · 열린 창 이름 · 손가락 아래 요소 이름과 숫자만.
"""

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
    """`stuck` 묶음을 걸러 낸다. 모양이 하나라도 어긋나면 None(호출부가 400)."""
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
