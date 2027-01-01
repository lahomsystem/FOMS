"""재시공 접수 · 판단 · 제작 · 재방문 · 정산을 받는 주소."""

from __future__ import annotations

import hashlib
import json
import logging
from typing import Any, Callable, Optional

from flask import request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.production_base.service.write_access import can_write_production
from foms.areas.remake.routes.answers import Answer, Refusal, answers_refusals, ok
from foms.areas.remake.schemas.remake_notice import (
    TYPE_MADE,
    TYPE_REGISTERED,
    TYPE_TO_FACTORY,
)
from foms.areas.remake.service import (
    remake_notice,
    remake_service as svc,
    remake_state as rs,
)
from foms.core.auth import current_user, is_accounting_or_admin, log_access
from foms.core.db import get_db
from foms.core.order_doc import RevisionError, read_doc
from foms.core.cache import invalidate_order_dashboard_families
from foms.services.erp_permissions import can_act_construction, can_edit_shipment
from foms.services.installer_pay import live_cache
from foms.services.notifications.installer_notices import (
    added_names,
    notify_installer_assigned,
)
from foms.services.orders.drawing_fix_transfer import can_fix_production_drawing
from foms.services.orders.item_construction_done import item_lines
from models import Order, OrderAttachment

logger = logging.getLogger(__name__)
_FORBIDDEN = "이 일을 할 권한이 없습니다."
_SAVE_FAILED = "저장하지 못했습니다. 잠시 뒤 다시 해 주세요."
_PHOTO_BAD = "시공 사진만 붙일 수 있습니다. 사진을 다시 올려 주세요."

#: 이 사람이 이 주문에 이 일을 할 수 있는가.
Allowed = Callable[[Any, Order], bool]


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


def _signed_in() -> Any:
    user = current_user()
    if user is None:
        raise Refusal(401, "AUTH_REQUIRED", "다시 로그인해 주세요.")
    return user


def _live_order(db: Any, order_id: int) -> Optional[Order]:
    order = db.get(Order, order_id)
    if order is None or order.status == "DELETED" or order.deleted_at is not None:
        return None
    return order


def _target(order_id: int, allowed: Allowed) -> tuple[Any, Order]:
    """로그인한 사람과 그 사람이 다룰 수 있는 주문. 아니면 401 · 404 · 403 차례로 거절한다."""
    user = _signed_in()
    order = _live_order(get_db(), order_id)
    if order is None:
        raise Refusal(404, "NOT_FOUND", "주문을 찾을 수 없습니다.")
    if not allowed(user, order):
        raise Refusal(403, "FORBIDDEN", _FORBIDDEN)
    return user, order


def cycle_view(sd: Any) -> Optional[dict]:
    """화면에 내는 지금 건(닫힌 건이어도 낸다). 없으면 None."""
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


def _save(user: Any, order_id: int, command: str, call: Callable[..., Any], values: dict[str, Any]) -> Any:
    """명령 하나를 저장한다. 순서가 틀렸거나 저장하지 못하면 되돌리고 거절한다."""
    db = get_db()
    body = _body()
    try:
        result = call(db, order_id=order_id, actor_user_id=int(user.id),
                      scope_hash=_hash(f"{command}:{order_id}"), request_hash=_req_hash(body),
                      idempotency_key=_idem(body), **values)
        db.commit()
        live_cache.drop()  # 재시공 줄은 어느 달 시공비에든 들어갈 수 있다.
    except svc.RemakeError as exc:
        db.rollback()
        raise Refusal(exc.status_code, exc.code, exc.message) from exc
    except RevisionError as exc:
        db.rollback()
        raise Refusal(exc.status_code, exc.error_code, str(exc)) from exc
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("[REMAKE] %s order %s failed", command, order_id)
        raise Refusal(500, "SAVE_FAILED", _SAVE_FAILED) from exc
    return result


def _forget_dashboards(order: Order) -> None:
    try:
        invalidate_order_dashboard_families(order)
    except Exception:  # noqa: BLE001 — 현황판 캐시를 못 지워도 저장은 이미 끝났다.
        logger.warning("[REMAKE] cache invalidate failed", exc_info=True)


