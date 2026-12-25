"""주문에 붙은 도면 한 장을 적고 지운다."""

from __future__ import annotations

import copy
import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.api.files import build_file_view_url
from foms.areas.drawing_detail.queries.blueprint import _new_event, _remove_attachment
from foms.services.datetime_kst import now_utc_naive
from foms.services.files.upload_authz import validate_upload_key
from foms.services.sidefx_outbox import enqueue_side_effect
from models import Order, OrderAttachment

BLUEPRINT_KEY = "blueprint"          # structured_data 최상위(고객 컨펌 상태와 공유·preserve list)
CURRENT_SUBKEY = "current"           # blueprint 이미지 현재 projection sub-key
VIEW_URL_PREFIX = "/api/files/view/"
EVENT_SET = "BLUEPRINT_SET"
EVENT_REPLACED = "BLUEPRINT_REPLACED"
EVENT_DELETED = "BLUEPRINT_DELETED"
PROVENANCE_TICKET = "ticket"
PROVENANCE_BACKFILL = "migration_backfill"
STORAGE_DELETE = "STORAGE_DELETE"


# --------------------------------------------------------------------------- #
# read helpers
# --------------------------------------------------------------------------- #
def get_current_blueprint(order: Order) -> Optional[dict]:
    """``structured_data['blueprint']['current']`` projection 을 반환(없으면 None).

    Args:
        order: 대상 :class:`~models.Order`.

    Returns:
        현재 blueprint projection dict, 또는 미설정 시 ``None``.
    """
    sd = order.structured_data or {}
    bp = sd.get(BLUEPRINT_KEY)
    if not isinstance(bp, dict):
        return None
    cur = bp.get(CURRENT_SUBKEY)
    return cur if isinstance(cur, dict) else None


def _view_url(object_key: str) -> str:
    """object key → canonical view URL(build_file_view_url 와 동일 규칙, lazy import)."""

    return build_file_view_url(object_key)


def derive_object_key(view_url: Any, order_id: int) -> Optional[str]:
    """canonical ``/api/files/view/<key>`` URL 에서만 object_key 를 유도한다(exact-only).

    URL prefix 가 canonical 이고 그 key 가 대상 order 기준 :func:`validate_upload_key` 를
    통과할 때만 key 를 돌려준다. 외부/비정규 URL 은 **자동 추정하지 않고**(ambiguous
    auto-map 금지) ``None`` 을 돌려준다.

    Args:
        view_url: scalar 에 저장된 URL 원문.
        order_id: 대상 주문 id(key order segment 대조).

    Returns:
        유도된 canonical object key, 또는 ambiguous 이면 ``None``.
    """
    if not isinstance(view_url, str) or not view_url.startswith(VIEW_URL_PREFIX):
        return None
    key = view_url[len(VIEW_URL_PREFIX):]
    ok, _category, _err = validate_upload_key(key, order_id)
    return key if ok else None


# --------------------------------------------------------------------------- #
# projection write helpers (deepcopy + flag_modified)
# --------------------------------------------------------------------------- #
def _write_current(order: Order, current: Optional[dict]) -> None:
    """``structured_data['blueprint']['current']`` 을 설정/삭제하고 flag_modified 한다.

    다른 ``blueprint`` sub-key(고객 컨펌 등)는 보존한다. ``current=None`` 이면 sub-key 제거.
    """
    sd = copy.deepcopy(order.structured_data or {})
    bp = sd.get(BLUEPRINT_KEY)
    if not isinstance(bp, dict):
        bp = {}
    if current is None:
        bp.pop(CURRENT_SUBKEY, None)
    else:
        bp[CURRENT_SUBKEY] = current
    sd[BLUEPRINT_KEY] = bp
    order.structured_data = sd
    flag_modified(order, "structured_data")


def _enqueue_storage_delete(
    session: Session, order_id: int, event_id: int, object_key: str
) -> None:
    """이전 blueprint R2 object 삭제를 STORAGE_DELETE outbox 로 예약한다(동기 삭제 금지)."""
    enqueue_side_effect(
        session, source_domain="ORDER_EVENT", source_id=event_id,
        effect_type=STORAGE_DELETE,
        payload={"object_key": object_key, "order_id": order_id},
        dedupe_key=f"blueprint:{order_id}:{object_key}",
    )


