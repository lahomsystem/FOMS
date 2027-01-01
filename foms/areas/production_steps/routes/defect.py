"""생산 불량을 알리는 주소."""

from __future__ import annotations

from flask import jsonify, request, session

from foms.areas.production_base.service import defect_write, floor_alarm
from foms.areas.production_base.service import production_defect_notice as defect_notice
from foms.areas.production_base.service.defect_board import request_key
from foms.areas.production_base.service.part_mark_gates import GateRefusal
from foms.areas.production_steps.queries.orders import find_live_order
from foms.areas.production_steps.routes.answers import (
    ok,
    order_not_found,
    refused,
    write_stopped,
)
from foms.areas.production_steps.routes.orders_gates import (
    idempotency_key_of,
    production_steps_edit_required,
)
from foms.areas.production_steps.service.defect import report_defect
from foms.areas.production_steps.service.orders import (
    PRODUCTION_DEFECT_REASONS,
    defect_replay_data,
)
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.core.notify import invalidate_badge_cache_for_user_ids
from foms.core.order_doc import RevisionError
from foms.services.error_logging import log_handled_exception

__all__ = ["NEW_VIEWS"]


@login_required
@production_steps_edit_required
def api_production_defect(order_id: int):
    """``{reason, memo?, attachment_id?, idempotency_key?}`` 를 받아 불량을 남기고 영업 담당과 관리자에게 알린다.

    같은 키로 다시 온 요청은 아무것도 더 남기지 않고 처음과 같은 답을 준다.
    """
    db = get_db()
    try:
        payload = request.get_json(silent=True) or {}
        reason = payload.get("reason")
        if reason not in PRODUCTION_DEFECT_REASONS:
            return refused(400, "불량 사유 값이 올바르지 않아요.")
        extra, gate = defect_write.read_extra(payload)
        if gate is not None:
            return jsonify(gate.body()), gate.status
        order = find_live_order(db, order_id)
        if order is None:
            return order_not_found()

        user_id = session.get("user_id")
        user = get_user_by_id(user_id)
        idempotency_key = idempotency_key_of(payload)
        saved = report_defect(db, order, user, user_id, payload, extra, idempotency_key)
        if saved is None:
            db.rollback()
            return ok(defect_replay_data(db, order_id, request_key(user_id, idempotency_key)))
        notice = defect_notice.prepare(db, order, user, reason)
        db.commit()
        floor_alarm.flush(db)  # 알람과 알림은 커밋한 뒤에 보내야 되감긴 불량이 나가지 않는다
        defect_notice.announce(db, notice, invalidate_badge_cache_for_user_ids)
        return ok(saved)
    except (RevisionError, GateRefusal) as stopped:
        db.rollback()
        return write_stopped(stopped)
    except Exception:  # noqa: BLE001 — 뜻밖의 오류도 화면이 읽을 수 있는 답으로 바꾼다.
        log_handled_exception("불량 알리기")
        db.rollback()
        return refused(500, "처리하지 못했어요. 잠시 뒤 다시 눌러 주세요.")


#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {"erp_orders_production.api_production_defect": api_production_defect}
