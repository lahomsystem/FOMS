"""재시공 한 건을 접수하고, 정하고, 만들고, 다시 방문하고, 닫는다."""

from __future__ import annotations

import copy
import datetime
import re
import uuid
from typing import Any, Callable, Optional, TypedDict, Unpack

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.remake.queries.remake_service import close_visit, reopen_visit
from foms.areas.remake.service import remake_state as rs
from foms.core.order_doc import editing, execute_order_mutation
from foms.core.clock import get_today_kst, now_utc_naive
from foms.services.notifications.drawing_order_change import format_spec_rows_display
from foms.services.order_hold.access import enabled as asks_before_moving
from foms.services.order_hold.gate import pass_hold
from foms.services.orders.item_construction_done import (
    item_lines,
    order_construction_dates,
)
from foms.services.orders.revision import MutationResult
from foms.services.orders.state_axes import read_as_status, read_hold, read_main_stage
from foms.services.shipment.item_workers import (
    ITEM_WORKERS_KEY,
    clean_names,
    pop_item_workers,
)
from foms.services.shipment.main_installers import remember_main
from models import Order, OrderEvent

POLICY_REGISTER = "STATE_REMAKE_REGISTER"
POLICY_DECIDE = "STATE_REMAKE_DECIDE"
POLICY_MAKE = "STATE_REMAKE_MAKE"
POLICY_VISIT = "STATE_REMAKE_VISIT"
POLICY_PAY = "STATE_REMAKE_PAY"
POLICY_CANCEL = "STATE_REMAKE_CANCEL"

#: 열린 AS 상태(시공 완료 문지기와 같은 잣대).
_OPEN_AS = ("RECEIVED", "IN_PROGRESS")
_ROUTES = {"factory": rs.TO_FACTORY, "fix": rs.DRAWING_FIX}
_MAKE_STEPS = {"start": (rs.TO_FACTORY, rs.MAKING), "done": (rs.MAKING, rs.MADE)}


class RemakeError(ValueError):
    """재시공 순서 · 막힘(409). ``code`` 는 화면이 갈라 읽는 글자."""

    status_code = 409

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


class RemakeInputError(RemakeError):
    """빈 입력 · 틀린 값(400)."""

    status_code = 400


class RequestKeys(TypedDict, total=False):
    """같은 요청이 두 번 와도 한 번만 저장하게 하는 열쇠와 저장하는 때."""

    scope_hash: str
    request_hash: str
    idempotency_key: Optional[str]
    now: Optional[datetime.datetime]


#: 잠근 문서 사본을 고치고 이벤트에 남길 내용을 돌려주는 함수(세션 · 사본 · 주문 · 지금).
Apply = Callable[[Session, dict[str, Any], Order, datetime.datetime], dict[str, Any]]


def _block(sd: dict[str, Any]) -> dict[str, Any]:
    block = sd.get("remake") if isinstance(sd.get("remake"), dict) else {}
    block.setdefault("cycles", [])
    sd["remake"] = block
    return block


def _shipment(sd: dict[str, Any]) -> dict[str, Any]:
    shipment = sd.get("shipment") if isinstance(sd.get("shipment"), dict) else {}
    sd["shipment"] = shipment
    return shipment


def _push(cycle: dict[str, Any], command: str, to: Optional[str], payload: dict[str, Any],
          actor_id: Optional[int], now: datetime.datetime) -> None:
    trs = cycle.setdefault("transitions", [])
    trs.append({"seq": len(trs) + 1, "command": command, "from": cycle.get("status"), "to": to,
                "payload": payload, "actor_id": actor_id, "at": now.isoformat()})
    if to is not None:
        cycle["status"] = to


def _need_open(sd: dict[str, Any]) -> dict[str, Any]:
    cycle = rs.open_cycle(sd)
    if cycle is None:
        raise RemakeError("REMAKE_NOT_OPEN", "열린 재시공 건이 없습니다.")
    return cycle


def _find_cycle(sd: dict[str, Any], cycle_id: Optional[str]) -> dict[str, Any]:
    cycles = [c for c in (_block(sd).get("cycles") or []) if isinstance(c, dict)]
    found = next((c for c in cycles if cycle_id and str(c.get("cycle_id")) == str(cycle_id)), None)
    if found is None:
        raise RemakeInputError("REMAKE_CYCLE_NOT_FOUND", "그 재시공 건을 찾지 못했습니다.")
    return found


