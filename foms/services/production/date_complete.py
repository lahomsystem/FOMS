"""날짜별 제작 완료 API 본문(설계서 2026-12-17-split-date-production §4 · §7 · §9 · §13 ``POST /api/orders/<id>/production/date-done``).

공장마다 제작 완료(:mod:`foms.services.production.factory_complete`)를 본떴다. 판정 · 쓰기 순서(주문 행 잠금 아래 — 두 사람이 마지막
날을 동시에 눌러도 한쪽만 '마지막'):

문(완료 = :func:`~foms.services.production.part_access.can_complete_order` · 완료 취소 = 반장 · 관리자
:func:`~foms.services.production.part_access.can_revert_completed`, 둘 다 403 ``LEAD_REQUIRED``) → 날짜 나눔 주문(409 ``NOT_SPLIT`` —
스위치가 꺼져도 여기) → 그 날 묶음 있음(409 ``NO_DATE_GROUP``) → 생산 단계(409 ``INVALID_STAGE``) → 완료 취소면 그 날 표시만 지움 →
이미 살아 있으면 같은 사람 200(바뀜 없음) · 다른 사람 409 ``DATE_DONE_ALREADY`` → 보류(409 ``HOLD_ACTIVE``) → 도면 고치는 중(409
``DRAWING_REVISING`` — 통째 · 그 날 완료에 드는 도면 · 마지막 날이면 막힌 도면 하나라도) → 그 날 도면 네 파트 완료(409
``DATE_NOT_READY`` + ``left``) → 남은 날이 이 날뿐이면 **마지막** = 지금 제작 완료 길 그대로(전이 ``PRODUCTION_COMPLETE`` · 곁일이 남은
날을 ``final`` 로 · 이벤트 ``PRODUCTION_COMPLETED`` 에 ``final_date``) → 시공 대기, 아니면 표시만(버전 +1 · 이벤트
``PRODUCTION_DATE_COMPLETED``).

완료 취소(시공 대기 → 생산) · 수정 제작이 표시를 지우는 일은 :func:`clear_dates_for_keys` 한 곳(API 층 ``orders.py`` 곁일이 부른다).

응답 ``{success, data: {date_done: {날: 표시|None}, stage, final, changed}, error}``. 거절은 ``data.code``.
"""

from __future__ import annotations

import copy
import logging
from typing import Any, Iterable, Optional

from flask import jsonify
from sqlalchemy.orm.attributes import flag_modified

from foms.services.erp_display import _ensure_dict
from foms.services.order_hold.access import enabled as asks_before_moving
from foms.services.order_hold.gate import pass_hold
from foms.services.orders.drawing_fix import blocked, blocked_entries, complete_blocked
from foms.services.orders.order_transition_service import TransitionError
from foms.services.orders.revision import RevisionError, execute_order_mutation, lock_order_row
from foms.services.orders.state_axes import read_main_stage
from foms.services.production import floor_alarm
from foms.services.production.complete_order import (
    POLICY_PRODUCTION_COMPLETE,
    AuditFn,
    _apply_complete_side_effects,
    _transition_complete,
)
from foms.services.production.date_groups import (
    DATE_DONE_KEY,
    SOURCE_BUTTON,
    DateGroup,
    clear_date_done,
    date_done_entry,
    date_done_map,
    date_groups,
    group_complete_state,
    group_for_day,
    order_date_groups,
    remaining_groups,
    write_date_done,
)
from foms.services.production.order_write_helpers import (
    _hold_active,
    _idempotency_receipt_exists,
    _is_rework_completion,
    _merge_event_payload,
    _replay_from,
    _request_hash,
    _scope_hash,
    _stage_quest_block,
    _steps_incomplete_block,
    _transition_error_response,
)
from foms.services.production.part_access import LEAD_ONLY_STEPS_CODE, can_complete_order, can_revert_completed
from foms.services.production.part_mark_gates import DRAWING_REVISING, REVISING_MESSAGE, hold_message
from foms.services.production.part_mark_rules import subject_particle
from foms.services.production.part_marks_query import order_marks
from models import Order, OrderEvent

logger = logging.getLogger(__name__)

