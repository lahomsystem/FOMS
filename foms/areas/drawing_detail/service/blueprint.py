"""주문에 붙은 도면 한 장을 적고 지운다."""

from __future__ import annotations

import copy
import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.drawing_detail.queries.blueprint import new_event, remove_attachment
from foms.core.files import file_view_url
from foms.services.datetime_kst import now_utc_naive
from foms.services.files.upload_authz import validate_upload_key
from foms.services.sidefx_outbox import enqueue_side_effect
from models import Order, OrderAttachment

BLUEPRINT_KEY = "blueprint"          # structured_data 맨 위 칸(고객 컨펌 상태도 같이 쓰며, 폼 저장 때 보존하는 칸이다)
CURRENT_SUBKEY = "current"           # 그 안에서 지금 도면 기록을 담는 칸
VIEW_URL_PREFIX = "/api/files/view/"
EVENT_SET = "BLUEPRINT_SET"
EVENT_REPLACED = "BLUEPRINT_REPLACED"
EVENT_DELETED = "BLUEPRINT_DELETED"
PROVENANCE_TICKET = "ticket"
PROVENANCE_BACKFILL = "migration_backfill"
STORAGE_DELETE = "STORAGE_DELETE"


# --------------------------------------------------------------------------- #
# 읽기 함수
# --------------------------------------------------------------------------- #
def get_current_blueprint(order: Order) -> Optional[dict]:
    """``structured_data['blueprint']['current']`` 에 적힌 지금 도면 기록을 돌려준다(없으면 None).

    Args:
        order: 대상 :class:`~models.Order`.

    Returns:
        지금 도면 기록 dict. 아직 없으면 ``None``.
    """
    sd = order.structured_data or {}
    bp = sd.get(BLUEPRINT_KEY)
    if not isinstance(bp, dict):
        return None
    cur = bp.get(CURRENT_SUBKEY)
    return cur if isinstance(cur, dict) else None


def _view_url(object_key: str) -> str:
    """저장 key 로 파일 보기 주소를 만든다(``file_view_url`` 과 같은 규칙, 쓸 때 불러온다)."""

    return file_view_url(object_key)


def derive_object_key(view_url: Any, order_id: int) -> Optional[str]:
    """정해진 꼴(``/api/files/view/<key>``)의 주소에서만 저장 key 를 뽑는다.

    앞부분이 정해진 꼴과 같고 그 key 가 이 주문 것으로 :func:`validate_upload_key` 를 통과할 때만
    key 를 돌려준다. 바깥 주소나 꼴이 다른 주소는 어느 파일인지 짐작하지 않고 ``None`` 을 돌려준다.

    Args:
        view_url: 옛 주소 칸에 저장된 원문.
        order_id: 대상 주문 id(key 에 든 주문 번호와 견준다).

    Returns:
        뽑아낸 저장 key. 어느 파일인지 뚜렷하지 않으면 ``None``.
    """
    if not isinstance(view_url, str) or not view_url.startswith(VIEW_URL_PREFIX):
        return None
    key = view_url[len(VIEW_URL_PREFIX):]
    ok, _category, _err = validate_upload_key(key, order_id)
    return key if ok else None


