"""주문의 단계를 바꾸기 전에 지나는 문. 관리자가 사유를 적고 뚫은 문은 따로 모은다."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from typing import Any

from foms.areas.order_rules.service.complete_path import rejects_completed_field_write, use_cs_complete_response_body
from foms.areas.order_rules.service.items_construction_gate import items_gate_blocks_locked, items_open_body
from foms.areas.order_rules.service.order_flags import is_erp_order_record
from foms.areas.order_rules.service.stage_moves import (
    DEDICATED_COMMAND_MESSAGE,
    OVERRIDE_BLOCK_MESSAGE,
    requires_dedicated_command,
    requires_privileged_override,
)
from foms.areas.order_stage.service.admin_override import (
    GATE_COMMAND_REQUIRED,
    GATE_OVERRIDE_BLOCK,
    GATE_STEPS_INCOMPLETE,
    GATE_USE_CS_COMPLETE,
    AdminOverride,
    Answer,
    admin_override_error,
    log_admin_override_denied,
    resolve_admin_override,
)
from foms.services.production.complete_move import production_complete_move_block
from models import Order


@dataclass
class StatusWrite:
    """단계 쓰기 한 번. 누가 어느 주문을 어디서 어디로 옮기는지와, 하면서 알게 된 것."""

    order: Order
    new_status: str
    old_status: str
    from_stage: Any
    user: Any
    user_id: Any
    body: dict[str, Any]
    override: AdminOverride | None
    idempotency_key: str | None
    #: 관리자가 뚫은 문.
    punched: list[str] = field(default_factory=list)
    #: 열린 AS 라 그대로 둔 상태 글. 빈 글이면 새 상태를 썼다.
    as_kept: str = ""
    #: 여러 건을 한꺼번에 바꾸는 가운데 하나인가.
    bulk: bool = False
    #: 미리 읽어 둔 제품 표시 줄. None 이면 문을 볼 때 이 주문 것만 읽는다.
    marks: Iterable[Any] | None = None
    #: 주문 내용의 꼴이 깨져 단계 칸을 못 맞췄는가. 여러 건 쪽은 이런 주문을 세지도 기록하지도 않는다.
    stage_unwritten: bool = False

    @property
    def completes(self) -> bool:
        """완료 문을 뚫은 쓰기인가(CS 완료 서비스로 간다)."""
        return GATE_USE_CS_COMPLETE in self.punched


def override_or_refusal(
    db: Any, order: Order, order_id: Any, user: Any, body: dict[str, Any],
) -> tuple[Answer | None, AdminOverride | None]:
    """``(거절, 관리자 넘기기 결정)``. 업무 조건보다 먼저 본다. 그래야 관리자가 아닌 사람이 정확한 까닭을 받는다."""
    denied = admin_override_error(user, body)
    if denied is not None:
        # 거절된 뚫기는 주문 이력이 아니라 감사 기록에만 남는다.
        log_admin_override_denied(
            db, order_id=order_id, gate=denied[0].get("code", ""), route="orders.update_order_status", user=user,
        )
        return denied, None
    override = resolve_admin_override(user, body)
    # 삭제된 주문은 뚫기로 되살리지 않는다. 되살리는 일은 휴지통이 한다.
    if override is not None and getattr(order, "deleted_at", None) is not None:
        return ({"success": False, "code": "NOT_FOUND",
                 "message": "삭제된 주문입니다. 휴지통에서 먼저 복구하세요."}, 404), None
    return None, override


def shut_gates(write: StatusWrite) -> Iterator[tuple[str, Answer]]:
    """이 쓰기를 막는 문을 차례대로 ``(문 이름, 거절)`` 로 준다. 뒤의 문은 앞의 문을 지나야 본다."""
    order, from_stage, new_status = write.order, write.from_stage, write.new_status
    if is_erp_order_record(order) and requires_privileged_override(from_stage, new_status):
        yield GATE_OVERRIDE_BLOCK, ({"success": False, "message": OVERRIDE_BLOCK_MESSAGE}, 403)
    # 도면 → 고객 확정 · 고객 확정 → 생산은 전용 단추만 쓴다. 일반 쓰기는 도면 · 승인 문을 통째로 건너뛴다.
    if is_erp_order_record(order) and requires_dedicated_command(from_stage, new_status):
        yield GATE_COMMAND_REQUIRED, (
            {"success": False, "code": "COMMAND_REQUIRED", "message": DEDICATED_COMMAND_MESSAGE}, 409)
    # 생산 → 시공은 [제작 완료] 단추와 같은 규칙이다. 검수까지 끝나야 한다.
    steps_blocked = production_complete_move_block(order, from_stage, new_status, marks=write.marks)
    if steps_blocked is not None:
        yield GATE_STEPS_INCOMPLETE, (steps_blocked, 409)


def gate_refusal(db: Any, write: StatusWrite) -> Answer | None:
    """막혔으면 ``(본문, 상태 번호)``, 지나가도 되면 None. 관리자가 뚫은 문은 ``write.punched`` 에 쌓는다."""
    # 남은 제품 문은 관리자 뚫기로도 못 넘는다. 행을 잠근 최신 값으로 보고, 이미 CS · 완료면 쉰다.
    if items_gate_blocks_locked(db, write.order, write.new_status):
        return items_open_body(write.order), 409
    for gate, refusal in shut_gates(write):
        if write.override is None:
            return refusal
        write.punched.append(gate)
    # ERP 주문의 최종 완료는 CS 완료 한 길만 쓴다(칸 고치기와 같은 판정 · 같은 문구).
    if rejects_completed_field_write(write.order, write.new_status):
        if write.override is None:
            return use_cs_complete_response_body(write.order, write.user), 409
        write.punched.append(GATE_USE_CS_COMPLETE)
    return None
