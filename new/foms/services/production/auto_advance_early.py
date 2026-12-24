"""밤 자동 넘김 — 시공일이 됐는데 아직 도면 · 컨펌 단계인 주문을 시공으로 옮긴다(2026-12-22 사장님).

공장이 ERP 를 안 쓰는 동안 시공팀 폰에는 시공 단계 주문만 보인다. 도면이 늦거나 컨펌을 ERP 에서 안 눌러 시공일에
도면 · 컨펌 단계에 남은 주문은 기사님 폰에 안 떠서 완료 처리를 못 한다(12-21 6176, 12-22 5519 · 6300 · 6468).
사장님이 고른 답: "다음부터는 새벽 2시에 시공일이 된 주문이면 도면 · 컨펌 단계여도 시공으로 옮기게 고칩니다."

쓰는 길은 관리자 [단계 강제 변경](``foms/api/orders/stage_override.py`` ``_mutate``)과 같다 — 물류 표시 닫기 →
:func:`apply_stage_override` → :func:`release_on_stage_exit` 를 :func:`execute_order_mutation`(정책 ``STAGE_OVERRIDE``) 안에서.
이벤트 payload 에 ``batch``(``advance-YYYY-MM-DD``) · ``source_screen`` · ``auto_advance=true`` 를 실어 되돌릴 때 찾는다.
초안 · AS · 보류 · 지워진 주문은 건너뛰고 까닭만 돌려준다. 생산 단계 주문은 :mod:`.auto_advance` 몫이라 여기서 안 본다.
"""

from __future__ import annotations

import datetime
import hashlib
import json
from typing import Any

from foms.services.erp_display import _ensure_dict
from foms.services.orders.drawing_fix_marks import release_on_stage_exit
from foms.services.orders.logistics_overlay import close_logistics_before_main
from foms.services.orders.revision import execute_order_mutation, lock_order_row
from foms.services.orders.stage_override import AS_OVERLAY_STATUSES, apply_stage_override
from foms.services.orders.state_axes import read_hold, read_main_stage
from foms.services.production.order_write_helpers import _hold_active
from models import Order

#: 시공일이 되면 시공으로 옮길 앞 단계(``erp_stage_code`` 값 — 한글 옛 값 포함).
EARLY_STAGE_CODES = ("DRAWING", "CONFIRM", "도면", "컨펌")
EARLY_MAIN_STAGES = ("DRAWING", "CONFIRM")
TARGET_STAGE = "CONSTRUCTION"
POLICY_ID = "STAGE_OVERRIDE"
MOVED = "moved"
DATE_PATTERN = r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
EARLY_REASON = "시공일이 됐는데 도면 · 컨펌 단계라 기사님 폰에 안 보여 자동으로 시공으로 옮김(공장 ERP 미사용)"


def early_candidate_ids(db: Any, *, today: datetime.date, days_ahead: int) -> list[int]:
    """도면 · 컨펌 단계 ERP 주문 중 시공일이 ``today + days_ahead`` 이하인 주문 id(지난 날짜 포함, id 순)."""
    limit = (today + datetime.timedelta(days=days_ahead)).isoformat()
    rows = (
        db.query(Order.id)
        .filter(
            Order.deleted_at.is_(None),
            Order.status != "DELETED",
            Order.is_erp_order.is_(True),
            Order.erp_stage_code.in_(EARLY_STAGE_CODES),
            Order.erp_construction_date.op("~")(DATE_PATTERN),
            Order.erp_construction_date <= limit,
        )
        .order_by(Order.id)
        .all()
    )
    return [int(r[0]) for r in rows]


def early_skip_reason(order: Any) -> str | None:
    """옮기면 안 되는 주문이면 까닭, 옮겨도 되면 None. 잠근 행으로 다시 본다."""
    if order is None or order.status == "DELETED" or order.deleted_at is not None:
        return "gone"
    sd = _ensure_dict(order.structured_data)
    meta = sd.get("meta") if isinstance(sd.get("meta"), dict) else {}
    if order.status == "DRAFT" or meta.get("draft") is True:
        return "draft"
    if read_main_stage(order) not in EARLY_MAIN_STAGES:
        return "stage_changed"
    if order.status in AS_OVERLAY_STATUSES or getattr(order, "as_axis_status", None):
        return "as"
    if order.status == "ON_HOLD" or read_hold(order) == "HELD" or _hold_active(sd)[0]:
        return "on_hold"
    return None


def move_early_one(db: Any, order_id: int, user: Any, *, batch: str) -> str:
    """한 주문을 도면 · 컨펌 → 시공으로 옮긴다. 옮기면 ``"moved"``, 아니면 건너뛴 까닭. 커밋은 호출자가 한다."""
    reason = early_skip_reason(lock_order_row(db, order_id))
    if reason is not None:
        return reason
    by_name = str(getattr(user, "name", "") or "")

    def _mutate(sess: Any, orders: list[Any]) -> dict[int, list[str]]:
        o = orders[0]
        close_logistics_before_main(sess, o, TARGET_STAGE, actor_id=user.id)
        payload = apply_stage_override(order=o, to_stage=TARGET_STAGE, reason=EARLY_REASON, user_id=user.id, db=sess,
                                       user_name=by_name)
        # 같은 dict 가 아직 쓰기 전 이벤트의 payload 다 — 되돌릴 때 찾을 표시를 싣는다.
        payload.update({"batch": batch, "source_screen": batch, "auto_advance": True})
        release_on_stage_exit(sess, o.id, o.structured_data, from_stage=payload.get("from"), to_stage=payload.get("to"),
                              user_id=user.id, by_name=by_name or None)
        return {o.id: [f"ORDER_DETAIL:{o.id}", "ORDERS_INDEX"]}

    body = {"to_stage": TARGET_STAGE, "batch": batch}
    execute_order_mutation(
        db,
        actor_user_id=user.id,
        policy_id=POLICY_ID,
        order_ids=[order_id],
        expected_versions=None,
        scope_hash=hashlib.sha256(f"{POLICY_ID}:{order_id}".encode("utf-8")).hexdigest(),
        request_hash=hashlib.sha256(json.dumps(body, sort_keys=True).encode("utf-8")).hexdigest(),
        mutation=_mutate,
    )
    return MOVED
