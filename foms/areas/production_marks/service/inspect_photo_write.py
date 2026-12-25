"""검수 사진을 지운다."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.service import inspect_photos as ip
from foms.areas.production_base.service.part_mark_notes import actor_name
from foms.areas.production_base.service.part_mark_write import MarkRefusal
from foms.areas.production_marks.queries.event_trail import add_event_and_audit
from foms.areas.production_marks.queries.inspect_photo_write import (
    alive_order,
    drawing_number,
)
from foms.areas.production_marks.schemas.inspect_photo_write import (
    FORBIDDEN_MESSAGE,
    PHOTO_GONE_MESSAGE,
)
from foms.services.datetime_kst import now_utc_naive
from foms.services.files.purge_policy import ATTACHMENT_PURGE_GRACE
from foms.services.orders.drawing_factory import sheet_factory
from foms.services.orders.revision import lock_order_row
from foms.services.orders.state_axes import read_main_stage
from foms.services.sidefx_outbox import enqueue_side_effect

DELETED_EVENT = "PRODUCTION_INSPECT_PHOTO_DELETED"
MADE_DELETE_MESSAGE = "제작 완료한 뒤에는 관리자만 사진을 지울 수 있어요."


def delete_photo(db: Any, user: Any, photo_id: int) -> dict[str, Any]:
    """사진 한 장 지우기(커밋 전까지) — 지운 표시 + 파일 지우기 예약 + 이벤트 · 감사.

    공장과 제작 완료 여부는 사진이 지금 붙어 있는 도면으로 본다(붙은 도면이 없으면 올릴 때의 도면 · 공장).

    Raises:
        MarkRefusal: 거절(상태 · 코드 · 글).
    """
    found = ip.find_row(db, photo_id)
    if found is None:
        raise MarkRefusal(404, "NOT_FOUND", PHOTO_GONE_MESSAGE)
    order = alive_order(user, lock_order_row(db, int(found.order_id)))
    row = ip.find_row(db, photo_id)  # 잠근 뒤 다시 — 그 사이 다른 태블릿이 먼저 지웠을 수 있다
    if row is None:
        raise MarkRefusal(404, "NOT_FOUND", PHOTO_GONE_MESSAGE)
    sd = order.structured_data or {}
    key = next(iter(ip.rows_by_key(sd, [row])), row.drawing_key)
    entry = next((e for e in ip.current_entries(sd) if e["key"] == key), None)
    factory = sheet_factory(sd, entry) if entry is not None else int(row.factory)
    if not ip.can_remove(user, sd, key, factory, in_production=read_main_stage(order) == "PRODUCTION"):
        if ip.is_inspector(user, factory):
            raise MarkRefusal(403, "ALREADY_MADE", MADE_DELETE_MESSAGE)
        raise MarkRefusal(403, "FORBIDDEN", FORBIDDEN_MESSAGE)
    now = now_utc_naive()
    row.deleted_at, row.deleted_by_user_id, row.deleted_by_name = now, user.id, actor_name(user)
    number = drawing_number(sd, key)
    event = add_event_and_audit(db, user, order, DELETED_EVENT,
                             {"photo_id": int(row.id), "drawing_key": key, "drawing_no": number, "factory": factory},
                             f"도면 {number} · 검수 사진 1장" if number else "검수 사진 1장", now)
    enqueue_side_effect(db, source_domain="ORDER_EVENT", source_id=event.id, effect_type="STORAGE_DELETE",
                        payload={"object_key": row.storage_key, "order_id": int(order.id)},
                        dedupe_key=f"inspect_photo:{int(row.id)}:{row.storage_key}",
                        available_at=now + ATTACHMENT_PURGE_GRACE, now=now)
    return {"deleted": int(row.id)}
