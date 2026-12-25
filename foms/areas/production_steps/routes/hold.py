"""orders.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

import copy
from typing import Any

from flask import jsonify, request, session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.production_base.service import defect_write, floor_alarm
from foms.areas.production_base.service.order_write_helpers import (
    _append_hold_history,
    _hold_active,
    _request_hash,
    _scope_hash,
    _transition_error_response,
)
from foms.areas.production_base.service.part_access import (
    HOLD_LEAD_ONLY_MESSAGE,
    RELEASE_LEAD_ONLY_MESSAGE,
)
from foms.areas.production_steps.queries.orders import _audit_production
from foms.areas.production_steps.routes.orders_gates import (
    _idempotency_key,
    _production_steps_edit_required,
)
from foms.areas.production_steps.routes.revert_gate import lead_or_admin_required
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.services.erp_display import _ensure_dict
from foms.services.orders.order_transition_service import (
    TransitionError,
    transition_order,
)
from foms.services.orders.revision import RevisionError
from models import Order


def _defect_replay_data(db: Any, order_id: int, key: str | None) -> dict[str, Any]:
    """같은 열쇠로 다시 온 불량 알리기의 답 — 처음 응답과 같은 꼴(주문 안 기록 · 그 줄 항목 · 수 · 새 표 줄 번호).

    엔진 영수증에는 업무 응답이 없어(``mutation_receipt`` · ``resources``) 지금 값을 다시 읽는다(주문 1 · 줄 1). 처음 요청이 이 표가
    생기기 전이라 줄이 없으면 ``defect_id`` 는 None, ``latest`` 는 마지막 항목이다.
    """
    row = defect_write.find_by_request(db, key)
    order = db.get(Order, order_id)
    production = _ensure_dict(order.structured_data if order else None).get("production")
    defects = production.get("defects") if isinstance(production, dict) else None
    defects = defects if isinstance(defects, list) else []
    defect_id = row.id if row is not None else None
    latest = next((d for d in reversed(defects) if isinstance(d, dict) and defect_id and d.get("defect_id") == defect_id),
                  defects[-1] if defects else None)
    return {"defects": defects, "latest": latest, "total": len(defects), "defect_id": defect_id}


def _mirror_workflow_hold_to_production(order: Order, active: bool, reason: str, user: Any) -> dict[str, Any]:
    """전이기(transitional) dual-write: canonical ``workflow.hold`` 를 legacy ``production.hold`` 배지로 미러.

    HOLD_ORDER/RELEASE_HOLD 전이는 canonical ``workflow.hold`` 축을 소유하지만, STATE-PROD-01
    게이트(:func:`_hold_active` 가 ``production.hold.active`` 를 읽음)와 생산 칸반 배지가 아직
    ``production.hold`` 를 읽는다. 따라서 전이 직후 **같은 tx** 에서 ``production.hold`` 를
    canonical 상태로 동기화해 게이트·배지를 무회귀로 보존한다. ``at`` 은 canonical
    ``workflow.hold.held_at`` 을 그대로 재사용해 두 저장소의 시각을 일치시킨다.

    ponytail: transitional mirror. 완전 통합(``production.hold`` → read-only projection, 게이트
    reader 를 ``workflow.hold`` 로 이관, backfill 마이그레이션)은 후속 packet(SSOT §350) 소관이며
    그때 이 미러를 제거한다. 영구 해법으로 위장하지 말 것.

    :param order: 전이가 ``workflow.hold`` 를 이미 쓴 주문(같은 tx, uncommitted).
    :param active: True 면 보류 활성(HELD), False 면 해제(NONE).
    :param reason: 보류 사유(active 일 때만 의미).
    :param user: 요청 actor(``by_name`` 표기용).
    :return: 미러된 ``production.hold`` dict(응답 body 용).
    """
    sd = copy.deepcopy(_ensure_dict(order.structured_data))
    workflow = sd.get("workflow") if isinstance(sd.get("workflow"), dict) else {}
    wf_hold = workflow.get("hold") if isinstance(workflow.get("hold"), dict) else {}
    production = sd.get("production")
    if not isinstance(production, dict):
        production = {}
        sd["production"] = production
    hold = {
        "active": active,
        "reason": reason if active else "",
        "at": wf_hold.get("held_at") if active else None,
        "by_name": (user.name if user else None) if active else None,
    }
    # 해제 미러 시 초기화 직전 active hold 를 이력에 보존한다(완료 후 사유 소실 방지).
    if not active:
        _append_hold_history(production, user.name if user else None)
    production["hold"] = hold
    order.structured_data = sd
    flag_modified(order, "structured_data")
    return hold


@login_required
@_production_steps_edit_required
@lead_or_admin_required(lambda body: HOLD_LEAD_ONLY_MESSAGE if body.get("active") else RELEASE_LEAD_ONLY_MESSAGE)
def api_production_hold(order_id: int):
    """생산 보류 토글 — canonical HOLD_ORDER/RELEASE_HOLD 전이(STATE-OVERLAY-01).

    body ``{active(bool), reason(str, optional), idempotency_key(optional)}``. active=True 는
    ``HOLD_ORDER``(NONE→HELD), active=False 는 ``RELEASE_HOLD``(HELD→NONE) 전이를
    :func:`transition_order` 로 실행한다 — canonical ``workflow.hold`` 축 소유 + mutation_version++
    + idempotency receipt + legacy ``OrderEvent``(ORDER_HELD/ORDER_HOLD_RELEASED) + 같은 tx
    outbox(HOLD_NOTIFICATION)를 원자 기록한다. 보류는 overlay 라 **main stage
    (erp_stage_code/workflow.stage)는 불변**이며, legacy ``order.status`` 는 projection 규칙
    (ON_HOLD>logistics>main)상 HELD 동안 ``ON_HOLD`` 로 파생된다.

    전이 후 같은 tx 에서 ``production.hold`` 배지를 canonical 상태로 미러한다(전이기 dual-write,
    :func:`_mirror_workflow_hold_to_production`). 해제(active=False) 미러 시에는 초기화 직전의
    active hold 를 ``production.hold_history`` 에 보존한다(완료 후 이력 소실 방지,
    :func:`_append_hold_history` — 전이 게이트 release 경로와 같은 헬퍼). 권한은 생산 팀
    (PRODUCTION_EDIT: 관리자 또는 생산팀, ``can_write_production``). 이미 보류/해제 상태에서 같은 방향을 다시
    호출하면 전이 엔진이 409 로 거부한다(상태 불변). same idempotency_key 재요청은 전이 1회 후
    저장된 응답을 replay 한다.

    :param order_id: 대상 주문 id.
    :return: ``{success, data:{hold}}`` 또는 오류 JSON.
    """
    db = get_db()
    try:
        payload = request.get_json(silent=True) or {}
        active = payload.get("active")
        if not isinstance(active, bool):
            return jsonify({"success": False, "error": "active 값(bool)이 올바르지 않아요."}), 400
        reason_raw = payload.get("reason")
        reason = reason_raw.strip() if isinstance(reason_raw, str) else ""

        order = db.get(Order, order_id)
        if not order or order.status == "DELETED" or order.deleted_at is not None:
            return jsonify({"success": False, "error": "주문을 찾을 수 없어요."}), 404

        user_id = session.get("user_id")
        user = get_user_by_id(user_id)
        command_id = "HOLD_ORDER" if active else "RELEASE_HOLD"
        try:
            result = transition_order(
                db, command_id=command_id, order_id=order_id,
                actor_user_id=user_id,
                expected_from="NONE" if active else "HELD",
                target_value="HELD" if active else "NONE",
                scope_hash=_scope_hash(command_id, order_id),
                request_hash=_request_hash(payload),
                idempotency_key=_idempotency_key(payload),
                reason=reason if active else None,
            )
        except (TransitionError, RevisionError) as exc:
            db.rollback()
            return _transition_error_response(exc)

        if result.replayed:
            hold = _hold_active(_ensure_dict(order.structured_data))[1] or {
                "active": active, "reason": reason if active else "", "at": None, "by_name": None,
            }
        else:
            hold = _mirror_workflow_hold_to_production(order, active, reason, user)
            floor_alarm.note(db, "hold" if active else "hold_released", order_id, user, reason=reason)
        _audit_production(
            order,
            "PRODUCTION_HOLD_SET" if active else "PRODUCTION_HOLD_RELEASED",
            user_id, note=reason or None, extra={"active": bool(active), "reason": reason or None},
        )
        db.commit()
        floor_alarm.flush(db)
        return jsonify({"success": True, "data": {"hold": hold}})
    except Exception as exc:
        db.rollback()
        return jsonify({"success": False, "error": str(exc)}), 500
