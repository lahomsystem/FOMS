"""AS 접수 주소와 접수 전에 묻는 주소."""

from typing import Optional

from flask import jsonify, make_response, request, session

from foms.api.cs.as_construction_push import is_construction_member, push_as_room_after_register
from foms.areas.as_visits.routes.answers import _load_active_order
from foms.areas.as_visits.routes.register_run import _undo_before, drawing_request_round, register_as_from_payload
from foms.areas.as_visits.service.cycle_register import workers_kept_stage
from foms.areas.as_visits.service.status import AS_IN_PROGRESS, AS_RECEIVED, current_cycle, cycle_status
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.services.construction.undo import as_register_hook
from foms.services.erp_permissions import can_edit_erp, erp_construction_edit_required
from foms.services.orders.construction_finish_service import asks_finish_on_as_register, close_before_as_register
from foms.services.orders.remake_state import remake_block_body
from models import Order


@login_required
@erp_construction_edit_required
def api_as_register(order_id):
    """AS 접수 등록: 새 RECEIVED cycle 발급 + 접수일 스탬프 + draft finalize(DRAFT-LIFECYCLE).

    접수 원문은 reception 항목으로, 접수 "사실"은 system 항목으로 타임라인에 남고,
    **새 건**이면 이번 접수에서 고른 as_billing 추정값을 (재)시드한다(모두 cycle 전이와
    같은 tx). 열린 건 재접수는 새 cycle 을 열지 않고 기록만 갱신하며 비용 판정은 잠근다.
    응답의 ``cycle_no``/``is_new_cycle`` 이 프런트 안내 문구를 가른다.

    선택 필드 ``drawing_request: {memo}`` — 접수 창의 '도면팀에 정확한 도면 부탁'(설계서
    ``2026-11-11-as-drawing-after-completion`` §4.1). 접수와 같은 mutation 안에서 AS 도면 차수를
    WAITING 으로 연다. 응답 ``as_drawing`` 은 ``opened``·``already_open``·``not_as_stage``.

    선택 필드 ``finish_construction: true`` — 사무실 접수 확인 창의 [네, 시공 끝났어요]. 시공일이 지난 시공 단계
    주문이면 완료로 닫고 AS 를 연다(같은 거래). 응답 ``main_flow_closed`` 가 닫았는지 알려 준다.

    응답 ``base_mutation_version`` 은 접수 바로 앞 번호다. 주문 화면은 이 번호가 자기가 본 번호와 같을 때만 새 번호로
    이어 저장한다 — 다르면 화면을 연 뒤에 주문이 바뀐 것이라, 그냥 저장하면 화면에 남은 옛 내용으로 되돌린다(2026-12-24).
    """
    data = request.get_json(silent=True) or {}
    user = get_user_by_id(session.get("user_id"))
    # 시공팀 접수는 시공 끝 + AS 접수다(사장님 2026-12-14 "as접수 하면 as접수 단계로"): 시공 · CS 에 머문 주문은
    # 먼저 완료로 닫고(같은 거래) 그 다음 AS 를 연다. 보류 중이면 단계는 그대로 두고 AS 만 연다.
    construction = is_construction_member(user)
    # 열린 AS 에 시공팀이 다시 접수하면 아무것도 바꾸지 않고 막는다(사장님 2026-12-16 "다시 접수를 아예 막음").
    # 닫기(close_before_as_register) 같은 부수 효과가 일어나기 전에 판정한다. 사무실 · 관리자는 옛 동작 그대로.
    if construction and not can_edit_erp(user):
        _open_cycle = current_cycle((getattr(get_db().get(Order, order_id), "structured_data", None)) or {})
        if _open_cycle is not None and cycle_status(_open_cycle) in (AS_RECEIVED, AS_IN_PROGRESS):
            _msg = "이미 접수된 AS입니다. 처리가 끝났으면 AS 방문 카드에서 [AS 처리 완료]를 눌러 주세요."
            return jsonify({"success": False, "data": None, "error": _msg, "message": _msg}), 409
    # 재시공이 열린 주문에 기사님이 AS 를 접수하면 막는다(설계서 2026-12-16-remake-one-item §5) — 닫기 전에 판정한다.
    if construction:
        blocked = remake_block_body(get_db().get(Order, order_id), "as")
        if blocked is not None:
            return jsonify(blocked), 409
    # 시공이 남은 단계에서 받은 접수는 시공자 칸을 그대로 둔다(옛 규칙 그대로) — 닫기 전에 판정해 넘긴다.
    # 닫은 뒤에 판정하면 단계가 완료라 시공자 칸이 비고, 시공 기사가 완료 탭 · 내 주문에서 자기 주문을 못 본다.
    keep_workers = construction and workers_kept_stage(get_db().get(Order, order_id))
    undo_order, undo_before = _undo_before(order_id, data, construction)
    office_finish = not construction and data.get("finish_construction") is True
    base_version = _locked_version(order_id)
    closed = (construction or (office_finish and _asks_finish(order_id))) and close_before_as_register(
        get_db(), order_id, user)
    if not closed:  # 시공 끝 처리가 거절되면 되돌리면서 잠금도 풀린다 — 접수 바로 앞 번호를 다시 읽는다
        base_version = _locked_version(order_id)
    result = register_as_from_payload(
        order_id, data, session.get("user_id"), drawing_round=drawing_request_round(data),
        keep_workers=bool(keep_workers),
        undo_hook=as_register_hook(get_db(), undo_order, undo_before, user_id=session.get("user_id"),
                                   closed=bool(closed)) if undo_before else None,
    )
    return _with_construction_push(order_id, result, user, closed, office_finish, base_version)


def _locked_version(order_id: int) -> Optional[int]:
    """지금 주문 번호. 행을 잠그고 읽어, 접수가 끝날 때까지 다른 저장이 끼어들지 못한다."""
    return get_db().query(Order.mutation_version).filter(Order.id == order_id).with_for_update().scalar()


def _asks_finish(order_id: int) -> bool:
    order = get_db().get(Order, order_id)
    return order is not None and asks_finish_on_as_register(order)


@login_required
@erp_construction_edit_required
def api_as_finish_ask(order_id):
    """AS 접수 앞에 "시공 완료로 처리할까요?"를 물을지 — ``{success, data: {ask}, error}``(읽기만).

    시공팀 접수는 묻지 않아도 늘 시공 끝으로 닫으므로 ``ask`` 가 거짓이다.
    """
    order, err = _load_active_order(get_db(), order_id)
    if err:
        return jsonify({"success": False, "data": None, "error": "주문을 찾을 수 없습니다."}), 404
    ask = not is_construction_member(get_user_by_id(session.get("user_id"))) and asks_finish_on_as_register(order)
    return jsonify({"success": True, "data": {"ask": ask}, "error": None})


def _with_construction_push(order_id, result, user, closed=False, office_finish=False, base_version=None):
    """시공팀 접수가 성공하면 AS방에도 바로 보내고 결과를 응답 ``channel_push`` 에 싣는다(사장님 2026-12-14).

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
