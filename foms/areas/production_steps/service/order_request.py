"""주문 하나의 제작 단계를 바꾸는 요청과, 그 요청을 거절하거나 생산 단계로 옮기는 일."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from foms.areas.production_base.service.order_write_helpers import (
    _request_hash,
    _scope_hash,
    _transition_error_response,
)
from foms.services.orders.admin_override import (
    AdminOverride,
    record_admin_override_event,
)
from foms.services.orders.gate_helpers import punch_or_return
from foms.services.orders.order_transition_service import (
    TransitionError,
    TransitionResult,
    transition_order,
)
from foms.services.orders.revision import RevisionError, execute_order_mutation
from models import Order


class Refused(Exception):
    """요청을 받지 않는다. ``undo`` 면 답하기 전에 그때까지 고친 것을 되돌려야 한다."""

    def __init__(self, body: dict[str, Any], status: int, *, undo: bool = False) -> None:
        super().__init__(body.get("message"))
        self.body, self.status, self.undo = body, status, undo


def wrong_stage(message: str) -> tuple[dict[str, Any], int]:
    """지금 단계에서는 할 수 없다는 답."""
    return {"success": False, "code": "INVALID_STAGE", "message": message}, 409


@dataclass
class OrderRequest:
    """누가 어느 주문에 무엇을 보냈는지. ``skipped`` 에는 관리자 강제 진행으로 건너뛴 검사의 코드가 쌓인다."""

    db: Any
    order: Order
    order_id: int
    body: dict[str, Any]
    user: Any
    user_id: Any
    override: AdminOverride | None
    route: str
    from_stage: Any
    skipped: list[str] = field(default_factory=list)

    @property
    def user_name(self) -> str | None:
        return self.user.name if self.user else None

    def check(self, blocked: tuple[Any, int] | None, code: str) -> None:
        """막혔으면 거절한다. 관리자 강제 진행이면 건너뛰고 코드를 적어 둔다."""
        refusal = punch_or_return(blocked, code, self.override, self.skipped)
        if refusal is not None:
            raise Refused(*refusal)

    def record_override(self, from_value: str, to_value: str) -> None:
        """관리자가 건너뛴 검사가 있으면 기록을 남긴다."""
        if self.override is not None and self.skipped:
            record_admin_override_event(
                self.db, self.order, override=self.override, gates=self.skipped, route=self.route,
                axis="MAIN", from_value=from_value, to_value=to_value)

    def change(self, policy_id: str, scope: str, idempotency_key: str | None,
               mutation: Callable[[Any, list[Order]], dict[int, list[str]]]) -> None:
        """단계는 그대로 두고 주문을 잠가 ``mutation`` 으로 고친다. 막히면 거절한다."""
        try:
            execute_order_mutation(
                self.db, actor_user_id=self.user_id, policy_id=policy_id, order_ids=[self.order_id],
                scope_hash=_scope_hash(scope, self.order_id), request_hash=_request_hash(self.body),
                idempotency_key=idempotency_key, mutation=mutation)
        except RevisionError as exc:
            raise Refused(*_transition_error_response(exc), undo=True) from exc

    def move_to_production(self, command_id: str, expected_from: str, idempotency_key: str | None,
                           *, drawing_gate_waived: bool = False) -> TransitionResult:
        """주문을 생산 단계로 옮긴다. ``expected_from`` 이 잠근 뒤의 단계와 다르면 거절해 남의 변경을 덮지 않는다."""
        try:
            return transition_order(
                self.db, command_id=command_id, order_id=self.order_id, actor_user_id=self.user_id,
                expected_from=expected_from, target_value="PRODUCTION",
                scope_hash=_scope_hash(command_id, self.order_id), request_hash=_request_hash(self.body),
                idempotency_key=idempotency_key, emergency_override=bool(self.override),
                reason=self.override.reason if self.override is not None else None,
                drawing_gate_waived=drawing_gate_waived)
        except (TransitionError, RevisionError) as exc:
            raise Refused(*_transition_error_response(exc), undo=True) from exc
