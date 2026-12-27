"""주문을 휴지통으로 보내고 되살린다."""

from __future__ import annotations

import copy
import datetime
import hashlib
import json
from functools import partial
from typing import Any, TypedDict, Unpack

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_rules.service.mutation import (
    MutationResult,
    OrderNotFoundError,
    execute_order_mutation,
)
from foms.areas.order_rules.service.state_axes import read_deleted
from foms.areas.order_trash.queries.orders import lock_order
from foms.services.datetime_kst import format_datetime_kst, now_utc_naive
from foms.services.orders.remake_service import (
    close_on_order_cancel as close_remake_on_order_cancel,
)
from models import Order, OrderEvent

# 주문 이벤트의 이름.
EVENT_SOFT_DELETED = "ORDER_SOFT_DELETED"
EVENT_RESTORED = "ORDER_RESTORED"

# 같은 요청을 두 번 처리하지 않으려고 남기는 기록에 적는 일 이름.
POLICY_SOFT_DELETE = "ORDER_SOFT_DELETE"
POLICY_RESTORE = "ORDER_RESTORE"

# 휴지통 목록이 이 글자를 그대로 견줘 늦은 것부터 세우므로 자릿수가 늘 같아야 한다.
_DELETED_AT_FORMAT = "%Y-%m-%d %H:%M:%S"

# 화면에 지운 때를 적는 꼴(한국 시각).
_TRASH_AT_DISPLAY_FORMAT = "%m-%d %H:%M"

# 지우거나 되살리면 비울 캐시. 주문 상세는 주문마다 따로 더한다.
_CACHE_FAMILIES = ("ORDERS_INDEX", "TRASH_INDEX")


