"""제품을 날짜별로 나눠 시공하는 주문의 그날 제작 완료와 완료 취소를 처리한다."""

from __future__ import annotations

import logging
from typing import Any, Iterable, Optional

from foms.areas.production_base.service import floor_alarm
from foms.areas.production_base.service.complete_order import (
    POLICY_PRODUCTION_COMPLETE,
    AuditFn,
    apply_complete_side_effects,
    transition_complete,
)
from foms.areas.production_base.service.date_groups import (
    SOURCE_BUTTON,
    DateGroup,
    date_done_entry,
    date_done_map,
    date_groups,
    group_complete_state,
    group_for_day,
    order_date_groups,
    remaining_groups,
    write_date_done,
)
from foms.areas.production_base.service.factory_marks import (
    DATE_DONE_KEY,
    clear_date_done,
)
from foms.areas.production_base.service.order_write_helpers import (
    hold_active,
    is_rework_completion,
    merge_event_payload,
    replay_from,
    request_hash,
    scope_hash,
    stage_quest_block,
    steps_incomplete_block,
    transition_error_response,
)
from foms.areas.production_base.service.part_access import (
    LEAD_ONLY_STEPS_CODE,
    can_complete_order,
    can_revert_completed,
)
from foms.areas.production_base.service.part_mark_gates import (
    DRAWING_REVISING,
    REVISING_MESSAGE,
    hold_message,
)
from foms.areas.production_base.service.part_mark_rules import subject_particle
from foms.areas.production_base.service.part_marks_query import order_marks
from foms.core.order_doc import editing
from foms.core.order_doc import read_doc
from foms.services.order_hold.access import enabled as asks_before_moving
from foms.services.order_hold.gate import pass_hold
from foms.services.orders.drawing_fix import blocked, blocked_entries, complete_blocked
from foms.services.orders.gate_helpers import (
    idempotency_receipt_exists as _idempotency_receipt_exists,
)
from foms.services.orders.order_transition_service import TransitionError
from foms.core.order_doc import RevisionError, execute_order_mutation, lock_order_row
from foms.services.orders.state_axes import read_main_stage
from models import Order, OrderEvent

logger = logging.getLogger(__name__)

#: 단계를 옮기지 않는 날짜 완료 · 완료 취소의 영수증 정책 이름.
POLICY_DATE_DONE = "PRODUCTION_DATE_DONE"
DATE_COMPLETED_EVENT = "PRODUCTION_DATE_COMPLETED"
DATE_UNCOMPLETED_EVENT = "PRODUCTION_DATE_UNCOMPLETED"
NOT_SPLIT_MESSAGE = "날짜를 나눠 시공하는 주문이 아니에요. [제작 완료]로 끝내 주세요."


def _fail(status: int, code: str, message: str, **extra: Any) -> Any:
    return {"success": False, "data": {"code": code, **extra}, "error": message}, status


def day_label(day: str) -> str:
    """``YYYY-MM-DD`` 를 ``12/16`` 꼴로 바꾼다. 화면과 거절 글에 쓴다."""
    try:
        _y, month, date = day.split("-")
        return f"{int(month)}/{int(date)}"
    except ValueError:
        return day


def date_done_payload(sd: Any, groups: Optional[list[DateGroup]] = None) -> dict[str, Any]:
    """응답의 ``date_done`` — 묶음 날마다 살아 있는 완료 표시(없으면 None)."""
    return date_done_map(sd, groups=groups)


def _ok(sd: Any, *, stage: str, final: bool, changed: bool) -> Any:
    return {"success": True, "data": {"date_done": date_done_payload(sd), "stage": stage, "final": final,
                                              "changed": changed}, "error": None}


def _done_by_other_message(entry: dict[str, Any], day: str) -> str:
    """다른 사람이 먼저 완료했을 때 누가 어느 날 제품을 완료했는지 알리는 글."""
    name = str(entry.get("by_name") or "").strip()
    who = f"{subject_particle(name)} " if name else ""
    return f"그사이 {who}{day_label(day)} 제품 제작 완료했어요. 더 할 일은 없어요."


