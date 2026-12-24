"""생산 '불량' 탭 [처리했어요] · [처리 취소] API(설계서 ``docs/specs/2026-12-01-production-defect-board_SPEC.md`` §4-1 · §4-2 · §4-3 · §6,
②단계 — 사장님 답 131 "누르면 흐리게" · 140 "흐린 줄에 늘 [처리 취소]" · 142 "반장 누구나 · 관리자").

``POST /api/orders/<id>/production/defects/<defect_id>/resolve`` — 몸 ``{done: true | false}``(true = [처리했어요], false = [처리 취소]).
응답 ``{success, data: {defect: {id, resolved, by, at, at_label}}, error}`` · 거절 ``{success: false, data: {code}, error: 글}``
(생산 파트 표시 · 펜 기록 API 와 같은 꼴).

* 문: 스위치(``FOMS_PRODUCTION_DEFECT_BOARD`` 꺼짐 = 404 ``DISABLED`` — 화면에 단추가 없다) → 로그인(401) → 생산 쓰기 사람(403
  ``FORBIDDEN`` — 앞문 정책 ``PRODUCTION_EDIT`` 과 같은 함수, 매니페스트 두 곳) → 반장 · 관리자(403 ``RESOLVE_FORBIDDEN`` —
  :func:`~foms.services.production.defect_board.can_resolve`, 어느 공장 불량이든 · 처리한 사람이 아니어도 · 시간 제한 없이).
* 줄: 그 주문의 그 줄만 ``FOR UPDATE`` 로 잠가 고친다(주문 줄은 잠그지 않는다 · 주문 버전 그대로). '불량' 탭에 보이는 줄만
  (살아 있는 주문 · 생산 단계에서 지운 '취소' 주문 — :func:`~foms.services.production.defect_board_read.visible_orders`), 없는 줄 ·
  다른 주문 주소 · 휴지통 주문 줄은 404 ``DEFECT_NOT_FOUND``.
* 같은 누름 두 번 · 두 사람이 동시에: 이미 그 상태면 200 + 지금 값(사건 · 감사 0 — 먼저 잠근 쪽만 적힌다).
* 바뀌면 사건 한 줄(:mod:`~foms.services.production.defect_write`) + 감사 한 줄(``_audit_production`` → ``log_access``, 같은 tx).
* API 층은 웹 층을 부르지 않는다(레이어 래칫) — 로그인은 ``g.current_user``.
"""

from __future__ import annotations

from typing import Any

from flask import Blueprint, g, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from db import get_db
# 감사는 다른 생산 쓰기와 같은 길(_audit_production → log_access: 대신 로그인 · 같은 tx · SAVEPOINT). 같은 생산 API 꾸러미 안 이웃
# 모듈(factory_done 과 같은 꼴).
from foms.api.production.orders import _audit_production
from foms.services.production import defect_write
from foms.services.production.defect_board import board_on, can_resolve
from foms.services.production.defect_board_read import resolved_view, visible_orders
from foms.services.production.write_access import PRODUCTION_WRITE_DENIED_MESSAGE, can_write_production
from models import Order, ProductionDefect

erp_orders_production_defects_bp = Blueprint("erp_orders_production_defects", __name__, url_prefix="/api/orders")

#: 거절 글(설계서 §4-3 — 해요체 한 문장)
DISABLED_MESSAGE = "지금은 불량 처리를 쓸 수 없어요."
RESOLVE_FORBIDDEN_MESSAGE = "불량 처리는 반장과 관리자만 할 수 있어요."
NOT_FOUND_MESSAGE = "불량 기록을 찾을 수 없어요. [다시 받기]를 눌러 주세요."
BAD_REQUEST_MESSAGE = "처리 값이 올바르지 않아요."
SAVE_FAILED_MESSAGE = "처리하지 못했어요. 잠시 뒤 다시 눌러 주세요."


def _fail(status: int, code: str, message: str):
    return jsonify({"success": False, "data": {"code": code}, "error": message}), status


def _defect_body(row: ProductionDefect) -> dict[str, Any]:
    """응답 줄 값 — ``at`` 은 UTC naive ISO, ``at_label`` 은 화면 글("12/1 16:20", 한국 시각 — 탭 줄과 같은 함수)."""
    shown = resolved_view(row)
    return {"id": int(row.id), "resolved": shown is not None, "by": shown["by"] if shown else None,
            "at": row.resolved_at.isoformat() if shown else None, "at_label": shown["at_label"] if shown else None}


def _locked_line(db: Any, order_id: int, defect_id: int) -> Any:
    """그 주문의 그 줄과 주문 — 불량 줄만 ``FOR UPDATE``(주문 줄은 잠그지 않는다). 탭에 안 보이는 줄 · 없는 줄은 None.

    두 사람이 동시에 누르면 나중 사람이 여기서 기다렸다가 먼저 사람이 커밋한 값을 읽는다(PG READ COMMITTED — 이미 처리됨 = 사건 0).
    """
    return (db.query(ProductionDefect, Order).join(Order, Order.id == ProductionDefect.order_id)
            .filter(ProductionDefect.id == defect_id, ProductionDefect.order_id == order_id, visible_orders())
            .with_for_update(of=ProductionDefect).one_or_none())


@erp_orders_production_defects_bp.route("/<int:order_id>/production/defects/<int:defect_id>/resolve", methods=["POST"])
def api_production_defect_resolve(order_id: int, defect_id: int):
    """[처리했어요](``done: true``) · [처리 취소](``done: false``) — 그 불량 줄의 처리 표시만 쓰거나 비운다."""
    if not board_on():
        return _fail(404, "DISABLED", DISABLED_MESSAGE)
    user = getattr(g, "current_user", None)  # before_request(_set_current_user) — 비활성 · 끊긴 세션은 이미 비웠다
    if user is None:
        return _fail(401, "AUTH_REQUIRED", "로그인이 필요해요.")
    if not can_write_production(user):
        return _fail(403, "FORBIDDEN", PRODUCTION_WRITE_DENIED_MESSAGE)
    if not can_resolve(user):
        return _fail(403, "RESOLVE_FORBIDDEN", RESOLVE_FORBIDDEN_MESSAGE)
    body = request.get_json(silent=True)
    done = body.get("done") if isinstance(body, dict) else None
    if not isinstance(done, bool):
        return _fail(400, "BAD_REQUEST", BAD_REQUEST_MESSAGE)
    db = get_db()
    try:
        found = _locked_line(db, order_id, defect_id)
        if found is None:
            db.rollback()
            return _fail(404, "DEFECT_NOT_FOUND", NOT_FOUND_MESSAGE)
        row, order = found
        if defect_write.resolve(db, row, user, done):
            kind = defect_write.RESOLVED_EVENT if done else defect_write.UNRESOLVED_EVENT
            _audit_production(order, kind, user.id, note=row.reason, extra={"defect_id": int(row.id), "reason": row.reason})
        data = {"defect": _defect_body(row)}
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        return _fail(500, "SAVE_FAILED", SAVE_FAILED_MESSAGE)
    return jsonify({"success": True, "data": data, "error": None})


__all__ = ["api_production_defect_resolve", "erp_orders_production_defects_bp"]
