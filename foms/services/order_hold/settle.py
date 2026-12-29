"""보류를 바꾼 뒤 주문 상태와 이력을 맞춘다. 전이 엔진을 부르지 않으므로 엔진도 이 파일을 부를 수 있다."""

from __future__ import annotations

from typing import Any, NamedTuple, Optional

from foms.core.auth import log_access
from foms.core.clock import now_utc_naive
from foms.core.order_doc import editing
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.order_hold.access import enabled
from foms.services.order_hold.badge import match_badge
from foms.services.order_hold.notify import note as note_to_tell
from foms.services.order_hold.scope import ALL, ON_HOLD, hold_scope, keeps_as_text, read_hold_doc, status_text
from foms.services.orders.order_action_audit import build_order_action_audit
from foms.services.orders.revision import lock_order_row
from foms.services.orders.state_axes import legacy_status_projection, read_as_status, read_state_axes
from models import Order, OrderEvent, User


class Actor(NamedTuple):
    """누른 사람과, 협력사 직원인지."""

    user: User
    is_partner: bool

    @property
    def memo_key(self) -> str:
        """메모를 적는 칸. 협력사와 직원의 칸이 달라, 서로의 메모를 덮거나 협력사에 직원 메모를 보내지 않는다."""
        return "partner_memo" if self.is_partner else "memo"


def settle_status(order: Order, before: Any) -> None:
    """보류 범위에 맞게 ``order.status`` 를 다시 정한다. 전체 보류만 ``ON_HOLD`` 이고, 진행 중인 AS 는 AS 글을 남긴다.

    ``before`` 는 보류하기 전의 글이다. 그것도 없고 단계도 모르는 옛 주문은 주문접수로 돌린다.
    문서에는 주문접수라고 적지 않는다. 상태만 바꾸며 넘기는 길에서 문서의 단계가 주문접수로 굳기 때문이다.
    """
    order.status = before  # 상태 글만 있는 옛 주문은 아래에서 이 글로 단계와 AS 를 읽는다
    if hold_scope(order.structured_data) == ALL and not keeps_as_text(read_as_status(order)):
        order.status = ON_HOLD
        return
    order.status = legacy_status_projection(read_state_axes(order)) or before
    if order.status != ON_HOLD:
        return
    with editing(order) as doc:
        doc.setdefault("workflow", {}).pop("stage", None)
    sync_erp_flat_columns(order, order.structured_data)
    order.status = "RECEIVED"


def take(db: Any, order: Order) -> None:
    """보류를 고치기 전에 주문을 잠그고 새로 읽는다. 부르는 쪽이 아직 저장하지 않은 값은 먼저 보내 두어 잃지 않는다."""
    db.flush()
    lock_order_row(db, order.id)


def write_down(order: Order, stage: str) -> None:
    """상태 글만 보류인 옛 주문은 보류를 문서에도 적는다. 상태 글이 바뀌면 보류가 말없이 사라지기 때문이다."""
    if order.status != ON_HOLD or read_hold_doc(order.structured_data):
        return
    with editing(order) as doc:
        doc.setdefault("workflow", {})["hold"] = {"active": True, "reason": None, "stage": stage}


def end_hold(order: Order, user_name: Optional[str]) -> None:
    """보류를 끝낸다. 부르는 쪽이 하고 있는 저장에 함께 실리므로 주문 버전을 따로 올리지 않는다."""
    before = status_text(order)
    with editing(order) as doc:
        doc.setdefault("workflow", {})["hold"] = {"active": False, "released_at": now_utc_naive().isoformat()}
        match_badge(doc, user_name)
    settle_status(order, before)


def stay_on_hold(order: Order) -> None:
    """전이 엔진을 거치지 않고 상태 글을 바로 쓴 뒤, 전체 보류면 글을 다시 보류로 돌린다. 새로 쓴 글은 보류를 풀 때 쓴다."""
    if not enabled() or hold_scope(order.structured_data) != ALL or order.status == ON_HOLD:
        return
    if keeps_as_text(read_as_status(order)):
        return
    with editing(order) as doc:
        doc["workflow"]["hold"]["status_before"] = order.status
    order.status = ON_HOLD


def add_history(order: Order, actor: Actor, event: OrderEvent, note: str, **facts: Any) -> None:
    """이력과 감사에 같은 내용을 남긴다. 메모는 협력사에 보이면 안 되므로 남기지 않는다."""
    kept = {key: value for key, value in facts.items() if value not in (None, "", [])}
    kept["by_side"] = "partner" if actor.is_partner else "staff"
    event.payload = {**event.payload, **kept}
    message, user_id, fields = build_order_action_audit(order, event.event_type, actor.user.id, note=note or None, extra=kept)
    log_access(message, user_id, **fields)
    note_to_tell(event)
