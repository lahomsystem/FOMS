"""시공 처리 요청의 되풀이 열쇠 · 증빙 사진 묶음 · 감사 기록 · 완료 뒤처리."""

import copy
import hashlib
import json
from typing import Any, Optional

from flask import jsonify, request

from foms.areas.construction_work.queries.attempts import _current_attempt
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_display import _ensure_dict
from foms.services.orders.cs_complete_service import apply_cs_complete_side_effects
from foms.services.orders.order_action_audit import build_order_action_audit
from foms.services.orders.order_transition_service import StageConflictError
from foms.web.auth import log_access
from models import Order


# --------------------------------------------------------------------------- #
# REV-00 조립 헬퍼(idempotency/scope/receipt) — STATE-PROD-01 관례 복제(파일 로컬)
# --------------------------------------------------------------------------- #
def _idempotency_key(body: dict[str, Any]) -> Optional[str]:
    """요청 idempotency key(헤더 우선, body fallback, ≤64자). 없으면 None."""
    key = request.headers.get("Idempotency-Key") or body.get("idempotency_key")
    key = str(key).strip() if key is not None else ""
    return key[:64] if key else None


def _scope_hash(command_id: str, order_id: int) -> str:
    """전이 scope 의 sha256 hex(receipt 저장용)."""
    return hashlib.sha256(f"{command_id}:{order_id}".encode("utf-8")).hexdigest()


def _request_hash(body: dict[str, Any]) -> str:
    """요청 payload 의 sha256 hex(same-key/different-hash 감지용)."""
    canonical = json.dumps(body, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _transition_error_response(exc: Exception):
    """전이 엔진/REV helper 예외를 route JSON 오류로 매핑(stage 불일치는 INVALID_STAGE)."""
    code = "INVALID_STAGE" if isinstance(exc, StageConflictError) else getattr(exc, "error_code", "TRANSITION_ERROR")
    status = getattr(exc, "status_code", 409)
    return jsonify({"success": False, "code": code, "message": str(exc)}), status


def _fresh_evidence() -> dict[str, Any]:
    """새 attempt 의 빈 evidence 블록(격리 — 이전 attempt evidence 미상속)."""
    return {"before": [], "after": []}


def _live_evidence(sd: dict[str, Any]) -> dict[str, Any]:
    """live 시공 evidence 블록(``construction.evidence``)의 deepcopy 스냅샷(없으면 빈 블록)."""
    construction = sd.get("construction") if isinstance(sd.get("construction"), dict) else {}
    evidence = construction.get("evidence") if isinstance(construction.get("evidence"), dict) else {}
    snapshot = copy.deepcopy(evidence)
    snapshot.setdefault("before", [])
    snapshot.setdefault("after", [])
    return snapshot


def _scheduled_date(sd: dict[str, Any]) -> Optional[str]:
    """``schedule.construction.date`` 시공 예정일 스냅샷(없으면 None)."""
    schedule = sd.get("schedule") if isinstance(sd.get("schedule"), dict) else {}
    construction = schedule.get("construction") if isinstance(schedule.get("construction"), dict) else {}
    value = construction.get("date")
    return str(value) if value else None


def _evidence_gate_missing(order: Order) -> list[str]:
    """완료 게이트 미충족 항목(after<2·signature 없음). live evidence 블록 기준."""
    sd = _ensure_dict(order.structured_data)
    evidence = ((sd.get("construction") or {}).get("evidence")) or {}
    missing: list[str] = []
    if len(evidence.get("after") or []) < 2:
        missing.append("after")
    if not evidence.get("signature_att_id"):
        missing.append("signature")
    return missing


def _audit_construction(
    order: Order,
    action: str,
    user_id: Any,
    note: str | None = None,
    extra: dict[str, Any] | None = None,
) -> None:
    """시공 행위 1건을 구조화 감사로 남긴다(내용은 :func:`build_order_action_audit`)."""
    message, actor, fields = build_order_action_audit(order, action, user_id, note=note, extra=extra)
    log_access(message, actor, **fields)


def _apply_complete_side_effects(db: Any, order: Order, user: Any, user_id: Any, completion_note: str,
                                 visit: Optional[dict[str, Any]] = None) -> None:
    """CONSTRUCTION_COMPLETE 전이 후 same-tx: 증빙 봉인 + 차수 COMPLETED 로 닫기 + history · sync · 감사.

    차수 닫기 · 진행 기록(COMPLETED) · 평면 칸 · SecurityLog 는 CS 완료와 같은 함수
    (:func:`apply_cs_complete_side_effects`)로 남긴다. ``visit`` 은 나눠 시공 주문의 마지막 방문
    ``{date, item_uids}`` — 봉인 스냅샷과 감사에 함께 남긴다.
    """
    attempt = _current_attempt(db, order.id)
    if attempt is not None:
        snapshot = _live_evidence(_ensure_dict(order.structured_data))  # live evidence 를 attempt 스냅샷으로 봉인.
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
    _audit_construction(order, "CONSTRUCTION_COMPLETED", user_id, note=completion_note or None, extra=extra)
