"""시공일이 다가온 생산 단계 주문을 밤에 시공 대기로 넘긴다."""

from __future__ import annotations

import datetime
from collections.abc import Container
from typing import Any, Optional

from foms.areas.production_base.service.complete_order import (
    _apply_complete_side_effects,
)
from foms.areas.production_base.service.date_groups import (
    SOURCE_AUTO,
    DateGroup,
    date_groups,
    group_complete_state,
    order_date_groups,
    remaining_groups,
    write_date_done,
)
from foms.areas.production_base.service.factory_marks import DATE_DONE_KEY
from foms.areas.production_base.service.order_write_helpers import (
    _hold_active,
    _is_rework_completion,
    _merge_event_payload,
    _request_hash,
    _scope_hash,
)
from foms.areas.production_base.service.part_marks_query import order_marks
from foms.areas.production_base.service.part_progress import cards_used, complete_ready
from foms.core.order_doc import editing, execute_order_mutation, lock_order_row
from foms.core.settings import env_text
from foms.services.erp_display import _ensure_dict
from foms.services.orders.drawing_fix import blocked, blocked_entries, complete_blocked
from foms.services.orders.order_transition_service import transition_order
from foms.services.orders.stage_override import AS_OVERLAY_STATUSES
from foms.services.orders.state_axes import read_main_stage
from models import Order, OrderEvent

ADVANCED = "advanced"

#: 날짜 완료 표시만 쓰고 주문은 생산에 남았다.
DATES_MARKED = "dates_marked"

#: 제품마다 시공일이 다른 주문인데 아직 날이 된 제품이 없다.
DATE_WAITING = "date_waiting"
POLICY_DATE_DONE_AUTO = "PRODUCTION_DATE_DONE_AUTO"
DATE_COMPLETED_EVENT = "PRODUCTION_DATE_COMPLETED"
AUTO_REASON = "시공일이 다가와 자동으로 시공 대기로 넘김(공장 ERP 미사용)"

#: 값이 ``1`` 이면 공장이 만들고 있는 주문과 날짜 묶음을 넘기지 않는다. 안 정하면 넘긴다.
WAIT_FACTORY_ENV = "FOMS_AUTO_ADVANCE_WAIT_FACTORY"


def wait_for_factory() -> bool:
    """공장이 만들고 있는 주문은 끝날 때까지 기다릴지."""
    return env_text(WAIT_FACTORY_ENV) == "1"


def batch_name(today: datetime.date) -> str:
    """그날 밤 작업의 이름. 이벤트의 ``source_screen`` 에 적혀, 되돌릴 때 이 이름으로 찾는다."""
    return f"advance-{today.isoformat()}"


def common_skip_reason(order: Any, stages: Container[str]) -> str | None:
    """주문이 없거나, 초안이거나, ``stages`` 단계가 아니거나, AS · 보류 중이면 그 까닭. 자동으로 넘겨도 되면 None."""
    if order is None or order.status == "DELETED" or order.deleted_at is not None:
        return "gone"
    sd = _ensure_dict(order.structured_data)
    meta = sd.get("meta") if isinstance(sd.get("meta"), dict) else {}
    if order.status == "DRAFT" or meta.get("draft") is True:
        return "draft"
    if read_main_stage(order) not in stages:
        return "stage_changed"
    if order.status in AS_OVERLAY_STATUSES or getattr(order, "as_axis_status", None):
        return "as"
    if order.status == "ON_HOLD" or _hold_active(sd)[0]:
        return "on_hold"
    return None


def skip_reason(order: Any, marks: Any = (), *, per_group: bool = False) -> str | None:
    """시공 대기로 넘기면 안 되는 주문이면 까닭, 넘겨도 되면 None. 주문을 잠근 뒤에 부른다.

    ``marks`` 는 그 주문의 파트 카드 표시다. ``per_group`` 이면 주문 전체에 걸린 까닭만 보고, 도면 하나가 막혔는지와
    공장이 만들고 있는지는 부르는 쪽이 날짜 묶음마다 따로 본다.
    """
    reason = common_skip_reason(order, ("PRODUCTION",))
    if reason is not None:
        return reason
    sd = _ensure_dict(order.structured_data)
    block = blocked(sd)
    if per_group:
        return "drawing_revising" if block.whole else None
    if block.whole or complete_blocked(sd, block=block):
        return "drawing_revising"
    if wait_for_factory() and not complete_ready(sd, marks):
        return "production_in_progress"
    return None


