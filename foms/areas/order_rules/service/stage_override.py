"""단계를 건너뛰어 옮긴다."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_rules.service.draft_guard import ensure_order_promoted
from foms.areas.order_rules.service.items_construction_gate import (
    close_remaining_items as _close_remaining_items,
    items_gate_blocks,
    items_open_error,
)
from foms.areas.order_rules.service.order_flags import is_erp_order_record
from foms.areas.order_rules.service.policy_constants import STAGE_LABELS
from foms.areas.order_rules.service.stage_moves import (
    MAIN_PIPELINE_CODES,
    STAGE_FORWARD_RANK,
    classify_stage_move,
    current_stage_for_order,
    normalize_main_stage,
    structured_measurement_date,
)
from foms.areas.order_rules.service.sync_columns import sync_erp_flat_columns
from foms.services.datetime_kst import now_utc_naive
from foms.services.order_hold.gate import pass_hold_on_write
from foms.services.order_hold.settle import stay_on_hold
from foms.services.orders.as_axis_read import open_as_status_text
from foms.services.orders.confirm_drawing_gate import effective_drawing_status, stage_override_drawing_warning
from foms.services.orders.stage_override_drawing import reopen_confirmed_drawing as _reopen_confirmed_drawing
from foms.services.production.factory_marks import clear_date_done, clear_factory_marks
from models import Order, OrderEvent


def _reopen_completed_stage_quest(
    sd: dict[str, Any], to_code: str, from_code: str, reason: str, at: str
) -> Optional[str]:
    """앞 단계로 되돌렸을 때 그 단계의 끝난 할 일 하나를 다시 연다.

    그대로 두면 화면에 완료 배지만 있고 승인 단추가 없어 더 나아갈 수 없다. 할 일의 단계는 영문('MEASURE')이나
    한글('실측')로 저장돼 있어 둘 다 찾는다. 끝난 것이 여럿이면 화면과 같은 차례로 가장 최근 하나만 연다.

    ``sd`` 는 겉만 베낀 것이라 ``sd["quests"]`` 는 주문의 원래 목록이다. 원래 목록과 할 일은 고치지 않고 새로 만들어
    넣는다.

    :param sd: ``dict(sd)`` 로 겉만 베낀 structured_data.
    :param to_code: 되돌아간 단계.
    :param from_code: 떠나온 단계(기록으로 남긴다).
    :param reason: 강제로 바꾼 까닭.
    :param at: 바꾼 시각(ISO 글).
    :return: 다시 연 할 일의 단계. 없으면 None.
    """
    aliases = {to_code, STAGE_LABELS.get(to_code, "")} - {""}
    quests = list(sd.get("quests") or [])
    candidates = [
        (i, q) for i, q in enumerate(quests)
        if isinstance(q, dict) and q.get("stage") in aliases
        and str(q.get("status") or "").upper() == "COMPLETED"
    ]
    if not candidates:
        return None
    index, quest = max(
        candidates,
        key=lambda item: str(
            item[1].get("completed_at") or item[1].get("updated_at")
            or item[1].get("created_at") or "1970-01-01T00:00:00"
        ),
    )
    new_quest = {k: v for k, v in quest.items() if k != "completed_at"}
    new_quest.update(
        status="OPEN",
        assignee_approval={},
        team_approvals={},
        updated_at=at,
        reopened_by_override={"at": at, "from_stage": from_code, "reason": reason},
    )
    quests[index] = new_quest
    sd["quests"] = quests
    return to_code


@dataclass(frozen=True)
class _Override:
    """한 번의 강제 변경에 쓰는 값 묶음."""

    from_code: str
    to_code: str
    mode: str
    reason: str
    user_id: Any
    user_name: str


def _checked_override(order: Order, to_stage: str, reason: str, user_id: Any, user_name: str) -> _Override:
    """목표 단계 · 사유 · 지금 단계를 본다. 막히면 ``ValueError`` 에 화면에 보일 글을 담는다."""
    to_code = normalize_main_stage(to_stage)
    if to_code is None or to_code not in MAIN_PIPELINE_CODES:
        raise ValueError(
            "메인 파이프라인 단계만 강제 변경할 수 있습니다. "
            "(AS·삭제는 관리자 권한이 필요합니다.)"
        )
    reason_clean = str(reason or "").strip()
    if not reason_clean:
        raise ValueError("사유를 입력하세요.")
    from_raw = current_stage_for_order(order)
    from_code = normalize_main_stage(from_raw) or str(from_raw or "").strip()
    mode = classify_stage_move(from_code, to_code)
    if mode == "same":
        raise ValueError("현재와 동일한 단계로는 변경할 수 없습니다.")
    return _Override(from_code, to_code, mode, reason_clean, user_id, user_name)


def _close_items_or_block(order: Order, change: _Override, db: Any, close_remaining_items: bool) -> list[str]:
    """남은 제품 시공이 있으면 막거나, 닫기로 했으면 닫고 그 제품 번호를 돌려준다.

    이미 CS · 완료에서 떠나는 변경(완료를 CS 로 되돌리기 따위)은 보지 않는다.
    """
    if not items_gate_blocks(getattr(order, "structured_data", None), change.to_code, current=change.from_code):
        return []
    if not close_remaining_items:
        raise items_open_error(order)
    return _close_remaining_items(
        order, user_id=change.user_id, user_name=change.user_name, reason=change.reason, db=db,
    )


def _undo_later_work(sd: dict[str, Any], change: _Override, at: str) -> dict[str, Any]:
    """되돌아간 단계에서 다시 일할 수 있게 뒤 단계의 끝난 표시를 푼다. 푼 것을 기록에 실을 모양으로 돌려준다.

    남겨 두면 승인 단추도 [제작 완료]도 안 나오는 막다른 길이 된다. 날짜 완료 표시를 남기면 밤 자동 넘김이
    다 끝난 주문으로 본다.
    """
    rank = STAGE_FORWARD_RANK.get(change.to_code, 99)
    undone: dict[str, Any] = {
        "quest_reopened": _reopen_completed_stage_quest(sd, change.to_code, change.from_code, change.reason, at)
    }
    if rank <= STAGE_FORWARD_RANK["PRODUCTION"]:
        undone["factories_reopened"] = clear_factory_marks(sd)
        clear_date_done(sd)
    if rank <= STAGE_FORWARD_RANK["DRAWING"]:
        undone["drawing_reopened"] = _reopen_confirmed_drawing(
            sd, reason=change.reason, user_id=change.user_id, user_name=change.user_name, at=at,
        )
    return undone


def _write_workflow_stage(order: Order, change: _Override) -> dict[str, Any]:
    """ERP 주문의 단계 칸을 쓰고, 되돌리기면 뒤 단계의 끝난 표시를 푼다. 푼 것을 돌려준다.

    겉만 복사하므로 이력 목록은 원래 것을 그대로 가리킨다. ``stage_override`` 표식은 이후 저장 때 실측일
    자동 전진이 사람이 건 되돌리기를 취소하지 못하게 한다.
    """
    sd = getattr(order, "structured_data", None)
    sd = dict(sd) if isinstance(sd, dict) else {}
    wf_raw = sd.get("workflow")
    workflow = dict(wf_raw) if isinstance(wf_raw, dict) else {}
    changed_at = now_utc_naive().isoformat()
    workflow["stage"] = change.to_code
    workflow["stage_updated_at"] = changed_at
    workflow["stage_override"] = {
        "at": changed_at,
        "stage": change.to_code,
        "measurement_date": structured_measurement_date(sd),
    }
    undone = _undo_later_work(sd, change, changed_at) if change.mode == "regress" else {}
    sd["workflow"] = workflow
    order.structured_data = sd
    flag_modified(order, "structured_data")
    sync_erp_flat_columns(order, sd)
    return undone


def _what_changes(order: Order, change: _Override) -> dict[str, Any]:
    """기록에 늘 남기는 값."""
    return {
        "from": change.from_code,
        "to": change.to_code,
        "mode": change.mode,
        "reason": change.reason,
        "manual": True,
        # 덮기 전 상태 글을 남긴다. 단계만 남기면 지워진 AS 표시를 되살릴 근거가 없다
        "from_status": str(getattr(order, "status", None) or "").strip(),
    }


def apply_stage_override(
    *,
    order: Order,
    to_stage: str,
    reason: str,
    user_id: Any,
    db: Any,
    close_remaining_items: bool = False,
    user_name: str = "",
) -> dict[str, Any]:
    """단계와 상태 글만 바꾸고 ``STAGE_OVERRIDE`` 기록을 남긴다. 단계 전이의 뒷일은 부르지 않는다.

    열린 AS 가 걸린 ERP 주문은 단계만 옮기고 상태 글의 AS 표시는 그대로 둔다. 남은 제품 시공이 있는데
    CS · 완료로 보내면 막고, ``close_remaining_items`` 면 남은 제품을 닫고 넘긴다.

    :returns: 기록에 남긴 값(``from`` · ``to`` · ``mode`` · ``reason`` · ``from_status`` 와 있을 때만 싣는 칸들).
    :raises ValueError: 단계나 사유가 맞지 않을 때(화면에 보일 글).
    :raises HoldStop: 보류한 주문인데 아직 고르지 않았거나(409) 고른 대로 할 수 없다(400 · 403).
    """
    ensure_order_promoted(order)
    change = _checked_override(order, to_stage, reason, user_id, user_name)
    items_closed = _close_items_or_block(order, change, db, close_remaining_items)
    pass_hold_on_write(db, order, change.to_code, user_id)  # 보류를 풀 수 있어 상태 글과 문서를 읽기 전에 묻는다
    is_erp = is_erp_order_record(order)
    payload = _what_changes(order, change)
    overlay_kept = open_as_status_text(order) if is_erp else ""
    sd_before = getattr(order, "structured_data", None)
    payload["drawing_status"] = effective_drawing_status(sd_before)
    extras: dict[str, Any] = {
        "drawing_unconfirmed": bool(stage_override_drawing_warning(sd_before, change.to_code)),
        "as_overlay_kept": overlay_kept,
    }
    if not overlay_kept:
        order.status = change.to_code
    undone = _write_workflow_stage(order, change) if is_erp else {}
    stay_on_hold(order)
    extras["quest_reopened"] = undone.get("quest_reopened")
    extras["items_closed"] = items_closed
    extras["factories_reopened"] = undone.get("factories_reopened")
    extras["drawing_reopened"] = bool(undone.get("drawing_reopened"))
    payload.update({name: value for name, value in extras.items() if value})
    db.add(OrderEvent(order_id=order.id, event_type="STAGE_OVERRIDE", payload=payload, created_by_user_id=user_id))
    return payload
