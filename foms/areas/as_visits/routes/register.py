"""AS 접수 주소와 접수 전에 묻는 주소."""

from typing import Any, Optional, Tuple

from flask import Response, jsonify, make_response, request, session

from foms.api.cs.as_construction_push import is_construction_member, push_as_room_after_register
from foms.areas.as_visits.queries.orders import find_order
from foms.areas.as_visits.routes.answers import load_active_order
from foms.areas.as_visits.routes.register_run import undo_snapshot, drawing_request_round, register_as_from_payload
from foms.areas.as_visits.service.cycle_register import workers_kept_stage
from foms.areas.as_visits.service.status import AS_IN_PROGRESS, AS_RECEIVED, current_cycle, cycle_status
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.core.order_doc import lock_order_row
from foms.services.construction.undo import as_register_hook
from foms.services.erp_permissions import can_edit_erp, erp_construction_edit_required
from foms.services.orders.construction_finish_service import asks_finish_on_as_register, close_before_as_register
from foms.services.orders.remake_state import remake_block_body
from models import Order


@login_required
@erp_construction_edit_required
def api_as_register(order_id):
    """AS 접수 등록. 새 AS 건을 열거나, 열린 건이 있으면 그 건의 기록을 고친다.

    시공팀 접수는 시공이 끝났다는 뜻도 된다. 그래서 주문을 먼저 완료로 닫고 같은 거래에서 AS 를 연다.
    요청의 선택 칸 ``drawing_request: {memo}`` 는 도면팀에 도면을 부탁하고, ``finish_construction: true`` 는
    사무실이 [네, 시공 끝났어요]를 눌렀다는 뜻이다.

    답의 ``base_mutation_version`` 은 접수 바로 앞의 주문 번호다. 주문 화면은 이 번호가 자기가 본 번호와 같을 때만
    이어서 저장한다. 다르면 화면을 연 뒤에 주문이 바뀐 것이라, 그냥 저장하면 화면에 남은 옛 내용으로 되돌아간다.
    """
    data = request.get_json(silent=True) or {}
    user = get_user_by_id(session.get("user_id"))
    construction = is_construction_member(user)
    # 먼저 잠그고 읽는다. 아래 판정과 [AS 접수 취소]에 쓸 앞 값에서 그사이 남이 고친 내용(시공일)이 빠지지 않는다.
    base_version = _locked_version(order_id)
    refused = _refuse_installer(order_id, user) if construction else None
    if refused is not None:
        return refused
    # 닫은 뒤에 보면 단계가 이미 완료라 시공자 칸이 비고, 시공 기사가 내 주문에서 자기 주문을 못 본다.
    keep_workers = construction and workers_kept_stage(find_order(order_id))
    undo_order, undo_before = undo_snapshot(order_id, data, construction)
    office_finish = not construction and data.get("finish_construction") is True
    closed = (construction or (office_finish and _asks_finish(order_id))) and close_before_as_register(
        get_db(), order_id, user)
    if not closed:  # 시공 끝 처리가 거절되면 되돌리면서 잠금도 풀린다. 접수 바로 앞 번호와 값을 다시 읽는다
        base_version = _locked_version(order_id)
        undo_order, undo_before = undo_snapshot(order_id, data, construction)
    result = register_as_from_payload(
        order_id, data, session.get("user_id"), drawing_round=drawing_request_round(data),
        keep_workers=bool(keep_workers),
        undo_hook=as_register_hook(get_db(), undo_order, undo_before, user_id=session.get("user_id"),
                                   closed=bool(closed)) if undo_before else None,
    )
    return _with_construction_push(order_id, result, user, closed, office_finish, base_version)


def _refuse_installer(order_id: int, user: Any) -> Optional[Tuple[Response, int]]:
    """시공팀이 접수할 수 없는 주문이면 거절하는 답. 주문을 완료로 닫기 전에 봐야 거절한 접수가 아무것도 바꾸지 않는다.

    이미 열린 AS 에는 시공팀이 다시 접수하지 못한다(사무실 권한이 있는 사람은 된다). 재시공이 열린 주문도 막는다.
    """
    if not can_edit_erp(user):
        open_cycle = current_cycle((getattr(find_order(order_id), "structured_data", None)) or {})
        if open_cycle is not None and cycle_status(open_cycle) in (AS_RECEIVED, AS_IN_PROGRESS):
            msg = "이미 접수된 AS입니다. 처리가 끝났으면 AS 방문 카드에서 [AS 처리 완료]를 눌러 주세요."
            return jsonify({"success": False, "data": None, "error": msg, "message": msg}), 409
    blocked = remake_block_body(find_order(order_id), "as")
    return (jsonify(blocked), 409) if blocked is not None else None


def _locked_version(order_id: int) -> Optional[int]:
    """주문을 잠그고 새로 읽어 지금 번호를 준다. 접수가 끝날 때까지 다른 저장이 끼어들지 못한다."""
    order = lock_order_row(get_db(), order_id)
    return order.mutation_version if order is not None else None


def _asks_finish(order_id: int) -> bool:
    order = get_db().get(Order, order_id)
    return order is not None and asks_finish_on_as_register(order)


@login_required
@erp_construction_edit_required
def api_as_finish_ask(order_id):
    """AS 접수 앞에 "시공 완료로 처리할까요?"를 물을지 — ``{success, data: {ask}, error}``(읽기만).

    시공팀 접수는 묻지 않아도 늘 시공 끝으로 닫으므로 ``ask`` 가 거짓이다.
    """
    order, err = load_active_order(get_db(), order_id)
    if err:
        return jsonify({"success": False, "data": None, "error": "주문을 찾을 수 없습니다."}), 404
    ask = not is_construction_member(get_user_by_id(session.get("user_id"))) and asks_finish_on_as_register(order)
    return jsonify({"success": True, "data": {"ask": ask}, "error": None})


def _with_construction_push(order_id, result, user, closed=False, office_finish=False, base_version=None):
    """시공팀 접수가 성공하면 AS방에도 바로 보내고 결과를 응답 ``channel_push`` 에 싣는다.

    ``closed`` 는 접수 앞에서 시공 끝 처리(완료로 닫기)를 했는가다. 접수가 실패하면 그 처리도 되돌린다.
    ``office_finish`` 는 사무실이 [네, 시공 끝났어요]를 골랐는가 — 닫았는지(``main_flow_closed``)만 싣는다.
    ``base_version`` 은 접수 바로 앞 번호 — 성공한 접수에는 늘 싣는다(``base_mutation_version``).
    """
    resp = make_response(result)
    body = resp.get_json(silent=True) if resp.status_code == 200 else None
    if not (isinstance(body, dict) and body.get("success")):
        if closed:
            get_db().rollback()
        return resp
    body["base_mutation_version"] = base_version
    installer = is_construction_member(user)
    if installer or office_finish:
        body["main_flow_closed"] = bool(closed)
    if installer:
        body["channel_push"] = push_as_room_after_register(get_db(), user, order_id)
    return jsonify(body), 200