def _run(order_id: int, command: str, allowed: Allowed, call: Callable[..., Any], *,
         notice: Optional[Callable[[dict], Optional[str]]] = None,
         after: Optional[Callable[[Any, Order, dict], None]] = None, **values: Any) -> Answer:
    """쓰기 공통. 저장한 뒤 기록과 알림을 남기고 지금 건을 돌려준다.

    ``notice`` 는 상태가 바뀌었을 때 보낼 알림 종류를, ``after`` 는 그 밖의 뒷일을 맡는다.
    같은 요청이 다시 온 것이면 둘 다 부르지 않는다.
    """
    user, order = _target(order_id, allowed)
    before = rs.current_cycle(read_doc(order.structured_data)) or {}
    result = _save(user, order_id, command, call, values)
    log_access(f"재시공 {command} 주문 {order_id}", int(user.id), action=command, target_type="order",
               target_id=order_id, detail={"replayed": bool(result.replayed)})
    db = get_db()
    order = db.get(Order, order_id)
    view = cycle_view(read_doc(order.structured_data))
    _forget_dashboards(order)
    if not result.replayed:
        changed = view is not None and view["status"] != before.get("status")
        kind = notice(view) if notice is not None and changed else None
        if kind:
            remake_notice.notify(db, order, kind, no=int(view["no"] or 0),
                                 items=[i["name"] for i in view["items"]], actor_user_id=int(user.id))
        if after is not None:
            after(user, order, before)
    return ok({"remake": view, "replayed": bool(result.replayed),
               "mutation_version": int(order.mutation_version or 0)})


def _installer(user: Any, _order: Order) -> bool:
    return can_act_construction(user)


def _factory(user: Any, _order: Order) -> bool:
    return can_write_production(user)


def _shipment(user: Any, _order: Order) -> bool:
    return can_edit_shipment(user)


def _accounting(user: Any, _order: Order) -> bool:
    return getattr(user, "partner_org_id", None) is None and is_accounting_or_admin(user)


def _photo_ids(order_id: int, raw: Any) -> list[int]:
    """이 주문의 시공 첨부(category=construction) 번호만 받는다. 하나라도 아니면 거절한다."""
    ids: list[int] = []
    for value in raw if isinstance(raw, list) else []:
        try:
            number = int(value)
        except (TypeError, ValueError) as exc:
            raise Refusal(400, "REMAKE_PHOTO_BAD", _PHOTO_BAD) from exc
        att = get_db().get(OrderAttachment, number)
        if att is None or att.order_id != order_id or (att.category or "") != "construction":
            raise Refusal(400, "REMAKE_PHOTO_BAD", _PHOTO_BAD)
        ids.append(number)
    return list(dict.fromkeys(ids))


def _name(user: Any) -> str:
    return str(getattr(user, "name", "") or "")


@answers_refusals
def api_remake_form(order_id: int) -> Answer:
    """[재시공 접수] 창에 보일 장 목록 · 까닭 목록 · 지금 건 · 다음 회차."""
    _user, order = _target(order_id, _installer)
    sd = read_doc(order.structured_data)
    raw = sd.get("items") if isinstance(sd.get("items"), list) else []
    items = []
    for line in item_lines(sd):
        item = raw[line.index] if line.index < len(raw) and isinstance(raw[line.index], dict) else {}
        items.append({"ref": line.ref, "name": line.name, "quantity": item.get("quantity"),
                      "spec": svc.item_spec_text(item)})
    return ok({"order_id": order_id, "items": items, "reasons": list(rs.REASONS),
               "next_no": rs.cycle_no(sd), "remake": cycle_view(sd)})


@answers_refusals
def api_remake_photos(order_id: int) -> Answer:
    """올린 시공 사진이 이 주문 것인지 확인만 한다. 접수할 때 ``photo_ids`` 로 다시 보낸다."""
    user, _order = _target(order_id, _installer)
    ids = _photo_ids(order_id, _body().get("photo_ids"))
    log_access(f"재시공 사진 확인 주문 {order_id}", int(user.id), action="REMAKE_PHOTOS", target_type="order",
               target_id=order_id, detail={"count": len(ids)})
    return ok({"photo_ids": ids})


@answers_refusals
def api_remake_register(order_id: int) -> Answer:
    """[재시공 접수]. 장 · 까닭이 없으면 400, 시공 단계가 아니거나 이미 열린 건 · AS · 보류가 있으면 409."""
    body = _body()
    user = _signed_in()  # 남의 첨부 번호를 떠보지 못하게 사진 번호보다 로그인 · 권한을 먼저 본다.
    if not can_act_construction(user):
        raise Refusal(403, "FORBIDDEN", _FORBIDDEN)
    ids = _photo_ids(order_id, body.get("photo_ids"))
    refs = body.get("item_refs") if isinstance(body.get("item_refs"), list) else []
    return _run(order_id, "REMAKE_REGISTER", _installer, svc.register_remake, notice=lambda _view: TYPE_REGISTERED,
                actor_name=_name(user), item_refs=[str(r) for r in refs],
                reason=str(body.get("reason") or ""), note=str(body.get("note") or ""), photo_ids=ids,
                rest_installed=bool(body.get("rest_installed", True)))