#: 마지막이 아닌 날짜 완료 · 완료 취소의 영수증 정책 칸 — 단계를 안 옮기는 주문 쓰기(§9).
POLICY_DATE_DONE = "PRODUCTION_DATE_DONE"
DATE_COMPLETED_EVENT = "PRODUCTION_DATE_COMPLETED"
DATE_UNCOMPLETED_EVENT = "PRODUCTION_DATE_UNCOMPLETED"

NOT_SPLIT_MESSAGE = "날짜를 나눠 시공하는 주문이 아니에요. [제작 완료]로 끝내 주세요."


def _fail(status: int, code: str, message: str, **extra: Any) -> Any:
    return jsonify({"success": False, "data": {"code": code, **extra}, "error": message}), status


def day_label(day: str) -> str:
    """``2026-12-16`` → ``12/16``(화면 · 거절 글에 쓰는 날)."""
    try:
        _y, month, date = day.split("-")
        return f"{int(month)}/{int(date)}"
    except ValueError:
        return day


def date_done_payload(sd: Any, groups: Optional[list[DateGroup]] = None) -> dict[str, Any]:
    """응답 ``date_done`` — 지금 묶음 날마다 살아 있는 표시(없으면 None)."""
    return date_done_map(sd, groups=groups)


def _ok(sd: Any, *, stage: str, final: bool, changed: bool) -> Any:
    return jsonify({"success": True, "data": {"date_done": date_done_payload(sd), "stage": stage, "final": final,
                                              "changed": changed}, "error": None})


def _done_by_other_message(entry: dict[str, Any], day: str) -> str:
    """"그사이 윤검수가 12/16 제품 제작 완료했어요. 더 할 일은 없어요."(공장 완료와 같은 꼴)."""
    name = str(entry.get("by_name") or "").strip()
    who = f"{subject_particle(name)} " if name else ""
    return f"그사이 {who}{day_label(day)} 제품 제작 완료했어요. 더 할 일은 없어요."


def _left_message(day: str, state: dict[str, Any]) -> str:
    """"12/16 제품에 미완료가 있어요 — 재단 1장 · 검수 2장"(공장 완료 거절 글과 같은 꼴)."""
    left = " · ".join(f"{m['label']} {state['left'].get(m['key'], 0)}장" for m in state["missing_steps"])
    return f"{day_label(day)} 제품에 미완료가 있어요 — {left}"


def _revising_fail(sd: dict[str, Any], group: DateGroup) -> Optional[Any]:
    """도면 고치는 중 막힘 — 주문 통째 · 그 날 완료에 드는 도면이 막힘 · 마지막 날이면 막힌 도면 하나라도([제작 완료]와 같은 판정)."""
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
    """날짜 완료 전 게이트(잠금 아래) — ``(막는 응답 또는 None, 그 날 묶음, 모든 묶음)``."""
    if order is None or order.status == "DELETED" or order.deleted_at is not None:
        return _fail(404, "NOT_FOUND", "주문을 찾을 수 없어요."), None, []
    label = day_label(day)
    if not done and not can_revert_completed(user):  # 날짜 완료 취소 = 반장 · 관리자만(사장님 2026-12-16 §13-1, 공장 완료 취소와 같은 문)
        return _fail(403, LEAD_ONLY_STEPS_CODE, f"[{label} 완료 취소]는 반장이나 관리자만 할 수 있어요.", date=day), None, []
    if done and not can_complete_order(user):  # 날짜 완료 = 반장 · 관리자 · 검수 파트 계정([제작 완료]와 같은 함수)
        return _fail(403, LEAD_ONLY_STEPS_CODE, f"[{label} 제작 완료]는 반장이나 관리자, 검수 담당만 할 수 있어요.",
                     date=day), None, []
    sd = _ensure_dict(order.structured_data)
    groups = order_date_groups(order, sd)  # 스위치 꺼짐 · 지방 상차일 주문(한 덩어리)이면 빈 목록 → NOT_SPLIT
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
    """마지막이 아닌 날짜 완료 · 날짜 완료 취소 — 표시만(단계 그대로, 버전 +1, 이벤트 · 감사). 다시 보냄(replay)은 바뀜 없음 · 감사 0."""
    order_id = int(order.id)
    user_id = getattr(user, "id", None)
    action = DATE_COMPLETED_EVENT if done else DATE_UNCOMPLETED_EVENT

    def _mutate(sess: Any, locked: list[Order]) -> dict[int, list[str]]:
        target = locked[0]
        if done and _hold_active(_ensure_dict(target.structured_data))[0]:
            pass_hold(sess, target, "PRODUCTION", user_id)
        sd = copy.deepcopy(_ensure_dict(target.structured_data))
        if done:
            entry = write_date_done(sd, group, user, source=SOURCE_BUTTON)
        else:
            entry = None
            clear_date_done(sd, (group.day,))
        target.structured_data = sd
        flag_modified(target, "structured_data")
        payload = {"date": group.day, "uids": list(group.uids), "keys": list(entry["keys"] if entry else group.need_keys),
                   "by_name": getattr(user, "name", None), "source": SOURCE_BUTTON, "domain": "PRODUCTION_DOMAIN",
                   "action": action}
        sess.add(OrderEvent(order_id=order_id, event_type=action, payload=payload, created_by_user_id=user_id))
        return {order_id: [f"ORDER_DETAIL:{order_id}", "ORDERS_INDEX"]}

    try:
        result = execute_order_mutation(db, actor_user_id=user_id, policy_id=POLICY_DATE_DONE, order_ids=[order_id],
                                        scope_hash=_scope_hash(f"{POLICY_DATE_DONE}:{group.day}", order_id),
                                        request_hash=_request_hash(body), idempotency_key=idem_key, mutation=_mutate)
    except RevisionError as exc:
        db.rollback()
        return _transition_error_response(exc)
    if not result.replayed:  # 같은 멱등 열쇠로 다시 온 요청(쓰기 0)은 감사 줄을 더 쓰지 않는다
        label = day_label(group.day)
        audit(order, action, user_id, note=f"{label} 제품 제작 완료" if done else f"{label} 제품 완료 취소",
              extra={"date": group.day})
    db.commit()
    return _ok(_ensure_dict(order.structured_data), stage="PRODUCTION", final=False, changed=not result.replayed)


