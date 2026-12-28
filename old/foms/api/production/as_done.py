"""AS 생산 완료 API(2026-12-22 생산 탭 'AS' 묶음 줄 [AS 생산 완료] · [취소]).

``POST /api/orders/<id>/production/as-done`` — 몸 ``{done: bool}``. 본문은 서비스 한 곳
(:func:`foms.services.production.as_production_done.set_as_production_done` — AS 기록에 ``production`` 한 줄). 이 모듈은
로그인 · 쓰기 문 · 몸 읽기 · 감사 · 대시보드 캐시만 맡는다(공장마다 제작 완료 ``factory_done.py`` 와 같은 꼴).

* 문: 앞문 = 제작 완료와 같은 정책(매니페스트 두 곳 — ``PRODUCTION_EDIT`` · CSRF), 처리기 = 생산 쓰기 사람
  (:func:`~foms.services.production.write_access.can_write_production`). 완료 취소도 같은 사람이면 된다. AS 주문이 아니면 409 ``NOT_AS``.
* 응답 ``{success, data: {as_done, changed}, error}`` · 거절 ``{success: false, data: {code}, error: 글}``.
"""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from db import get_db
# 감사는 지금 [제작 완료]와 같은 길(_audit_production → log_access) — 공장 완료 API 와 같은 이웃 모듈 읽기.
from foms.api.production.orders import _audit_production
from foms.api.production.lang_reply import register as _register_reply_lang
from foms.services.common.dashboard_cache import DASHBOARD_FAMILY_PRODUCTION, invalidate_order_dashboard_families
from foms.services.orders.revision import RevisionError
from foms.services.orders.schedule_row_kind import is_as_status
from foms.services.production.as_production_done import set_as_production_done
from foms.services.production.write_access import PRODUCTION_WRITE_DENIED_MESSAGE, can_write_production
from models import Order

erp_orders_as_done_bp = Blueprint("erp_orders_as_done", __name__, url_prefix="/api/orders")
# 영어 보기(2026-12-03 §4-3): 태블릿이 부르는 생산 API 라 안내 · 거절 글을 누른 계정 언어로(공장 완료 API 와 같은 고리).
_register_reply_lang(erp_orders_as_done_bp)

AS_PRODUCTION_DONE_ACTION = "AS_PRODUCTION_DONE"
AS_PRODUCTION_UNDONE_ACTION = "AS_PRODUCTION_UNDONE"


def _fail(status: int, code: str, message: str):
    return jsonify({"success": False, "data": {"code": code}, "error": message}), status


@erp_orders_as_done_bp.route("/<int:order_id>/production/as-done", methods=["POST"])
def api_production_as_done(order_id: int):
    """AS 주문 생산 완료 · 완료 취소 — AS 기록에 한 줄을 쌓고 지금 상태를 돌려준다(같은 값이면 쓰지 않는다)."""
    user = getattr(g, "current_user", None)  # before_request(_set_current_user) — 비활성 · 끊긴 세션은 이미 비웠다
    if user is None:
        return _fail(401, "AUTH_REQUIRED", "다시 로그인해 주세요.")
    if not can_write_production(user):
        return _fail(403, "FORBIDDEN", PRODUCTION_WRITE_DENIED_MESSAGE)
    done = (request.get_json(silent=True) or {}).get("done")
    if not isinstance(done, bool):
        return _fail(400, "BAD_REQUEST", "완료 값이 올바르지 않아요.")
    db = get_db()
    order = (db.query(Order).filter(Order.id == order_id, Order.deleted_at.is_(None))
             .populate_existing().with_for_update().one_or_none())
    if order is None:
        db.rollback()
        return _fail(404, "NOT_FOUND", "주문을 찾을 수 없어요.")
    if not is_as_status(order):
        db.rollback()
        return _fail(409, "NOT_AS", "AS 주문이 아니에요. 화면을 다시 불러와 주세요.")
    try:
        result = set_as_production_done(db, order, user, done)
    except RevisionError as exc:
        db.rollback()
        return _fail(getattr(exc, "status_code", 409), getattr(exc, "error_code", "CONFLICT"), "저장하지 못했어요. 화면을 다시 불러와 주세요.")
    if result["changed"]:
        _audit_production(order, AS_PRODUCTION_DONE_ACTION if done else AS_PRODUCTION_UNDONE_ACTION, getattr(user, "id", None),
                          note="AS 생산 완료" if done else "AS 생산 완료 취소")
    db.commit()
    if result["changed"]:
        invalidate_order_dashboard_families(order, extra=(DASHBOARD_FAMILY_PRODUCTION,))
    return jsonify({"success": True, "data": result, "error": None})
