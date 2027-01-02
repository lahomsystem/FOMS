"""목록 줄의 칸 하나를 고친다."""

from __future__ import annotations

import copy
import logging
from typing import Any, Callable

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_field.service.field_effects import (
    apply_field_update_change_alerts,
    bridge_as_completed_date,
    team_scope_error,
)
from foms.areas.order_field.service.field_record import record_change, run_after_commit
from foms.areas.order_field.service.field_status import (
    ROUTE_NAME,
    answer_status_without_plain_write,
    move_stage,
    write_stage_into_doc,
)
from foms.areas.order_field.service.field_values import (
    ORDER_UPDATE_ALLOWED_FIELDS,
    STRUCTURED_SYNC_FIELDS,
    build_order_update_response,
    clear_as_pending_if_both_as_dates_empty,
)
from foms.areas.order_field.service.field_writers import Answer, FieldEdit, write_into_doc
from foms.areas.order_rules.service.construction_type import normalize_regional_construction_type
from foms.areas.order_rules.service.draft_guard import draft_not_promoted_body, is_unpromoted_draft
from foms.areas.order_rules.service.order_flags import is_erp_order_record
from foms.areas.order_rules.service.state_axes import open_as_outranks_main_status_write
from foms.areas.order_rules.service.sync_columns import sync_as_axis_after_status_write, sync_erp_flat_columns
from foms.areas.order_stage.service.admin_override import (
    admin_override_error,
    log_admin_override_denied,
    resolve_admin_override,
)
from foms.core.auth import get_user_by_id
from foms.core.company import current_company
from foms.core.db import get_db
from foms.core.order_doc import lock_order_row
from foms.services.as_content_safety import (
    load_order_structured_data_for_update as _load_order_structured_data_for_update,
)
from foms.services.erp_permissions import can_edit_erp
from foms.services.error_logging import words_for_screen
from foms.services.order_hold.gate import HoldStop, pass_hold_on_write
from foms.services.order_hold.settle import stay_on_hold
from foms.services.orders.as_log import append_system_log
from models import Order

# 옛 코드가 앱 로거로 남기던 기록이다. 운영 기록에 같은 이름으로 남게 그 이름을 쓴다.
logger = logging.getLogger("app")

_NOT_SAVED = "저장하지 못했습니다. 잠시 뒤 다시 해 주세요."

#: 영업 · CS 가 고치는 날짜 칸. 나머지 칸은 직원이면 고친다.
_DATE_FIELDS = ("measurement_date", "scheduled_date")


def update_order_field_from_payload(
    data: Any,
    user_id: Any,
    username: Any,
    *,
    clean_dict_like_name: Callable[[Any], str],
    read_key_header: Callable[[], str | None],
) -> Answer:
    """주문의 칸 하나를 고치고, 주문 내용(``structured_data``)과 표의 칸을 함께 맞춘다.

    로그인 확인과 주문 정책 확인은 부르는 쪽 몫이다. AS 완료일 칸은 값을 바로 쓰지 않고
    AS 건을 완료 · 완료 취소하는 :func:`bridge_as_completed_date` 에 맡긴다.

    Args:
        data: 요청 본문 dict(``order_id`` · ``field``/``field_name`` · ``value``/``new_value`` …).
        user_id: 고치는 사용자 번호.
        username: 고치는 사람 아이디(알림에서 이름이 없을 때 대신 쓴다).
        clean_dict_like_name: 담당자 이름을 다듬는 함수.
        read_key_header: ``Idempotency-Key`` 머리글을 읽는 함수. 단계를 옮길 때에야 부른다.
    """
    db = get_db()
    order_id = data.get("order_id")
    field = data["field"] if "field" in data else data.get("field_name")
    value = data["value"] if "value" in data else data.get("new_value")
    # 다른 사람이 저장하는 중이면 끝나기를 기다린다. 먼저 읽으면 그 사람이 적은 것을 옛 문서로 덮어쓴다.
    order = lock_order_row(db, order_id)
    if not order:
        return {"success": False, "message": "유효하지 않은 주문입니다."}, 404
    status_snapshot = getattr(order, "status", None)
    user = get_user_by_id(user_id) if user_id else None
    if not user:
        return {"success": False, "message": "로그인이 필요합니다."}, 401

    edit = FieldEdit(
        db=db, order=order, user=user, user_id=user_id, username=username, data=data, field=field, value=value,
        status_snapshot=status_snapshot, clean_name=clean_dict_like_name, read_key_header=read_key_header,
    )
    early = _answer_before_write(edit)
    return _write_or_undo(edit, order_id) if early is None else early


