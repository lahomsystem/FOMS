"""orders.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

import copy
import datetime
from typing import Any

from flask import jsonify, request, session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.production_base.service import defect_write, floor_alarm
from foms.areas.production_base.service import production_defect_notice as defect_notice
from foms.areas.production_base.service.defect_board import (
    request_key as _defect_request_key,
)
from foms.areas.production_base.service.order_write_helpers import (
    _request_hash,
    _scope_hash,
)
from foms.areas.production_base.service.part_mark_gates import GateRefusal
from foms.areas.production_steps.queries.orders import _audit_production
from foms.areas.production_steps.routes.hold import _defect_replay_data
from foms.areas.production_steps.routes.orders_gates import (
    _POLICY_PRODUCTION_DEFECT,
    _PRODUCTION_DEFECTS_CAP,
    _idempotency_key,
    _production_steps_edit_required,
)
from foms.areas.production_steps.service.orders import _PRODUCTION_DEFECT_REASONS
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.core.notify import invalidate_badge_cache_for_user_ids
from foms.services.erp_display import _ensure_dict
from foms.services.orders.revision import RevisionError, execute_order_mutation
from models import Order, OrderEvent


@login_required
@_production_steps_edit_required
def api_production_defect(order_id: int):
    """생산 불량 보고. body {reason, memo?, attachment_id?}.

    memo · attachment_id 는 알리기 창 스위치(``FOMS_PRODUCTION_DEFECT_EXTRA``)를 켰을 때만 받는다(꺼짐에 오면 400 DISABLED) — 새 표 줄에만
    쓰고 사건 · 감사에는 has_memo · has_photo 만 싣는다. 첨부는 주문 잠금 아래에서 검사한다(설계서 2026-12-01 불량 모아 보기 §4-1 · §4-3).
    알림 스위치(``FOMS_PRODUCTION_DEFECT_NOTIFY``)를 켰으면 그 주문 영업 담당 · 관리자에게 알림 줄 하나(커밋 전) + 종 · 폰(커밋 뒤) —
    같은 열쇠로 다시 온 요청은 알림을 또 만들지 않는다(같은 설계서 §5).

    reason 은 화이트리스트(_PRODUCTION_DEFECT_REASONS)로 검증한다. 통과 시
    sd['production']['defects'] 에 {reason, at(UTC iso), by_name} 를 append 하고
    최근 _PRODUCTION_DEFECTS_CAP(20)건만 유지한다. defect 보고는 execute_order_mutation(REV-00)
    경유로 Order.mutation_version++ 와 PRODUCTION_DEFECT_REPORTED OrderEvent 를 한 트랜잭션에
    원자 기록한다(JSONB 는 deepcopy+flag_modified). idempotency key 를 주면 same-token 재요청은
    replay(중복 bump/event 0)한다 — 없으면 dedupe 안 함.

    :param order_id: 대상 주문 id.
    :return: {success, data:{defects, latest, total}} 또는 오류 JSON.
    """
    db = get_db()
    try:
        payload = request.get_json(silent=True) or {}
        reason = payload.get("reason")
        if reason not in _PRODUCTION_DEFECT_REASONS:
            return jsonify({"success": False, "error": "불량 사유 값이 올바르지 않아요."}), 400
        extra, refused = defect_write.read_extra(payload)  # ③ 메모 · 사진(스위치 꺼짐에 오면 400 — 설계서 2026-12-01 §4-1)
        if refused is not None:
            return jsonify(refused.body()), refused.status

        order = db.get(Order, order_id)
        if not order or order.status == "DELETED" or order.deleted_at is not None:
            return jsonify({"success": False, "error": "주문을 찾을 수 없어요."}), 404

        user = get_user_by_id(session.get("user_id"))
        user_id = session.get("user_id")
        idem_key = _idempotency_key(payload)
        defect_key = _defect_request_key(user_id, idem_key)  # 같은 요청이 다시 오면 새 표 줄을 찾는 열쇠(열쇠 없는 옛 요청은 None)
        captured: dict[str, Any] = {}

        def _mutate(sess: Any, orders: list[Order]) -> dict[int, list[str]]:
            o = orders[0]
            sd = copy.deepcopy(_ensure_dict(o.structured_data))
            production = sd.get("production")
            if not isinstance(production, dict):
                production = {}
                sd["production"] = production
            defects = production.get("defects")
            if not isinstance(defects, list):
                defects = []
            photo_refused = defect_write.photo_gate(sess, o.id, extra.attachment_id, user_id)  # 잠금 아래 — 쓰기 · 사건 없음
            if photo_refused is not None:
                raise GateRefusal(photo_refused)
            now = datetime.datetime.now(datetime.timezone.utc)
            row = defect_write.record(sess, o, user, reason, defect_key, now.replace(tzinfo=None), extra)  # 새 표 한 줄(§3-4 의 1)
            entry = {"reason": reason, "at": now.isoformat(), "by_name": (user.name if user else None), "defect_id": row.id}
            defects.append(entry)
            if len(defects) > _PRODUCTION_DEFECTS_CAP:
                defects = defects[-_PRODUCTION_DEFECTS_CAP:]
            production["defects"] = defects
            o.structured_data = sd
            flag_modified(o, "structured_data")
            event = OrderEvent(
                order_id=o.id,
                event_type="PRODUCTION_DEFECT_REPORTED",
                payload={
                    "reason": reason,
                    "domain": "PRODUCTION_DOMAIN",
                    "action": "PRODUCTION_DEFECT_REPORTED",
                    "defect_id": row.id,
                    **extra.flags(),  # has_memo · has_photo 만(메모 글은 안 싣는다 — §3-4)
                },
                created_by_user_id=user_id,
            )
            sess.add(event)
            defect_write.link_event(sess, row, event)  # 사건 번호를 줄에 — 사건 줄은 다시 고치지 않는다
            captured.update(defects=defects, entry=entry, defect_id=row.id)
            floor_alarm.note(sess, "defect", o.id, user, label=reason)
            return {o.id: []}

        try:
            result = execute_order_mutation(
                db,
                actor_user_id=user_id,
                policy_id=_POLICY_PRODUCTION_DEFECT,
                order_ids=[order_id],
                scope_hash=_scope_hash("PRODUCTION_DEFECT", order_id),
                request_hash=_request_hash(payload),
                mutation=_mutate,
                idempotency_key=idem_key,
            )
        except RevisionError as exc:
            db.rollback()
            return jsonify({"success": False, "error": str(exc), "code": exc.error_code}), exc.status_code
        except GateRefusal as refusal:  # PHOTO_BAD(남의 주문 · 다른 분류 · 지운 · 남이 올린 · 이미 붙은 첨부)
            db.rollback()
            return jsonify(refusal.gate.body()), refusal.gate.status
        if result.replayed:  # 같은 열쇠로 다시 옴 — 줄 · 사건 · 감사 · 알람 0, 처음 줄 번호 그대로(설계서 §4-2)
            db.rollback()
            return jsonify({"success": True, "data": _defect_replay_data(db, order_id, defect_key)})

        _audit_production(order, "PRODUCTION_DEFECT_REPORTED", user_id,
                          note=reason, extra={"reason": reason, **extra.flags()})
        notice = defect_notice.prepare(db, order, user, reason)  # ④ 알림 줄 + 받는 사람 상태(스위치 꺼짐 = None · 쿼리 0)
        db.commit()
        floor_alarm.flush(db)
        defect_notice.announce(db, notice, invalidate_badge_cache_for_user_ids)  # 커밋 뒤 종 배지 · 폰 · 종 숫자 실시간
        defects = captured["defects"]
        return jsonify({"success": True, "data": {"defects": defects, "latest": captured["entry"], "total": len(defects),
                                                  "defect_id": captured["defect_id"]}})
    except Exception as exc:
        db.rollback()
        return jsonify({"success": False, "error": str(exc)}), 500
