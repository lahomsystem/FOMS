"""시공 시작과 시공 완료의 주소."""

from typing import Any

from flask import request

from foms.areas.construction_work.routes.common import Answer, answer, read_work, refuse_override, with_order
from foms.areas.construction_work.schemas.policy import COMPLETE_ROUTE, START_ROUTE
from foms.areas.construction_work.service.complete import complete_construction, remake_refusal
from foms.areas.construction_work.service.item_visit import split_complete_response
from foms.areas.construction_work.service.start import start_construction
from foms.core.auth import login_required
from foms.core.order_doc import lock_order_row
from foms.services.erp_permissions import erp_construction_edit_required
from foms.services.orders.construction_visit import split_flow_active
from models import Order


@login_required
@erp_construction_edit_required
def api_construction_start(order_id: int) -> Answer:
    """시공을 시작한다. 새 방문 기록을 열고 사진 · 서명 칸을 비운다."""
    return with_order(order_id, _start, failed="시공을 시작하지 못했습니다. 잠시 뒤 다시 해 주세요.",
                      log_as="construction-start")


@login_required
@erp_construction_edit_required
def api_construction_complete(order_id: int) -> Answer:
    """시공을 끝내고 주문을 완료한다. 나눠 시공하는 주문은 오늘 끝낸 제품만 닫을 수도 있다.

    주문을 잠그고 읽는다. 그래야 [취소]에 쓸 앞 값에서 그사이 남이 고친 시공일이 빠지지 않는다.
    """
    return with_order(order_id, _complete, failed="시공 완료로 처리하지 못했습니다. 잠시 뒤 다시 해 주세요.",
                      log_as="construction-complete", find=lock_order_row)


def _start(db: Any, order: Order) -> Answer:
    work = read_work(request.get_json(silent=True) or {})
    refusal = refuse_override(db, order, work, START_ROUTE)
    if refusal is not None:
        return refusal
    return answer(start_construction(db, order, work))


def _complete(db: Any, order: Order) -> Answer:
    body = request.get_json(silent=True) or {}
    completion_note = (body.get("completion_note") or "").strip()
    work = read_work(body)
    refusal = refuse_override(db, order, work, COMPLETE_ROUTE)
    if refusal is not None:
        return refusal
    remake = remake_refusal(order)
    if remake is not None:
        return answer(remake)
    if split_flow_active(order.structured_data):
        return answer(split_complete_response(db, order.id, work))
    return answer(complete_construction(db, order, work, completion_note))


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_orders_construction.api_construction_start": api_construction_start,
    "erp_orders_construction.api_construction_complete": api_construction_complete,
}
