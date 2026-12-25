"""시공 불가 뒤처리(단계 되돌림 · 다시 잡은 날 · 이력)."""

import copy
from typing import Any, Optional

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.construction_work.queries.attempts import _current_attempt
from foms.areas.construction_work.schemas.policy import _REWORK_LABELS, _REWORK_STAGE_MAP
from foms.areas.construction_work.service.requests import _fresh_evidence, _live_evidence
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_display import _ensure_dict
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.orders.construction_schedule import reschedule_text_after_fail
from models import Order


def _apply_fail_side_effects(db: Any, order: Order, user: Any, user_id: Any, reason: str,
                             detail: str, reschedule_date: Any, keep_stage: Optional[str] = None) -> Optional[int]:
    """CONSTRUCTION_REWORK 전이 후 same-tx 부수효과(단계·status 는 절대 쓰지 않는다).

    현재 attempt 를 REWORKED 로 봉인하고, 시공 불가 이력·workflow 이력·재예약을 남긴다.
    main stage 는 전이 엔진이 소유하므로 여기서는 읽기만 한다(이중 쓰기 0).

    :param reason: 사유 코드(``drawing_error`` 등).
    :param detail: 사유 상세(자유 문장).
    :param reschedule_date: 재예약 시공일(없으면 None).
    :param keep_stage: 나눠 시공 주문의 생산 단계 방문만 닫을 때 그 단계(전이 없음 — 이력에 그 단계를
        적고 재작업 사유는 남기지 않으며, 다음 방문에 섞이지 않게 사진 · 서명 칸을 비운다).
    :returns: 봉인한 attempt id(열린 attempt 가 없으면 None).
    """
    now = now_utc_naive()
    new_stage = keep_stage or _REWORK_STAGE_MAP.get(reason, "CONSTRUCTION")
    sd = copy.deepcopy(_ensure_dict(order.structured_data))

    # 현재(열린) attempt 만 REWORKED 로 봉인 — 과거 terminal attempt 는 손대지 않는다.
    attempt = _current_attempt(db, order.id)
    attempt_id = None
    if attempt is not None:
        attempt.evidence = _live_evidence(sd)
        attempt.status = "REWORKED"
        attempt.is_current = False
        attempt.fail_reason = reason
        attempt.fail_detail = detail
        attempt_id = attempt.id
    if keep_stage:  # 방문만 닫음 — 다음 [시공 시작] 전에도 이 방문 사진이 남은 칸에 남지 않게 비운다.
        construction = sd.get("construction") if isinstance(sd.get("construction"), dict) else {}
        construction["evidence"] = _fresh_evidence()
        sd["construction"] = construction

    fail_info = sd.get("construction_fail_history") or []
    fail_info.append({
        "id": len(fail_info) + 1, "failed_at": now.isoformat(),
        "failed_by": user.name if user else "Unknown", "reason": reason,
        "detail": detail, "reschedule_date": reschedule_date, "previous_stage": keep_stage or "CONSTRUCTION",
    })
    sd["construction_fail_history"] = fail_info

    wf = sd.get("workflow") or {}
    actor = user.name if user else "Unknown"
    if not keep_stage:  # 단계를 옮기지 않으면 단계 바꾼 사람 · 재작업 사유도 쓰지 않는다.
        wf["stage_updated_by"] = actor
        wf["rework_reason"] = reason
    hist = wf.get("history") or []
    label = _REWORK_LABELS.get(reason, reason)
    hist.append({
        "stage": new_stage,
        "updated_at": now.isoformat() if keep_stage else (wf.get("stage_updated_at") or now.isoformat()),
        "updated_by": actor,
        "note": f"시공 불가 (단계 그대로) → {label}: {detail}" if keep_stage else f"시공 불가 → {label}: {detail}",
    })
    wf["history"] = hist
    sd["workflow"] = wf

    if reschedule_date:
        # 스위치가 켜져 있으면 그 방문 날 하나만 새 날로 옮긴다(설계서 2026-11-21 8절 — 꺼져 있으면 지금처럼 통째로).

        schedule = sd.get("schedule") or {}
        construction = schedule.get("construction") or {}
        construction["date"] = reschedule_text_after_fail(
            sd, reschedule_date, getattr(attempt, "started_at", None))
        construction["rescheduled"] = True
        construction["reschedule_reason"] = reason
        schedule["construction"] = construction
        sd["schedule"] = schedule

    order.structured_data = sd
    flag_modified(order, "structured_data")
    sync_erp_flat_columns(order, sd)
    return attempt_id
