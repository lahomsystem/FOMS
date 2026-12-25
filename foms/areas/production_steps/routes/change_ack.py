"""orders.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from flask import jsonify, request, session
from sqlalchemy.exc import IntegrityError

from foms.areas.production_steps.queries.orders import (
    _audit_production,
    _record_immutable_ack_receipt,
)
from foms.areas.production_steps.routes.orders_gates import (
    _idempotency_key,
    _production_change_ack_required,
)
from foms.areas.production_steps.schemas.orders import _POLICY_PRODUCTION_ACK
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.orders.gate_helpers import (
    idempotency_receipt_exists as _idempotency_receipt_exists,
)
from models import Order, OrderEvent


@login_required
@_production_change_ack_required
def api_production_change_ack(order_id: int):
    """생산 변경 확인(ack). 카드/시트 변경 스트립·묘비 [확인] 버튼이 호출한다.

    **Order 불변**(structured_data·상태·mutation_version 무변경) — ``PRODUCTION_CHANGE_ACK``
    OrderEvent 1건과 (idempotency key 가 있으면) REV-00 receipt 1건만 기록한다. 이 ack 시각이
    변경 감지 윈도를 리셋하므로 이후 대시보드 재조회 시 해당 주문의 변경 스트립이 사라진다.
    **삭제(취소)된 주문에도 허용**한다 — 묘비 카드 확인용이라 존재 여부만 확인한다.

    **idempotent**: body/헤더 idempotency key 를 주면 same-token 재요청은 event/receipt 를
    재기록하지 않고 저장 응답을 replay 한다(event 0). key 가 없으면 dedupe 하지 않는다(레거시
    묘비 재확인·매 요청 기록 — 기존 동작 보존).

    권한: 생산 화면을 보는 사람 모두(관리자 · CS · 회계 · 영업 · 생산 · 도면 · 시공 · 출고, ``can_ack_production_change``,
    문지기 정책 PRODUCTION_ACK). ack 는 "사람마다" 남기는 확인 기록이라 주문을 바꾸는 쓰기(관리자 · 생산팀)보다 넓다 —
    PC 보기 전용에서도 누른다(설계서 2026-11-21-production-pc-viewer §13 결정 5). 조회 전용 · 팀 없음 · 협력사는 403.

    :param order_id: 대상 주문 id.
    :return: ``{success, data:{order_id}}`` 또는 오류 JSON.
    """
    db = get_db()
    try:
        order = db.get(Order, order_id)
        if order is None:
            return jsonify({"success": False, "message": "주문을 찾을 수 없어요."}), 404

        body = request.get_json(silent=True) or {}
        idem_key = _idempotency_key(body)
        user_id = session.get("user_id")
        response_body = {"success": True, "data": {"order_id": order_id}}

        # idempotent: 같은 token 재요청은 event/receipt 재기록 없이 저장 응답을 replay 한다.
        if _idempotency_receipt_exists(db, user_id, _POLICY_PRODUCTION_ACK, idem_key):
            return jsonify(response_body)

        payload = {"source": "tablet_kanban"}
        if order.deleted_at is not None:
            # 묘비 확인: 이 삭제 시점을 마커로 고정한다(시계 비교 없이 동등성으로 판정).
            # 복구 후 재삭제되면 deleted_at 값이 달라져 묘비가 다시 나타난다(의도된 동작).
            payload["deleted_at"] = str(order.deleted_at)
        db.add(
            OrderEvent(
                order_id=order_id,
                event_type="PRODUCTION_CHANGE_ACK",
                payload=payload,
                created_by_user_id=user_id,
            )
        )

        # Order 는 건드리지 않는다(version bump 없음) — receipt 만 same-token idempotency 를 건다.
        if idem_key is not None:
            try:
                _record_immutable_ack_receipt(db, user_id, order_id, idem_key, body, response_body)
            except IntegrityError:
                db.rollback()  # 동시 same-token → event/receipt 0, replay 로 수렴.
                return jsonify(response_body)
        _audit_production(order, "PRODUCTION_CHANGE_ACKNOWLEDGED", user_id,
                          extra={"source": "tablet_kanban"})
        db.commit()
        return jsonify(response_body)
    except Exception as exc:
        db.rollback()
        return jsonify({"success": False, "message": str(exc)}), 500
