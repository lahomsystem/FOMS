"""패킹 저장. 주문을 잠근 채 체크, 누락 신고, 줄 더하기, 출발 보고를 한 번에 쓴다."""

from __future__ import annotations

import copy
import datetime
import hashlib
import json
from typing import Any, Mapping, Optional

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.packing.queries.packing_access import packing_factories
from foms.areas.packing.queries.packing_factory import factory_payload, is_factory_layout, stored_packing
from foms.areas.packing.queries.packing_items import derive_packing_items
from foms.areas.packing.schemas.packing_factory import LAYOUT_FACTORY
from foms.areas.packing.service.packing_factory import (
    NOT_ALL_CHECKED_MESSAGE,
    PackingRefusal,
    Writer,
    apply_factory_write,
    new_row,
    require_first_factory,
    row_not_here,
    write_row,
)
from foms.areas.packing.service.packing_request import PackingRequest
from foms.areas.packing.service.packing_view import order_payload
from foms.core.auth import log_access
from foms.core.order_doc import execute_order_mutation
from foms.services.audit_message_display import describe_order_action
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.revision import MutationResult
from models import Order, OrderEvent

#: 패킹을 쓸 수 있는 사람을 정한 정책 이름. 되풀이 요청을 가르는 열쇠에도 들어간다.
PACKING_WRITE_POLICY_ID = "PACKING_WRITE"
_AUDIT_ACTION = "SHIPMENT_PACKING_SAVED"


class NotReadyToDepart(Exception):
    """체크하지 않은 줄이 남아 출발 보고를 할 수 없다."""


class NothingChanged(Exception):
    """이미 한 상차 완료나 출발 보고를 다시 보냈다. 아무것도 쓰지 않고 지금 자료(`data`)로 답한다."""

    def __init__(self, data: dict[str, Any]) -> None:
        super().__init__("no change")
        self.data = data


def save_packing(
    db: Session,
    order: Order,
    user: Any,
    wanted: PackingRequest,
    *,
    expected_versions: Optional[Mapping[int, int]],
    once: Mapping[str, Optional[str]],
) -> tuple[MutationResult, dict[str, Any]]:
    """패킹을 저장하고 (저장 결과, 화면에 보낼 자료)를 돌려준다. commit 은 부른 쪽이 한다.

    `once` 는 `send_once` 가 만든 값이다. 같은 열쇠로 다시 온 요청이면 쓰지 않으므로 자료가 비어 있다.
    """
    writer = _writer_of(user)
    saved: dict[str, Any] = {}

    def write(session: Session, orders: list[Order]) -> Mapping[int, list[str]]:
        locked = orders[0]
        saved.update(_write_locked(session, locked, user, wanted, writer))
        return {locked.id: [f"ORDER_DETAIL:{locked.id}", "ORDERS_INDEX"]}

    outcome = execute_order_mutation(
        db,
        actor_user_id=writer.user_id,
        policy_id=PACKING_WRITE_POLICY_ID,
        order_ids=[order.id],
        expected_versions=expected_versions,
        mutation=write,
        **once,
    )
    context = order_audit_context(order)
    log_access(
        describe_order_action(order_id=order.id, action=_AUDIT_ACTION, **context),
        writer.user_id,
        auto_commit=False,
        action=_AUDIT_ACTION,
        target_type="order",
        target_id=order.id,
        detail=context,
    )
    return outcome, saved


def _writer_of(user: Any) -> Writer:
    name = getattr(user, "name", None) or getattr(user, "username", None) or ""
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    return Writer(name.strip(), getattr(user, "id", None), now_iso, packing_factories(user))


def send_once(order_id: int, wanted: PackingRequest, idempotency_key: Optional[str]) -> dict[str, Optional[str]]:
    """같은 요청을 한 번만 쓰게 하는 값. 열쇠, 무엇에 대한 요청인지, 무엇을 보냈는지를 담는다."""
    body: dict[str, Any] = {"updates": wanted.updates, "add": wanted.add, "departed": wanted.departed}
    if wanted.loaded is not None:
        body["loaded"] = wanted.loaded
    text = json.dumps(body, sort_keys=True, ensure_ascii=False, default=str)
    scope = f"{PACKING_WRITE_POLICY_ID}:{order_id}"
    return {
        "idempotency_key": idempotency_key,
        "scope_hash": hashlib.sha256(scope.encode()).hexdigest(),
        "request_hash": hashlib.sha256(text.encode()).hexdigest(),
    }


