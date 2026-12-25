"""시공일이 됐는데 도면이나 컨펌 단계에 남은 주문을 밤에 시공으로 옮긴다."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from foms.areas.production_steps.service.auto_advance import common_skip_reason
from foms.services.orders.drawing_fix_marks import release_on_stage_exit
from foms.services.orders.logistics_overlay import close_logistics_before_main
from foms.services.orders.revision import execute_order_mutation, lock_order_row
from foms.services.orders.stage_override import apply_stage_override
from foms.services.orders.state_axes import read_hold

EARLY_MAIN_STAGES = ("DRAWING", "CONFIRM")
TARGET_STAGE = "CONSTRUCTION"
POLICY_ID = "STAGE_OVERRIDE"
MOVED = "moved"
EARLY_REASON = "시공일이 됐는데 도면 · 컨펌 단계라 기사님 폰에 안 보여 자동으로 시공으로 옮김(공장 ERP 미사용)"


def early_skip_reason(order: Any) -> str | None:
    """시공으로 옮기면 안 되는 주문이면 까닭, 옮겨도 되면 None. 주문을 잠근 뒤에 부른다."""
    reason = common_skip_reason(order, EARLY_MAIN_STAGES)
    if reason is not None:
        return reason
    return "on_hold" if read_hold(order) == "HELD" else None


def move_early_one(db: Any, order_id: int, user: Any, *, batch: str) -> str:
    """주문 하나를 시공으로 옮긴다. 옮기면 ``"moved"``, 아니면 건너뛴 까닭을 돌려준다. 저장(commit)은 부른 쪽이 한다."""
    reason = early_skip_reason(lock_order_row(db, order_id))
    if reason is not None:
        return reason
    by_name = str(getattr(user, "name", "") or "")

    def _mutate(sess: Any, orders: list[Any]) -> dict[int, list[str]]:
        o = orders[0]
        close_logistics_before_main(sess, o, TARGET_STAGE, actor_id=user.id)
        payload = apply_stage_override(order=o, to_stage=TARGET_STAGE, reason=EARLY_REASON, user_id=user.id, db=sess,
                                       user_name=by_name)
        # 이 dict 는 아직 저장하지 않은 이벤트의 내용이다. 되돌릴 때 찾을 이름을 적는다.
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