def advance_one(db: Any, order_id: int, user: Any, *, batch: str, limit: Optional[str] = None,
                notes: Optional[list[str]] = None) -> str:
    """주문 하나를 시공 대기로 넘긴다. 넘기면 ``"advanced"``, 아니면 건너뛴 까닭을 돌려준다. 저장(commit)은 부른 쪽이 한다.

    ``limit``(``YYYY-MM-DD``)을 주면 제품마다 시공일이 다른 주문은 그날까지의 날짜 묶음만 본다. 날짜 완료 표시만 쓰고
    주문은 안 넘겼으면 ``"dates_marked"`` 다. ``notes`` 에는 묶음마다 ``advanced_date:<날>`` 이나 ``skip_date:<날>:<까닭>`` 을 붙인다.
    """
    order = lock_order_row(db, order_id)
    marks = order_marks(db, order.id) if order is not None else ()
    groups = order_date_groups(order) if order is not None and limit is not None else []
    if groups:
        return _advance_split(db, order, marks, groups, user, batch=batch, limit=limit, notes=notes)
    reason = skip_reason(order, marks)
    if reason is not None:
        return reason
    return _transition(db, order, user, batch=batch)


def _transition(db: Any, order: Any, user: Any, *, batch: str) -> str:
    """주문을 시공 대기로 넘긴다. 사람이 [제작 완료]를 누를 때와 같은 일을 한다."""
    order_id = order.id
    sd = _ensure_dict(order.structured_data)
    body = {"batch": batch}
    result = transition_order(
        db, command_id="PRODUCTION_COMPLETE", order_id=order_id,
        actor_user_id=user.id, expected_from="PRODUCTION", target_value="CONSTRUCTION",
        scope_hash=_scope_hash("PRODUCTION_COMPLETE", order_id), request_hash=_request_hash(body),
        reason=AUTO_REASON, source_screen=batch,
    )
    _apply_complete_side_effects(db, order, user, user.id, False, False, _is_rework_completion(sd),
                                 result.event_id, audit=_no_audit)
    # 앞 함수가 화면 이름을 [제작 완료] 화면으로 덮어쓰므로, 되돌릴 때 찾을 이름을 그 뒤에 적는다.
    _merge_event_payload(db, result.event_id, {"source_screen": batch, "batch": batch, "auto_advance": True,
                                               "change_method": "AUTO", "reason": AUTO_REASON})
    return ADVANCED


def group_in_progress(sd: Any, marks: Any, group: DateGroup) -> bool:
    """공장이 그 날짜 묶음을 만들고 있는지. 손도 안 댄 묶음은 아니라고 답한다.

    파트 카드를 안 쓴 주문은 공정 칸이 주문에 하나뿐이라, 칸을 켰는데 덜 끝났으면 어느 묶음이든 만드는 중으로 본다.
    """
    marks = list(marks)
    state = group_complete_state(sd, marks, group)
    if state["ready"]:
        return False
    if not state["uses_cards"]:
        return True
    need = set(group.need_keys)
    return bool(cards_used(m for m in marks if str(getattr(m, "drawing_key", "") or "") in need))


