"""관리자가 막힌 문을 열고 지나간 것을 가리고 적는다."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Mapping, Optional, Sequence

from sqlalchemy.exc import SQLAlchemyError

from foms.services.audit_writer import normalize_security_detail
from foms.services.orders.confirm_drawing_gate import effective_drawing_status
from foms.services.orders.remake_state import REMAKE_ACTIVE_CODE
from foms.services.production.steps import STEPS_INCOMPLETE_CODE
from models import OrderEvent, SecurityLog

#: 뚫기에 성공했을 때만 남기는 주문 이벤트 종류(실패한 시도는 SecurityLog 만).
ADMIN_OVERRIDE_EVENT = "ADMIN_OVERRIDE_USED"
logger = logging.getLogger(__name__)

#: 화면에 돌려줄 답 — ``(본문, 상태 번호)``. 응답으로 바꾸는 일은 라우트가 한다.
Answer = tuple[dict[str, Any], int]

#: 뚫기 시도가 거부됐을 때 남기는 감사 action 태그.
ADMIN_OVERRIDE_DENIED_ACTION = "ADMIN_OVERRIDE_DENIED"

# 게이트 코드(화면 재시도 화이트리스트·타임라인 한글 표와 1:1).
GATE_OVERRIDE_BLOCK = "OVERRIDE_BLOCK"
GATE_USE_CS_COMPLETE = "USE_CS_COMPLETE"
GATE_INVALID_STAGE = "INVALID_STAGE"
GATE_QUEST_INCOMPLETE = "QUEST_INCOMPLETE"
GATE_HOLD_ACTIVE = "HOLD_ACTIVE"
GATE_AS_ACTIVE = "AS_ACTIVE"
GATE_COMMAND_REQUIRED = "COMMAND_REQUIRED"
GATE_DRAWING_STATUS = "DRAWING_STATUS"

#: [제작 완료] 도면 고치는 중 — 보류처럼 관리자가 뚫을 수 있다. 글자는 생산 ``part_mark_gates.DRAWING_REVISING``.
GATE_DRAWING_REVISING = "DRAWING_REVISING"
GATE_EVIDENCE_MISSING = "EVIDENCE_MISSING"
GATE_OVERRIDE_TARGET = "OVERRIDE_TARGET"

#: [제작 완료] 검수 전(공정 4칸 미완) — 코드 글자는 공정 모듈 한 곳(``production.steps``)에서 온다.
GATE_STEPS_INCOMPLETE = STEPS_INCOMPLETE_CODE

#: [생산으로 넘기기] 최종 도면을 다 올리기 전 — 글자는 ``final_drawing_gate.FINAL_DRAWING_PENDING``.
GATE_FINAL_DRAWING_PENDING = "FINAL_DRAWING_PENDING"

#: [완료] 재시공이 열려 있음 — 관리자가 뚫으면 완료 뒤 건을 닫는다. 글자는 ``remake_state.REMAKE_ACTIVE_CODE``.
GATE_REMAKE_ACTIVE = REMAKE_ACTIVE_CODE

GATE_CODES: tuple[str, ...] = (
    GATE_OVERRIDE_BLOCK,
    GATE_USE_CS_COMPLETE,
    GATE_INVALID_STAGE,
    GATE_QUEST_INCOMPLETE,
    GATE_HOLD_ACTIVE,
    GATE_AS_ACTIVE,
    GATE_COMMAND_REQUIRED,
    GATE_DRAWING_STATUS,
    GATE_DRAWING_REVISING,
    GATE_EVIDENCE_MISSING,
    GATE_OVERRIDE_TARGET,
    GATE_STEPS_INCOMPLETE,
    GATE_FINAL_DRAWING_PENDING,
    GATE_REMAKE_ACTIVE,
)

#: 뚫기 축 이름(이벤트 payload 의 ``axis``).
AXIS_VALUES: tuple[str, ...] = (
    "MAIN", "AS", "DELETE", "QUEST", "DRAWING", "HOLD", "CONSTRUCTION",
)
ADMIN_ONLY_MESSAGE = "관리자만 검사를 건너뛸 수 있습니다."
REASON_REQUIRED_MESSAGE = "검사를 건너뛰려면 사유가 필요합니다."

SHAPE_MESSAGE = (
    "주문별 관리자 강제 진행은 받지 않습니다. "
    "요청 본문 맨 위에 admin_override 와 사유를 한 번만 넣으세요."
)


@dataclass(frozen=True)
class AdminOverride:
    """뚫기가 성립한 요청 1건의 사람 판단 기록(사유와 행위자)."""

    reason: str
    actor_id: int
    actor_name: str
    actor_role: str


def _role_of(user: Any) -> str:
    """사용자 role 을 대문자 문자열로 읽는다(없으면 빈 문자열)."""
    return str(getattr(user, "role", "") or "").strip().upper()


def _reason_of(payload: Any) -> str:
    """본문에서 사유를 읽는다 — ``override_reason`` 우선, 없으면 ``reason``.

    강제 단계 변경 라우트는 ``reason`` 이 이미 필수 필드라, 사용자가 같은 사유를 두 번
    적지 않도록 같은 본문의 ``reason`` 을 뒤이어 읽는다.
    """
    if not isinstance(payload, Mapping):
        return ""
    raw = payload.get("override_reason")
    if raw is None or not str(raw).strip():
        raw = payload.get("reason")
    return str(raw or "").strip()


def _flag_of(payload: Any) -> Any:
    """본문의 ``admin_override`` 원값(없으면 None)."""
    if not isinstance(payload, Mapping):
        return None
    return payload.get("admin_override")


def _error(code: str, message: str, status: int) -> Answer:
    """표준 거부 답. ``error`` 와 ``message`` 를 둘 다 싣는다.

    강제 단계 변경 라우트는 ``error`` 키를, 상태·게이트 라우트는 ``message`` 키를 읽는다 —
    한쪽만 실으면 화면이 빈 오류를 띄운다.
    """
    return {"success": False, "code": code, "message": message, "error": message}, status


def resolve_admin_override(user: Any, payload: Any) -> Optional[AdminOverride]:
    """요청이 관리자 강제 진행으로 성립하는지 판정한다.

    ``admin_override`` 가 정확히 ``True`` 이고 role 이 ADMIN 이고 사유가 비어 있지 않을
    때만 객체를 돌려준다. ``emergency_override`` 만 실은 요청은 다른 축이라 None 이다.

    Args:
        user: 요청 사용자(User ORM 또는 role/id/name 속성을 가진 객체).
        payload: 요청 본문 매핑.

    Returns:
        성립하면 :class:`AdminOverride`, 아니면 None.
    """
    if _flag_of(payload) is not True:
        return None
    if _role_of(user) != "ADMIN":
        return None
    reason = _reason_of(payload)
    if not reason:
        return None
    try:
        actor_id = int(getattr(user, "id", 0) or 0)
    except (TypeError, ValueError):
        actor_id = 0
    return AdminOverride(
        reason=reason,
        actor_id=actor_id,
        actor_name=str(getattr(user, "name", "") or getattr(user, "username", "") or ""),
        actor_role="ADMIN",
    )


def admin_override_error(user: Any, payload: Any) -> Optional[Answer]:
    """뚫기 요청의 모양·권한·사유를 검사한다(업무 게이트보다 **먼저** 돈다).

    비관리자가 게이트 코드 대신 정확한 오답(403)을 받게 하려고 순서를 고정한다.

    Args:
        user: 요청 사용자.
        payload: 요청 본문 매핑.

    Returns:
        거부 답 ``(본문, 상태 번호)`` — 400 ``ADMIN_OVERRIDE_SHAPE`` / 403 ``ADMIN_ONLY`` /
        422 ``REASON_REQUIRED``. 뚫기 요청이 아니거나 문제가 없으면 None.
    """
    flag = _flag_of(payload)
    if isinstance(flag, (dict, list, tuple)):
        return _error("ADMIN_OVERRIDE_SHAPE", SHAPE_MESSAGE, 400)
    if flag is not True:
        return None
    if _role_of(user) != "ADMIN":
        return _error("ADMIN_ONLY", ADMIN_ONLY_MESSAGE, 403)
    if not _reason_of(payload):
        return _error("REASON_REQUIRED", REASON_REQUIRED_MESSAGE, 422)
    return None


def _normalize_gates(gates: Optional[Sequence[Any]]) -> list[str]:
    """건너뛴 게이트 코드를 중복 없는 문자열 목록으로 고른다(항상 1개 이상).

    호출부가 빈 목록을 주면 ``UNSPECIFIED`` 한 칸을 남긴다 — 어떤 검사를 건너뛰었는지
    모르는 채로 기록이 통째로 비는 것보다, 모른다고 적힌 편이 낫다.
    """
    out: list[str] = []
    for raw in gates or ():
        code = str(raw or "").strip()
        if code and code not in out:
            out.append(code)
    return out or ["UNSPECIFIED"]


def _override_record(
    order: Any, *, override: AdminOverride, codes: list[str], route: str, axis: str,
    from_value: Any, to_value: Any, bulk: bool,
) -> dict[str, Any]:
    """주문 이벤트와 감사행이 함께 싣는 뚫기 한 건의 내용."""
    return {
        "gate": codes[0],
        "gates": codes,
        "route": str(route or ""),
        "axis": str(axis or ""),
        "from": str(from_value or ""),
        "to": str(to_value or ""),
        "reason": override.reason,
        "actor": {
            "id": override.actor_id,
            "name": override.actor_name,
            "role": override.actor_role,
        },
        "bulk": bool(bulk),
        # 그 순간의 도면 상태 — 게이트 코드가 COMMAND_REQUIRED 뿐이어도 "도면 수정 중" 이 남는다.
        "drawing_status": effective_drawing_status(getattr(order, "structured_data", None)),
    }


def record_admin_override_event(
    db: Any, order: Any, *, override: AdminOverride, gates: Optional[Sequence[Any]], route: str, axis: str,
    from_value: Any = "", to_value: Any = "", bulk: bool = False,
) -> None:
    """뚫기에 **성공한** 주문 1건에 ``ADMIN_OVERRIDE_USED`` 이벤트와 감사행을 남긴다.

    커밋하지 않는다 — 호출부의 transaction 에 함께 실린다. 기존 전이 이벤트는 그대로 남는다.

    Args:
        db: 활성 DB 세션.
        order: 대상 주문.
        override: 성립한 뚫기 판정.
        gates: 이 요청이 실제로 건너뛴 게이트 코드 전부(1개 이상).
        route: 라우트 이름(``blueprint.endpoint``).
        axis: 움직인 축(:data:`AXIS_VALUES`). 축이 움직이지 않는 게이트면 from/to 는 빈 문자열이다.
        from_value: 이전 축 값(없으면 빈 문자열).
        to_value: 이후 축 값(없으면 빈 문자열).
        bulk: 일괄 요청이면 True.
    """
    codes = _normalize_gates(gates)
    order_id = int(getattr(order, "id", 0) or 0)
    payload = _override_record(
        order, override=override, codes=codes, route=route, axis=axis,
        from_value=from_value, to_value=to_value, bulk=bulk,
    )
    actor_id = override.actor_id or None
    db.add(OrderEvent(
        order_id=order_id, event_type=ADMIN_OVERRIDE_EVENT, payload=payload, created_by_user_id=actor_id,
    ))
    # 감사행은 호출부의 commit 에 함께 실린다(업무 변경이 되감기면 감사도 함께 되감긴다).
    db.add(SecurityLog(
        user_id=actor_id,
        message=(
            f"주문 #{order_id} 관리자 강제 진행(건너뛴 검사: {', '.join(codes)}) "
            f"— {route} ({override.reason})"
        ),
        action=ADMIN_OVERRIDE_EVENT,
        target_type="order",
        target_id=order_id,
        detail=normalize_security_detail(payload),
    ))


def log_admin_override_denied(
    db: Any, *, order_id: Any, gate: str, route: str, user: Any
) -> None:
    """거부된 뚫기 시도를 감사 원장(SecurityLog)에만 남긴다.

    주문 이벤트는 남기지 않는다 — 일어나지 않은 일을 주문 이력에 적으면 안 된다.

    Args:
        db: 활성 DB 세션.
        order_id: 대상 order id(없으면 None).
        gate: 거부 사유 코드(``ADMIN_ONLY``·``REASON_REQUIRED`` 또는 게이트 코드).
        route: 라우트 이름.
        user: 시도한 사용자.
    """
    try:
        target_id = int(order_id) if order_id is not None else None
    except (TypeError, ValueError):
        target_id = None
    db.add(
        SecurityLog(
            user_id=getattr(user, "id", None),
            message=f"주문 #{target_id} 관리자 강제 진행 거부({gate}) — {route}",
            action=ADMIN_OVERRIDE_DENIED_ACTION,
            target_type="order",
            target_id=target_id,
            detail=normalize_security_detail({
                "gate": str(gate or ""),
                "route": str(route or ""),
                "actor_role": _role_of(user),
            }),
        )
    )
    try:
        # 거부 응답 뒤에는 커밋할 업무 변경이 없다 — 감사행을 여기서 직접 남긴다.
        db.commit()
    except SQLAlchemyError:
        # 감사 한 줄 때문에 거부 응답을 못 돌려주면 안 된다 — 스택은 남기고 되감는다.
        logger.warning("관리자 강제 진행 거부 감사행 기록 실패", exc_info=True)
        db.rollback()
