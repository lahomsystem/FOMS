"""시공 불가. 까닭에 맞는 단계로 주문을 되돌리고 방문 기록 · 이력 · 다시 잡은 날을 남긴다."""

import copy
import datetime
from typing import Any, NamedTuple, Optional

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.construction_work.queries.attempts import current_attempt
from foms.areas.construction_work.schemas.policy import REWORK_LABELS, REWORK_STAGE_MAP
from foms.areas.construction_work.service import undo as undo_log
from foms.areas.construction_work.service.requests import (
    Reply,
    WorkRequest,
    audit_construction,
    live_evidence,
    request_hash,
    scope_hash,
    transition_error,
)
from foms.areas.construction_work.service.visit_parts import clear_evidence
from foms.core.clock import now_utc_naive
from foms.core.order_doc import RevisionError, read_doc
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.orders.construction_schedule import reschedule_text_after_fail
from foms.services.orders.order_transition_service import TransitionError, transition_order
from models import Order, OrderConstructionAttempt


class FailReport(NamedTuple):
    """시공을 못 한 까닭.

    Attributes:
        reason: 까닭의 코드(`drawing_error` 등).
        detail: 까닭을 풀어 쓴 말.
        reschedule_date: 다시 잡은 시공일.
        label: 화면과 이력에 적는 까닭의 이름.
        stage: 이 까닭이면 되돌아갈 단계.
    """

    reason: Any
    detail: Any
    reschedule_date: Any
    label: Any
    stage: str

    def summary(self) -> Any:
        """까닭의 이름과 풀어 쓴 말을 한 줄로 잇는다. 이벤트 하나만 봐도 왜 되돌렸는지 알 수 있다."""
        return f"{self.label}: {self.detail}" if self.detail else self.label


def read_report(body: dict[str, Any]) -> FailReport:
    """요청 본문에서 까닭을 읽는다. 안 적었으면 현장 문제로 본다."""
    reason = body.get("reason", "site_issue")
    return FailReport(reason, body.get("detail", ""), body.get("reschedule_date"),
                      label=REWORK_LABELS.get(reason, reason), stage=REWORK_STAGE_MAP.get(reason, "CONSTRUCTION"))


def fail_construction(db: Any, order: Order, work: WorkRequest, report: FailReport) -> Reply:
    """까닭에 맞는 단계로 주문을 되돌린다. 시공 단계가 아니면 409 다. 다시 보낸 요청이면 아무것도 더 남기지 않는다."""
    before = undo_log.capture(db, order)
    try:
        result = transition_order(
            db, command_id="CONSTRUCTION_REWORK", order_id=order.id, actor_user_id=work.user_id,
            expected_from="CONSTRUCTION", target_value=report.stage,
            scope_hash=scope_hash("CONSTRUCTION_REWORK", order.id), request_hash=request_hash(work.body),
            idempotency_key=work.idem_key, reason=report.summary(), source_screen="erp_construction_dashboard",
        )
    except (TransitionError, RevisionError) as exc:
        db.rollback()
        return transition_error(exc)

    if not result.replayed:
        attempt_id = apply_fail_side_effects(db, order, work.user, report)
        undo_log.record(db, order, before, action=undo_log.FAIL, user_id=work.user_id)
        audit_construction(
            order, "CONSTRUCTION_REWORK_REQUESTED", work.user_id, note=report.label,
            extra={"reason": report.reason, "detail": report.detail or None, "new_stage": report.stage,
                   "attempt_id": attempt_id},
        )
    db.commit()
    return {
        "success": True,
        "message": f"시공 불가로 처리되었습니다. {report.label}로 인해 {report.stage} 단계로 이동합니다.",
        "new_status": report.stage,
        "reason": report.reason,
    }, 200


def apply_fail_side_effects(db: Any, order: Order, user: Any, report: FailReport,
                            keep_stage: Optional[str] = None) -> Optional[str]:
    """열린 방문을 닫고 이력과 다시 잡은 날을 남긴다. 주문 단계는 바꾸지 않는다.

    Args:
        keep_stage: 방문만 닫을 때 주문이 머무는 단계. 다음 방문에 섞이지 않게 사진 · 서명 칸도 비운다.

    Returns:
        닫은 방문의 id. 열린 방문이 없었으면 None.
    """
    now = now_utc_naive()
    actor = user.name if user else "Unknown"
    doc = copy.deepcopy(read_doc(order.structured_data))
    attempt = current_attempt(db, order.id)
    if attempt is not None:
        _seal_failed_attempt(attempt, doc, report)
    if keep_stage:
        clear_evidence(doc)
    _add_fail_record(doc, report, actor, now, keep_stage)
    _add_history(doc, report, actor, now, keep_stage)
    if report.reschedule_date:
        _reschedule(doc, report, getattr(attempt, "started_at", None))
    order.structured_data = doc
    flag_modified(order, "structured_data")
    sync_erp_flat_columns(order, doc)
    return attempt.id if attempt is not None else None


def _seal_failed_attempt(attempt: OrderConstructionAttempt, doc: dict[str, Any], report: FailReport) -> None:
    """열린 방문을 까닭과 사진을 담아 닫는다."""
    attempt.evidence = live_evidence(doc)
    attempt.status = "REWORKED"
    attempt.is_current = False
    attempt.fail_reason = report.reason
    attempt.fail_detail = report.detail


def _add_fail_record(doc: dict[str, Any], report: FailReport, actor: str, now: datetime.datetime,
                     keep_stage: Optional[str]) -> None:
    """시공 불가 기록에 한 줄을 더한다."""
    records = doc.get("construction_fail_history") or []
    records.append({
        "id": len(records) + 1, "failed_at": now.isoformat(), "failed_by": actor, "reason": report.reason,
        "detail": report.detail, "reschedule_date": report.reschedule_date,
        "previous_stage": keep_stage or "CONSTRUCTION",
    })
    doc["construction_fail_history"] = records


def _add_history(doc: dict[str, Any], report: FailReport, actor: str, now: datetime.datetime,
                 keep_stage: Optional[str]) -> None:
    """진행 이력에 한 줄을 더한다. 단계를 옮기지 않았으면 단계를 바꾼 사람과 까닭은 적지 않는다."""
    workflow = doc.get("workflow") or {}
    history = workflow.get("history") or []
    if keep_stage:
        updated_at, title = now.isoformat(), "시공 불가 (단계 그대로)"
    else:
        workflow["stage_updated_by"] = actor
        workflow["rework_reason"] = report.reason
        updated_at, title = workflow.get("stage_updated_at") or now.isoformat(), "시공 불가"
    history.append({"stage": keep_stage or report.stage, "updated_at": updated_at, "updated_by": actor,
                    "note": f"{title} → {report.label}: {report.detail}"})
    workflow["history"] = history
    doc["workflow"] = workflow


def _reschedule(doc: dict[str, Any], report: FailReport, visit_started_at: Any) -> None:
    """시공일을 다시 잡은 날로 바꾼다. 나눠 시공하는 주문이면 못 한 방문의 날만 옮긴다."""
    schedule = doc.get("schedule") or {}
    construction = schedule.get("construction") or {}
    construction["date"] = reschedule_text_after_fail(doc, report.reschedule_date, visit_started_at)
    construction["rescheduled"] = True
    construction["reschedule_reason"] = report.reason
    schedule["construction"] = construction
    doc["schedule"] = schedule