def item_spec_text(item: dict[str, Any]) -> str:
    """장 한 개의 크기 글 — '900 x 350'(가로 · 깊이 · 높이 순, 줄이 여럿이면 ' / '). 없으면 ''.

    마법사 주문은 크기를 ``spec_rows`` 에만 담고 옛 주문은 품목 맨 위 칸에 담는다. 읽는 규칙은
    견적 · 도면 변경 알림이 쓰는 공용 ``format_spec_rows_display`` 하나만 쓴다. 화면 네 곳은 ' x ' 를 ' × ' 로 바꿔 보인다.
    """
    rows = item.get("spec_rows")
    text = (format_spec_rows_display(rows) if isinstance(rows, list) else "") or format_spec_rows_display([item])
    if text:
        return re.sub(r"(?<=\d)x(?=\d)", " x ", text)
    spec = item.get("spec")
    return spec.strip() if isinstance(spec, str) else ""


def _picked_items(sd: dict[str, Any], refs: list[str]) -> list[dict[str, Any]]:
    """고른 품목 줄(uid, 없으면 'idx:N') → 건에 남길 장 정보. 모르는 줄이 있으면 400."""
    raw = sd.get("items") if isinstance(sd.get("items"), list) else []
    lines = {line.ref: line for line in item_lines(sd)}
    out = []
    for ref in dict.fromkeys(str(r).strip() for r in refs if str(r or "").strip()):
        line = lines.get(ref)
        if line is None:
            raise RemakeInputError("REMAKE_ITEM_UNKNOWN", "고른 장을 주문에서 찾지 못했습니다. 화면을 새로 고쳐 주세요.")
        item = raw[line.index] if line.index < len(raw) and isinstance(raw[line.index], dict) else {}
        spec = item_spec_text(item)
        out.append({"uid": line.uid, "ref": line.ref, "index": line.index, "name": line.name, "spec": spec})
    return out


def _run(session: Session, policy_id: str, event_type: str, apply: Apply, *, order_id: int,
         actor_user_id: int, **keys: Unpack[RequestKeys]) -> MutationResult:
    """주문을 잠그고 ``apply`` 로 고친 뒤 이벤트를 남긴다. 커밋은 부르는 쪽이 한다."""
    now = keys.get("now") or now_utc_naive()

    def _mutate(sess: Session, orders: list[Order]) -> dict[int, list[str]]:
        order = orders[0]
        # 글자로 담긴 옛 문서를 여기서 풀지 않으려고 `editing` 을 쓰지 않는다.
        sd = copy.deepcopy(order.structured_data or {})
        payload = apply(sess, sd, order, now)
        order.structured_data = sd
        flag_modified(order, "structured_data")
        reproject(order)
        sess.add(OrderEvent(order_id=order.id, event_type=event_type, payload=payload,
                            created_by_user_id=actor_user_id, created_at=now))
        sess.flush()
        return {order.id: [f"ORDER_DETAIL:{order.id}", "ORDERS_INDEX"]}

    return execute_order_mutation(
        session, actor_user_id=actor_user_id, policy_id=policy_id, order_ids=[order_id],
        scope_hash=keys["scope_hash"], request_hash=keys["request_hash"], mutation=_mutate,
        idempotency_key=keys.get("idempotency_key"), now=now,
    )


