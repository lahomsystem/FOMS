"""고른 도면 여러 장을 한꺼번에 '기본'으로 표시한다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.production_base.service.factory_scope import factory_gate
from foms.areas.production_base.service.part_access import can_revert_completed
from foms.areas.production_base.service.part_constants import (
    BASIC_ALLOWED_PART,
    BASIC_WORDS,
)
from foms.areas.production_base.service.part_mark_decide import decide_mark
from foms.areas.production_base.service.part_mark_gates import (
    hand_step_gate,
    order_gate,
)
from foms.areas.production_base.service.part_mark_notes import actor_name
from foms.areas.production_base.service.part_mark_rules import (
    ACTION_BASIC,
    DECISION_APPLY,
    DECISION_CONFLICT,
    MarkSnapshot,
)
from foms.areas.production_base.service.part_mark_orders import StepSync, apply_order_changes, step_note
from foms.areas.production_base.service.part_mark_write import (
    MarkRefusal,
    MarkWrite,
    after_views,
    check_order,
    current_entry,
    flush_writes,
    mark_body,
    plan_write,
    restart_writes,
    write_audit,
)
from foms.areas.production_base.service.part_marks_query import orders_with_current_run
from foms.services.datetime_kst import now_utc_naive
from models import Order, ProductionPartMark


def lock_orders(db: Any, order_ids: list[int]) -> dict[int, Order]:
    """주문들을 id 순으로 한 번에 잠근다(교착 없는 순서 — ``execute_order_mutation`` 과 같은 규칙)."""
    rows = (db.query(Order).filter(Order.id.in_(sorted(set(order_ids)))).order_by(Order.id.asc())
            .populate_existing().with_for_update().all())
    return {int(o.id): o for o in rows}


def _bulk_one(user: Any, admin: bool, order: Optional[Order], key: str, row: Any,
              cut_rows: list[Any], part: str = BASIC_ALLOWED_PART) -> tuple[Optional[MarkWrite], list[MarkWrite]]:
    """도면 한 장을 '기본'으로 표시할 내용. 한 장씩 누를 때와 똑같이 공장 · 보류 · 도면 고치는 중 · 손으로 켠 칸을 본다.

    둘째 값은 같은 시트의 옛 도면에 열려 있던 몫을 닫는 줄이다. 이미 내가 기본으로 표시한 도면이면 쓸 것이 없어 첫 값이 None 이다.

    Raises:
        MarkRefusal: 이 도면만 건너뛸 까닭. ``reason`` 이 코드다.
    """
    order = check_order(order)
    entry = current_entry(order, key, order_card=False)  # 주문 카드(@order)는 일괄 대상이 아니다 — 409 DRAWING_NOT_CURRENT 로 건너뜀
    decision = decide_mark(MarkSnapshot.from_row(row), action=ACTION_BASIC, seen="none", actor_id=user.id, admin=admin,
                           actor_name=actor_name(user))
    if decision.kind not in (DECISION_APPLY, DECISION_CONFLICT):
        return None, []
    gate = (factory_gate(user, order.structured_data, entry, action=ACTION_BASIC)
            or order_gate(order.structured_data, ACTION_BASIC, entry, lead=can_revert_completed(user))
            or hand_step_gate(order.structured_data, cut_rows, part))
    if gate is not None:
        raise MarkRefusal.from_gate(gate)
    if decision.kind == DECISION_CONFLICT:
        raise MarkRefusal(409, "MARK_CONFLICT", decision.message)
    now = now_utc_naive()
    write = plan_write(order, entry, row, part=part, target=decision.target, user=user,
                       action=ACTION_BASIC, override=False, decision=decision, now=now)
    return write, restart_writes(order, entry, cut_rows, user, part, ACTION_BASIC, decision.target, now)


def bulk_basic(db: Any, user: Any, admin: bool, pairs: list[tuple[int, str]], part: str = BASIC_ALLOWED_PART) -> dict[str, Any]:
    """보낸 목록만 그 파트의 기본으로(일부 성공). 주문 잠금 · 표시 줄 읽기 · 회차 찾기 · 감사는 요청마다 한 번씩(장 수와 무관)."""
    orders = lock_orders(db, [oid for oid, _ in pairs])
    rows = (db.query(ProductionPartMark)
            .filter(ProductionPartMark.order_id.in_(sorted(orders)), ProductionPartMark.part == part)
            .all()) if orders else []
    marks = {(int(m.order_id), str(m.drawing_key)): m for m in rows}
    by_order = after_views(rows, [])
    applied: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    writes: list[MarkWrite] = []
    closes: list[MarkWrite] = []  # 옛 도면 기록 닫기(답 195 ② — 감사 장 수에는 안 든다)
    changed: dict[int, list[str]] = {}
    for order_id, key in pairs:
        row = marks.get((order_id, key))
        try:
            write, shut = _bulk_one(user, admin, orders.get(order_id), key, row, by_order.get(order_id, []), part)
        except MarkRefusal as refusal:
            skipped.append({"order_id": order_id, "drawing_key": key, "reason": refusal.code, "error": refusal.message,
                            "mark": mark_body(row, order_id, key, part)})
            continue
        if write is not None:
            writes.append(write)
            closes.extend(shut)
            changed.setdefault(order_id, []).append(key)
        view = write.view if write is not None else row
        applied.append({**mark_body(view, order_id, key, part), "changed": write is not None})
    if not writes:
        return {"applied": applied, "skipped": skipped, "order_steps": [], "run_started": []}
    flush_writes(db, [*writes, *closes])
    starting = set(changed) - orders_with_current_run(db, list(changed))
    sync = StepSync(after_views(rows, [*writes, *closes]), user, parts=(part,), starting=starting)
    steps, started = apply_order_changes(db, [orders[oid] for oid in changed], sync)
    only = orders[next(iter(changed))] if len(changed) == 1 else None
    start_tail = f" · 제작 시작 {len(started)}건" if started else ""
    write_audit(db, user, f"{BASIC_WORDS[part]['audit']} {len(writes)}장" + step_note(steps) + start_tail,
                {"part": part, "to": "BASIC", "bulk": True, "order_steps": steps, "run_started": started,
                 "orders": [{"order_id": oid, "keys": keys} for oid, keys in changed.items()]},
                order=only, order_count=len(changed))
    return {"applied": applied, "skipped": skipped, "order_steps": steps, "run_started": started}