def _write_or_undo(edit: FieldEdit, order_id: Any) -> Answer:
    """칸을 고친다. 고치지 못하면 되돌리고 까닭을 답한다."""
    try:
        return _write_field(edit)
    except HoldStop:  # 되묻는 답과 되돌리기는 ``foms/platform/order_hold_question.py`` 가 맡는다
        raise
    except ValueError as exc:
        edit.db.rollback()
        logger.warning(f"주문 #{order_id} 필드 업데이트 중단: {str(exc)}")
        return {"success": False, "message": words_for_screen(exc, _NOT_SAVED, "order-field")}, 409
    except Exception as exc:  # noqa: BLE001 — 무엇이 깨지든 되감고 화면이 읽을 수 있는 500 으로 답한다
        edit.db.rollback()
        logger.error(f"주문 #{order_id} 필드 업데이트 실패: {str(exc)}", exc_info=True)
        return {"success": False, "message": _NOT_SAVED}, 500


def _answer_before_write(edit: FieldEdit) -> Answer | None:
    """쓰기 전에 끝나는 요청(거절 · AS 완료일 · 따로 다루는 상태 쓰기)의 답. 써야 하면 None."""
    refused = _refuse_by_right(edit)
    if refused is None:
        refused = _refuse_by_override(edit)
    if refused is not None:
        return refused
    # AS 완료 · 완료 취소는 AS 건의 상태를 옮기는 일이라 여느 칸처럼 쓰지 않는다.
    if edit.field == "as_completed_date":
        return bridge_as_completed_date(edit.db, edit.order, edit.user, edit.value, edit.data, edit.user_id)
    if edit.field == "status":
        return answer_status_without_plain_write(edit)
    return None


def _refuse_by_right(edit: FieldEdit) -> Answer | None:
    """이 사람이 이 칸을 고칠 수 있는지 본다."""
    user, field = edit.user, edit.field
    if field in _DATE_FIELDS:
        if not can_edit_erp(user):
            teams = ", ".join(brand.label for brand in current_company().brands)
            return {
                "success": False,
                "message": f"실측일/시공일 수정 권한이 없습니다. (영업, {teams}, CS팀만 가능)",
            }, 403
    elif user.role not in ("ADMIN", "MANAGER", "STAFF"):
        return {"success": False, "message": "이 작업을 수행할 권한이 없습니다."}, 403

    if field not in ORDER_UPDATE_ALLOWED_FIELDS:
        return {"success": False, "message": f"허용되지 않은 필드입니다: {field}"}, 400

    return team_scope_error(user, field, edit.value)


def _refuse_by_override(edit: FieldEdit) -> Answer | None:
    """관리자 뚫기 요청을 판정해 ``edit.override`` 에 적는다. 뚫기로도 못 넘는 주문이면 거절한다."""
    db, order, user = edit.db, edit.order, edit.user
    # 뚫기를 쓸 수 있는 사람인지는 업무 문보다 먼저 본다.
    err = admin_override_error(user, edit.data)
    if err is not None:
        # 거절된 뚫기 시도는 주문 이력이 아니라 감사 기록에만 남는다.
        log_admin_override_denied(
            db, order_id=getattr(order, "id", None),
            gate=err[0].get("code", ""),
            route=ROUTE_NAME, user=user,
        )
        return err
    edit.override = resolve_admin_override(user, edit.data)
    # 지운 주문은 뚫기로도 되살리지 않는다. 되살리기는 휴지통에서 한다.
    if edit.override is not None and getattr(order, "deleted_at", None) is not None:
        return {"success": False, "code": "NOT_FOUND",
                "message": "삭제된 주문입니다. 휴지통에서 먼저 복구하세요."}, 404
    # 아직 주문이 되지 않은 초안의 상태 칸을 쓰면 표시만 남은 숨은 주문이 생긴다. 뚫기로도 못 넘는다.
    # 초안을 쓰는 동안 다른 칸(담당자 · 날짜 따위)을 고치는 것은 그대로 둔다.
    if edit.field == "status" and is_unpromoted_draft(order):
        return draft_not_promoted_body(order.id), 409
    return None


