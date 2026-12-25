"""출고 칸 저장. 주문 문서를 고치고 바뀐 기록을 한 트랜잭션에 쓴다. 커밋은 부르는 쪽이 한다."""

from __future__ import annotations

import copy
import hashlib
import json
import uuid
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.ship_assign.service.item_load import (
    UnknownItemError,
    apply_item_load_to_sd,
)
from foms.areas.ship_assign.service.item_workers import (
    ITEM_WORKERS_KEY,
    TOO_MANY_MESSAGE,
    is_split,
    minted_refs,
    order_names,
)
from foms.areas.ship_assign.service.main_installers import edit_main, has_main
from foms.areas.ship_assign.service.save_request import (
    ITEM_LOAD_KEY,
    SaveRefused,
    SaveRequest,
)
from foms.areas.ship_assign.service.separate_install import separate_map
from foms.areas.ship_assign.service.writer import (
    CONSTRUCTION_WORKERS_MAX,
    apply_shipment_settings,
)
from foms.core.auth import log_access
from foms.services.audit_message_display import describe_order_action
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_shipment_settings import load_erp_shipment_settings
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.order_field_change_writer import record_field_changes
from foms.services.orders.revision import execute_order_mutation
from foms.services.orders.structured_diff import diff_structured
from models import Order, OrderEvent

__all__ = ["SavedChanges", "save_order"]

_LOAD_UNKNOWN_MESSAGE = "상차지는 1공장 · 2공장 · 두 곳 중 하나예요"
_LOAD_NO_ITEM_MESSAGE = "없는 제품이에요. 새로 고친 뒤 다시 골라 주세요"
_MAIN_ROW_MISSING_MESSAGE = "본 시공자 칸이 없는 주문이에요. 새로 고친 뒤 다시 골라 주세요"


@dataclass
class SavedChanges:
    """저장하며 알게 된 것. 커밋 뒤 알림과 답에 쓴다. 다시 보낸 요청이면 비어 있다."""

    #: 감사 기록과 칸마다 바뀐 기록을 잇는 번호.
    change_set: str = field(default_factory=lambda: str(uuid.uuid4()))
    rows: int = 0
    #: 풀어낸 상차지가 실제로 바뀐 품목.
    load: dict[str, Any] = field(default_factory=dict)
    #: (고치기 전 이름들, 고친 뒤 이름들).
    names: tuple[list[str], list[str]] | None = None
    #: 저장하며 번호를 새로 단 옛 품목(``{'idx:<자리>': uid}``).
    refs: dict[str, str] = field(default_factory=dict)


def _workers_sep_map(payload: dict, structured_data: Any) -> dict[str, str] | None:
    """품목 칸을 쓰는 저장이면 별도 시공 상자 지도, 아니면 None(설정을 안 읽는다)."""
    if ITEM_WORKERS_KEY in payload or ("construction_workers" in payload and is_split(structured_data)):
        return separate_map(load_erp_shipment_settings())
    return None


def _with_settings(sd: Any, request: SaveRequest) -> dict[str, Any]:
    """보낸 칸을 적은 새 주문 문서. 본 시공자 줄이면 본 시공자 칸만 고치고 지금 시공자 칸은 그대로 둔다."""
    actor = None if request.main_row else {"id": request.actor_id, "name": request.actor_name}

    def write(sd_in: Any) -> dict[str, Any]:
        return apply_shipment_settings(
            sd_in, request.payload, sep_map=_workers_sep_map(request.payload, sd_in), actor=actor)

    if not request.main_row:
        return write(sd)
    if not has_main(sd):
        raise SaveRefused(_MAIN_ROW_MISSING_MESSAGE, "MAIN_ROW_MISSING")
    try:
        return edit_main(sd, write)
    except ValueError as exc:
        raise SaveRefused(str(exc), "MAIN_ROW_EMPTY") from exc


def _apply_loads(new_sd: dict[str, Any], raw: dict[str, Any], actor_name: str) -> dict[str, Any]:
    """새 문서에 제품별 상차지를 적고, 실제로 바뀐 품목을 준다."""
    try:
        return apply_item_load_to_sd(new_sd, raw, actor_name)
    except UnknownItemError as exc:
        raise SaveRefused(_LOAD_NO_ITEM_MESSAGE, "ITEM_LOAD_UNKNOWN_ITEM") from exc
    except ValueError as exc:
        raise SaveRefused(_LOAD_UNKNOWN_MESSAGE, "ITEM_LOAD_INVALID") from exc


