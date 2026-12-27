"""칸을 고친 것을 기록하고, 저장이 끝난 뒤 따라오는 일을 한다."""

from __future__ import annotations

import uuid
from typing import Any

from foms.areas.order_field.service.field_effects import (
    finalize_field_update_alerts,
    invalidate_field_update_caches,
)
from foms.areas.order_field.service.field_values import (
    LEDGER_SD_TWIN,
    ORDER_FORM_COLUMNS,
    ledger_flat_change,
)
from foms.areas.order_field.service.field_writers import FieldEdit
from foms.areas.order_rules.service.diff import diff_structured
from foms.areas.order_rules.service.field_change_writer import record_field_changes
from foms.areas.order_rules.service.mutation import bump_mutation_version
from foms.core.alimtalk import maybe_send_measure_alimtalk
from foms.core.auth import log_access
from foms.services.audit_message_display import describe_field_change
from foms.services.notifications.installer_notices import added_names, notify_installer_assigned
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.partners.notify import notify_partner_as_visit
from foms.services.shipment.item_workers import order_names


def record_change(edit: FieldEdit) -> None:
    """바뀐 칸 기록과 감사 줄을 남긴다. 둘 다 부르는 쪽의 커밋에 함께 실린다."""
    order, field = edit.order, edit.field
    ledger_changes, flat_change = _ledger_lines(edit)
    # 주문 화면에도 있는 값이 정말 바뀌었을 때만 주문 번호를 올린다(단계 전환은 전환 함수가 이미 올렸다).
    if edit.doc != edit.doc_before or (flat_change is not None and field in ORDER_FORM_COLUMNS):
        bump_mutation_version(order)
    change_set_id = str(uuid.uuid4())
    recorded_rows = record_field_changes(
        edit.db, ledger_changes,
        order_id=int(order.id),
        actor_user_id=edit.user_id,
        change_set_id=change_set_id,
    )
    # 바꾸기 전 값도 함께 남긴다. '무엇에서 무엇으로'가 없으면 되돌릴 수도 따질 수도 없다.
    audit_context = order_audit_context(order)
    audit_detail = {
        "field": field,
        "before": edit.old_value,
        "after": edit.value,
        # 감사 화면이 이 값으로 바뀐 칸 기록을 찾아간다. 바뀐 줄이 하나도 없어도 꼭 넣는다
        # (줄이 0 이면 '바뀐 것 없음'이라는 뜻이다).
        "change_set": change_set_id,
        "change_count": recorded_rows,
        **audit_context,
    }
    log_access(
        describe_field_change(
            order_id=order.id, field=field, before=edit.old_value, after=edit.value,
            has_before=True, **audit_context,
        ),
        edit.user_id,
        auto_commit=False,
        action="ORDER_STATUS_CHANGED" if field == "status" else "ORDER_FIELD_UPDATED",
        target_type="order", target_id=order.id,
        detail=audit_detail,
    )


def _ledger_lines(edit: FieldEdit) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """바뀐 칸 기록에 실을 줄과, 그 가운데 표의 칸이 바뀐 줄(없으면 None).

    주문 내용이 바뀐 칸은 주문 화면에서 저장할 때와 같은 경로 이름으로 남기고, 표의 칸만 바뀐 칸은
    칸 이름으로 남긴다. 같은 값이 두 곳에 함께 바뀌었으면 주문 내용 쪽 줄만 남긴다.
    """
    field = edit.field
    ledger_changes: list[dict[str, Any]] = []
    if edit.doc:
        ledger_changes.extend(diff_structured(
            edit.ledger_base if edit.ledger_base is not None else edit.doc_before,
            edit.doc,
            max_changes=-1,
        ).changes)
    flat_change = ledger_flat_change(
        edit.order, field, edit.status_snapshot if field == "status" else edit.old_value
    )
    if flat_change is not None:
        twin_path = LEDGER_SD_TWIN.get(field)
        if twin_path is None or twin_path not in {c.get("path") for c in ledger_changes}:
            ledger_changes.append(flat_change)
    return ledger_changes, flat_change


def run_after_commit(edit: FieldEdit) -> None:
    """커밋이 끝난 뒤에만 하는 일. 알림이 실패해도 저장은 그대로다."""
    db, order, field = edit.db, edit.order, edit.field
    # 실측 예약 알림톡. 실측 일정을 건드리는 칸은 실측일 하나뿐이다.
    if field == "measurement_date":
        maybe_send_measure_alimtalk(order.id)
    # AS 방문일을 잡으면 협력사 주문의 협력사 직원에게 알린다.
    if field == "as_visit_date" and edit.value:
        notify_partner_as_visit(db, order)
    # 시공자 칸에 새로 넣은 시공팀 기사님에게 배정을 알린다.
    if field == "construction_workers" and edit.doc_changed:
        notify_installer_assigned(db, order, added_names(order_names(edit.doc_before), order_names(edit.doc)),
                                  actor_user_id=edit.user_id)
    if edit.doc_changed:
        finalize_field_update_alerts(db, *edit.alerts)
    invalidate_field_update_caches(order, field, edit.status_snapshot)