def _final_complete(db: Any, order: Order, user: Any, group: DateGroup, sd: dict[str, Any], marks: list[Any],
                    body: dict[str, Any], idem_key: Optional[str], audit: AuditFn) -> Any:
    """마지막 날 완료 = 지금 제작 완료 길(승인 · 남은 단계 게이트 → 전이 → 곁일) → 시공 대기.

    누른 날은 ``button`` 으로 먼저 쓰고, 곁일(:func:`~foms.services.production.complete_order.mark_remaining_dates`)이 그 밖에 남은 날을
    ``final`` 로 같은 tx 에 쓴다. 전이 이벤트 ``PRODUCTION_COMPLETED`` 에는 ``final_date`` 를 더한다(§9).
    """
    for block in (_stage_quest_block(sd, "PRODUCTION", "생산"), _steps_incomplete_block(sd, marks)):
        if block is not None:
            return block
    user_id = getattr(user, "id", None)
    try:
        result = _transition_complete(db, int(order.id), user_id, read_main_stage(order), body, idem_key, None)
    except (TransitionError, RevisionError) as exc:
        db.rollback()
        return _transition_error_response(exc)
    if not result.replayed:
        is_rework, was_held = _is_rework_completion(sd), _hold_active(sd)[0]
        pressed = copy.deepcopy(_ensure_dict(order.structured_data))
        write_date_done(pressed, group, user, source=SOURCE_BUTTON)  # 전이와 같은 tx · 같은 버전(곁일이 같은 칸을 이어 쓴다)
        order.structured_data = pressed
        flag_modified(order, "structured_data")
        _apply_complete_side_effects(db, order, user, user_id, False, was_held, is_rework, result.event_id, audit=audit)
        _merge_event_payload(db, result.event_id, {"final_date": group.day})
    db.commit()
    floor_alarm.flush(db)
    return _ok(_ensure_dict(order.structured_data), stage="CONSTRUCTION", final=True, changed=not result.replayed)


def _final_replay(db: Any, order: Order, user: Any, body: dict[str, Any], idem_key: Optional[str]) -> Any:
    """마지막 날 완료를 같은 멱등 열쇠로 다시 보냄 — 첫 요청이 이미 시공 대기로 옮겼으니 게이트(단계 검사 409)를 건너뛰고 엔진
    replay 로 같은 답(바뀜 없음). [제작 완료]의 :func:`~foms.services.production.complete_order.complete_production` 과 같은 처리
    (사장님 2026-11-29 답 78 — :func:`~foms.services.production.order_write_helpers._replay_from`). 몸이 다르면 엔진이 409.
    """
    expected = _replay_from("PRODUCTION_COMPLETE", read_main_stage(order), True)
    try:
        result = _transition_complete(db, int(order.id), getattr(user, "id", None), expected, body, idem_key, None)
    except (TransitionError, RevisionError) as exc:
        db.rollback()
        return _transition_error_response(exc)
    db.commit()
    return _ok(_ensure_dict(order.structured_data), stage=read_main_stage(order), final=True, changed=not result.replayed)


