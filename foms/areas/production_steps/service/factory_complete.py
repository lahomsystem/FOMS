"""factory_complete.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import logging
from typing import Any, Optional

from flask import jsonify

from foms.areas.production_base.service.complete_order import AuditFn, _done_table
from foms.areas.production_base.service.factory_constants import factory_label
from foms.areas.production_base.service.factory_home import factory_left_message
from foms.areas.production_base.service.order_write_helpers import _hold_active
from foms.areas.production_base.service.part_access import (
    LEAD_ONLY_STEPS_CODE,
    can_complete_order,
    can_finish_factory,
    can_revert_completed,
    factory_complete_lead_only_message,
    factory_uncomplete_lead_only_message,
)
from foms.areas.production_base.service.part_mark_gates import DRAWING_REVISING, REVISING_MESSAGE, hold_message
from foms.areas.production_base.service.part_mark_rules import subject_particle
from foms.areas.production_base.service.part_marks_query import order_marks
from foms.areas.production_base.service.part_progress import complete_state
from foms.areas.production_steps.queries.factory_complete import _final_complete, _write_mark, factory_done_payload
from foms.services.erp_display import _ensure_dict
from foms.services.orders.drawing_factory import factory_done_entry, present_factories
from foms.services.orders.drawing_fix import blocked, factory_complete_blocked, per_drawing_numbers
from foms.services.orders.revision import lock_order_row
from foms.services.orders.state_axes import read_main_stage
from models import Order

logger = logging.getLogger(__name__)


def _fail(status: int, code: str, message: str, **extra: Any) -> Any:
    return jsonify({"success": False, "data": {"code": code, **extra}, "error": message}), status


def _done_by_other_message(sd: dict[str, Any], factory: Optional[int] = None) -> str:
    """그사이 남이 완료(§4-4) — "그사이 윤검수가 제작 완료했어요. 더 할 일은 없어요." · 공장이면 "그사이 강검수가 2공장 제작 완료했어요. …"."""
    if factory is not None:
        name = str((factory_done_entry(sd, factory) or {}).get("by_name") or "").strip()
        what = f"{factory_label(factory)} 제작 완료"
    else:
        history = ((sd.get("workflow") or {}).get("history") or []) if isinstance(sd.get("workflow"), dict) else []
        last = next((h for h in reversed(history) if isinstance(h, dict) and h.get("stage") == "CONSTRUCTION"), {})
        name, what = str(last.get("updated_by") or "").strip(), "제작 완료"
    who = f"{subject_particle(name)} " if name else ""
    return f"그사이 {who}{what}했어요. 더 할 일은 없어요."


def _revising_fail(sd: dict[str, Any], factory: int, final: bool) -> Optional[Any]:
    """도면 고치는 중 막힘 — 주문 통째(지금 그대로) · 그 공장에 막힌 도면 · 마지막 공장이면 막힌 도면 하나라도(= [제작 완료] 판정,
    2026-11-25 설계서 §4-3 지휘 풀이). 도면별 막힘은 자료에 ``numbers``(막힌 장 번호)를 싣는다. 안 막히면 None."""
    block = blocked(sd)
    if block.whole:
        return _fail(409, DRAWING_REVISING, REVISING_MESSAGE)
    if not factory_complete_blocked(sd, factory, final=final, block=block):
        return None
    numbers = per_drawing_numbers(sd, block=block, factory=None if final else factory)
    return _fail(409, DRAWING_REVISING, REVISING_MESSAGE, factory=factory, numbers=numbers)


def _factory_gate(db: Any, order: Optional[Order], user: Any, factory: int, done: bool) -> Optional[Any]:
    """공장 완료 전 게이트(잠금 아래) — 막히면 응답 튜플."""
    if order is None or order.status == "DELETED" or order.deleted_at is not None:
        return _fail(404, "NOT_FOUND", "주문을 찾을 수 없어요.")
    if not can_finish_factory(user, factory):
        return _fail(403, "FACTORY_FORBIDDEN", f"{factory_label(factory)} 제작 완료는 {factory_label(factory)} 계정이나 관리자만 할 수 있어요.",
                     factory=factory)
    if not done and not can_revert_completed(user):  # 공장 완료 취소 = 반장 · 관리자만(사장님 2026-11-28, [완료 취소]와 같은 함수)
        return _fail(403, LEAD_ONLY_STEPS_CODE, factory_uncomplete_lead_only_message(factory), factory=factory)
    if done and not can_complete_order(user):  # 공장 완료 = 반장 · 관리자 · 검수 파트 계정(2026-11-29 답 54, [제작 완료]와 같은 함수)
        return _fail(403, LEAD_ONLY_STEPS_CODE, factory_complete_lead_only_message(factory), factory=factory)
    sd = _ensure_dict(order.structured_data)
    if factory not in present_factories(sd):
        return _fail(409, "NO_FACTORY_SHEETS", f"이 주문에는 {factory_label(factory)} 도면이 없어요.", factory=factory)
    stage = read_main_stage(order)
    if stage != "PRODUCTION":
        later = order.erp_stage_code in ("시공", "CONSTRUCTION") or stage in ("CONSTRUCTION", "CS", "COMPLETED")
        message = _done_by_other_message(sd) if later and done else "생산 단계 주문이 아니에요. 다시 받아 주세요."
        return _fail(409, "INVALID_STAGE", message, stage=stage)
    return None


def finish_factory(db: Any, order_id: int, user: Any, body: dict[str, Any], idem_key: Optional[str], *, factory: int,
                   done: bool, audit: AuditFn) -> Any:
    """공장 제작 완료 · 완료 취소(§4-14) — 응답 튜플. 잠금 아래에서 판정(두 공장 마지막 검수가 동시에 와도 한쪽만 '마지막').

    Args:
        db: 세션(커밋은 여기서).
        order_id: 주문.
        user: 누른 사람(이미 읽은 행).
        body: 요청 몸(영수증 hash).
        idem_key: 멱등 열쇠(없으면 None).
        factory: 1 · 2.
        done: True = 공장 완료, False = 공장 완료 취소.
        audit: 감사 한 줄 함수(API 층).
    """
    try:
        order = lock_order_row(db, order_id)
        blocked = _factory_gate(db, order, user, factory, done)
        if blocked is not None:
            return blocked
        sd = _ensure_dict(order.structured_data)
        alive = factory_done_entry(sd, factory)
        if not done:
            if str(factory) not in _done_table(sd):
                return jsonify({"success": True, "data": {"factory_done": factory_done_payload(sd), "stage": "PRODUCTION",
                                                          "final": False, "changed": False}, "error": None})
            return _write_mark(db, order, user, factory, False, body, idem_key, audit)
        if alive is not None:
            if alive.get("by_user_id") not in (None, getattr(user, "id", None)):
                return _fail(409, "FACTORY_DONE_ALREADY", _done_by_other_message(sd, factory), factory=factory)
            return jsonify({"success": True, "data": {"factory_done": factory_done_payload(sd), "stage": "PRODUCTION",
                                                      "final": False, "changed": False}, "error": None})
        if _hold_active(sd)[0]:
            return _fail(409, "HOLD_ACTIVE", hold_message(can_revert_completed(user)))  # 글은 누른 사람에 맞춰(답 193)
        others = [f for f in present_factories(sd) if f != factory]
        final = all(factory_done_entry(sd, f) is not None for f in others)
        revising = _revising_fail(sd, factory, final)  # 보류와 같은 자리(2026-11-25) — 마지막 공장(= 주문 제작 완료)도 여기서 막힌다
        if revising is not None:
            return revising
        marks = order_marks(db, order_id)
        state = complete_state(sd, marks, factory=factory)
        if not state["ready"]:
            return _fail(409, "FACTORY_NOT_READY", factory_left_message(factory, state), factory=factory, left=state["left"])
        if final:
            return _final_complete(db, order, user, sd, marks, body, idem_key, audit)
        return _write_mark(db, order, user, factory, True, body, idem_key, audit)
    except Exception:  # noqa: BLE001 - 최종 방어(구체 예외는 위에서 매핑) — 되감고 로그를 남긴 뒤 해요체 한 문장
        db.rollback()
        logger.exception("[PRODUCTION] factory-done failed order=%s factory=%s", order_id, factory)
        return _fail(500, "SAVE_FAILED", "저장하지 못했어요. 잠시 뒤 다시 해 주세요.")
