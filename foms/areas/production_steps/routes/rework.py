"""orders.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

import copy

from flask import jsonify, request, session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.production_base.service import floor_alarm
from foms.areas.production_base.service.date_complete import clear_dates_for_keys
from foms.areas.production_base.service.part_access import REWORK_LEAD_ONLY_MESSAGE
from foms.areas.production_base.service.rework_sheets import (
    ReworkRefusal,
    apply_pick,
    read_pick,
)
from foms.areas.production_steps.queries.orders import (
    _audit_production,
    _drawing_block_response,
)
from foms.areas.production_steps.routes.orders_gates import (
    _production_steps_edit_required,
)
from foms.areas.production_base.service.start_run import mint_current_production_run as _mint_current_production_run
from foms.areas.production_steps.service.hold import _apply_production_hold_gate
from foms.areas.production_steps.routes.revert_gate import lead_or_admin_required
from foms.areas.remake.service.remake_state import remake_block_body
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_display import _ensure_dict
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.orders.admin_override import (
    admin_override_error,
    log_admin_override_denied,
    record_admin_override_event,
    resolve_admin_override,
)
from foms.services.orders.confirm_drawing_gate import revision_in_flight_block
from foms.services.orders.gate_helpers import punch_or_return as _punch_or_return
from foms.services.orders.hold_axis_release import reproject_legacy_status
from foms.services.orders.revision import lock_order_row
from foms.services.orders.state_axes import (
    open_as_outranks_main_status_write,
    read_main_stage,
)
from models import OrderEvent


@login_required
@_production_steps_edit_required
@lead_or_admin_required(REWORK_LEAD_ONLY_MESSAGE)
def api_production_rework(order_id: int):
    """수정 제작 시작 (제작완료 → PRODUCTION 되돌림).

    제작완료(시공/CONSTRUCTION) 상태의 주문을 다시 제작중(PRODUCTION)으로 되돌린다.
    재제작 회차(count)를 누적하고 ``sd['production']['rework']`` 에 활성 표식을 남긴다
    (완료 시 ``api_production_complete`` 가 active=False 로 해제하며 count 는 보존).
    단계 쓰기 뒤 새 회차 current run 을 발급한다(버킷 = 단계 + run → 제작중).
    가드는 start/complete 와 동일 순서: 404 → INVALID_STAGE(제작완료가 아니면 409) →
    보류 게이트(HOLD_ACTIVE / release_hold, via="release_on_rework") → 고른 것(2026-11-28 — 400 REWORK_PICK_REQUIRED ·
    409 DRAWING_NOT_CURRENT · 403 OTHER_FACTORY, :mod:`foms.services.production.rework_sheets`). 고른 도면만 네 파트 미정 · 고른 칸만 끈다.

    :param order_id: 대상 주문 id.
    :param keys: (body) 다시 만들 도면 key 들 — 도면이 1장 이상인 주문은 꼭(한 장 이상).
    :param steps: (body) 다시 할 공정 key 들 — 도면이 0장인 주문은 꼭(한 칸 이상).
    :param reason: (body) 수정 제작 사유(선택, trim). 빈 값 허용.
    :param release_hold: (body) 보류 해제 후 진행 여부(선택, bool).
    :return: ``{success, message, new_status}`` 또는 오류 JSON(에러 키 = message).
    """
    db = get_db()
    try:
        # 첫 조회부터 행 잠금 — 도면·보류 게이트를 잠금 아래 sd 로 판정한다(제작 시작과 같다).
        order = lock_order_row(db, order_id)
        if not order or order.status == "DELETED" or order.deleted_at is not None:
            return jsonify({"success": False, "message": "주문을 찾을 수 없어요."}), 404

        body = request.get_json(silent=True) or {}
        release_hold = body.get("release_hold") is True
        reason_raw = body.get("reason")
        reason = reason_raw.strip() if isinstance(reason_raw, str) else ""

        user_id = session.get("user_id")
        user = get_user_by_id(user_id)

        # 권한 축 판정은 업무 게이트보다 먼저 — 비관리자가 게이트 코드 대신 정확한 오답을 받는다.
        err = admin_override_error(user, body)
        if err is not None:
            log_admin_override_denied(
                db, order_id=order_id, gate=err[0].get_json().get("code"),
                route="erp_orders_production.api_production_rework", user=user)
            return err
        override = resolve_admin_override(user, body)
        punched: list = []
        from_stage = read_main_stage(order)

        blocked = remake_block_body(order, "rework")   # 재시공 열린 주문은 주문 전체를 되돌리지 않는다
        if blocked is not None:
            return jsonify(blocked), 409

        # 전이 전제조건: 제작완료(시공/CONSTRUCTION) 에서만 수정 제작 허용. 레거시 한글 값 포함.
        if order.erp_stage_code not in ("시공", "CONSTRUCTION"):
            if override is None:
                return (
                    jsonify(
                        {
                            "success": False,
                            "code": "INVALID_STAGE",
                            "message": "제작 완료일 때만 수정 제작을 시작할 수 있어요.",
                        }
                    ),
                    409,
                )
            punched.append("INVALID_STAGE")

        sd = _ensure_dict(order.structured_data)

        # 사용자 결정(2026-09-29): 수정 제작도 도면이 수정 중(RETURNED·TRANSFERRED)이면 막는다 —
        # 옛 도면으로 다시 만들지 않게. [제작 시작] (a) 와 같은 판정. 보류 해제(쓰기)보다 먼저 본다.
        drawing_gate = _punch_or_return(
            _drawing_block_response(db, order, sd, revision_in_flight_block),
            "DRAWING_STATUS", override, punched)
        if drawing_gate is not None:
            return drawing_gate

        hold_block, hold_axis_released = _apply_production_hold_gate(
            sd,
            release_hold=release_hold,
            via="release_on_rework",
            order=order,
            user_id=user_id,
            released_by=user.name if user else None,
            db=db,
            actor=user,
        )
        hold_gate = _punch_or_return(hold_block, "HOLD_ACTIVE", override, punched)
        if hold_gate is not None:
            return hold_gate

        # 고른 도면 · 공정(설계서 2026-11-28 §2-3) — 한 장도(한 칸도) 안 고른 요청 · 값 없는 옛 화면은 여기서 400. 관리자 뚫기 대상이
        # 아니다. 보류를 풀며 온 요청이면 그 풀기도 같이 되감는다(아무것도 안 바뀜).
        try:
            pick = read_pick(user, sd, body)
        except ReworkRefusal as refusal:
            db.rollback()
            return jsonify(refusal.body()), refusal.status

        wf = sd.get("workflow") or {}
        wf["stage"] = "PRODUCTION"
        wf["stage_updated_at"] = now_utc_naive().isoformat()
        wf["stage_updated_by"] = user.name if user else "Unknown"

        note = "수정 제작 시작"
        if reason:
            note += f" — {reason}"
        hist = wf.get("history") or []
        hist.append(
            {
                "stage": "PRODUCTION",
                "updated_at": wf["stage_updated_at"],
                "updated_by": wf["stage_updated_by"],
                "note": note,
            }
        )
        wf["history"] = hist
        sd["workflow"] = wf

        production = sd.get("production")
        if not isinstance(production, dict):
            production = {}
            sd["production"] = production
        prev_rework = production.get("rework")
        prev_count = prev_rework.get("count") if isinstance(prev_rework, dict) else 0
        count = (prev_count or 0) + 1
        production["rework"] = {
            "active": True,
            "reason": reason,
            "count": count,
            "at": now_utc_naive().isoformat(),
            "by_name": user.name if user else None,
            **pick.record(),
        }
        # 고른 도면만 네 파트 미정 · 고른 칸만 끔 · 공장 완료 표지는 고른 도면이 있는 공장만 지움(서비스 한 곳 — rework_sheets)
        apply_pick(db, order, sd, pick, user, count=count)
        # 날짜 나눔 주문(설계서 2026-12-17 §7): 고른 도면이 든 날 표시만 · 공정을 골랐으면(도면 없는 주문) 모든 날 표시를 지운다
        clear_dates_for_keys(sd, pick.keys if pick.entries else None)

        order.structured_data = copy.deepcopy(sd)
        flag_modified(order, "structured_data")
        # 열린 AS(접수 · 처리 중)가 걸린 주문은 단계만 생산으로 옮기고 status 의 AS 표시는 둔다(STATE-AS-01).
        if not open_as_outranks_main_status_write(order, "PRODUCTION"):
            order.status = "PRODUCTION"
        if hold_axis_released:
            reproject_legacy_status(order)  # 보류 축을 풀었으니 ON_HOLD 대신 축에서 다시 계산(사장님 답 76)
        sync_erp_flat_columns(order, sd)
        # 버킷 = 단계 + run: 새 회차 run 을 열어야 보드가 제작중으로 잡는다(있으면 멱등 skip).
        _mint_current_production_run(db, order_id, sd)

        db.add(
            OrderEvent(
                order_id=order_id,
                event_type="PRODUCTION_REWORK_STARTED",
                payload={
                    "reason": reason,
                    "count": count,
                    "domain": "PRODUCTION_DOMAIN",
                    "action": "PRODUCTION_REWORK_STARTED",
                    **pick.event_extra(),
                },
                created_by_user_id=user_id,
            )
        )
        _audit_production(order, "PRODUCTION_REWORK_STARTED", user_id,
                          note=reason or None, extra={"reason": reason or None, "count": count, **pick.record()})
        if override is not None and punched:
            record_admin_override_event(
                db, order, override=override, gates=punched,
                route="erp_orders_production.api_production_rework", axis="MAIN",
                from_value=from_stage, to_value="PRODUCTION")
        floor_alarm.note(db, "rework", order_id, user, **pick.alarm())
        db.commit()
        floor_alarm.flush(db)
        return jsonify(
            {"success": True, "message": pick.message(), "new_status": order.status}
        )
    except Exception as exc:
        db.rollback()
        return jsonify({"success": False, "message": str(exc)}), 500
