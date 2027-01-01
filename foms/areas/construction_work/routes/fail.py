"""시공 불가의 주소."""

from typing import Any

from flask import request

from foms.areas.construction_work.routes.common import Answer, answer, read_work, with_order
from foms.areas.construction_work.service import visit_fail
from foms.areas.construction_work.service.fail import fail_construction, read_report
from foms.core.auth import login_required
from foms.core.order_doc import lock_order_row
from foms.services.erp_permissions import erp_construction_edit_required
from foms.services.orders.remake_state import remake_block_body
from models import Order


@login_required
@erp_construction_edit_required
def api_construction_fail(order_id: int) -> Answer:
    """시공을 못 한 주문을 까닭에 맞는 단계로 되돌린다. 생산 중에 먼저 나간 방문이면 방문만 닫는다.

    주문을 잠그고 읽는다. 그래야 [취소]에 쓸 앞 값에서 그사이 남이 고친 시공일이 빠지지 않는다.
    """
    return with_order(order_id, _fail, failed="시공 불가로 처리하지 못했습니다. 잠시 뒤 다시 해 주세요.",
                      log_as="construction-fail", find=lock_order_row, missing="주문을 찾을 수 없습니다.")


def _fail(db: Any, order: Order) -> Answer:
    body = request.get_json() or {}
    report = read_report(body)
    work = read_work(body)
    blocked = remake_block_body(order, "fail")  # 재시공이 열린 주문은 단계를 되돌리지 않는다.
    if blocked is not None:
        return answer((blocked, 409))
    if visit_fail.production_visit_fail_applies(db, order, work.user_id, work.idem_key):
        return answer(visit_fail.visit_fail_response(db, order.id, work, report))
    return answer(fail_construction(db, order, work, report))


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_orders_construction.api_construction_fail": api_construction_fail,
}