def _tell_cancelled(_user: Any, order: Order, before: dict) -> None:
    if before:
        names = [i.get("name") for i in before.get("items") or [] if isinstance(i, dict)]
        remake_notice.notify_cancelled(get_db(), order, no=int(before.get("no") or 0), items=names)


@answers_refusals
def api_remake_cancel(order_id: int) -> Answer:
    """잘못 접수한 재시공을 취소한다.

    도면팀이 아직 정하지 않은 건만 받는다. 도면을 고치거나 공장이 시작한 건은 409 이고 사무실이 정리한다.
    취소하면 접수 때 닫은 방문 줄이 되살아나고, 화면은 이어서 [AS 접수] 창을 연다.
    """
    _signed_in()
    order = _live_order(get_db(), order_id)
    if order is not None:
        cycle = rs.open_cycle(read_doc(order.structured_data))
        if cycle is None:
            raise Refusal(409, "REMAKE_NOT_OPEN", "취소할 재시공 접수가 없습니다. 화면을 새로 고쳐 주세요.")
        if cycle.get("status") != rs.RECEIVED:
            raise Refusal(409, "REMAKE_DECIDED", "도면팀이 이미 처리를 시작해 여기서 취소할 수 없습니다. 사무실에 말해 주세요.")
    note = str(_body().get("note") or "잘못 접수 — AS 로 다시 접수").strip()
    return _run(order_id, "REMAKE_CANCEL", _installer, svc.cancel_remake, after=_tell_cancelled, note=note)


@answers_refusals
def api_remake_decide(order_id: int) -> Answer:
    """도면팀 두 단추. ``route`` 는 ``factory``(도면 그대로 공장으로) 또는 ``fix``(이 장 도면 고치기)."""
    body = _body()
    return _run(order_id, "REMAKE_DECIDE", can_fix_production_drawing, svc.decide_remake,
                notice=lambda view: TYPE_TO_FACTORY if view["status"] == rs.TO_FACTORY else None,
                route=str(body.get("route") or ""), decided_reason=body.get("decided_reason"))


@answers_refusals
def api_remake_make(order_id: int) -> Answer:
    """공장 두 단추. ``step`` 은 ``start``(제작 시작) 또는 ``done``(제작 완료). 순서가 틀리면 409."""
    return _run(order_id, "REMAKE_MAKE", _factory, svc.make_remake,
                notice=lambda view: TYPE_MADE if view["status"] == rs.MADE else None,
                step=str(_body().get("step") or ""))


def _push_new_visit_workers(user: Any, order: Order, before: dict) -> None:
    """재방문을 저장한 뒤 이번에 새로 들어간 기사님 폰에만 배정 푸시를 보낸다."""
    cycle = rs.current_cycle(read_doc(order.structured_data)) or {}
    old = (before.get("visit") or {}).get("workers") or []
    new = (cycle.get("visit") or {}).get("workers") or []
    try:
        notify_installer_assigned(get_db(), order, added_names(old, new), actor_user_id=int(user.id))
    except Exception:  # noqa: BLE001 — 알림이 실패해도 저장을 되돌리지 않는다.
        logger.warning("[REMAKE] visit installer push failed", exc_info=True)


@answers_refusals
def api_remake_visit(order_id: int) -> Answer:
    """출고 [저장]. 재방문 날짜(필수) · 시간 · 시공자를 접수한 때부터 언제든 잡는다."""
    body = _body()
    workers = body.get("workers") if isinstance(body.get("workers"), list) else []
    return _run(order_id, "REMAKE_VISIT", _shipment, svc.set_remake_visit, after=_push_new_visit_workers,
                actor_name=_name(current_user()), date=str(body.get("date") or ""),
                time=str(body.get("time") or ""), workers=[str(w) for w in workers])


@answers_refusals
def api_remake_pay_line() -> Answer:
    """정산 [정하기]. ``{order_id, cycle_id, amount}`` 를 받고, 닫힌 건도 정할 수 있다."""
    body = _body()
    try:
        target = int(body.get("order_id"))
    except (TypeError, ValueError) as exc:
        raise Refusal(400, "ORDER_REQUIRED", "주문 번호가 필요합니다.") from exc
    return _run(target, "REMAKE_PAY", _accounting, svc.set_remake_pay, actor_name=_name(current_user()),
                cycle_id=str(body.get("cycle_id") or ""), amount=body.get("amount"))


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "remake_api.api_remake_form": api_remake_form,
    "remake_api.api_remake_photos": api_remake_photos,
    "remake_api.api_remake_register": api_remake_register,
    "remake_api.api_remake_cancel": api_remake_cancel,
    "remake_api.api_remake_decide": api_remake_decide,
    "remake_api.api_remake_make": api_remake_make,
    "remake_api.api_remake_visit": api_remake_visit,
    "remake_api.api_remake_pay_line": api_remake_pay_line,
}
