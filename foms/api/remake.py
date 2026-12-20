"""재시공(장 하나만 다시 만들기) JSON API — 설계서 ``docs/specs/2026-12-16-remake-one-item_SPEC.md`` §4.

스위치 ``FOMS_REMAKE_ENABLED`` 가 꺼지면 모든 경로가 404 다(다른 기능은 지금과 같다). 응답은 ``{"success", "data", "error"}``,
막힘은 ``code`` 를 함께 싣는다(화면이 갈라 읽는다). 쓰기는 공용 CSRF · Origin 가드와 매니페스트 정책 뒤에 있고, 처리기가 권한을
한 번 더 본다. 같은 ``Idempotency-Key`` 로 다시 보내면 쓰기 없이 같은 결과를 낸다. 알림은 커밋 뒤에 보내고, 실패해도 쓰기는 그대로다.

| 경로 | 권한 |
|---|---|
| ``GET  /api/orders/<id>/remake/form`` | 시공 권한(배정은 정책 CONSTRUCTION_ASSIGNED) |
| ``POST /api/orders/<id>/remake/photos`` | 같음 — 올린 시공 첨부 번호를 확인만 한다(쓰기 없음) |
| ``POST /api/orders/<id>/remake`` | 같음 — [재시공 접수] |
| ``POST /api/orders/<id>/remake/cancel`` | 같음 — 잘못 접수한 건 취소(도면팀이 정하기 전만) |
| ``POST /api/orders/<id>/remake/decide`` | 도면팀 [수정 시작] 권한 |
| ``POST /api/orders/<id>/remake/make`` | 생산 쓰기 권한 |
| ``POST /api/orders/<id>/remake/visit`` | 출고 쓰기 권한 |
| ``POST /api/installer-pay/remake-line`` | 회계 · 관리자 |
"""
from __future__ import annotations

import hashlib
import json
import logging
from typing import Any, Callable, Optional

from flask import Blueprint, abort, g, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from db import get_db
from foms.services.common.dashboard_cache import invalidate_order_dashboard_families
from foms.services.erp_permissions import can_act_construction, can_edit_shipment
from foms.services.erp_display import _ensure_dict
from foms.services.installer_pay import live_cache
from foms.services.notifications import remake_notice
from foms.services.notifications.installer_notices import added_names, notify_installer_assigned
from foms.services.orders import remake_service as svc
from foms.services.orders import remake_state as rs
from foms.services.orders.drawing_fix_transfer import can_fix_production_drawing
from foms.services.orders.item_construction_done import item_lines
from foms.services.orders.revision import RevisionError
from foms.services.production.write_access import can_write_production
from foms.services.settlement_channel_access import is_accounting_or_admin
# 감사 원장 기록 — web 층을 거치지 않고 서비스 층 함수를 바로 쓴다(foms.web.auth.log_access 와 같은 함수).
from foms.services.security_log_writer import record_security_log as log_access
from models import Order, OrderAttachment

logger = logging.getLogger(__name__)

remake_api_bp = Blueprint("remake_api", __name__)

_NOT_FOUND = "주문을 찾을 수 없습니다."
_FORBIDDEN = "이 일을 할 권한이 없습니다."
_SAVE_FAILED = "저장하지 못했습니다. 잠시 뒤 다시 해 주세요."
_PHOTO_BAD = "시공 사진만 붙일 수 있습니다. 사진을 다시 올려 주세요."


@remake_api_bp.before_request
def _switch_gate():
    if not rs.enabled():
        abort(404)


def _fail(status: int, code: str, message: str):
    return jsonify({"success": False, "data": None, "code": code, "error": message, "message": message}), status


