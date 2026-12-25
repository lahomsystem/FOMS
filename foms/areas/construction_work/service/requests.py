"""시공 처리 요청의 되풀이 열쇠 · 증빙 사진 묶음 · 감사 기록 · 완료 뒤처리."""

import copy
import hashlib
import json
from typing import Any, NamedTuple, Optional

from foms.areas.construction_work.queries.attempts import current_attempt
from foms.core.auth import log_access
from foms.core.clock import now_utc_naive
from foms.core.order_doc import read_doc
from foms.services.orders.admin_override import AdminOverride, record_admin_override_event
from foms.services.orders.cs_complete_service import apply_cs_complete_side_effects
from foms.services.orders.order_action_audit import build_order_action_audit
from foms.services.orders.order_transition_service import StageConflictError
from models import Order, User

#: 답으로 내보낼 JSON 과 상태 코드.
Reply = tuple[dict[str, Any], int]


class WorkRequest(NamedTuple):
    """시공 처리 요청 하나.

    Attributes:
        body: 요청 본문. 지문을 만들 때 쓰므로 고치지 않는다.
        override: 관리자가 검사를 건너뛰겠다고 한 요청이면 그 사유와 사람.
        idem_key: 같은 요청을 다시 보냈는지 알아보는 열쇠.
    """

    body: dict[str, Any]
    user_id: Any
    user: Optional[User]
    override: Optional[AdminOverride]
    idem_key: Optional[str]


def is_gone(order: Optional[Order]) -> bool:
    """주문이 없거나 지워졌는가."""
    return order is None or getattr(order, "status", None) == "DELETED" or getattr(order, "deleted_at", None) is not None


def idempotency_key(header: Optional[str], body: dict[str, Any]) -> Optional[str]:
    """되풀이 열쇠. 헤더에 있으면 그것을, 없으면 본문의 것을 64자까지 쓴다. 둘 다 없으면 None."""
    key = header or body.get("idempotency_key")
    key = str(key).strip() if key is not None else ""
    return key[:64] if key else None


def scope_hash(command_id: str, order_id: int) -> str:
    """어느 주문에 무엇을 하는 요청인지를 줄인 지문. 영수증에 적는다."""
    return hashlib.sha256(f"{command_id}:{order_id}".encode("utf-8")).hexdigest()


def request_hash(body: dict[str, Any]) -> str:
    """요청 본문의 지문. 같은 열쇠로 다른 내용을 보냈는지 알아본다."""
    canonical = json.dumps(body, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def transition_error(exc: Exception) -> Reply:
    """단계를 옮기지 못한 까닭을 답으로 바꾼다. 단계가 어긋난 것은 INVALID_STAGE 로 알린다."""
    code = "INVALID_STAGE" if isinstance(exc, StageConflictError) else getattr(exc, "error_code", "TRANSITION_ERROR")
    return {"success": False, "code": code, "message": str(exc)}, getattr(exc, "status_code", 409)


def record_override(db: Any, order: Order, work: WorkRequest, punched: list[str], *, route: str, axis: str,
                    from_value: Any = "", to_value: Any = "") -> None:
    """관리자가 실제로 건너뛴 검사가 있으면 주문 이벤트와 감사 기록에 남긴다."""
    if work.override is not None and punched:
        record_admin_override_event(db, order, override=work.override, gates=punched, route=route, axis=axis,
                                    from_value=from_value, to_value=to_value)


def fresh_evidence() -> dict[str, Any]:
    """새 방문의 빈 증빙 묶음. 앞 방문의 사진을 물려받지 않는다."""
    return {"before": [], "after": []}


def live_evidence(sd: dict[str, Any]) -> dict[str, Any]:
    """지금 방문의 증빙 묶음 사본. 없으면 빈 묶음이다."""
    construction = sd.get("construction") if isinstance(sd.get("construction"), dict) else {}
    evidence = construction.get("evidence") if isinstance(construction.get("evidence"), dict) else {}
    snapshot = copy.deepcopy(evidence)
    snapshot.setdefault("before", [])
    snapshot.setdefault("after", [])
    return snapshot


def scheduled_date(sd: dict[str, Any]) -> Optional[str]:
    """주문 문서에 적힌 시공 예정일. 없으면 None."""
    schedule = sd.get("schedule") if isinstance(sd.get("schedule"), dict) else {}
    construction = schedule.get("construction") if isinstance(schedule.get("construction"), dict) else {}
    value = construction.get("date")
    return str(value) if value else None


def evidence_gate_missing(order: Order) -> list[str]:
    """완료하기에 모자란 것. 시공 뒤 사진이 두 장이 안 되면 after, 서명이 없으면 signature 다."""
    sd = read_doc(order.structured_data)
    evidence = ((sd.get("construction") or {}).get("evidence")) or {}
    missing: list[str] = []
    if len(evidence.get("after") or []) < 2:
        missing.append("after")
    if not evidence.get("signature_att_id"):
        missing.append("signature")
    return missing


def audit_construction(
    order: Order,
    action: str,
    user_id: Any,
    note: str | None = None,
    extra: dict[str, Any] | None = None,
) -> None:
    """시공 처리 한 건을 감사 기록에 남긴다."""
    message, actor, fields = build_order_action_audit(order, action, user_id, note=note, extra=extra)
    log_access(message, actor, **fields)


def apply_complete_side_effects(db: Any, order: Order, user: Any, user_id: Any, completion_note: str,
                                visit: Optional[dict[str, Any]] = None) -> None:
    """완료로 옮긴 뒤 같은 저장 안에서 방문 기록을 닫고 이력과 감사 기록을 남긴다.

    Args:
        visit: 나눠 시공하는 주문의 마지막 방문(`date` · `item_uids`). 방문 기록과 감사 기록에 함께 적는다.
    """
    attempt = current_attempt(db, order.id)
    if attempt is not None:
        snapshot = live_evidence(read_doc(order.structured_data))
        if visit:
            snapshot["visit"] = dict(visit)
        attempt.evidence = snapshot
        attempt.completed_at = now_utc_naive()
        attempt.completed_by = user.name if user else None
        if completion_note:
            attempt.completion_note = completion_note
    note = "시공 완료 -> 최종 완료" + ((" | 코멘트: " + completion_note[:100]) if completion_note else "")
    apply_cs_complete_side_effects(db, order, user, user_id, note=note)
    extra: dict[str, Any] = {"new_stage": "COMPLETED", "completion_note": completion_note or None}
    if visit:
        extra["visit"] = dict(visit)
    audit_construction(order, "CONSTRUCTION_COMPLETED", user_id, note=completion_note or None, extra=extra)