def _advance_split(db: Any, order: Any, marks: Any, groups: list[DateGroup], user: Any, *, batch: str, limit: str,
                   notes: Optional[list[str]]) -> str:
    """날이 된 묶음마다 날짜 완료 표시를 쓰고, 남은 묶음이 없으면 주문을 시공 대기로 넘긴다."""
    notes = notes if notes is not None else []
    reason = skip_reason(order, marks, per_group=True)
    if reason is not None:
        return reason
    sd = _ensure_dict(order.structured_data)
    block = blocked(sd)
    blocked_keys = {entry["key"] for entry in blocked_entries(sd, block=block)}
    to_mark: list[DateGroup] = []
    skipped: list[str] = []
    lines: list[tuple[str, str]] = []  # (날, 보고 줄)
    for group in remaining_groups(sd, groups=groups):
        if group.day > limit:
            continue
        if blocked_keys & set(group.need_keys):
            why = "drawing_revising"
        elif wait_for_factory() and group_in_progress(sd, marks, group):
            why = "production_in_progress"
        else:
            to_mark.append(group)
            continue
        skipped.append(why)
        lines.append((group.day, f"skip_date:{group.day}:{why}"))
    if to_mark:
        _write_date_marks(db, order, to_mark, user, batch=batch)
        lines.extend((group.day, f"advanced_date:{group.day}") for group in to_mark)
        sd = _ensure_dict(order.structured_data)
    notes.extend(text for _day, text in sorted(lines))
    left = remaining_groups(sd)
    if not left and groups[-1].day <= limit and not complete_blocked(sd, block=block):
        # 날짜 표시가 다 있어도 [수정 제작]으로 다시 만드는 중일 수 있어 주문 전체를 한 번 더 본다.
        if wait_for_factory() and not complete_ready(sd, marks):
            return "production_in_progress"
        return _transition(db, order, user, batch=batch)
    if to_mark:
        return DATES_MARKED
    return skipped[0] if skipped else DATE_WAITING


def _write_date_marks(db: Any, order: Any, to_mark: list[DateGroup], user: Any, *, batch: str) -> None:
    """묶음마다 날짜 완료 표시를 쓰고 이벤트를 한 줄씩 남긴다."""
    order_id = int(order.id)
    days = [group.day for group in to_mark]

    def _mutate(sess: Any, locked: list[Order]) -> dict[int, list[str]]:
        at_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
        with editing(locked[0]) as sd:
            fresh = {group.day: group for group in date_groups(sd)}
            due = [fresh[day] for day in days if day in fresh]
            for group in due:
                write_date_done(sd, group, user, source=SOURCE_AUTO, batch=batch, at_iso=at_iso)
        for group in due:
            sess.add(OrderEvent(order_id=order_id, event_type=DATE_COMPLETED_EVENT, created_by_user_id=user.id,
                                payload={"date": group.day, "uids": list(group.uids), "keys": list(group.need_keys),
                                         "batch": batch, "source_screen": batch, "auto_advance": True,
                                         "change_method": "AUTO", "domain": "PRODUCTION_DOMAIN"}))
        return {order_id: [f"ORDER_DETAIL:{order_id}", "ORDERS_INDEX"]}

    execute_order_mutation(db, actor_user_id=user.id, policy_id=POLICY_DATE_DONE_AUTO, order_ids=[order_id],
                           scope_hash=_scope_hash(POLICY_DATE_DONE_AUTO, order_id),
                           request_hash=_request_hash({"batch": batch, "days": days}), mutation=_mutate)


def revert_date_marks(sd: dict[str, Any], batch: str) -> list[str]:
    """밤 작업 ``batch`` 가 쓴 날짜 완료 표시를 ``sd`` 에서 지우고, 지운 날을 날짜 순으로 돌려준다.

    사람이 쓴 표시와 다른 날 밤에 쓴 표시는 그대로 둔다. ``sd`` 는 부르는 쪽이 만든 사본이다.
    """
    production = sd.get("production") if isinstance(sd.get("production"), dict) else None
    table = production.get(DATE_DONE_KEY) if production is not None else None
    if not isinstance(table, dict):
        return []
    mine = sorted(day for day, entry in table.items()
                  if isinstance(entry, dict) and entry.get("source") == SOURCE_AUTO and entry.get("batch") == batch)
    if mine:
        production[DATE_DONE_KEY] = {day: entry for day, entry in table.items() if day not in mine}
    return mine


def _no_audit(*_args: Any, **_kwargs: Any) -> None:
    """밤 작업은 감사 기록을 남기지 않는다. 이벤트와 단계 이력만 남긴다."""