# --------------------------------------------------------------------------- #
# mutations (호출자가 version bump·commit 소유)
# --------------------------------------------------------------------------- #
def set_current_blueprint(
    session: Session, order: Order, *, attachment: OrderAttachment,
    actor_user_id: Optional[int], now: Optional[datetime.datetime] = None,
) -> dict:
    """완료된 ticket 첨부를 현재 blueprint projection 으로 설정한다(교체 시 이전 정리).

    projection(structured_data)·파생 scalar 를 갱신하고 SET/REPLACED event 를 남긴다. 교체면
    이전 object 를 STORAGE_DELETE outbox 로 예약하고 이전 첨부 row 를 제거한다(동기 R2 삭제
    금지). **version bump 는 호출자(complete_ticket REV-00)가 소유** 하므로 여기서 bump 하지
    않는다 — scalar 갱신은 그 version tx 안에서 일어나는 파생 projection 이다.

    Args:
        session: business tx 세션(호출자 소유·commit 미수행).
        order: 대상 주문(호출자가 FOR UPDATE 로 잠갔다고 가정).
        attachment: complete_ticket 이 만든 :class:`~models.OrderAttachment`.
        actor_user_id: 저장 actor(event provenance).
        now: 기준 시각(테스트 주입).

    Returns:
        새 current projection dict.
    """
    now = now or now_utc_naive()
    prev = get_current_blueprint(order)
    prev_key = (prev or {}).get("object_key")
    replacing = bool(prev_key and prev_key != attachment.storage_key)

    view = _view_url(attachment.storage_key)
    current = {
        "attachment_id": attachment.id,
        "object_key": attachment.storage_key,
        "filename": attachment.filename,
        "view_url": view,
        "uploaded_at": now.isoformat(),
        "uploaded_by": actor_user_id,
        "provenance": PROVENANCE_TICKET,
    }
    _write_current(order, current)
    order.blueprint_image_url = view  # 파생 projection(version tx 내부·direct write 아님)

    event = _new_event(
        session, order.id, EVENT_REPLACED if replacing else EVENT_SET,
        {"object_key": attachment.storage_key, "attachment_id": attachment.id,
         "previous_object_key": prev_key}, actor_user_id, now,
    )
    if replacing:
        _enqueue_storage_delete(session, order.id, event.id, prev_key)
        _remove_attachment(session, order.id, (prev or {}).get("attachment_id"), prev_key)
    session.flush()
    return current


def clear_current_blueprint(
    session: Session, order: Order, *,
    actor_user_id: Optional[int], now: Optional[datetime.datetime] = None,
) -> Optional[dict]:
    """현재 blueprint projection 을 삭제하고 이전 object 를 STORAGE_DELETE outbox 로 예약한다.

    projection·scalar 를 비우고 DELETED event 를 남긴다. 이전 object 의 R2 blob 은 동기
    삭제하지 않고 outbox 로 예약한다. version bump 는 호출자(REV-00 mutation)가 소유한다.

    Args:
        session: business tx 세션(호출자 소유·commit 미수행).
        order: 대상 주문(호출자가 FOR UPDATE 로 잠갔다고 가정).
        actor_user_id: 삭제 actor(event provenance).
        now: 기준 시각(테스트 주입).

    Returns:
        제거된 이전 projection dict, 또는 처음부터 없었으면 ``None``.
    """
    now = now or now_utc_naive()
    prev = get_current_blueprint(order)
    if prev is None:
        return None
    _write_current(order, None)
    order.blueprint_image_url = None  # 파생 projection(version tx 내부·direct write 아님)

    obj = prev.get("object_key")
    event = _new_event(
        session, order.id, EVENT_DELETED,
        {"object_key": obj, "attachment_id": prev.get("attachment_id")},
        actor_user_id, now,
    )
    if obj:
        _enqueue_storage_delete(session, order.id, event.id, obj)
    _remove_attachment(session, order.id, prev.get("attachment_id"), obj)
    session.flush()
    return prev
