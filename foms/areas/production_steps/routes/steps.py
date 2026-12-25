"""orders.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

import copy
import datetime
from typing import Any

from flask import jsonify, request, session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.production_base.service.factory_home import factory_step_fields
from foms.areas.production_base.service.factory_scope import order_factory_gate
from foms.areas.production_base.service.order_write_helpers import (
    _request_hash,
    _scope_hash,
)
from foms.areas.production_base.service.part_access import (
    can_revert_completed,
    steps_lock,
)
from foms.areas.production_base.service.part_mark_gates import (
    GateRefusal,
    step_cell_gate,
)
from foms.areas.production_base.service.part_marks_query import order_marks
from foms.areas.production_base.service.part_progress import (
    complete_ready,
    step_api_extras,
)
from foms.areas.production_base.service.steps import (
    STEP_VIA_SHEET,
    VIEW_ONLY_STEP_KEYS,
    set_production_step,
)
from foms.areas.production_steps.queries.orders import _audit_production
from foms.areas.production_steps.routes.orders_gates import (
    _idempotency_key,
    _production_steps_edit_required,
)
from foms.areas.production_steps.schemas.orders import _POLICY_PRODUCTION_STEP
from foms.areas.production_base.service.steps import PRODUCTION_STEP_KEYS as _PRODUCTION_STEP_KEYS, normalize_production_steps as _normalize_production_steps
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.services.erp_display import _ensure_dict
from foms.services.orders.drawing_fix import confirm_extras
from foms.services.orders.revision import RevisionError, execute_order_mutation
from models import Order, OrderEvent


@login_required
@_production_steps_edit_required
def api_production_steps(order_id: int):
    """생산 공정 스텝 체크 토글. body {key, done(bool)[, idempotency_key]}.

    최초 접근 시 기본 4단계(cut/edge/assemble/inspect)를 생성한 뒤 해당 key의
    done 상태를 반영한다(체크 시 at=UTC iso, by_name 기록). 스텝 변경은
    execute_order_mutation(REV-00) 경유로 Order.mutation_version++ 와 PRODUCTION_STEP_CHECKED
    OrderEvent 를 한 트랜잭션에 원자 기록한다(JSONB 는 deepcopy+flag_modified). idempotency
    key 를 주면 same-token 재요청은 replay(중복 bump/event 0)한다 — 없으면 dedupe 안 함.
    """
    db = get_db()
    try:
        user = get_user_by_id(session.get("user_id"))
        lock = steps_lock(user)  # 파트 계정 = 도면 카드 동기화만(§15.4 · D53) · 반장 아닌 생산팀 = 못 체크('승인 때 고친 것' 5)
        if lock is not None:
            return jsonify({"success": False, "data": {"code": lock.code}, "error": lock.message}), 403
        payload = request.get_json(silent=True) or {}
        key = payload.get("key")
        done = payload.get("done")
        if key not in _PRODUCTION_STEP_KEYS or not isinstance(done, bool):
            return jsonify({"success": False, "error": "key 또는 done 값이 올바르지 않아요."}), 400
        if key in VIEW_ONLY_STEP_KEYS:  # 엣지는 보기만(사장님 2026-12-10) — 칸에 단추가 없다. 낡은 화면 · 직접 요청만 닿는다
            return jsonify({"success": False, "data": {"code": "STEP_VIEW_ONLY"},
                            "error": "엣지는 보기만 하는 공정이에요. 누르지 않아도 다음 공정으로 넘어가요."}), 403

        order = db.get(Order, order_id)
        if not order or order.status == "DELETED" or order.deleted_at is not None:
            return jsonify({"success": False, "error": "주문을 찾을 수 없어요."}), 404

        user_id = session.get("user_id")
        captured: dict[str, Any] = {}

        def _mutate(sess: Any, orders: list[Order]) -> dict[int, list[str]]:
            o = orders[0]
            sd = copy.deepcopy(_ensure_dict(o.structured_data))
            marks = order_marks(sess, o.id)  # 잠금 아래 — 카드를 쓴 파트는 카드가 기준(§4-2 B5′, +1)
            # 장이 모두 남의 공장인 주문 = 도면 칸과 같은 403(비평 C02 — 반장도 자기 공장만, 섞인 주문은 지금 규칙 · 판결 A)
            gate = order_factory_gate(user, sd) or step_cell_gate(sd, marks, key, done, lead=can_revert_completed(user))
            if gate is not None:
                raise GateRefusal(gate)  # 쓰기 · 이벤트 없음(부르는 쪽이 되감는다)
            name = user.name if user else None
            # 옛 '막힌 도면만 빼고 풀어 쓰기'(2026-11-25 §3-6 ①)는 지웠다 — 켜기는 도면이 1장이라도 있으면 위 문(STEP_PER_SHEET)이 먼저
            # 막아(사장님 2026-11-27) 그 길에 닿는 주문이 없었다. 여기 오는 켜기는 도면 0장 주문뿐이다.
            now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
            steps = set_production_step(sd, key, done, by_name=name, at_iso=now_iso, via=STEP_VIA_SHEET)
            sess.add(OrderEvent(order_id=o.id, event_type="PRODUCTION_STEP_CHECKED", created_by_user_id=user_id,
                                payload={"key": key, "done": done, "domain": "PRODUCTION_DOMAIN",
                                         "action": "PRODUCTION_STEP_CHECKED", "via": STEP_VIA_SHEET, "by_name": name}))
            o.structured_data = sd
            flag_modified(o, "structured_data")
            captured["steps"] = steps
            captured["complete_ready"] = complete_ready(sd, marks)
            captured["extras"] = {**step_api_extras(sd, marks), **factory_step_fields(sd, marks),  # 공장 단추 다시 그리기(섞인 주문만)
                                  **confirm_extras(sd)}  # 막힌 도면이 있으면 확인 창 본문 재료(fix)
            return {o.id: []}

        try:
            execute_order_mutation(
                db,
                actor_user_id=user_id,
                policy_id=_POLICY_PRODUCTION_STEP,
                order_ids=[order_id],
                scope_hash=_scope_hash("PRODUCTION_STEP", order_id),
                request_hash=_request_hash(payload),
                mutation=_mutate,
                idempotency_key=_idempotency_key(payload),
            )
        except RevisionError as exc:
            db.rollback()
            return jsonify({"success": False, "error": str(exc), "code": exc.error_code}), exc.status_code
        except GateRefusal as refusal:  # OTHER_FACTORY(403) · PART_USES_CARDS(+left) · STEP_PER_SHEET · STEP_SET_BY_CARDS
            db.rollback()
            return jsonify(refusal.gate.body()), refusal.gate.status

        _audit_production(order, "PRODUCTION_STEP_CHECKED", user_id,
                          note=f"{key}: {'완료' if done else '해제'}",
                          extra={"step": key, "done": bool(done)})
        db.commit()
        steps = _normalize_production_steps(captured["steps"])  # 옛 주문의 paint 는 응답에서 뺀다(D15)
        done_count = sum(1 for s in steps if s.get("done"))
        # complete_ready = 제작 완료 API 와 같은 한 함수 — 작업 시트 JS 가 [제작 완료] 단추 색을 이 값으로 바꾼다.
        data = {"steps": steps, "done_count": done_count, "total": len(steps),
                "complete_ready": captured["complete_ready"], **captured["extras"]}
        return jsonify({"success": True, "data": data})
    except Exception as exc:
        db.rollback()
        return jsonify({"success": False, "error": str(exc)}), 500