def register_remake(session: Session, *, order_id: int, actor_user_id: int, actor_name: str,
                    item_refs: list[str], reason: str, note: str = "", photo_ids: Optional[list[int]] = None,
                    rest_installed: bool = True,
                    **keys: Unpack[RequestKeys]) -> MutationResult:
    """기사님 [재시공 접수] — 방문 줄을 닫고, 처음 시공자를 기억하고, 건을 연다(고객컨펌은 다시 받지 않는다)."""
    reason = str(reason or "").strip()
    if not [r for r in (item_refs or []) if str(r or "").strip()]:
        raise RemakeInputError("REMAKE_ITEMS_REQUIRED", "다시 만들 장을 골라 주세요.")
    if reason not in rs.REASONS:
        raise RemakeInputError("REMAKE_REASON_REQUIRED", "다시 만드는 까닭을 골라 주세요.")

    def _apply(sess: Session, sd: dict[str, Any], order: Order, now: datetime.datetime) -> dict[str, Any]:
        if read_main_stage(order) != "CONSTRUCTION":
            raise RemakeError("REMAKE_STAGE", "시공 단계 주문만 재시공을 접수할 수 있습니다.")
        if rs.open_cycle(sd) is not None:
            raise RemakeError("REMAKE_ALREADY_OPEN", "이미 접수한 재시공이 있습니다.")
        if read_as_status(order) in _OPEN_AS:
            raise RemakeError("AS_ACTIVE", "AS가 열려 있는 주문은 재시공을 접수할 수 없습니다.")
        if read_hold(order) == "HELD":
            if not asks_before_moving():
                raise RemakeError("HOLD_ACTIVE", "보류 중인 주문은 재시공을 접수할 수 없습니다.")
            pass_hold(sess, order, "CONSTRUCTION", actor_user_id)
            sd.update(copy.deepcopy(order.structured_data))  # 보류를 풀었으면 고치던 사본에도 옮긴다
        items = _picked_items(sd, item_refs)
        shipment = _shipment(sd)
        # 처음 시공한 날 = 주문 시공일 가운데 가장 이른 날(접수한 날이 아니다 — 정산 화면 "처음 시공 M/D")
        first = {"workers": clean_names(shipment.get("construction_workers")),
                 "item_workers": copy.deepcopy(shipment.get(ITEM_WORKERS_KEY)) or None,
                 "day": min(order_construction_dates(sd) or [str(shipment.get("construction_date") or "")[:10]])}
        remember_main(shipment, first["workers"], first["item_workers"], get_today_kst().isoformat())
        attempt_id = close_visit(sess, order, sd, rest_installed=bool(rest_installed))
        block = _block(sd)
        cycle_id = uuid.uuid4().hex
        cycle = {"cycle_id": cycle_id, "no": rs.cycle_no(sd), "status": None, "opened_at": now.isoformat(),
                 "opened_by": actor_name, "items": items, "reason": reason, "decided_reason": None,
                 "route": None, "note": str(note or "").strip()[:500],
                 "photo_ids": [int(p) for p in (photo_ids or []) if str(p).isdigit()],
                 "rest_installed": bool(rest_installed), "first_installers": first, "fix_idents": [],
                 "visit": {}, "pay": {}, "transitions": []}
        block["cycles"].append(cycle)
        block["current_cycle_id"] = cycle_id
        _push(cycle, "REMAKE_REGISTER", rs.RECEIVED, {"items": [i["ref"] for i in items], "reason": reason,
                                                       "attempt_id": attempt_id}, actor_user_id, now)
        return {"cycle_id": cycle_id, "no": cycle["no"], "items": [i["name"] for i in items], "reason": reason,
                "photo_count": len(cycle["photo_ids"])}

    return _run(session, POLICY_REGISTER, "REMAKE_REGISTERED", _apply,
                order_id=order_id, actor_user_id=actor_user_id, **keys)


def decide_remake(session: Session, *, order_id: int, actor_user_id: int, route: str,
                  decided_reason: Optional[str] = None,
                  **keys: Unpack[RequestKeys]) -> MutationResult:
    """도면팀 두 단추 — [도면 그대로 공장으로](factory → TO_FACTORY) · [이 장 도면 고치기](fix → DRAWING_FIX)."""
    route = str(route or "").strip()
    if route not in _ROUTES:
        raise RemakeInputError("REMAKE_ROUTE_REQUIRED", "공장으로 보낼지, 도면을 고칠지 골라 주세요.")
    decided = str(decided_reason or "").strip() or None
    if decided is not None and decided not in rs.REASONS:
        raise RemakeInputError("REMAKE_REASON_REQUIRED", "까닭을 다시 골라 주세요.")

    def _apply(sess: Session, sd: dict[str, Any], order: Order, now: datetime.datetime) -> dict[str, Any]:
        cycle = _need_open(sd)
        if cycle.get("status") != rs.RECEIVED:
            raise RemakeError("REMAKE_ORDER", "이미 정한 재시공입니다.")
        cycle["route"] = route
        cycle["decided_reason"] = decided or cycle.get("reason")
        _push(cycle, "REMAKE_DECIDE", _ROUTES[route], {"route": route, "reason": cycle["decided_reason"]},
              actor_user_id, now)
        return {"cycle_id": cycle["cycle_id"], "route": route, "status": cycle["status"]}

    return _run(session, POLICY_DECIDE, "REMAKE_DECIDED", _apply,
                order_id=order_id, actor_user_id=actor_user_id, **keys)


