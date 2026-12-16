"""공장이 ERP 를 안 쓸 때 — 시공일이 다가온 생산 주문을 시공으로 넘긴다(설계서 2026-12-09-construction-team-flow-without-production).

밤 단계 ``tools/cron/auto_advance_production.py`` 가 부른다. 쓰는 길은 사람이 [제작 완료]를 누를 때와 같다
(전이 엔진 ``PRODUCTION_COMPLETE`` → :func:`foms.services.production.complete_order._apply_complete_side_effects`).
다른 점은 생산 단계 할 일 검사(``QUEST_INCOMPLETE``)를 보지 않고, 공정 칸 · 파트 카드에 진행 기록이 하나도 없는 주문은
[제작 완료] 검사를 거치지 않고 넘긴다는 것이다. 공장이 기록을 하나라도 남겼는데 아직 다 끝나지 않은 주문(:func:`complete_ready`
가 False)은 공장이 하는 중이니 넘기지 않는다(``production_in_progress``, 2026-12-16). 보류 중 · 도면 고치는 중 · AS · 초안 주문도
넘기지 않고 건너뛴 까닭만 돌려준다.

이벤트 ``source_screen`` · ``batch`` 에 배치 이름(``advance-YYYY-MM-DD``)과 ``auto_advance=true`` 를 싣는다 — 되돌릴 때 이 이름으로 찾는다.
"""

from __future__ import annotations

import datetime
from typing import Any

from foms.services.erp_display import _ensure_dict
from foms.services.orders.drawing_fix import blocked, complete_blocked
from foms.services.orders.order_transition_service import transition_order
from foms.services.orders.revision import lock_order_row
from foms.services.orders.stage_override import AS_OVERLAY_STATUSES
from foms.services.orders.state_axes import read_main_stage
from foms.services.production.complete_order import _apply_complete_side_effects
from foms.services.production.order_write_helpers import (
    _hold_active,
    _is_rework_completion,
    _merge_event_payload,
    _request_hash,
    _scope_hash,
)
from foms.services.production.part_marks_query import order_marks
from foms.services.production.part_progress import complete_ready
from models import Order

PRODUCTION_STAGE_CODES = ("PRODUCTION", "생산")
DATE_PATTERN = r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
ADVANCED = "advanced"
AUTO_REASON = "시공일이 다가와 자동으로 시공 대기로 넘김(공장 ERP 미사용)"


def batch_name(today: datetime.date) -> str:
    """그날 배치 이름 — 이벤트 ``source_screen`` 에 실린다."""
    return f"advance-{today.isoformat()}"


def candidate_ids(db: Any, *, today: datetime.date, days_ahead: int) -> list[int]:
    """생산 단계 ERP 주문 중 시공일이 ``today + days_ahead`` 이하인 주문 id(지난 날짜 포함, id 순)."""
    limit = (today + datetime.timedelta(days=days_ahead)).isoformat()
    rows = (
        db.query(Order.id)
        .filter(
            Order.deleted_at.is_(None),
            Order.status != "DELETED",
            Order.is_erp_order.is_(True),
            Order.erp_stage_code.in_(PRODUCTION_STAGE_CODES),
            Order.erp_construction_date.op("~")(DATE_PATTERN),
            Order.erp_construction_date <= limit,
        )
        .order_by(Order.id)
        .all()
    )
    return [int(r[0]) for r in rows]


def skip_reason(order: Any, marks: Any = ()) -> str | None:
    """넘기면 안 되는 주문이면 까닭, 넘겨도 되면 None. 잠근 행으로 다시 본다.

    ``marks`` 는 그 주문의 파트 카드 표시 줄(:func:`order_marks`). 공정 칸 · 카드를 하나도 안 쓴 주문은
    :func:`complete_ready` 가 True 라 그대로 넘어가고, 하나라도 썼는데 덜 끝났으면 ``production_in_progress`` 다.
    """
    if order is None or order.status == "DELETED" or order.deleted_at is not None:
        return "gone"
    sd = _ensure_dict(order.structured_data)
    meta = sd.get("meta") if isinstance(sd.get("meta"), dict) else {}
    if order.status == "DRAFT" or meta.get("draft") is True:
        return "draft"
    if read_main_stage(order) != "PRODUCTION":
        return "stage_changed"
    if order.status in AS_OVERLAY_STATUSES or getattr(order, "as_axis_status", None):
        return "as"
    if order.status == "ON_HOLD" or _hold_active(sd)[0]:
        return "on_hold"
    block = blocked(sd)  # [제작 완료]의 도면 고치는 중 판정과 같은 함수(jsonify 없이 — 밤 단계는 Flask 앱을 안 띄운다)
    if block.whole or complete_blocked(sd, block=block):
        return "drawing_revising"
    if not complete_ready(sd, marks):
        return "production_in_progress"
    return None


def advance_one(db: Any, order_id: int, user: Any, *, batch: str) -> str:
    """한 주문을 생산 → 시공으로 넘긴다. 넘기면 ``"advanced"``, 아니면 건너뛴 까닭. 커밋은 호출자가 한다."""
    order = lock_order_row(db, order_id)
    marks = order_marks(db, order.id) if order is not None else ()
    reason = skip_reason(order, marks)
    if reason is not None:
        return reason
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
    # 보강 함수가 화면 이름을 [제작 완료] 화면으로 덮어쓰므로 그 뒤에 자동 넘김 표식을 다시 싣는다(되돌릴 때 배치 이름으로 찾는다).
    _merge_event_payload(db, result.event_id, {"source_screen": batch, "batch": batch, "auto_advance": True,
                                               "change_method": "AUTO", "reason": AUTO_REASON})
    return ADVANCED


def _no_audit(*_args: Any, **_kwargs: Any) -> None:
    """감사 한 줄은 API 층 몫이다 — 밤 단계는 이벤트 · 단계 이력만 남긴다."""