def left_message(day: str, state: dict[str, Any]) -> str:
    """덜 끝났을 때 남은 공정을 알리는 글("12/16 제품에 미완료가 있어요 — 재단 1장 · 검수 2장")."""
    left = " · ".join(f"{m['label']} {state['left'].get(m['key'], 0)}장" for m in state["missing_steps"])
    return f"{day_label(day)} 제품에 미완료가 있어요 — {left}"


def _revising_fail(sd: dict[str, Any], group: DateGroup) -> Optional[Any]:
    """도면을 고치는 중이면 거절 응답. 주문 전체나 그날 도면이 막혔을 때, 마지막 날이면 막힌 도면이 하나라도 있을 때 막는다."""
    block = blocked(sd)
    if block.whole:
        return _fail(409, DRAWING_REVISING, REVISING_MESSAGE)
    if group.last:
        if not complete_blocked(sd, block=block):
            return None
        rows = blocked_entries(sd, block=block)
    else:
        need = set(group.need_keys)
        rows = [row for row in blocked_entries(sd, block=block) if row["key"] in need]
        if not rows:
            return None
    return _fail(409, DRAWING_REVISING, REVISING_MESSAGE, date=group.day, numbers=[row["no"] for row in rows])


def _gate(order: Optional[Order], user: Any, day: str, done: bool) -> tuple[Optional[Any], Optional[DateGroup], list[DateGroup]]:
    """잠근 채 날짜 완료를 막을 까닭을 살핀다 — ``(막는 응답 또는 None, 그날 묶음, 모든 묶음)``."""
    if order is None or order.status == "DELETED" or order.deleted_at is not None:
        return _fail(404, "NOT_FOUND", "주문을 찾을 수 없어요."), None, []
    label = day_label(day)
    if not done and not can_revert_completed(user):  # 완료 취소는 반장 · 관리자만
        return _fail(403, LEAD_ONLY_STEPS_CODE, f"[{label} 완료 취소]는 반장이나 관리자만 할 수 있어요.", date=day), None, []
    if done and not can_complete_order(user):  # 완료는 [제작 완료]를 누를 수 있는 사람만
        return _fail(403, LEAD_ONLY_STEPS_CODE, f"[{label} 제작 완료]는 반장이나 관리자, 검수 담당만 할 수 있어요.",
                     date=day), None, []
    sd = read_doc(order.structured_data)
    groups = order_date_groups(order, sd)  # 날짜를 나눈 주문이 아니면 빈 목록이고 NOT_SPLIT 으로 막힌다
    if not groups:
        return _fail(409, "NOT_SPLIT", NOT_SPLIT_MESSAGE), None, []
    group = group_for_day(sd, day, groups=groups)
    if group is None:
        return _fail(409, "NO_DATE_GROUP", f"{label}에 시공하는 제품이 없어요. 화면을 다시 불러와 주세요.", date=day), None, groups
    stage = read_main_stage(order)
    if stage != "PRODUCTION":
        return _fail(409, "INVALID_STAGE", "생산 단계 주문이 아니에요. 화면을 다시 불러와 주세요.", stage=stage), None, groups
    return None, group, groups