def _write_locked(
    session: Session, order: Order, user: Any, wanted: PackingRequest, writer: Writer
) -> dict[str, Any]:
    """잠근 주문에 쓰고 일어난 일을 한 줄 남긴다. 화면에 보낼 자료를 돌려준다."""
    # 글자로 담긴 문서는 목록 화면에서도 빈 문서로 보이므로 저장도 빈 문서에서 시작한다
    sd = copy.deepcopy(order.structured_data) if isinstance(order.structured_data, dict) else {}
    write = _write_by_factory if is_factory_layout(sd) else _write_list
    event_type, extra = write(sd, order, wanted, writer)
    data = order_payload(sd, user)
    order.structured_data = sd
    flag_modified(order, "structured_data")
    counts = {name: data[name] for name in ("checked_count", "total", "issues_count")}
    session.add(OrderEvent(order_id=order.id, event_type=event_type, payload={**counts, **extra},
                           created_by_user_id=writer.user_id))
    return data


def _write_by_factory(
    sd: dict[str, Any], order: Order, wanted: PackingRequest, writer: Writer
) -> tuple[str, dict[str, Any]]:
    """2공장 도면이 섞인 주문. 공장마다 나눈 줄에 쓴다."""
    stored = stored_packing(sd)
    result = apply_factory_write(sd, wanted, writer, new_key=_new_key(stored["items"] if stored else []))
    if not result["changed"]:
        before = order.structured_data if isinstance(order.structured_data, dict) else {}
        raise NothingChanged(factory_payload(before, writer.factories))
    extra = {name: result[name] for name in ("factory", "factories") if name in result}
    return result["event_type"], {"layout": LAYOUT_FACTORY, **extra}


def _write_list(
    sd: dict[str, Any], _order: Order, wanted: PackingRequest, writer: Writer
) -> tuple[str, dict[str, Any]]:
    """1공장뿐인 주문. 제품마다 나눈 줄에 쓴다."""
    if wanted.loaded is not None:
        raise PackingRefusal(400, "BAD_REQUEST", "공장마다 상차하는 주문이 아니에요. 화면을 다시 열어 주세요.")
    require_first_factory(writer.factories)
    packing = _packing_to_write(sd)
    items = packing["items"]
    by_key = {row.get("key"): row for row in items if isinstance(row, dict)}
    for update in wanted.updates or []:
        if not isinstance(update, dict):
            continue
        row = by_key.get(update.get("key"))
        if row is None:
            raise row_not_here()
        write_row(row, update, writer)
    if wanted.label:
        items.append(new_row(_new_key(items), wanted.label, wanted.qty))
    packing["updated_at"] = writer.now_iso
    # 줄이 아닌 것이 섞인 목록은 여기서 오류가 나 저장하지 않는다
    all_checked = all([row.get("checked") for row in items])
    if not wanted.departed:
        return "PACKING_UPDATED", {}
    if not items or not all_checked:
        raise NotReadyToDepart(NOT_ALL_CHECKED_MESSAGE)
    packing["departed_at"], packing["departed_by_name"] = writer.now_iso, writer.name
    return "PACKING_DEPARTED", {}


def _packing_to_write(sd: dict[str, Any]) -> dict[str, Any]:
    """문서 안의 패킹 칸. 없으면 기본 줄로 만들어 넣는다."""
    packing = stored_packing(sd)
    if packing is None:
        packing = {"items": derive_packing_items(sd), "updated_at": None}
        if not isinstance(sd.get("shipment"), dict):
            sd["shipment"] = {}
        sd["shipment"]["packing"] = packing
    return packing


def _new_key(items: list[Any]) -> str:
    return f"custom_{int(datetime.datetime.now().timestamp() * 1000)}_{len(items)}"