def _write_field(edit: FieldEdit) -> Answer:
    """값을 쓰고 기록하고 커밋한 뒤 답한다. 틀린 값은 ``ValueError`` 로 알린다."""
    order, field = edit.order, edit.field
    if field == "construction_type":
        edit.value = _regional_construction_type(order, edit.value)
    edit.is_erp = is_erp_order_record(order)
    refused = _move_status(edit) if field == "status" else None
    if refused is not None:
        return refused
    _open_doc_and_set_column(edit)
    if field == "status":
        write_stage_into_doc(edit)
    if edit.as_overlay_kept:
        # 감사 줄과 답에는 실제로 저장돼 있는 상태 글(AS 표시)이 나간다.
        edit.value = edit.as_overlay_kept
    refused = write_into_doc(edit)
    if refused is not None:
        return refused
    _save_doc(edit)
    if field == "status" and not edit.transitioned:
        sync_as_axis_after_status_write(order)
        stay_on_hold(order)
    record_change(edit)
    edit.db.commit()
    run_after_commit(edit)
    return build_order_update_response(order, field, edit.value, edit.doc), 200


def _regional_construction_type(order: Order, value: Any) -> Any:
    """지방주문 구분 값을 다듬는다. 주문과 맞지 않으면 ``ValueError``."""
    normalized = normalize_regional_construction_type(value)
    if str(value or "").strip() and not normalized:
        raise ValueError("시공 구분은 하우드 시공 또는 협력사 시공만 가능합니다.")
    if not getattr(order, "is_regional", False) and normalized:
        raise ValueError("비지방 주문에는 지방주문 구분을 저장할 수 없습니다.")
    if getattr(order, "is_regional", False) and not normalized:
        raise ValueError("지방주문 구분(하우드/협력사)을 선택해주세요.")
    return normalized or None


def _move_status(edit: FieldEdit) -> Answer | None:
    """상태 칸이면 단계를 옮기고, 열린 AS 때문에 상태 글을 그대로 둘지 정한다."""
    if edit.is_erp:
        # 단계를 옮기면 주문 내용의 단계가 먼저 바뀐다. 바뀐 칸 기록은 요청이 들어온 때의 값과 견줘야
        # 하므로 옮기기 전 것을 떠 둔다(다른 칸은 옮기는 일이 없어 떠 두지 않는다).
        edit.ledger_base = copy.deepcopy(getattr(edit.order, "structured_data", None) or {})
        refused = move_stage(edit)
        if refused is not None:
            return refused
    if not edit.transitioned:
        pass_hold_on_write(edit.db, edit.order, edit.value, edit.user_id)  # 보류를 풀 수 있어 주문 내용을 펴기 전에 묻는다
        # 열린 AS 가 있으면 단계만 옮기고 상태 칸의 AS 표시는 둔다.
        edit.as_overlay_kept = open_as_outranks_main_status_write(edit.order, edit.value)
    return None


def _open_doc_and_set_column(edit: FieldEdit) -> None:
    """고칠 주문 내용을 펴 두고, 표의 칸에 값을 쓴다."""
    order, field = edit.order, edit.field
    if edit.is_erp or field in STRUCTURED_SYNC_FIELDS:
        edit.doc = _load_order_structured_data_for_update(order)
        edit.doc_before = copy.deepcopy(edit.doc)
    edit.old_value = getattr(order, field, None)
    # 주문 내용에만 있는 칸은 표에 쓰지 않는다. 단계 전환 함수가 이미 옮긴 상태와, 열린 AS 때문에
    # 그대로 두는 상태도 쓰지 않는다.
    if field not in STRUCTURED_SYNC_FIELDS and not edit.transitioned and not edit.as_overlay_kept:
        setattr(order, field, edit.value)


def _save_doc(edit: FieldEdit) -> None:
    """바뀐 주문 내용을 주문에 다시 넣고, 따라 바뀌는 표의 칸과 알림을 맞춘다."""
    order, field, doc = edit.order, edit.field, edit.doc
    if edit.is_erp and field in ("as_received_date", "as_visit_date"):
        if clear_as_pending_if_both_as_dates_empty(order, doc):
            edit.doc_changed = True
    # 값이 정말 바뀌었을 때만 AS 기록에 한 줄 남긴다. AS 방문일 · 가능시간은 화면이 이 주소로만 보낸다.
    if edit.as_event and isinstance(doc, dict):
        append_system_log(doc, text=edit.as_event)
        edit.doc_changed = True
    if not edit.doc_changed:
        return
    edit.alerts = apply_field_update_change_alerts(
        edit.db, order, field, edit.doc_before, doc, edit.old_value,
        edit.user, edit.username, edit.cons_change,
    )
    setattr(order, "structured_data", doc)
    flag_modified(order, "structured_data")
    sync_erp_flat_columns(order, doc)