# --------------------------------------------------------------------------- #
# 지금 도면 기록을 쓰는 함수(deepcopy 뒤 flag_modified)
# --------------------------------------------------------------------------- #
def write_current(order: Order, current: Optional[dict]) -> None:
    """``structured_data['blueprint']['current']`` 을 새로 쓰거나 지우고 ``flag_modified`` 를 부른다.

    ``blueprint`` 안의 다른 칸(고객 컨펌 등)은 그대로 둔다. ``current=None`` 이면 그 칸을 없앤다.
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
    """예전 도면 파일을 저장소에서 지우는 일(``STORAGE_DELETE``)을 예약한다. 여기서 바로 지우지 않는다."""
    enqueue_side_effect(
        session, source_domain="ORDER_EVENT", source_id=event_id,
        effect_type=STORAGE_DELETE,
        payload={"object_key": object_key, "order_id": order_id},
        dedupe_key=f"blueprint:{order_id}:{object_key}",
    )


# --------------------------------------------------------------------------- #
# 고치는 함수(버전 올리기와 커밋은 부르는 쪽이 한다)
# --------------------------------------------------------------------------- #
def set_current_blueprint(
    session: Session, order: Order, *, attachment: OrderAttachment,
    actor_user_id: Optional[int], now: Optional[datetime.datetime] = None,
) -> dict:
    """올리기를 마친 첨부를 지금 도면으로 삼는다. 바꾸는 것이면 예전 것을 정리한다.

    ``structured_data`` 의 지금 도면 기록과 옛 주소 칸을 함께 고치고, 주문 이력에 SET 이나 REPLACED 를
    남긴다. 바꾸는 것이면 예전 파일을 지우는 일을 예약하고 예전 첨부 줄을 없앤다(저장소에서 바로 지우지
    않는다). **버전은 부르는 쪽(``complete_ticket``)이 올리므로** 여기서는 올리지 않는다. 옛 주소 칸은 그
    버전을 올리는 저장 안에서 함께 고쳐진다.

    Args:
        session: DB 세션(부르는 쪽 것이며 여기서 커밋하지 않는다).
        order: 대상 주문(부르는 쪽이 FOR UPDATE 로 잠갔다고 본다).
        attachment: ``complete_ticket`` 이 만든 :class:`~models.OrderAttachment`.
        actor_user_id: 저장한 사람(주문 이력에 남는다).
        now: 기준 시각(시험에서 정해 준다).

    Returns:
        새로 적은 지금 도면 기록 dict.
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
    write_current(order, current)
    order.blueprint_image_url = view  # 옛 주소 칸도 함께 맞춘다(버전을 올리는 저장 안이며, 따로 쓰는 것이 아니다)

    event = new_event(
        session, order.id, EVENT_REPLACED if replacing else EVENT_SET,
        {"object_key": attachment.storage_key, "attachment_id": attachment.id,
         "previous_object_key": prev_key}, actor_user_id, now,
    )
    if replacing:
        _enqueue_storage_delete(session, order.id, event.id, prev_key)
        remove_attachment(session, order.id, (prev or {}).get("attachment_id"), prev_key)
    session.flush()
    return current


def clear_current_blueprint(
    session: Session, order: Order, *,
    actor_user_id: Optional[int], now: Optional[datetime.datetime] = None,
) -> Optional[dict]:
    """지금 도면 기록을 지우고, 예전 파일을 저장소에서 지우는 일(``STORAGE_DELETE``)을 예약한다.

    지금 도면 기록과 옛 주소 칸을 비우고 주문 이력에 DELETED 를 남긴다. 저장소의 파일은 바로 지우지 않고
    예약만 한다. 버전은 부르는 쪽이 올린다.

    Args:
        session: DB 세션(부르는 쪽 것이며 여기서 커밋하지 않는다).
        order: 대상 주문(부르는 쪽이 FOR UPDATE 로 잠갔다고 본다).
        actor_user_id: 지운 사람(주문 이력에 남는다).
        now: 기준 시각(시험에서 정해 준다).

    Returns:
        지운 예전 기록 dict. 처음부터 없었으면 ``None``.
    """
    now = now or now_utc_naive()
    prev = get_current_blueprint(order)
    if prev is None:
        return None
    write_current(order, None)
    order.blueprint_image_url = None  # 옛 주소 칸도 함께 비운다(버전을 올리는 저장 안이며, 따로 쓰는 것이 아니다)

    obj = prev.get("object_key")
    event = new_event(
        session, order.id, EVENT_DELETED,
        {"object_key": obj, "attachment_id": prev.get("attachment_id")},
        actor_user_id, now,
    )
    if obj:
        _enqueue_storage_delete(session, order.id, event.id, obj)
    remove_attachment(session, order.id, prev.get("attachment_id"), obj)
    session.flush()
    return prev
