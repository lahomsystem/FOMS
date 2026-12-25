"""나눠 시공하는 주문의 마지막 방문. 남은 제품에 '시공 끝'을 찍고 주문을 완료한다."""

from __future__ import annotations

import copy
from typing import Any

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.construction_work.queries.attempts import current_attempt
from foms.areas.construction_work.schemas.policy import COMPLETE_ROUTE, COMPLETE_SUCCESS_MESSAGE
from foms.areas.construction_work.service import undo as undo_log
from foms.areas.construction_work.service.complete import move_to_completed
from foms.areas.construction_work.service.requests import (
    Reply,
    apply_complete_side_effects,
    record_override,
    transition_error,
)
from foms.areas.construction_work.service.visit_parts import (
    Visit,
    item_done_event,
    mark_items,
    remember_response,
    replayed,
)
from foms.core.order_doc import RevisionError, read_doc
from foms.services.notifications.installer_notices import done_installer_names, notify_construction_done
from foms.services.orders.construction_visit import names_for_uids
from foms.services.orders.order_transition_service import TransitionError
from foms.services.orders.remake_service import close_on_complete
from foms.services.orders.state_axes import read_main_stage
from foms.services.partners.notify import notify_partner_construction_done
from models import Order


def full_complete(db: Any, order: Order, visit: Visit, *, replay: bool = False) -> Reply:
    """남은 제품을 찍고 같은 저장 안에서 주문을 완료로 옮긴 뒤 알린다.

    Args:
        replay: 앞서 끝난 요청을 다시 보냈는가. 주문은 이미 완료라서, 처음 요청이 출발한 단계를 넘겨야
            단계 검사를 지나 영수증에 적힌 처음 답을 찾는다.
    """
    work = visit.work
    from_stage = "CONSTRUCTION" if replay else read_main_stage(order)
    before = undo_log.capture(db, order)  # 찍기 전에 떠 두어야 [시공 완료 취소]가 되돌릴 수 있다.
    marked = _mark_last_items(db, order, visit) if visit.wanted else []
    try:
        result = move_to_completed(db, order, work, from_stage)
    except (TransitionError, RevisionError) as exc:
        db.rollback()
        return transition_error(exc)

    payload = {
        "success": True, "message": COMPLETE_SUCCESS_MESSAGE, "new_status": "COMPLETED",
        "data": {"mode": "complete", "remaining_summary": "", "remaining": [], "done_item_uids": marked},
        "error": None,
    }
    if result.replayed:
        return replayed(db, result.mutation.body, payload)
    done_visit = {"date": visit.day_iso, "item_uids": marked} if marked else None
    apply_complete_side_effects(db, order, work.user, work.user_id, visit.note, visit=done_visit)
    close_on_complete(order, actor_user_id=work.user_id)
    undo_log.record(db, order, before, action=undo_log.COMPLETE, user_id=work.user_id, day=visit.day_iso)
    record_override(db, order, work, visit.punched, route=COMPLETE_ROUTE, axis="MAIN",
                    from_value=from_stage, to_value="COMPLETED")
    remember_response(db, result.mutation.read_receipt_id, payload)
    db.commit()
    notify_partner_construction_done(db, order)
    notify_construction_done(db, order, done_installer_names(order, work.user), actor_user_id=work.user_id)
    return payload, 200


def _mark_last_items(db: Any, order: Order, visit: Visit) -> list[str]:
    """고른 제품에 '시공 끝'을 찍고 이벤트를 남긴다. 찍은 제품들을 돌려준다."""
    attempt = current_attempt(db, order.id)
    attempt_id = attempt.id if attempt is not None else None
    doc = copy.deepcopy(read_doc(order.structured_data))
    marked = mark_items(doc, visit, attempt_id)
    order.structured_data = doc
    flag_modified(order, "structured_data")
    db.add(item_done_event(order.id, marked, names_for_uids(doc, marked), visit.day_iso, attempt_id,
                           visit.work.user_id))
    # 단계를 옮길 때 주문을 다시 읽으므로, 먼저 내려 보내야 방금 찍은 표시가 남는다.
    db.flush()
    return marked
