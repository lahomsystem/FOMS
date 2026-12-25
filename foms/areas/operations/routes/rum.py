"""화면 속도 측정값을 받고, 모아 둔 값을 관리자에게 보고하는 주소."""

from __future__ import annotations

import json
import logging

from flask import Response, jsonify, request

from foms.areas.operations.routes.answers import refuse_unless_operator, refused
from foms.areas.operations.service.rum_payload import validate_rum_payload
from foms.areas.operations.service.rum_report import build_rum_report
from foms.areas.operations.service.rum_store import record_metric
from foms.core.cache import get_dashboard_redis

__all__ = ["NEW_VIEWS"]

_logger = logging.getLogger("foms.rum")

#: 보고할 날수. 측정값은 35일 동안만 남는다.
_DEFAULT_DAYS: int = 7
_MIN_DAYS: int = 1
_MAX_DAYS: int = 35


def ingest_rum_event() -> tuple[Response, int]:
    """화면이 보내온 측정값 하나를 받는다. 로그인하지 않아도 보낼 수 있다.

    걸러 낸 값만 한 줄로 기록한다. 받은 본문은 어디에도 그대로 남기지 않는다.
    """
    record, error = validate_rum_payload(request.get_json(silent=True), request.path)
    if record is None:
        return refused(error, 400)
    _logger.info(json.dumps({"event": "foms_rum", **record}, ensure_ascii=False))
    record_metric(record["metric"], record["value"])
    return jsonify({"success": True}), 200


def rum_report() -> tuple[Response, int]:
    """날마다 화면이 얼마나 빨랐는지, 요즘 느려졌는지 준다.

    ``days`` 로 며칠치를 볼지 정한다. Redis 가 없으면 읽을 값이 없어 503 이다.
    """
    refusal = refuse_unless_operator()
    if refusal is not None:
        return refusal
    days, days_error = _parse_report_days(request.args.get("days"))
    if days_error is not None:
        return refused(days_error, 400)
    client = get_dashboard_redis()
    if client is None:
        return refused("redis_unavailable", 503)
    return jsonify({"success": True, "data": build_rum_report(client, days)}), 200


def _parse_report_days(raw: str | None) -> tuple[int, str | None]:
    """``(날수, None)`` 을 준다. 받을 수 없는 값이면 ``(0, 거절 까닭)`` 이다."""
    if raw is None:
        return _DEFAULT_DAYS, None
    try:
        days = int(raw)
    except (TypeError, ValueError):
        return 0, "days must be an integer"
    if days < _MIN_DAYS or days > _MAX_DAYS:
        return 0, f"days out of range ({_MIN_DAYS}..{_MAX_DAYS})"
    return days, None


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "foms_rum.ingest_rum_event": ingest_rum_event,
    "foms_rum.rum_report": rum_report,
}
