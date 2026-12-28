"""주문 자료의 어긋남과 워커의 심박을 날마다 확인하는 주소."""

from __future__ import annotations

import time

from flask import Response, jsonify

from foms.areas.operations.queries.drift import relax_statement_timeout
from foms.areas.operations.routes.answers import refuse_unless_operator
from foms.areas.operations.service.drift import as_axis_summary, erp_flat_summary
from foms.areas.operations.service.worker_heartbeats import summarize_heartbeats
from foms.core.db import get_db
from foms.services.sidefx_worker import collect_readiness_observations

__all__ = ["NEW_VIEWS"]


def drift_audit() -> tuple[Response, int]:
    """주문 자료가 서로 어긋난 건수를 준다. 읽기만 한다.

    날마다 도는 점검은 ``drift_total`` 하나로 판정한다. ``truncated`` 는 전부 세었다는 뜻으로 늘 False 이며,
    나중에 건수를 줄여 세게 되면 점검이 알아챌 수 있도록 남겨 둔다.
    """
    refusal = refuse_unless_operator()
    if refusal is not None:
        return refusal

    session = get_db()
    # 주문 전체를 두 번 훑으므로 DB 의 시간 제한을 넘을 수 있다. 아래 rollback 뒤에는 제한이 되살아난다.
    relax_statement_timeout(session)
    started = time.perf_counter()
    as_axis = as_axis_summary(session)
    erp_flat = erp_flat_summary(session)
    session.rollback()

    data = {
        "as_axis": as_axis,
        "erp_flat": erp_flat,
        "drift_total": as_axis["drift"] + erp_flat["drift"],
        "truncated": False,
        "elapsed_ms": _elapsed_ms(started),
    }
    return jsonify({"success": True, "data": data}), 200


def worker_heartbeats() -> tuple[Response, int]:
    """뒤에서 도는 워커들이 살아 있는지 준다. 읽기만 한다.

    날마다 도는 점검은 ``ready`` 로 판정한다. ``not_ready_count`` 는 심박만 보지만 ``ready`` 는 밀린 일과 죽은 일까지 본다.
    """
    refusal = refuse_unless_operator()
    if refusal is not None:
        return refusal

    session = get_db()
    started = time.perf_counter()
    observations = collect_readiness_observations(session)
    session.rollback()

    data = summarize_heartbeats(observations)
    data["elapsed_ms"] = _elapsed_ms(started)
    return jsonify({"success": True, "data": data}), 200


def _elapsed_ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "ops_drift.drift_audit": drift_audit,
    "ops_worker_heartbeat.worker_heartbeats": worker_heartbeats,
}
