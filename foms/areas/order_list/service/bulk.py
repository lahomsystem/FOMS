"""주문 목록에서 고른 여러 건을 한꺼번에 지우거나 복사하거나 상태를 바꾼다."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Optional

from foms.areas.order_list.queries.chosen_orders import lock_orders_by_number, orders_by_number
from foms.areas.order_list.service.copy import OrderCopyError, copy_orders_batch
from foms.areas.order_new.service.page_form import form_owner_user_id
from foms.areas.order_rules.service.items_construction_gate import (
    items_gate_blocks_locked,
)
from foms.areas.order_rules.service.logistics_overlay import close_logistics_before_main
from foms.areas.order_rules.service.state_axes import open_as_outranks_main_status_write
from foms.areas.order_rules.service.status_constants import STATUS
from foms.areas.order_rules.service.sync_columns import sync_as_axis_after_status_write
from foms.core.auth import get_user_by_id, log_access
from foms.core.cache import invalidate_dashboard_caches_after_delete_transition
from foms.core.db import get_db
from foms.services.audit_message_display import describe_field_change
from foms.services.datetime_kst import now_utc_naive
from foms.services.order_hold.ask import HOLD_ONE_BY_ONE, held_note
from foms.services.order_hold.gate import must_ask, needs_reason, pass_hold_on_write
from foms.services.order_hold.settle import stay_on_hold
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.order_create import OrderCreateError
from models import Order

logger = logging.getLogger("app")  # 운영 기록에 남는 이름을 옛것(current_app.logger)과 같게 둔다

#: 화면 위에 띄울 (글, 종류)
Note = tuple[str, str]


@dataclass(frozen=True)
class Chosen:
    """화면에서 고른 것. 번호는 화면이 보낸 글자 그대로이고, 기록에도 그 글자가 남는다."""

    action: str
    order_ids: list[str]
    form: Mapping[str, str]
    user_id: Any


@dataclass(frozen=True)
class Count:
    """처리한 건수와 처리하지 못한 건수."""

    done: int = 0
    failed: int = 0


def run_bulk(chosen: Chosen) -> list[Note]:
    """고른 일을 하고 저장한 뒤 화면에 띄울 글을 준다. 하다가 오류가 나면 되돌리고 하지 못했다는 글을 준다."""
    notes: list[Note] = []
    db = None
    try:
        db = get_db()
        count = _do_action(db, chosen, notes)
        if count is None:
            return notes
        db.commit()
        _empty_caches(chosen.action)
        notes.extend(_result_notes(chosen, count))
    except Exception as exc:  # noqa: BLE001 — 어떤 오류든 되돌리고 목록 화면에 알린다
        if db is not None:
            db.rollback()
        notes.append(('주문을 한꺼번에 처리하지 못했습니다. 잠시 뒤 다시 해 주세요.', 'error'))
        logger.error(f"일괄 작업 실패: {exc}", exc_info=True)
    return notes


def _do_action(db: Any, chosen: Chosen, notes: list[Note]) -> Optional[Count]:
    """고른 일을 한다. 할 수 없는 일이면 까닭을 ``notes`` 에 적고 None 을 준다(저장하지 않는다)."""
    if chosen.action == 'delete':
        return _delete(db, chosen)
    if chosen.action == 'copy':
        return _copy(db, chosen, notes)
    if chosen.action.startswith('status_'):
        return _change_status(db, chosen, notes)
    return Count()


def _delete(db: Any, chosen: Chosen) -> Count:
    """고른 주문을 휴지통으로 보낸다."""
    orders = orders_by_number(db, [int(order_id) for order_id in chosen.order_ids])
    done = 0
    for order_id in chosen.order_ids:
        order = orders.get(int(order_id))
        if order is None:
            continue
        original_status = order.status
        # 지운 때는 세계 표준시로 적는다. 화면이 읽을 때 9시간을 더하므로 한국 시각을 넣으면 9시간 뒤로 보인다.
        deleted_at = now_utc_naive().strftime('%Y-%m-%d %H:%M:%S')
        order.status = 'DELETED'
        order.original_status = original_status
        order.deleted_at = deleted_at
        log_access(f"주문 #{order_id} 삭제 (일괄 작업)", chosen.user_id, {"order_id": order_id})
        done += 1
    return Count(done, len(chosen.order_ids) - done)


def _copy(db: Any, chosen: Chosen, notes: list[Note]) -> Optional[Count]:
    """고른 주문을 새 주문으로 복사한다. 하나라도 복사할 수 없으면 아무것도 복사하지 않는다."""
    actor = get_user_by_id(chosen.user_id)
    try:
        copied = copy_orders_batch(
            db,
            actor=actor,
            order_ids=[int(order_id) for order_id in chosen.order_ids],
            requested_owner_user_id=form_owner_user_id(chosen.form),
        )
    except (OrderCopyError, OrderCreateError) as exc:
        db.rollback()
        notes.append((str(exc), 'error'))
        return None
    for original_id, new_order in copied:
        log_access(
            f"주문 #{original_id}를 새 주문 #{new_order.id}로 복사 (일괄 작업)",
            chosen.user_id,
            {"original_order_id": original_id, "new_order_id": new_order.id},
        )
    return Count(len(copied))


def _change_status(db: Any, chosen: Chosen, notes: list[Note]) -> Optional[Count]:
    """고른 주문의 상태를 바꾼다. AS 접수 중이거나 시공할 제품이 남았거나 보류한 주문은 건너뛰고 알린다."""
    new_status = _status_code(chosen.action)
    if needs_reason(new_status):
        notes.append((HOLD_ONE_BY_ONE, 'warning'))
        return None
    if new_status not in STATUS:
        notes.append((f"'{new_status}'는 유효하지 않은 상태입니다.", 'error'))
        return None
    orders = lock_orders_by_number(db, [int(order_id) for order_id in chosen.order_ids])
    done = failed = 0
    left: dict[str, list[int]] = {"as": [], "items": [], "held": [], "same": []}
    for order_id in chosen.order_ids:
        order = orders.get(int(order_id))
        if order is None:
            failed += 1
            continue
        old_status = order.status  # 아래에서 주문을 잠그면 새로 읽히므로, 기록에 남길 상태는 먼저 적어 둔다
        why_left = _why_left(db, order, new_status)
        if why_left:
            left[why_left].append(order.id)
        else:
            _write_status(db, order, order_id, (old_status, new_status), chosen.user_id)
            done += 1
    if left["as"]:
        notes.append((f"AS 접수 중인 주문 {len(left['as'])}건은 상태를 바꾸지 않았습니다. AS 표시는 그대로 남습니다.", 'warning'))
    if left["items"]:
        notes.append((f"남은 제품 시공이 있는 주문 {len(left['items'])}건은 상태를 바꾸지 않았습니다.", 'warning'))
    if left["held"]:
        notes.append((held_note(left["held"]), 'warning'))
    return Count(done, failed)


def _why_left(db: Any, order: Order, new_status: str) -> str:
    """이 주문의 상태를 바꾸지 않는 까닭. 바꿔도 되면 빈 글이다."""
    if open_as_outranks_main_status_write(order, new_status):
        return "as"
    if order.status == new_status:
        return "same"
    if items_gate_blocks_locked(db, order, new_status):
        return "items"
    return "held" if must_ask(order, new_status) else ""


def _write_status(db: Any, order: Order, order_id: str, change: tuple[str, str], user_id: Any) -> None:
    """주문 하나의 상태를 ``change`` 의 앞 값에서 뒤 값으로 바꾸고 기록을 남긴다."""
    old_status, new_status = change
    pass_hold_on_write(db, order, new_status, user_id)
    # 출고 표시를 먼저 닫는다. 남겨 두면 바꾼 뒤에 '설치예정'이 되살아난다.
    close_logistics_before_main(db, order, new_status, actor_id=user_id)
    order.status = new_status
    sync_as_axis_after_status_write(order)
    stay_on_hold(order)
    context = order_audit_context(order)
    message = describe_field_change(
        order_id=order_id, field="status", before=old_status, after=new_status, has_before=True, **context,
    )
    log_access(
        message + " (일괄 작업)",
        user_id,
        auto_commit=False,  # 한 건마다 저장하면 잠금이 풀린다. 끝에서 한꺼번에 저장한다
        action="ORDER_STATUS_CHANGED", target_type="order", target_id=int(order_id),
        detail={"field": "status", "before": old_status, "after": new_status, "bulk": True, **context},
    )


def _status_code(action: str) -> str:
    """``status_COMPLETED`` 에서 ``COMPLETED`` 를 꺼낸다."""
    return action.split('_', 1)[1]


def _empty_caches(action: str) -> None:
    """현황판이 옛 값을 보이지 않게 담아 둔 자료를 비운다. 비우지 못해도 바꾼 것은 그대로 저장돼 있다."""
    try:
        invalidate_dashboard_caches_after_delete_transition(f"order_bulk_action:{action}")
    except Exception:  # noqa: BLE001 — 이미 저장한 뒤라 비우기가 틀어져도 직원에게는 끝났다고 알린다
        logger.warning("post bulk_action dashboard cache invalidate failed", exc_info=True)


def _action_name(action: str) -> str:
    """끝났다는 글에 넣을 일 이름."""
    if action.startswith('status_'):
        code = _status_code(action)
        return f"상태를 '{STATUS.get(code, code)}'(으)로 변경"
    return {'copy': "'복사'", 'delete': "'삭제'"}.get(action, f"'{action}'")


def _result_notes(chosen: Chosen, count: Count) -> list[Note]:
    """몇 건을 했고 몇 건을 못 했는지 알리는 글."""
    notes: list[Note] = []
    if count.failed > 0:
        notes.append((f"{count.failed}개의 주문은 처리할 수 없었습니다 (이미 삭제되었거나 존재하지 않음).", 'warning'))
    if count.done > 0:
        done = f"{count.done}개의 주문에 대해 {_action_name(chosen.action)} 작업을 완료했습니다."
        notes.append((done, 'success'))
    elif count.failed == len(chosen.order_ids):
        notes.append(('선택한 주문을 처리할 수 없습니다.', 'error'))
    else:
        notes.append(('변경된 사항이 없습니다.', 'info'))
    return notes