def _write_mark(db: Any, order: Order, user: Any, group: DateGroup, done: bool, body: dict[str, Any],
                idem_key: Optional[str], audit: AuditFn) -> Any:
    """마지막이 아닌 날의 완료 · 완료 취소를 쓴다. 단계는 그대로 두고 표시 · 이벤트 · 감사만 남긴다."""
    order_id = int(order.id)
    user_id = getattr(user, "id", None)
    action = DATE_COMPLETED_EVENT if done else DATE_UNCOMPLETED_EVENT

    def _mutate(sess: Any, locked: list[Order]) -> dict[int, list[str]]:
        if done and hold_active(read_doc(locked[0].structured_data))[0]:
            pass_hold(sess, locked[0], "PRODUCTION", user_id)
        with editing(locked[0]) as sd:
            if done:
                entry = write_date_done(sd, group, user, source=SOURCE_BUTTON)
            else:
                entry = None
                clear_date_done(sd, (group.day,))
        payload = {"date": group.day, "uids": list(group.uids), "keys": list(entry["keys"] if entry else group.need_keys),
                   "by_name": getattr(user, "name", None), "source": SOURCE_BUTTON, "domain": "PRODUCTION_DOMAIN",
                   "action": action}
        sess.add(OrderEvent(order_id=order_id, event_type=action, payload=payload, created_by_user_id=user_id))
        return {order_id: [f"ORDER_DETAIL:{order_id}", "ORDERS_INDEX"]}

    try:
        result = execute_order_mutation(db, actor_user_id=user_id, policy_id=POLICY_DATE_DONE, order_ids=[order_id],
                                        scope_hash=scope_hash(f"{POLICY_DATE_DONE}:{group.day}", order_id),
                                        request_hash=request_hash(body), idempotency_key=idem_key, mutation=_mutate)
    except RevisionError as exc:
        db.rollback()
        return transition_error_response(exc)
    if not result.replayed:  # 같은 열쇠로 다시 온 요청은 감사 줄을 더 쓰지 않는다
        label = day_label(group.day)
        audit(order, action, user_id, note=f"{label} 제품 제작 완료" if done else f"{label} 제품 완료 취소",
              extra={"date": group.day})
    db.commit()
    return _ok(read_doc(order.structured_data), stage="PRODUCTION", final=False, changed=not result.replayed)


def _final_complete(db: Any, order: Order, user: Any, group: DateGroup, sd: dict[str, Any], marks: list[Any],
                    body: dict[str, Any], idem_key: Optional[str], audit: AuditFn) -> Any:
    """마지막 날 완료 — 주문 전체의 [제작 완료]와 같은 길로 시공 단계로 옮긴다.

    누른 날은 ``button`` 으로 먼저 쓰고, 남은 날은
    :func:`~foms.areas.production_base.service.complete_order.mark_remaining_dates`
    가 같은 트랜잭션에서 ``final`` 로 쓴다. 완료 이벤트에는 ``final_date`` 를 더한다.
    """
    for block in (stage_quest_block(sd, "PRODUCTION", "생산"), steps_incomplete_block(sd, marks)):
        if block is not None:
            return block
    user_id = getattr(user, "id", None)
    try:
        result = transition_complete(db, int(order.id), user_id, read_main_stage(order), body, idem_key, None)
    except (TransitionError, RevisionError) as exc:
        db.rollback()
        return transition_error_response(exc)
    if not result.replayed:
        is_rework, was_held = is_rework_completion(sd), hold_active(sd)[0]
        with editing(order) as pressed:  # 단계 이동과 같은 트랜잭션 · 같은 버전에 쓴다
            write_date_done(pressed, group, user, source=SOURCE_BUTTON)
        apply_complete_side_effects(db, order, user, user_id, False, was_held, is_rework, result.event_id, audit=audit)
        merge_event_payload(db, result.event_id, {"final_date": group.day})
    db.commit()
    floor_alarm.flush(db)
    return _ok(read_doc(order.structured_data), stage="CONSTRUCTION", final=True, changed=not result.replayed)


def _final_replay(db: Any, order: Order, user: Any, body: dict[str, Any], idem_key: Optional[str]) -> Any:
    """마지막 날 완료를 같은 요청 번호로 다시 보냈을 때 첫 답을 그대로 준다. 몸이 다르면 409.

    첫 요청이 이미 시공 단계로 옮겨 놓아 단계 검사를 하면 막히므로, 검사를 건너뛰고 엔진 영수증으로 답한다.
    """
    expected = replay_from("PRODUCTION_COMPLETE", read_main_stage(order), True)
    try:
        result = transition_complete(db, int(order.id), getattr(user, "id", None), expected, body, idem_key, None)
    except (TransitionError, RevisionError) as exc:
        db.rollback()
        return transition_error_response(exc)
    db.commit()
    return _ok(read_doc(order.structured_data), stage=read_main_stage(order), final=True, changed=not result.replayed)


def _is_marked(sd: dict[str, Any], day: str) -> bool:
    """그날 완료 표시가 저장돼 있는가."""
    production = sd.get("production")
    table = production.get(DATE_DONE_KEY) if isinstance(production, dict) else None
    return isinstance(table, dict) and day in table