def finish_date(db: Any, order_id: int, user: Any, body: dict[str, Any], idem_key: Optional[str], *, day: str, done: bool,
                audit: AuditFn) -> Any:
    """그 날 제품 제작 완료 · 완료 취소(§9) — 응답 튜플. 잠금 아래에서 판정(마지막 날을 둘이 동시에 눌러도 전이는 한 번).

    Args:
        db: 세션(커밋은 여기서).
        order_id: 주문.
        user: 누른 사람(이미 읽은 행).
        body: 요청 몸(영수증 hash).
        idem_key: 멱등 열쇠(없으면 None).
        day: 묶음 날(``YYYY-MM-DD``).
        done: True = 그 날 완료, False = 그 날 완료 취소.
        audit: 감사 한 줄 함수(API 층).
    """
    try:
        order = lock_order_row(db, order_id)
        if done and order is not None and read_main_stage(order) != "PRODUCTION" \
                and _idempotency_receipt_exists(db, getattr(user, "id", None), POLICY_PRODUCTION_COMPLETE, idem_key):
            return _final_replay(db, order, user, body, idem_key)
        block, group, groups = _gate(order, user, day, done)
        if block is not None:
            return block
        sd = _ensure_dict(order.structured_data)
        if not done:
            table = (sd.get("production") or {}).get(DATE_DONE_KEY) if isinstance(sd.get("production"), dict) else None
            if not isinstance(table, dict) or day not in table:
                return _ok(sd, stage="PRODUCTION", final=False, changed=False)
            return _write_mark(db, order, user, group, False, body, idem_key, audit)
        alive = date_done_entry(sd, day, groups=groups)
        if alive is not None:
            if alive.get("by") not in (None, getattr(user, "id", None)):
                return _fail(409, "DATE_DONE_ALREADY", _done_by_other_message(alive, day), date=day)
            return _ok(sd, stage="PRODUCTION", final=False, changed=False)
        if _hold_active(sd)[0] and not asks_before_moving():
            return _fail(409, "HOLD_ACTIVE", hold_message(can_revert_completed(user)))  # 글은 누른 사람에 맞춰(공장 완료와 같다)
        revising = _revising_fail(sd, group)
        if revising is not None:
            return revising
        marks = order_marks(db, order_id)
        state = group_complete_state(sd, marks, group)
        if not state["ready"]:
            return _fail(409, "DATE_NOT_READY", _left_message(day, state), date=day, left=state["left"])
        final = [g.day for g in remaining_groups(sd, groups=groups)] == [day]
        if final:
            return _final_complete(db, order, user, group, sd, marks, body, idem_key, audit)
        return _write_mark(db, order, user, group, True, body, idem_key, audit)
    except Exception:  # noqa: BLE001 - 최종 방어(구체 예외는 위에서 매핑) — 되감고 로그를 남긴 뒤 해요체 한 문장
        db.rollback()
        logger.exception("[PRODUCTION] date-done failed order=%s date=%s", order_id, day)
        return _fail(500, "SAVE_FAILED", "저장하지 못했어요. 잠시 뒤 다시 해 주세요.")


def clear_dates_for_keys(sd: dict[str, Any], keys: Optional[Iterable[str]] = None) -> list[str]:
    """완료 취소 · 수정 제작이 날짜 완료 표시를 지운다(§7) — ``sd`` 는 부르는 쪽 deepcopy.

    ``keys`` 를 안 주면(도면을 안 고름 · 공정을 고름) 모든 날을 지운다. 주면 그 도면이 완료 조건에 드는 날만 지운다 — 지금 묶음의
    ``need_keys`` 나 저장된 표시의 ``keys`` 에 하나라도 들면(§13-2: 안 이어진 도면은 마지막 날 묶음에만 든다).

    Returns:
        지운 날들(날 순).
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