def _digest(*parts: object) -> str:
    """같은 값이면 늘 같은 글자가 나오는 지문. 같은 요청이 또 왔는지 가릴 때 쓴다."""
    payload = json.dumps(list(parts), sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _write_delete_projection(
    order: Order,
    *,
    deleted: bool,
    actor_user_id: int,
    reason: str | None,
    now: datetime.datetime,
) -> None:
    """주문에 지운 때 · 사람 · 까닭을 적거나 비운다. 진행 상태(``order.status``)는 건드리지 않는다."""
    stamp = now.strftime(_DELETED_AT_FORMAT)
    order.deleted_at = stamp if deleted else None

    sd = copy.deepcopy(order.structured_data) if isinstance(order.structured_data, dict) else {}
    if deleted:
        sd["delete"] = {
            "deleted_by": actor_user_id,
            "deleted_at": stamp,
            "reason": reason,
        }
    else:
        sd.pop("delete", None)
    order.structured_data = sd
    flag_modified(order, "structured_data")
    if deleted:
        # 주문을 지우면 열려 있던 재시공 건도 닫는다. 되살려도 다시 열지는 않는다.
        close_remake_on_order_cancel(order, actor_user_id=actor_user_id, now=now)


def read_order_trash(order: Any) -> dict[str, Any]:
    """화면에 적을 휴지통 정보. 언제 왜 지웠는지를 보이는 글로 준다.

    휴지통을 말하는 화면은 모두 이 함수를 읽어 같은 글을 보인다. 지웠는지를 가리는 자리에서는 이 값 대신
    ``read_deleted`` 를 쓴다.

    Args:
        order: 주문. 못 찾았으면 None 을 줘도 된다.

    Returns:
        ``trashed``(휴지통에 있는지) · ``trashed_at_text``(지운 때. 모르면 빈 글) ·
        ``trashed_note``(지운 까닭. 없으면 빈 글).
    """
    blank = {"trashed": False, "trashed_at_text": "", "trashed_note": ""}
    if order is None:
        return blank
    # 휴지통 화면에서 되살린 주문에는 지운 때와 까닭이 남아 있을 수 있다. 되살아난 주문에 지운 때가 뜨지 않게
    # 휴지통에 없으면 읽지 않는다.
    if read_deleted(order) != "DELETED":
        return blank
    meta = getattr(order, "structured_data", None)
    delete_meta = meta.get("delete") if isinstance(meta, dict) else None
    if not isinstance(delete_meta, dict):
        delete_meta = {}
    # 옛 방식으로 지운 주문은 칸이 비어 있고 문서에만 때가 남아 있을 수 있다. 둘 다 없으면 빈 글을 준다.
    stamp = getattr(order, "deleted_at", None) or delete_meta.get("deleted_at")
    return {
        "trashed": True,
        "trashed_at_text": format_datetime_kst(stamp, _TRASH_AT_DISPLAY_FORMAT) or "",
        "trashed_note": str(delete_meta.get("reason") or "").strip(),
    }


class _Options(TypedDict, total=False):
    """지우거나 되살릴 때 더 줄 수 있는 값."""

    reason: str | None  # 까닭. 이벤트에 함께 남는다
    expected_version: int | None  # 화면이 본 판 번호. 지금 번호와 다르면 RevisionConflictError 가 난다
    idempotency_key: str | None  # 같은 요청이 두 번 와도 한 번만 처리하게 하는 열쇠
    now: datetime.datetime | None  # 기준 시각(UTC). 안 주면 지금이다


def _write_change(
    session: Session,
    locked: list[Order],
    *,
    deleted: bool,
    actor_user_id: int,
    reason: str | None,
    now: datetime.datetime,
) -> dict[int, list[str]]:
    """잠근 주문에 지움 · 되살림을 적고 이벤트를 싣는다. 주문마다 비울 캐시 이름을 돌려준다."""
    families: dict[int, list[str]] = {}
    for order in locked:
        _write_delete_projection(order, deleted=deleted, actor_user_id=actor_user_id, reason=reason, now=now)
        session.add(OrderEvent(
            order_id=order.id,
            event_type=EVENT_SOFT_DELETED if deleted else EVENT_RESTORED,
            payload={"actor_user_id": actor_user_id, "reason": reason},
            created_by_user_id=actor_user_id,
            created_at=now,
        ))
        families[order.id] = list(_CACHE_FAMILIES) + [f"ORDER_DETAIL:{order.id}"]
    return families


def _transition(
    session: Session,
    order_id: int,
    actor_user_id: int,
    *,
    target_deleted: bool,
    reason: str | None = None,
    expected_version: int | None = None,
    idempotency_key: str | None = None,
    now: datetime.datetime | None = None,
) -> MutationResult | None:
    """주문을 지운 상태나 살아 있는 상태로 바꾼다. 이미 그 상태면 아무것도 적지 않고 None 을 준다.

    주문을 먼저 잠그고 상태를 본다. 두 사람이 함께 눌러도 판 번호와 이벤트가 한 번만 늘어난다.
    """
    now = now or now_utc_naive()
    order = lock_order(session, order_id)
    if order is None:
        raise OrderNotFoundError(f"order not found: {order_id}")
    if (read_deleted(order) == "DELETED") == target_deleted:
        return None

    return execute_order_mutation(
        session,
        actor_user_id=actor_user_id,
        policy_id=POLICY_SOFT_DELETE if target_deleted else POLICY_RESTORE,
        order_ids=[order_id],
        expected_versions={order_id: expected_version} if expected_version is not None else None,
        idempotency_key=idempotency_key,
        scope_hash=_digest("scope", order_id),
        request_hash=_digest("request", order_id, target_deleted, reason),
        mutation=partial(_write_change, deleted=target_deleted, actor_user_id=actor_user_id, reason=reason, now=now),
        now=now,
    )


def soft_delete_order(
    session: Session, *, order_id: int, actor_user_id: int, **options: Unpack[_Options],
) -> MutationResult | None:
    """주문을 휴지통으로 보낸다. 커밋은 부르는 쪽이 한다.

    주문은 지워지지 않고 남으며 진행 상태도 그대로다. 없는 주문이면 OrderNotFoundError 가 난다.

    Returns:
        바뀐 판 번호가 든 결과. 이미 휴지통에 있으면 None.
    """
    return _transition(session, order_id, actor_user_id, target_deleted=True, **options)


def restore_order(
    session: Session, *, order_id: int, actor_user_id: int, **options: Unpack[_Options],
) -> MutationResult | None:
    """휴지통에 있는 주문을 되살린다. 커밋은 부르는 쪽이 한다.

    지운 때와 까닭만 비우고 진행 상태는 건드리지 않는다. 없는 주문이면 OrderNotFoundError 가 난다.

    Returns:
        바뀐 판 번호가 든 결과. 휴지통에 없으면 None.
    """
    return _transition(session, order_id, actor_user_id, target_deleted=False, **options)