def _stopped(sd: dict[str, Any], user: Any, day: str, group: DateGroup, groups: list[DateGroup]) -> Optional[Any]:
    """도면 상태를 세기 전에 완료를 멈출 답. 이미 완료했거나 보류 · 도면 수정 중이면 그 답을, 아니면 None 을 준다."""
    alive = date_done_entry(sd, day, groups=groups)
    if alive is not None:
        if alive.get("by") not in (None, getattr(user, "id", None)):
            return _fail(409, "DATE_DONE_ALREADY", _done_by_other_message(alive, day), date=day)
        return _ok(sd, stage="PRODUCTION", final=False, changed=False)
    if hold_active(sd)[0] and not asks_before_moving():
        return _fail(409, "HOLD_ACTIVE", hold_message(can_revert_completed(user)))  # 누른 사람이 할 수 있는 일에 맞춘 글
    return _revising_fail(sd, group)


def finish_date(db: Any, order_id: int, user: Any, body: dict[str, Any], idem_key: Optional[str], *, day: str, done: bool,
                audit: AuditFn) -> Any:
    """그날 제품의 제작 완료(``done=True``) · 완료 취소를 처리하고 응답 튜플을 돌려준다. 커밋도 여기서 한다.

    주문을 잠근 채 판정하므로 둘이 마지막 날을 동시에 눌러도 단계는 한 번만 옮긴다.
    """
    try:
        order = lock_order_row(db, order_id)
        if done and order is not None and read_main_stage(order) != "PRODUCTION" \
                and _idempotency_receipt_exists(db, getattr(user, "id", None), POLICY_PRODUCTION_COMPLETE, idem_key):
            return _final_replay(db, order, user, body, idem_key)
        block, group, groups = _gate(order, user, day, done)
        if block is not None:
            return block
        sd = read_doc(order.structured_data)
        if not done:
            if not _is_marked(sd, day):
                return _ok(sd, stage="PRODUCTION", final=False, changed=False)
            return _write_mark(db, order, user, group, False, body, idem_key, audit)
        stopped = _stopped(sd, user, day, group, groups)
        if stopped is not None:
            return stopped
        marks = order_marks(db, order_id)
        state = group_complete_state(sd, marks, group)
        if not state["ready"]:
            return _fail(409, "DATE_NOT_READY", left_message(day, state), date=day, left=state["left"])
        final = [g.day for g in remaining_groups(sd, groups=groups)] == [day]
        if final:
            return _final_complete(db, order, user, group, sd, marks, body, idem_key, audit)
        return _write_mark(db, order, user, group, True, body, idem_key, audit)
    except Exception:  # noqa: BLE001 — 뜻밖의 오류도 되감고 로그를 남긴 뒤 정해진 답을 준다
        db.rollback()
        logger.exception("[PRODUCTION] date-done failed order=%s date=%s", order_id, day)
        return _fail(500, "SAVE_FAILED", "저장하지 못했어요. 잠시 뒤 다시 해 주세요.")


def clear_dates_for_keys(sd: dict[str, Any], keys: Optional[Iterable[str]] = None) -> list[str]:
    """완료 취소 · 수정 제작 때 날짜 완료 표시를 지우고, 지운 날들을 돌려준다. ``sd`` 는 부르는 쪽이 만든 사본이다.

    ``keys`` 를 안 주면 모든 날을 지운다. 주면 지금 묶음이나 저장된 표시에 그 도면이 든 날만 지운다.
    """
    if keys is None:
        return clear_date_done(sd)
    picked = {str(k) for k in keys}
    production = sd.get("production") if isinstance(sd.get("production"), dict) else {}
    table = production.get(DATE_DONE_KEY) if isinstance(production.get(DATE_DONE_KEY), dict) else {}
    if not table or not picked:
        return []
    need = {g.day: set(g.need_keys) for g in date_groups(sd)}
    days = [day for day, entry in table.items()
            if picked & need.get(day, set())
            or (isinstance(entry, dict) and picked & {str(k) for k in entry.get("keys") or []})]
    return clear_date_done(sd, days)