def make_remake(session: Session, *, order_id: int, actor_user_id: int, step: str,
                **keys: Unpack[RequestKeys]) -> MutationResult:
    """공장 두 단추 — [제작 시작](TO_FACTORY → MAKING) · [제작 완료](MAKING → MADE). 진행 표시일 뿐 재방문은 막지 않는다."""
    step = str(step or "").strip()
    if step not in _MAKE_STEPS:
        raise RemakeInputError("REMAKE_STEP_REQUIRED", "제작 시작인지 제작 완료인지 알려 주세요.")
    before, after = _MAKE_STEPS[step]

    def _apply(sess: Session, sd: dict[str, Any], order: Order, now: datetime.datetime) -> dict[str, Any]:
        cycle = _need_open(sd)
        if cycle.get("status") != before:
            msg = "도면이 아직 공장으로 넘어오지 않았습니다." if step == "start" else "제작을 시작한 뒤에 완료할 수 있습니다."
            raise RemakeError("REMAKE_ORDER", msg)
        _push(cycle, "REMAKE_MAKE", after, {"step": step}, actor_user_id, now)
        return {"cycle_id": cycle["cycle_id"], "step": step, "status": after}

    return _run(session, POLICY_MAKE, "REMAKE_MADE" if step == "done" else "REMAKE_MAKING", _apply,
                order_id=order_id, actor_user_id=actor_user_id, **keys)


def set_remake_visit(session: Session, *, order_id: int, actor_user_id: int, actor_name: str,
                     date: str, time: str = "", workers: Optional[list[str]] = None,
                     **keys: Unpack[RequestKeys]) -> MutationResult:
    """출고 [저장] — 재방문 날짜 · 시간 · 시공자(공장 단계와 상관없이 접수 때부터 잡을 수 있다).

    시공자는 시공자 칸에도 쓴다(기사님 폰 '내 현장'에 뜨게). 처음 시공자는 접수 때 본 시공자 칸에 기억해 두었다.
    """
    day = str(date or "").strip()[:10]
    try:
        datetime.date.fromisoformat(day)
    except ValueError:
        raise RemakeInputError("REMAKE_VISIT_DATE", "재방문 날짜를 골라 주세요.") from None
    names = clean_names(workers or [])
    if not names:
        raise RemakeInputError("REMAKE_VISIT_WORKERS", "재방문 시공자를 골라 주세요.")

    def _apply(sess: Session, sd: dict[str, Any], order: Order, now: datetime.datetime) -> dict[str, Any]:
        cycle = _need_open(sd)
        cycle["visit"] = {"date": day, "time": str(time or "").strip()[:20], "workers": names,
                          "set_by": actor_name, "set_at": now.isoformat()}
        shipment = _shipment(sd)
        pop_item_workers(shipment)
        shipment["construction_workers"] = list(names)
        _push(cycle, "REMAKE_VISIT", None, {"date": day, "workers": names}, actor_user_id, now)
        return {"cycle_id": cycle["cycle_id"], "date": day, "workers": names}

    return _run(session, POLICY_VISIT, "REMAKE_VISIT_SET", _apply,
                order_id=order_id, actor_user_id=actor_user_id, **keys)


def set_remake_pay(session: Session, *, order_id: int, actor_user_id: int, actor_name: str,
                   cycle_id: str, amount: Any,
                   **keys: Unpack[RequestKeys]) -> MutationResult:
    """정산 [정하기] — 재방문 시공비(닫힌 건도 정할 수 있다). 처음 시공비 · 처음 시공자는 건드리지 않는다."""
    if isinstance(amount, bool) or not isinstance(amount, int) or amount < 0:
        raise RemakeInputError("REMAKE_PAY_AMOUNT", "재방문 시공비를 0원 이상 숫자로 넣어 주세요.")

    def _apply(sess: Session, sd: dict[str, Any], order: Order, now: datetime.datetime) -> dict[str, Any]:
        cycle = _find_cycle(sd, cycle_id)
        if cycle.get("status") == rs.CANCELLED:
            raise RemakeError("REMAKE_CANCELLED", "취소한 재시공입니다.")
        cycle["pay"] = {"amount": amount, "set_by": actor_name, "set_at": now.isoformat()}
        _push(cycle, "REMAKE_PAY", None, {"amount": amount}, actor_user_id, now)
        return {"cycle_id": cycle["cycle_id"], "amount": amount}

    return _run(session, POLICY_PAY, "REMAKE_PAY_SET", _apply,
                order_id=order_id, actor_user_id=actor_user_id, **keys)


