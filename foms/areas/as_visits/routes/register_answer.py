"""AS 접수의 답."""

from __future__ import annotations

from flask import Response, jsonify

from foms.areas.as_visits.schemas.register import RegisterJob, RegisterOutcome
from foms.areas.as_visits.service.assignees import build_history_line, last_assigned_names
from foms.areas.as_visits.service.cycle_view import current_cycle_ordinal
from foms.areas.as_visits.service.status import current_cycle
from foms.services.orders.as_drawing import current_round, round_view
from foms.services.shipment.main_installers import main_names


def register_answer(job: RegisterJob, outcome: RegisterOutcome, *, draft_cleared: bool) -> Response:
    """저장을 마친 주문으로 만든 답.

    ``cycle_no`` 는 이번 건이 몇 번째 AS 인가(없으면 0)다. 화면은 이 값과 ``is_new_cycle`` 로 안내 문구를 고른다.
    ``as_worker_names`` 는 고른 이름이 아니라 실제로 적힌 AS 기사다. 시공이 남은 주문에는 적지 않으므로 빈 목록이다.
    """
    order = job.order
    sd = order.structured_data or {}
    return jsonify({
        "success": True,
        "message": "AS 접수가 등록되었습니다.",
        "cycle_no": current_cycle_ordinal(sd),
        "is_new_cycle": not job.reregistering,
        "as_received_date": job.received_date,
        "new_status": order.status,
        "shipping_scheduled_date": getattr(order, "shipping_scheduled_date", None) or "",
        "construction_workers": (sd.get("shipment") or {}).get("construction_workers") or [],
        "as_worker_names": last_assigned_names(current_cycle(sd)),
        "as_main_names": main_names(sd),
        "as_history_line": build_history_line(sd),
        "as_drawing": outcome.as_drawing,
        "as_drawing_round": round_view(sd, current_round(sd)),
        "draft_cleared": draft_cleared,
        "reception_log_id": outcome.reception_log_id,
        "mutation_version": getattr(order, "mutation_version", None),
    })