def _change_order(db: Any, target: Order, request: SaveRequest, saved: SavedChanges) -> None:
    """잠근 주문의 문서를 바꾸고 주문 기록과 칸마다 바뀐 기록을 쓴다.

    바뀐 기록은 반드시 여기서(엔진이 부르는 안쪽에서) 쓴다. 바깥에서 쓰면 같은 요청이 동시에 와 엔진이 주문을 되감았을 때
    주문은 안 바뀌었는데 기록만 남는다.
    """
    old_sd = copy.deepcopy(getattr(target, "structured_data", None) or {})
    new_sd = _with_settings(old_sd if request.main_row else getattr(target, "structured_data", None), request)
    if is_split(new_sd) and len(order_names(new_sd)) > CONSTRUCTION_WORKERS_MAX:
        raise SaveRefused(TOO_MANY_MESSAGE.format(limit=CONSTRUCTION_WORKERS_MAX), "ITEM_WORKERS_TOO_MANY")
    if ITEM_LOAD_KEY in request.payload:
        saved.load = _apply_loads(new_sd, request.payload[ITEM_LOAD_KEY], request.actor_name)
    target.structured_data = new_sd
    saved.names = (order_names(old_sd), order_names(new_sd))
    saved.refs = minted_refs(old_sd, new_sd)
    changes = diff_structured(old_sd, new_sd, max_changes=-1).changes
    flag_modified(target, "structured_data")
    target.structured_updated_at = now_utc_naive()
    db.add(OrderEvent(
        order_id=target.id, event_type="SHIPMENT_SETTINGS_UPDATED",
        payload={"domain": "SHIPMENT_DOMAIN", "action": "UPDATE_SHIPMENT_SETTINGS",
                 "change_method": "API", "source_screen": "erp_shipment_dashboard"},
        created_by_user_id=request.actor_id,
    ))
    saved.rows = record_field_changes(
        db, changes, order_id=int(target.id), actor_user_id=request.actor_id, change_set_id=saved.change_set)


def _log_save(order: Order, request: SaveRequest, saved: SavedChanges) -> None:
    """감사 기록 한 줄. 바뀐 값이 없어도 남기고, 칸마다 바뀐 기록과 이을 번호를 늘 넣는다."""
    context = order_audit_context(order)
    log_access(
        describe_order_action(order_id=request.order_id, action="SHIPMENT_UPDATED", **context),
        request.actor_id,
        auto_commit=False,
        action="SHIPMENT_UPDATED", target_type="order", target_id=int(request.order_id),
        detail={
            "fields": sorted(request.payload.keys()),
            "change_set": saved.change_set,
            "change_count": saved.rows,
            **context,
        },
    )


def save_order(db: Any, order: Order, request: SaveRequest) -> tuple[Any, SavedChanges]:
    """주문을 잠그고 판 번호를 견준 뒤 출고 칸을 저장한다. 같은 요청 열쇠로 다시 오면 고치지 않고 앞 답을 준다.

    Returns:
        ``(엔진 결과, 저장하며 알게 된 것)``.

    Raises:
        RevisionError: 다른 사람이 먼저 고쳤거나, 같은 요청 열쇠로 다른 내용을 보냄.
        SaveRefused: 10명 넘음 · 상차지 값 틀림 · 본 시공자 칸 없음.
    """
    saved = SavedChanges()
    order_id = request.order_id

    def change(session: Any, orders: list[Order]) -> dict[int, list[str]]:
        target = orders[0]
        _change_order(session, target, request, saved)
        return {target.id: [f"ORDER_DETAIL:{target.id}", "ORDERS_INDEX"]}

    canonical = json.dumps(request.payload, sort_keys=True, ensure_ascii=False, default=str)
    result = execute_order_mutation(
        db, actor_user_id=request.actor_id, policy_id="SHIPMENT_EDIT", order_ids=[order_id],
        expected_versions=({order_id: request.expected_version} if request.expected_version is not None else None),
        idempotency_key=request.idempotency_key,
        scope_hash=hashlib.sha256(f"shipment_update:{order_id}".encode()).hexdigest(),
        request_hash=hashlib.sha256(canonical.encode()).hexdigest(),
        mutation=change,
    )
    _log_save(order, request, saved)
    return result, saved