def _ok(data: Any):
    response = jsonify({"success": True, "data": data, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, 200


def _body() -> dict:
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


def _idem(body: dict) -> Optional[str]:
    key = request.headers.get("Idempotency-Key") or body.get("idempotency_key")
    key = str(key).strip() if key is not None else ""
    return key[:64] or None


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _req_hash(body: dict) -> str:
    return _hash(json.dumps({k: v for k, v in body.items() if k != "idempotency_key"},
                            sort_keys=True, ensure_ascii=False, default=str))


def _live_order(db: Any, order_id: int) -> Optional[Order]:
    order = db.get(Order, order_id)
    if order is None or order.status == "DELETED" or order.deleted_at is not None:
        return None
    return order


def cycle_view(sd: Any) -> Optional[dict]:
    """화면에 내는 지금 건(닫힌 건이어도) — 없으면 None."""
    cycle = rs.current_cycle(sd)
    if cycle is None:
        return None
    return {"cycle_id": cycle.get("cycle_id"), "no": cycle.get("no"), "status": cycle.get("status"),
            "open": cycle.get("status") in rs.OPEN_STATUSES, "reason": cycle.get("reason"),
            "decided_reason": cycle.get("decided_reason"), "route": cycle.get("route"),
            "items": [{"ref": i.get("ref"), "name": i.get("name"), "spec": i.get("spec")}
                      for i in cycle.get("items") or [] if isinstance(i, dict)],
            "note": cycle.get("note") or "", "photo_ids": list(cycle.get("photo_ids") or []),
            "visit": dict(cycle.get("visit") or {}), "pay": dict(cycle.get("pay") or {}),
            "revisit_ready": rs.revisit_ready(cycle)}


def _run(order_id: int, command: str, allowed: Callable[[Any, Order], bool],
         call: Callable[..., Any], notice: Optional[Callable[[Any, Order, dict], Optional[str]]] = None,
         after: Optional[Callable[[Any, Order, dict], None]] = None, **kwargs: Any):
    """쓰기 공통 — 401 · 404 · 403 · 400 · 409 · 500, 커밋 뒤 알림."""
    user = getattr(g, "current_user", None)
    if user is None:
        return _fail(401, "AUTH_REQUIRED", "다시 로그인해 주세요.")
    db = get_db()
    order = _live_order(db, order_id)
    if order is None:
        return _fail(404, "NOT_FOUND", _NOT_FOUND)
    if not allowed(user, order):
        return _fail(403, "FORBIDDEN", _FORBIDDEN)
    body = _body()
    before = rs.current_cycle(_ensure_dict(order.structured_data)) or {}
    before_status = before.get("status")
    try:
        result = call(db, order_id=order_id, actor_user_id=int(user.id),
                      scope_hash=_hash(f"{command}:{order_id}"), request_hash=_req_hash(body),
                      idempotency_key=_idem(body), **kwargs)
        db.commit()
        live_cache.drop()   # 재시공 줄은 시공비 달 어디든 들어갈 수 있다
    except svc.RemakeError as exc:
        db.rollback()
        return _fail(exc.status_code, exc.code, exc.message)
    except RevisionError as exc:
        db.rollback()
        return _fail(int(getattr(exc, "status_code", 409)), str(getattr(exc, "error_code", "REVISION_ERROR")), str(exc))
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[REMAKE] %s order %s failed", command, order_id)
        return _fail(500, "SAVE_FAILED", _SAVE_FAILED)
    log_access(f"재시공 {command} 주문 {order_id}", int(user.id), action=command, target_type="order",
               target_id=order_id, detail={"replayed": bool(result.replayed)})
    order = db.get(Order, order_id)
    sd = _ensure_dict(order.structured_data)
    view = cycle_view(sd)
    try:
        invalidate_order_dashboard_families(order)
    except Exception:  # noqa: BLE001 - 캐시 지우기 실패는 쓰기와 무관
        logger.warning("[REMAKE] cache invalidate failed", exc_info=True)
    if notice is not None and view is not None and not result.replayed and view.get("status") != before_status:
        kind = notice(user, order, view)
        if kind:
            remake_notice.notify(db, order, kind, no=int(view.get("no") or 0),
                                 items=[i.get("name") for i in view["items"]], actor_user_id=int(user.id))
    if after is not None and not result.replayed:
        after(user, order, before)
    return _ok({"remake": view, "replayed": bool(result.replayed),
                "mutation_version": int(order.mutation_version or 0)})


def _installer(user: Any, order: Order) -> bool:
    return can_act_construction(user)


def _drawing(user: Any, order: Order) -> bool:
    return can_fix_production_drawing(user, order)


def _factory(user: Any, order: Order) -> bool:
    return can_write_production(user)


def _shipment(user: Any, order: Order) -> bool:
    return can_edit_shipment(user)


def _accounting(user: Any, order: Order) -> bool:
    return getattr(user, "partner_org_id", None) is None and is_accounting_or_admin(user)


def _photo_ids(db: Any, order_id: int, raw: Any) -> Optional[list[int]]:
    """이 주문의 시공 첨부(category=construction)만 받는다 — 하나라도 아니면 None."""
    ids: list[int] = []
    for value in raw if isinstance(raw, list) else []:
        try:
            att_id = int(value)
        except (TypeError, ValueError):
            return None
        att = db.get(OrderAttachment, att_id)
        if att is None or att.order_id != order_id or (att.category or "") != "construction":
            return None
        ids.append(att_id)
    return list(dict.fromkeys(ids))


# --------------------------------------------------------------------------- #
# 기사님
# --------------------------------------------------------------------------- #
@remake_api_bp.route("/api/orders/<int:order_id>/remake/form", methods=["GET"])
def api_remake_form(order_id: int):
    """[재시공 접수] 창 자료 — 장 목록 · 까닭 목록 · 지금 건 · 다음 회차."""
    user = getattr(g, "current_user", None)
    if user is None:
        return _fail(401, "AUTH_REQUIRED", "다시 로그인해 주세요.")
    db = get_db()
    order = _live_order(db, order_id)
    if order is None:
        return _fail(404, "NOT_FOUND", _NOT_FOUND)
    if not _installer(user, order):
        return _fail(403, "FORBIDDEN", _FORBIDDEN)
    sd = _ensure_dict(order.structured_data)
    raw = sd.get("items") if isinstance(sd.get("items"), list) else []
    items = []
    for line in item_lines(sd):
        item = raw[line.index] if line.index < len(raw) and isinstance(raw[line.index], dict) else {}
        items.append({"ref": line.ref, "name": line.name, "quantity": item.get("quantity"),
                      "spec": svc.item_spec_text(item)})
    return _ok({"order_id": order_id, "items": items, "reasons": list(rs.REASONS),
                "next_no": rs.cycle_no(sd), "remake": cycle_view(sd)})


@remake_api_bp.route("/api/orders/<int:order_id>/remake/photos", methods=["POST"])
def api_remake_photos(order_id: int):
    """올린 시공 사진(첨부 번호)이 이 주문 것인지 확인만 한다 — 접수 때 ``photo_ids`` 로 다시 보낸다."""
    user = getattr(g, "current_user", None)
    if user is None:
        return _fail(401, "AUTH_REQUIRED", "다시 로그인해 주세요.")
    db = get_db()
    order = _live_order(db, order_id)
    if order is None:
        return _fail(404, "NOT_FOUND", _NOT_FOUND)
    if not _installer(user, order):
        return _fail(403, "FORBIDDEN", _FORBIDDEN)
    ids = _photo_ids(db, order_id, _body().get("photo_ids"))
    if ids is None:
        return _fail(400, "REMAKE_PHOTO_BAD", _PHOTO_BAD)
    log_access(f"재시공 사진 확인 주문 {order_id}", int(user.id), action="REMAKE_PHOTOS", target_type="order",
               target_id=order_id, detail={"count": len(ids)})
    return _ok({"photo_ids": ids})


def _registered(user: Any, order: Order, view: dict) -> str:
    return remake_notice.TYPE_REGISTERED


@remake_api_bp.route("/api/orders/<int:order_id>/remake", methods=["POST"])
def api_remake_register(order_id: int):
    """[재시공 접수] — 장 · 까닭 필수(400), 시공 단계 아님 · 열린 건 · 열린 AS · 보류면 409."""
    body = _body()
    user = getattr(g, "current_user", None)
    if user is None:   # 로그인 확인이 사진 번호 검사보다 먼저 — 남의 첨부 번호를 떠보지 못하게
        return _fail(401, "AUTH_REQUIRED", "다시 로그인해 주세요.")
    if not can_act_construction(user):
        return _fail(403, "FORBIDDEN", _FORBIDDEN)
    ids = _photo_ids(get_db(), order_id, body.get("photo_ids") or [])
    if ids is None:
        return _fail(400, "REMAKE_PHOTO_BAD", _PHOTO_BAD)
    refs = body.get("item_refs") if isinstance(body.get("item_refs"), list) else []
    return _run(order_id, "REMAKE_REGISTER", _installer, svc.register_remake, notice=_registered,
                actor_name=str(getattr(user, "name", "") or ""), item_refs=[str(r) for r in refs],
                reason=str(body.get("reason") or ""), note=str(body.get("note") or ""), photo_ids=ids,
                rest_installed=bool(body.get("rest_installed", True)))


def _cancelled(user: Any, order: Order, before: dict) -> None:
    if before:
        remake_notice.notify_cancelled(get_db(), order, no=int(before.get("no") or 0),
                                       items=[i.get("name") for i in before.get("items") or [] if isinstance(i, dict)])


@remake_api_bp.route("/api/orders/<int:order_id>/remake/cancel", methods=["POST"])
def api_remake_cancel(order_id: int):
    """잘못 접수한 [재시공 접수] 취소(사장님 2026-12-21 "재시공 접수 취소 및 as접수 할 수 있게").

    도면팀이 아직 안 정한 건(접수됨)만 받는다 — 도면 고치기 · 공장이 시작한 건은 409(사무실이 정리한다).
    취소하면 접수 때 닫은 방문 줄이 되살아나고, 화면은 이어서 [AS 접수] 창을 연다.
    """
    user = getattr(g, "current_user", None)
    if user is None:
        return _fail(401, "AUTH_REQUIRED", "다시 로그인해 주세요.")
    order = _live_order(get_db(), order_id)
    if order is not None:
        cycle = rs.open_cycle(_ensure_dict(order.structured_data))
        if cycle is None:
            return _fail(409, "REMAKE_NOT_OPEN", "취소할 재시공 접수가 없습니다. 화면을 새로 고쳐 주세요.")
        if cycle.get("status") != rs.RECEIVED:
            return _fail(409, "REMAKE_DECIDED", "도면팀이 이미 처리를 시작해 여기서 취소할 수 없습니다. 사무실에 말해 주세요.")
    note = str(_body().get("note") or "잘못 접수 — AS 로 다시 접수").strip()
    return _run(order_id, "REMAKE_CANCEL", _installer, svc.cancel_remake, after=_cancelled, note=note)


def _decided(user: Any, order: Order, view: dict) -> Optional[str]:
    return remake_notice.TYPE_TO_FACTORY if view.get("status") == rs.TO_FACTORY else None


@remake_api_bp.route("/api/orders/<int:order_id>/remake/decide", methods=["POST"])
def api_remake_decide(order_id: int):
    """도면팀 두 단추 — ``route`` = ``factory``(도면 그대로 공장으로) | ``fix``(이 장 도면 고치기)."""
    body = _body()
    return _run(order_id, "REMAKE_DECIDE", _drawing, svc.decide_remake, notice=_decided,
                route=str(body.get("route") or ""), decided_reason=body.get("decided_reason"))


def _made(user: Any, order: Order, view: dict) -> Optional[str]:
    return remake_notice.TYPE_MADE if view.get("status") == rs.MADE else None


@remake_api_bp.route("/api/orders/<int:order_id>/remake/make", methods=["POST"])
def api_remake_make(order_id: int):
    """공장 두 단추 — ``step`` = ``start``(제작 시작) | ``done``(제작 완료). 순서가 틀리면 409."""
    return _run(order_id, "REMAKE_MAKE", _factory, svc.make_remake, notice=_made,
                step=str(_body().get("step") or ""))


def _push_new_visit_workers(user: Any, order: Order, before: dict) -> None:
    """재방문 [저장] 뒤 — 이번에 새로 들어간 기사님 폰에만 배정 푸시(12-17 사장님 '재방문도 푸시')."""
    cycle = rs.current_cycle(_ensure_dict(order.structured_data)) or {}
    old = (before.get("visit") or {}).get("workers") or []
    new = (cycle.get("visit") or {}).get("workers") or []
    try:
        notify_installer_assigned(get_db(), order, added_names(old, new), actor_user_id=int(user.id))
    except Exception:  # noqa: BLE001 - 알림 실패가 저장을 되돌리지 않는다
        logger.warning("[REMAKE] visit installer push failed", exc_info=True)


@remake_api_bp.route("/api/orders/<int:order_id>/remake/visit", methods=["POST"])
def api_remake_visit(order_id: int):
    """출고 [저장] — 재방문 날짜(필수) · 시간 · 시공자. 접수 때부터 언제든 잡는다."""
    body = _body()
    workers = body.get("workers") if isinstance(body.get("workers"), list) else []
    user = getattr(g, "current_user", None)
    return _run(order_id, "REMAKE_VISIT", _shipment, svc.set_remake_visit, after=_push_new_visit_workers,
                actor_name=str(getattr(user, "name", "") or ""), date=str(body.get("date") or ""),
                time=str(body.get("time") or ""), workers=[str(w) for w in workers])


@remake_api_bp.route("/api/installer-pay/remake-line", methods=["POST"])
def api_remake_pay_line():
    """정산 [정하기] — ``{order_id, cycle_id, amount}``. 닫힌 건도 정할 수 있다."""
    body = _body()
    try:
        target = int(body.get("order_id"))
    except (TypeError, ValueError):
        return _fail(400, "ORDER_REQUIRED", "주문 번호가 필요합니다.")
    user = getattr(g, "current_user", None)
    amount = body.get("amount")
    return _run(target, "REMAKE_PAY", _accounting, svc.set_remake_pay, actor_name=str(getattr(user, "name", "") or ""),
                cycle_id=str(body.get("cycle_id") or ""), amount=amount)


__all__ = ["remake_api_bp", "cycle_view"]
