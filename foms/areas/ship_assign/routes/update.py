"""출고 칸 저장 주소(시공자 · 상차지 · 시간 · AS 메모)."""

from __future__ import annotations

import logging
from typing import Any

from flask import jsonify, request

from foms.areas.ship_assign.queries.orders import find_active_order
from foms.areas.ship_assign.routes.guards import expected_version, shipment_edit_gate
from foms.areas.ship_assign.service.after_save import answer_data, run_after_save
from foms.areas.ship_assign.service.save_order import save_order
from foms.areas.ship_assign.service.save_request import (
    SaveRefused,
    SaveRequest,
    check_payload,
    take_main_row,
)
from foms.core.auth import login_required, role_required
from foms.core.db import get_db
from foms.services.erp_permissions import shipment_edit_required
from foms.services.orders.revision import RevisionError

logger = logging.getLogger("foms.api.shipment.settings")


def _refuse(status: int, message: str, code: str):
    """저장 API 거절 응답(``{success, data, error}`` + 화면 글 ``message`` · ``code``)."""
    return jsonify({"success": False, "data": None, "error": message, "message": message, "code": code}), status


def _resulting_version(result: Any) -> int | None:
    return (result.body.get("resources") or [{}])[0].get("resulting_version")


def _saved_answer(result: Any, version: int | None, details: dict[str, Any]):
    """저장 성공 답. 이 저장 앞뒤의 판 번호와 영수증 뒤에 ``details`` 를 잇는다."""
    own = _resulting_version(result)  # 묶인 AS 를 맞추며 더 오르기 전의 번호
    resp = jsonify({"success": True, "data": {
        "version": version,
        "base_version": own - 1 if own is not None else None,
        "mutation_receipt": result.read_receipt_id,
        **details,
    }})
    resp.headers["Cache-Control"] = "private, no-store"
    return resp


def _read_body(user: Any) -> tuple[Any, int | None, bool]:
    """``(본문, 화면이 보던 판 번호, 본 시공자 줄인가)``. 받을 수 없는 모양이면 ``SaveRefused``."""
    payload = request.get_json(silent=True) or {}
    check_payload(payload, user)
    version = expected_version(payload)
    return payload, version, take_main_row(payload)


@login_required
@shipment_edit_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def api_erp_shipment_update(order_id: int):
    """주문 하나의 출고 칸을 저장한다. 보낸 칸만 바뀐다. 시공팀은 볼 수만 있다.

    본문에 담는 칸: ``site_extra`` · ``construction_time`` · ``construction_workers``(이름 목록) · ``item_workers``(``{참조: [이름]}``) ·
    ``item_load``(``{참조: 1|2|12}``, 12 = 두 곳) · ``as_note`` · ``as_seq`` · ``main_row``(본 시공자 줄). 참조는 품목 uid 나 ``idx:<자리>``.
    ``If-Match`` 헤더나 ``settings_version`` 으로 판 번호를 견주고, 같은 ``Idempotency-Key`` 로 다시 보내면 고치지도 알리지도 않는다.

    Returns:
        ``{success, data: {version, base_version, mutation_receipt, …}}``(나머지 칸은 ``answer_data``). 모양 틀림 400 · 권한 없음 403 · 주문 없음 404 ·
        판 번호 어긋남 409 · 받을 수 없는 값 422 · 그 밖 500.
    """
    user, denied = shipment_edit_gate()
    if denied is not None:
        return denied
    try:
        payload, version, main_row = _read_body(user)
    except SaveRefused as err:
        return _refuse(err.status, err.message, err.code)
    db = get_db()
    order = find_active_order(db, order_id)
    if not order:
        return jsonify({"success": False, "message": "주문을 찾을 수 없습니다."}), 404

    save = SaveRequest(
        order_id=order_id,
        payload=payload,
        main_row=main_row,
        actor_id=getattr(user, "id", None),
        actor_name=str(getattr(user, "name", "") or "").strip(),
        expected_version=version,
        idempotency_key=(request.headers.get("Idempotency-Key") or "").strip() or None,
    )
    try:
        result, saved = save_order(db, order, save)
        db.commit()
    except RevisionError as err:
        db.rollback()
        return _refuse(err.status_code, str(err), err.error_code)
    except SaveRefused as err:
        db.rollback()
        return _refuse(err.status, err.message, err.code)
    except Exception as exc:
        db.rollback()
        logger.exception("[ERP_SHIPMENT] 업데이트 오류: %s", exc)
        return jsonify({"success": False, "message": "출고 내용을 저장하지 못했습니다. 잠시 뒤 다시 해 주세요."}), 500

    version = _resulting_version(result)
    if not result.replayed:
        version = run_after_save(db, order, save, saved, version)
    return _saved_answer(result, version, answer_data(db, order, save, saved, replayed=result.replayed))


#: 옛 주소 이름마다 부를 새 함수.
NEW_VIEWS = {
    "erp_shipment.api_erp_shipment_update": api_erp_shipment_update,
}