def cancel_remake(session: Session, *, order_id: int, actor_user_id: int, note: str = "",
                  **keys: Unpack[RequestKeys]) -> MutationResult:
    """잘못 접수한 건 취소. 도면팀이 아직 안 정한 건(RECEIVED)이면 접수 때 닫은 방문 줄도 되돌린다.

    기사님이 AS 를 재시공으로 잘못 접수한 집은 취소한 뒤
    바로 AS 를 접수한다. 접수가 닫았던 방문 줄(완료 사진 · 서명)을 되살려야 AS 접수의 시공 끝 처리가 그 사진으로 닫는다.
    """

    def _apply(sess: Session, sd: dict[str, Any], order: Order, now: datetime.datetime) -> dict[str, Any]:
        cycle = _need_open(sd)
        restored = reopen_visit(sess, order, sd, cycle) if cycle.get("status") == rs.RECEIVED else None
        _push(cycle, "REMAKE_CANCEL", rs.CANCELLED, {"note": str(note or "")[:200], "restored_attempt_id": restored},
              actor_user_id, now)
        cycle["closed_at"] = now.isoformat()
        return {"cycle_id": cycle["cycle_id"], "restored_attempt_id": restored}

    return _run(session, POLICY_CANCEL, "REMAKE_CANCELLED", _apply,
                order_id=order_id, actor_user_id=actor_user_id, **keys)


def _close_in_tx(order: Order, *, command: str, to: str, actor_user_id: Optional[int],
                 note: str, now: Optional[datetime.datetime]) -> bool:
    """이미 잠근 주문의 열린 건을 닫는다. 커밋은 부르는 쪽이 한다."""
    if rs.open_cycle(order.structured_data) is None:
        return False
    now = now or now_utc_naive()
    with editing(order) as sd:
        cycle = _need_open(sd)
        _push(cycle, command, to, {"note": note}, actor_user_id, now)
        cycle["closed_at"] = now.isoformat()
    reproject(order)
    return True


def close_on_complete(order: Order, *, actor_user_id: Optional[int],
                      now: Optional[datetime.datetime] = None) -> bool:
    """재방문 [시공 완료]가 주문을 완료로 넘긴 뒤 같은 거래에서 건을 닫는다. 닫았으면 True."""
    return _close_in_tx(order, command="REMAKE_CLOSE", to=rs.CLOSED, actor_user_id=actor_user_id,
                        note="재방문 시공 완료", now=now)


def close_on_forced_complete(order: Order, *, actor_user_id: Optional[int],
                             now: Optional[datetime.datetime] = None) -> bool:
    """관리자가 재시공 문을 뚫고 CS · 지방 완료로 넘긴 뒤 같은 거래에서 건을 닫는다. 닫았으면 True."""
    return _close_in_tx(order, command="REMAKE_CLOSE", to=rs.CLOSED, actor_user_id=actor_user_id,
                        note="관리자 강제 완료", now=now)


def close_on_order_cancel(order: Order, *, actor_user_id: Optional[int],
                          now: Optional[datetime.datetime] = None) -> bool:
    """주문 취소 때 열린 재시공 건도 닫는다(취소로 남긴다). 닫았으면 True."""
    return _close_in_tx(order, command="REMAKE_CANCEL", to=rs.CANCELLED, actor_user_id=actor_user_id,
                        note="주문 취소", now=now)


def advance_after_drawing_fix(sd: dict[str, Any], *, still_blocked: bool, actor_user_id: Optional[int],
                              now: Optional[datetime.datetime] = None) -> bool:
    """도면 고치기 전달로 막힘이 모두 풀리면 DRAWING_FIX → TO_FACTORY(부르는 쪽이 sd 를 다시 넣고 평면 칸을 고친다)."""
    cycle = rs.open_cycle(sd)
    if cycle is None or cycle.get("status") != rs.DRAWING_FIX or still_blocked:
        return False
    _push(cycle, "REMAKE_FIX_SENT", rs.TO_FACTORY, {}, actor_user_id, now or now_utc_naive())
    return True


def reproject(order: Order) -> None:
    """평면 칸 ``remake_status`` 를 ``structured_data`` 에 맞춘다(갈고리가 sd 를 고친 뒤)."""
    cycle = rs.open_cycle(order.structured_data)
    order.remake_status = cycle.get("status") if cycle is not None else None
