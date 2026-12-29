"""제작 시작 · 완료 · 보류 · 취소 API 가 함께 쓰는 막힘 판정과 저장 도우미."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.production_base.service.part_mark_gates import (
    DRAWING_REVISING,
    REVISING_MESSAGE,
)
from foms.areas.production_base.service.part_progress import complete_block_body
from foms.core.clock import now_utc_naive
from foms.services.order_hold.access import enabled as asks_before_moving
from foms.services.orders.drawing_fix import (
    blocked,
    complete_blocked,
    per_drawing_numbers,
)
from foms.services.orders.erp_policy_quests import check_quest_approvals_complete
from foms.services.orders.hold_axis_release import release_hold_axis_in_sd
from foms.services.orders.order_transition_service import (
    StageConflictError,
    get_command,
)
from models import OrderEvent, ProductionRun

#: 해제된 보류 기록을 남기는 최대 수.
PRODUCTION_HOLD_HISTORY_CAP = 20


def append_hold_history(production: dict[str, Any], released_by: str | None) -> None:
    """보류를 풀기 직전, 걸려 있던 보류를 ``production['hold_history']`` 에 남긴다. 완료 뒤에도 보류한 까닭을 볼 수 있어야 한다.

    최근 ``PRODUCTION_HOLD_HISTORY_CAP`` 건만 둔다. 걸린 보류가 없으면 아무것도 하지 않는다. ``production`` 은 부르는 쪽이
    deepcopy 한 사본이어야 하고, 보류를 비우는 것은 부르는 쪽이 이 함수 뒤에 한다.
    """
    hold = production.get("hold")
    if not (isinstance(hold, dict) and hold.get("active")):
        return
    history = production.get("hold_history")
    if not isinstance(history, list):
        history = []
    history.append(
        {
            "reason": hold.get("reason") or "",
            "at": hold.get("at"),
            "released_at": now_utc_naive().isoformat(),
            "released_by": released_by,
        }
    )
    if len(history) > PRODUCTION_HOLD_HISTORY_CAP:
        history = history[-PRODUCTION_HOLD_HISTORY_CAP:]
    production["hold_history"] = history


def scope_hash(command_id: str, order_id: int) -> str:
    """전이 범위의 sha256(영수증 저장용)."""
    return hashlib.sha256(f"{command_id}:{order_id}".encode("utf-8")).hexdigest()


def request_hash(body: dict[str, Any]) -> str:
    """요청 내용의 sha256. 같은 키로 다른 내용을 보낸 것을 알아챈다."""
    canonical = json.dumps(body, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def replay_from(command_id: str, from_stage: Any, replay: bool) -> Any:
    """전이 엔진에 넘길 ``expected_from``. 같은 키로 다시 보낸 요청이면 그 명령의 출발 단계, 아니면 지금 단계다.

    엔진은 영수증보다 "이 단계에서 나갈 수 있나"를 먼저 본다. 이미 단계를 옮긴 요청이 다시 오면 지금 단계로는 ``INVALID_TRANSITION``
    이 나므로 출발 단계를 넘겨 그 검사를 지나게 한다. 영수증이 그사이 지워졌어도 엔진이 잠금 아래에서 단계를 다시 확인해 막는다.
    """
    return get_command(command_id).from_values[0] if replay else from_stage


def hold_active(sd: dict[str, Any]) -> tuple[bool, dict[str, Any] | None]:
    """(보류 중인지, 보류 dict)."""
    production = sd.get("production")
    hold = production.get("hold") if isinstance(production, dict) else None
    if isinstance(hold, dict):
        return bool(hold.get("active")), hold
    return False, None


def hold_block_response(sd: dict[str, Any], release_hold: bool):
    """보류 중이고 ``release_hold`` 가 아니면 409 ``HOLD_ACTIVE`` 응답, 아니면 None.

    주문 보류 기능이 켜져 있으면 막지 않는다. 단계를 옮기기 바로 앞에서 보류한 채 넘길지 묻는다(``order_hold/gate.py``).
    """
    active, hold = hold_active(sd)
    if not active or release_hold or asks_before_moving():
        return None
    message = "보류 중인 주문이에요."
    reason = hold.get("reason")
    if reason:
        message += f" (사유: {reason})"
    return {"success": False, "code": "HOLD_ACTIVE", "message": message, "hold": hold}, 409


def revising_block_response(sd: dict[str, Any]):
    """도면을 고치는 중이면 409 ``DRAWING_REVISING`` 응답, 아니면 None. 새 도면이 와야 풀리고 ``release_hold`` 로는 풀 수 없다.

    도면 하나라도 고치는 중이면 제작 완료를 막는다. 도면별로 막혔으면 응답에 ``numbers``(막힌 도면 번호)를 싣는다.
    """
    block = blocked(sd)
    if block.whole:
        return {"success": False, "code": DRAWING_REVISING, "message": REVISING_MESSAGE}, 409
    if not complete_blocked(sd, block=block):
        return None
    return {"success": False, "code": DRAWING_REVISING, "message": REVISING_MESSAGE,
                    "numbers": per_drawing_numbers(sd, block=block)}, 409


def stage_quest_block(sd: dict[str, Any], stage_code: str, stage_label: str, *, require_quest: bool = False):
    """지금 단계의 승인(quest)이 있는데 끝나지 않았으면 409 ``QUEST_INCOMPLETE``, 아니면 None.

    승인 기록이 아예 없는 옛 주문은 막히지 않게 통과시킨다. ``require_quest=True`` 면 그것도 409 로 막고 ``reason`` 에
    ``QUEST_MISSING`` 을 싣는다. 화면의 승인 단추가 기록을 만들고 전이까지 하므로 막다른 길은 아니다.
    """
    quests = sd.get("quests")
    has_stage_quest = isinstance(quests, list) and any(
        isinstance(q, dict) and q.get("stage") in (stage_code, stage_label) for q in quests
    )
    if not has_stage_quest:
        if not require_quest:
            return None
        _complete, missing = check_quest_approvals_complete(sd, stage_code)
        return (
            {
                "success": False, "code": "QUEST_INCOMPLETE", "reason": "QUEST_MISSING",
                "message": f"{stage_label} 승인이 먼저 필요해요.", "missing_teams": missing,
            },
            409,
        )
    for stage in (stage_code, stage_label):
        complete, _missing = check_quest_approvals_complete(sd, stage)
        if complete:
            return None
    _complete, missing = check_quest_approvals_complete(sd, stage_code)
    return (
        {
            "success": False, "code": "QUEST_INCOMPLETE",
            "message": "필수 승인이 완료되지 않아 다음 단계로 넘길 수 없어요.", "missing_teams": missing,
        },
        409,
    )


def steps_incomplete_block(sd: dict[str, Any], marks: list[Any]):
    """검수까지 끝나지 않았으면 409 ``STEPS_INCOMPLETE`` 응답, 끝났으면 None.

    판정과 글은 작업 시트 단추 · 일반 단계 쓰기와 같은 :func:`complete_block_body` 를 쓴다.
    """
    body = complete_block_body(sd, marks)
    return None if body is None else (body, 409)


def transition_error_response(exc: Exception):
    """전이 엔진의 예외를 JSON 오류 응답으로 바꾼다. 단계가 맞지 않으면 ``INVALID_STAGE``."""
    code = "INVALID_STAGE" if isinstance(exc, StageConflictError) else getattr(exc, "error_code", "TRANSITION_ERROR")
    status = getattr(exc, "status_code", 409)
    return {"success": False, "code": code, "message": str(exc)}, status


def is_rework_completion(sd: dict[str, Any]) -> bool:
    """수정 제작 중인 주문의 완료인지. 완료할 때 수정 제작 표시를 끄고 다시 만든 표식을 남기려고 본다."""
    production = sd.get("production") if isinstance(sd.get("production"), dict) else None
    rework = production.get("rework") if isinstance(production, dict) else None
    return bool(isinstance(rework, dict) and rework.get("active"))


def release_hold_in_sd(sd: dict[str, Any], db: Any, order: Any, user_id: Any, via: str | None,
                        released_by: str | None = None) -> bool:
    """보류를 풀며 진행하는 네 동작(제작 시작 · 제작 완료 · 수정 제작 · 제작 시작 취소)이 함께 쓰는 보류 해제. 같은 트랜잭션에서 한다.

    ``production.hold`` 와 주문 진행 쪽 보류 ``workflow.hold`` 를 함께 푼다. 주문 진행 쪽 보류를 이번에 풀었으면 True 를 주고, 그때 부르는 쪽은
    ``sd`` 를 주문에 다시 넣은 뒤 ``reproject_legacy_status`` 로 ``order.status`` 를 다시 계산해야 한다.

    ``via`` 가 있으면 ``PRODUCTION_HOLD_TOGGLED`` 사건을 남긴다. 제작 시작 취소는 제 사건에 이미 적으므로 None 을 넘긴다.
    현장 알람은 부르는 쪽이 보낸다.
    """
    production = sd.get("production")
    if not isinstance(production, dict):
        production = {}
        sd["production"] = production
    append_hold_history(production, released_by)
    production["hold"] = {"active": False, "reason": "", "at": None, "by_name": None}
    if via is not None:
        db.add(OrderEvent(
            order_id=order.id, event_type="PRODUCTION_HOLD_TOGGLED",
            payload={"active": False, "reason": "", "via": via,
                     "domain": "PRODUCTION_DOMAIN", "action": "PRODUCTION_HOLD_TOGGLED"},
            created_by_user_id=user_id,
        ))
    return release_hold_axis_in_sd(sd, order, actor_user_id=user_id)


def current_production_run(db: Any, order_id: int) -> ProductionRun | None:
    """주문의 지금 작업 회차(없으면 None)."""
    return (
        db.query(ProductionRun)
        .filter(ProductionRun.order_id == order_id, ProductionRun.is_current.is_(True))
        .first()
    )


def close_current_production_run(db: Any, order_id: int) -> None:
    """진행 중인 지금 회차를 완료로 닫는다. 없으면 아무것도 하지 않는다."""
    run = current_production_run(db, order_id)
    if run is None:
        return
    run.status = "COMPLETED"
    run.is_current = False


def supersede_production_run(run: ProductionRun | None) -> Any:
    """제작 시작 취소로 회차를 SUPERSEDED 로 닫고 그 id 를 준다(없으면 None). 닫으면 주문이 제작 대기로 돌아간다.

    부르는 쪽이 잠금 아래에서 읽은 회차를 넘긴다.
    """
    if run is None:
        return None
    run.status = "SUPERSEDED"
    run.is_current = False
    return run.id


def merge_event_payload(db: Any, event_id: Any, extra: dict[str, Any]) -> None:
    """전이가 만든 사건의 payload 에 옛 화면이 읽는 표시 값을 더한다(같은 키는 덮어쓴다). ``event_id`` 가 None 이면 아무것도 하지 않는다."""
    if not event_id:
        return
    event = db.get(OrderEvent, event_id)
    if event is None:
        return
    payload = dict(event.payload or {})
    payload.update(extra)
    event.payload = payload
    flag_modified(event, "payload")


def enrich_production_completed_event(db: Any, event_id: Any, is_rework: bool) -> None:
    """``PRODUCTION_COMPLETED`` 사건의 payload 에 옛 화면이 읽는 표시 값과 수정 제작 표식을 더한다."""
    extra: dict[str, Any] = {
        "domain": "PRODUCTION_DOMAIN", "action": "PRODUCTION_COMPLETED",
        "target": "workflow.stage", "before": "PRODUCTION", "after": "CONSTRUCTION",
        "change_method": "API", "source_screen": "erp_production_dashboard",
        "reason": "제작 완료 (시공 대기)",
    }
    if is_rework:
        extra["rework"] = True
    merge_event_payload(db, event_id, extra)
