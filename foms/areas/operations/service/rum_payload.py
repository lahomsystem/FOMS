"""로그인하지 않은 사람도 보낼 수 있는 측정값을 엄격하게 거른다."""

from __future__ import annotations

import math
from typing import Any

from foms.areas.operations.service.rum_breakdown import MAX_VALUE_MS, validate_nav, validate_slow
from foms.areas.operations.service.rum_store import ALLOWED_METRICS
from foms.areas.operations.service.rum_stuck import STUCK_METRIC, validate_stuck

#: 화면이 보내는 칸. 이 밖의 칸이 하나라도 있으면 거절한다. ``nav`` 와 ``slow`` 는 화면이 느리게 열렸을 때만 온다.
_ALLOWED_KEYS: frozenset[str] = frozenset({"metric", "value", "path", "viewport", "mobile_v2", "nav", "slow", "stuck"})
_MAX_PATH_LEN: int = 500
_MAX_VIEWPORT_DIM: int = 10000
_MAX_VIEWPORT_LEN: int = 32


def _valid_relative_path(path: str) -> bool:
    """우리 사이트 안의 주소인지 확인한다.

    다른 사이트 주소, 물음표 뒤의 값, 줄바꿈 같은 제어 문자를 막아 로그에 엉뚱한 글이 섞이지 않게 한다.
    """
    if not isinstance(path, str) or not path or len(path) > _MAX_PATH_LEN:
        return False
    if not path.startswith("/") or path.startswith("//"):
        return False
    if "?" in path or "#" in path:
        return False
    return all(ord(ch) >= 0x20 for ch in path)


def _valid_viewport(viewport: str) -> bool:
    """``"1920x1080"`` 처럼 적은 화면 크기인지 확인한다."""
    if not isinstance(viewport, str) or len(viewport) > _MAX_VIEWPORT_LEN:
        return False
    parts = viewport.split("x")
    if len(parts) != 2:
        return False
    try:
        width = int(parts[0])
        height = int(parts[1])
    except ValueError:
        return False
    return 1 <= width <= _MAX_VIEWPORT_DIM and 1 <= height <= _MAX_VIEWPORT_DIM


def validate_rum_payload(payload: Any, request_path: str) -> tuple[dict[str, Any] | None, str | None]:
    """보내온 측정값을 걸러 기록해도 되는 모양으로 바꾼다.

    Args:
        payload: 요청 본문을 읽은 값. dict 가 아니면 거절한다.
        request_path: 본문에 화면 주소가 없을 때 대신 적을 주소.

    Returns:
        받아들이면 ``(기록할 값, None)``, 거절하면 ``(None, 거절 까닭)``.
    """
    record, error = _basic_record(payload, request_path)
    if record is None:
        return None, error
    error = _add_stuck(record, payload) or _add_breakdown(record, payload)
    return (None, error) if error else (record, None)


def _basic_record(payload: Any, request_path: str) -> tuple[dict[str, Any] | None, str | None]:
    """모든 측정값이 함께 쓰는 다섯 칸을 차례대로 확인한다."""
    if not isinstance(payload, dict):
        return None, "payload must be a JSON object"
    if set(payload) - _ALLOWED_KEYS:
        return None, "unexpected keys"

    metric = payload.get("metric")
    if not isinstance(metric, str) or (metric not in ALLOWED_METRICS and metric != STUCK_METRIC):
        return None, "invalid metric"
    value, error = _read_value(payload.get("value"))
    if error:
        return None, error

    path = payload.get("path")
    if path is None:
        path = request_path
    elif not _valid_relative_path(path):
        return None, "invalid path"
    viewport = payload.get("viewport")
    if viewport is not None and not _valid_viewport(viewport):
        return None, "invalid viewport"
    mobile_v2 = payload.get("mobile_v2")
    if mobile_v2 is not None and not isinstance(mobile_v2, bool):
        return None, "invalid mobile_v2"
    return {"metric": metric, "value": value, "path": path, "viewport": viewport, "mobile_v2": mobile_v2}, None


def _read_value(raw: Any) -> tuple[float | None, str | None]:
    # 파이썬에서는 참 · 거짓도 정수로 치므로 따로 거른다.
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return None, "value must be a number"
    value = float(raw)
    if not math.isfinite(value) or value < 0 or value > MAX_VALUE_MS:
        return None, "value out of range"
    return value, None


def _add_stuck(record: dict[str, Any], payload: dict[str, Any]) -> str | None:
    """스크롤이 멈춘 기록에는 ``stuck`` 묶음이 꼭 있어야 하고, 다른 측정값에는 있으면 안 된다."""
    if (record["metric"] == STUCK_METRIC) != ("stuck" in payload):
        return "stuck only with STUCK"
    if "stuck" in payload:
        record["stuck"] = validate_stuck(payload["stuck"])
        if record["stuck"] is None:
            return "invalid stuck"
    return None


def _add_breakdown(record: dict[str, Any], payload: dict[str, Any]) -> str | None:
    """무엇을 기다렸는지 적은 묶음은 화면을 여는 데 걸린 시간(LOAD)에만 붙는다."""
    checks = {"nav": validate_nav, "slow": validate_slow}
    given = [key for key in checks if key in payload]
    if given and record["metric"] != "LOAD":
        return "breakdown only for LOAD"
    for key in given:
        record[key] = checks[key](payload[key])
        if record[key] is None:
            return f"invalid {key}"
    return None
