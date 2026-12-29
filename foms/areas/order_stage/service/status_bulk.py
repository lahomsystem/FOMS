"""여러 주문의 단계를 한꺼번에 바꾼다."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from foms.areas.order_rules.service.complete_path import rejects_completed_field_write
from foms.areas.order_rules.service.draft_guard import is_unpromoted_draft
from foms.areas.order_rules.service.items_construction_gate import items_gate_blocks_locked
from foms.areas.order_rules.service.logistics_overlay import completed_logistics_block
from foms.areas.order_rules.service.mutation import RevisionError
from foms.areas.order_rules.service.policy_request import user_can
from foms.areas.order_rules.service.stage_moves import (
    AS_OVERLAY_STATUSES,
    as_overlay_status,
    current_stage_for_order,
    normalize_main_stage,
)
from foms.areas.order_rules.service.status_constants import BULK_ACTION_STATUS, STATUS
from foms.areas.order_stage.queries.status import find_orders
from foms.areas.order_stage.service.admin_override import (
    GATE_USE_CS_COMPLETE,
    AdminOverride,
    Answer,
    admin_override_error,
    log_admin_override_denied,
    record_admin_override_event,
    resolve_admin_override,
)
from foms.areas.order_stage.service.status import bulk_audit, complete_order, move_stage
from foms.areas.order_stage.service.status_bulk_answer import (
    AS_KEPT,
    AS_ORDERS,
    COMPLETED,
    ITEMS_OPEN,
    LIST_OF_GATE,
    UNPROMOTED_DRAFT,
    BulkResult,
    bulk_answer,
)
from foms.areas.order_stage.service.status_common import idempotency_key_of
from foms.areas.order_stage.service.status_gates import StatusWrite, shut_gates
from foms.areas.order_trash.service.trash_mirror import invalidate_trash_caches, soft_delete_with_trash_mirror
from foms.core.auth import get_user_by_id, log_access
from foms.services.order_hold.ask import held_order, reason_needed_body
from foms.services.order_hold.gate import must_ask, needs_reason
from foms.services.production.part_marks_query import marks_by_order
from models import Order

_ROUTE = "orders.bulk_update_order_status"


def _parse_expected_versions(data: dict[str, Any]) -> dict[int, int]:
    """본문의 ``versions`` 에서 주문마다 화면이 보던 판 번호를 꺼낸다.

    JSON 의 열쇠는 글자라 숫자로 바꾼다. 숫자가 아닌 줄은 건너뛰고, 그 주문은 판을 견주지 않고 지운다.

    Args:
        data: 요청 본문.

    Returns:
        ``{주문 번호: 판 번호}``. 본문에 없으면 빈 dict.
    """
    raw = data.get("versions")
    if not isinstance(raw, dict):
        return {}
    parsed: dict[int, int] = {}
    for key, value in raw.items():
        try:
            parsed[int(key)] = int(value)
        except (TypeError, ValueError):
            continue
    return parsed


def _bulk_soft_delete_response(
    db: Any, order_ids: list[int], expected_versions: dict[int, int], *, actor_user_id: Any, actor_user: Any,
) -> Answer:
    """주문 여러 건을 휴지통으로 보낸다. 하나라도 막히면 모두 되감는다.

    Args:
        db: 이 요청의 세션. 커밋과 되감기를 여기서 한다.
        order_ids: 지울 주문 번호.
        expected_versions: 화면이 보던 판 번호. 적힌 주문만 견준다.
        actor_user_id: 지우는 사람의 번호.
        actor_user: 권한을 볼 사람. 관리자 · 매니저만 지운다.

    Returns:
        ``(본문, 상태 번호)``. 권한이 없으면 403, 판이 다르면 409, 없는 주문이면 404.
    """
    if not user_can("MANAGER_MUTATION", actor_user):
        return {"success": False, "code": "FORBIDDEN",
                "message": "대량 삭제는 관리자(ADMIN/MANAGER) 권한이 필요합니다."}, 403
    try:
        deleted = 0
        for order_id in order_ids:
            deleted += soft_delete_with_trash_mirror(
                db, order_id=order_id, actor_user_id=actor_user_id,
                expected_version=expected_versions.get(order_id), bulk=True, audit_sink=log_access,
            )
        db.commit()
        # 커밋한 뒤에 한 번만 비운다. 먼저 비우면 옛 값이 다시 담긴다.
        invalidate_trash_caches("order_bulk_delete")
    except RevisionError as exc:
        db.rollback()
        return {"success": False, "code": exc.error_code, "message": str(exc)}, exc.status_code
    return {
        "success": True,
        "updated": deleted,
        "new_status": "DELETED",
        "status_display": STATUS.get("DELETED", "DELETED"),
    }, 200


def _request_refusal(order_ids: Any, new_status: str) -> Answer | None:
    """본문이 모자라거나 모르는 상태면 400 답을, 아니면 None 을 준다."""
    if not order_ids or not isinstance(order_ids, list):
        message = "order_ids(배열)가 필요합니다."
    elif not new_status:
        message = "status가 필요합니다."
    elif new_status != "DELETED" and new_status not in BULK_ACTION_STATUS:
        message = "유효한 status가 필요합니다."
    else:
        return None
    return {"success": False, "message": message}, 400


def _valid_ids(order_ids: list[Any]) -> list[int]:
    """숫자로 읽히는 주문 번호만 고른다."""
    found: list[int] = []
    for order_id in order_ids:
        try:
            found.append(int(order_id))
        except (TypeError, ValueError):
            continue
    return found


def _left_out(order: Order, new_status: str, *, include_as: bool) -> tuple[str, Any] | None:
    """문을 보기 전에 뺄 주문이면 ``(담을 목록, 적을 값)``, 아니면 None. 관리자 뚫기로도 못 넘는다."""
    if is_unpromoted_draft(order):
        return UNPROMOTED_DRAFT, int(order.id)
    overlay = as_overlay_status(order)
    # AS 주문을 다른 상태로 한꺼번에 바꾸면 AS 화면에서 통째로 사라진다. 골라서 넣었을 때만 바꾼다.
    if overlay and not include_as and new_status not in AS_OVERLAY_STATUSES:
        return AS_ORDERS, {"order_id": int(order.id), "status": overlay}
    if completed_logistics_block(order, new_status) is not None:
        return COMPLETED, int(order.id)
    return None


def _blocked_list(db: Any, write: StatusWrite) -> str | None:
    """문에 막혔으면 담을 목록, 지나가도 되면 None. 관리자가 뚫은 문은 ``write.punched`` 에 쌓는다."""
    # 남은 제품 문은 관리자 뚫기로도 못 넘는다. 행을 잠근 최신 값으로 본다.
    if items_gate_blocks_locked(db, write.order, write.new_status):
        return ITEMS_OPEN
    for gate, _ in shut_gates(write):
        if write.override is None:
            return LIST_OF_GATE[gate]
        write.punched.append(gate)
    if rejects_completed_field_write(write.order, write.new_status):
        if write.override is None:
            return LIST_OF_GATE[GATE_USE_CS_COMPLETE]
        write.punched.append(GATE_USE_CS_COMPLETE)
    return None


def _change(db: Any, write: StatusWrite, result: BulkResult, today: Callable[[], Any]) -> Answer | None:
    """문을 지난 주문 하나를 옮기고 센다. 실패하면 세션을 되감고 묶음 전체를 멈출 답을 준다.

    전환이 실패하면 세션 전체가 되감긴다. 다음 주문으로 넘어가면 앞 주문의 변경은 사라졌는데
    바꾼 수에는 남아서, 여기서 모두 멈춘다.
    """
    if write.completes:
        refusal = complete_order(db, write)
        if refusal is not None:
            db.rollback()
    else:
        refusal = move_stage(db, write, today)
    if refusal is not None:
        return refusal
    if write.as_kept:
        result.lists[AS_KEPT].append(int(write.order.id))
    if write.stage_unwritten:
        return None
    if write.override is not None and write.punched:
        record_admin_override_event(
            db, write.order, override=write.override, gates=write.punched, route=_ROUTE, axis="MAIN",
            from_value=write.from_stage, to_value=write.new_status, bulk=True,
        )
    bulk_audit(write.order, write.old_status, write.as_kept or write.new_status, write.user_id)
    result.updated += 1
    return None


def _change_all(
    db: Any, order_ids: list[int], new_status: str, *, include_as: bool, user: Any, user_id: Any,
    override: AdminOverride | None, idempotency_key: str | None, today: Callable[[], Any],
) -> Answer:
    """주문을 하나씩 옮기고 끝에 한 번 커밋한다. 막힌 주문은 까닭별로 모으고 다음 주문으로 간다."""
    result = BulkResult()
    orders = find_orders(db, order_ids)
    # 제품 표시 줄은 시공으로 옮길 때만 보므로, 그때만 한 번에 읽는다.
    to_construction = normalize_main_stage(new_status) == "CONSTRUCTION"
    marks = marks_by_order(db, [order.id for order in orders]) if to_construction else {}
    for order in orders:
        left_out = _left_out(order, new_status, include_as=include_as)
        if left_out is not None:
            name, value = left_out
            result.lists[name].append(value)
            continue
        write = StatusWrite(
            order=order, new_status=new_status, old_status=getattr(order, "status", None) or "",
            from_stage=current_stage_for_order(order), user=user, user_id=user_id,
            body={"order_id": order.id, "status": new_status}, override=override,
            idempotency_key=idempotency_key, bulk=True, marks=marks.get(order.id),
        )
        blocked = _blocked_list(db, write)
        if blocked is not None:
            result.lists[blocked].append(int(order.id))
            continue
        if must_ask(order, new_status):
            result.held.append(held_order(order, user))
            continue
        refusal = _change(db, write, result, today)
        if refusal is not None:
            return refusal
    db.commit()
    return bulk_answer(result, new_status)


def bulk_update_order_status_response(
    db: Any,
    *,
    user_id: Any,
    read_payload: Callable[[], Any],
    idempotency_header: str | None,
    get_today_kst_func: Callable[[], Any],
) -> Answer:
    """여러 주문의 단계를 바꾸고 ``(본문, 상태 번호)`` 를 준다. 예외가 나면 되감기는 부르는 쪽 몫이다.

    Args:
        db: 이 요청의 세션.
        user_id: 요청한 사람.
        read_payload: 요청 본문을 읽는 함수. 깨진 본문의 예외도 부르는 쪽이 받게 여기서 읽는다.
        idempotency_header: ``Idempotency-Key`` 머리글 값. 본 단계 전환만 쓴다.
        get_today_kst_func: 오늘 날짜(AS 접수일).
    """
    data = read_payload() or {}
    order_ids, new_status = data.get("order_ids"), (data.get("status") or "").strip()
    refusal = _request_refusal(order_ids, new_status)
    if refusal is not None:
        return refusal
    if needs_reason(new_status):
        return reason_needed_body(), 409
    user = get_user_by_id(user_id)
    # 뚫을 수 있는 사람인지는 주문을 보기 전에 한 번만 본다.
    refusal = admin_override_error(user, data)
    if refusal is not None:
        log_admin_override_denied(db, order_id=None, gate=refusal[0].get("code", ""), route=_ROUTE, user=user)
        return refusal
    override = resolve_admin_override(user, data)
    valid_ids = _valid_ids(order_ids)
    if not valid_ids:
        return {"success": False, "message": "유효한 주문 ID가 없습니다."}, 400
    if new_status == "DELETED":
        # 사람을 한 번 더 읽는 것은 예전과 읽는 횟수를 맞춘 것이다. 답은 달라지지 않는다.
        return _bulk_soft_delete_response(
            db, valid_ids, _parse_expected_versions(data), actor_user_id=user_id,
            actor_user=get_user_by_id(user_id),
        )
    return _change_all(
        db, valid_ids, new_status, include_as=data.get("include_as") is True, user=user, user_id=user_id,
        override=override, idempotency_key=idempotency_key_of(idempotency_header, {}), today=get_today_kst_func,
    )
