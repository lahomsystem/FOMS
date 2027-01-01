"""첨부 한 줄을 화면에 줄 모양으로 만들고, AS 묶음과 차례를 정한다."""

from __future__ import annotations

from typing import Any

from foms.api.cs.as_orders import ensure_as_upload_anchor_on_order
from foms.areas.attachments.schemas.categories import normalize_attachment_category
from foms.areas.attachments.schemas.sort import next_attachment_sort_order, parse_attachment_sort_order
from foms.areas.attachments.service.permissions import can_delete_order_attachment
from foms.core.files import (
    file_download_url as build_file_download_url,
    file_view_url as build_file_view_url,
    list_thumb_url,
    mid_thumb_url,
)
from foms.services.error_logging import words_for_screen
from models import OrderAttachment


def _att_key(att: OrderAttachment, key: str) -> str | None:
    """첨부 줄에서 저장 열쇠를 글자로 꺼낸다. 비어 있으면 None 이다."""
    value = getattr(att, key, None)
    return str(value) if value is not None and value else None


def resolve_as_log_ref(order: Any, category, raw_as_log_id):
    """AS 첨부를 어느 AS 기록에 묶을지 확인한다. 서버를 거쳐 올리든 저장소로 바로 올리든 같은 규칙을 쓴다.

    Args:
        order: 대상 주문. 그 AS 기록이 정말 있는지 본다.
        category: 정리된 첨부 종류.
        raw_as_log_id: 화면이 보낸 값 그대로. 없으면 None 이나 빈 글자.

    Returns:
        ``(통과, 기록 번호 또는 None, 오류 글 또는 None)``. 값이 없으면 ``(True, None, None)``.
    """
    log_id = str(raw_as_log_id or "").strip()
    if not log_id:
        return True, None, None
    if len(log_id) > 64:
        return False, None, "as_log_id 형식이 올바르지 않습니다."
    if category != "as":
        # 다른 종류의 첨부에 붙으면 회차별로 거르는 화면이 말없이 틀어지므로, 무시하지 않고 거절한다.
        return False, None, "as_log_id 는 AS 첨부에만 지정할 수 있습니다."
    structured = getattr(order, "structured_data", None)
    entries = ((structured or {}).get("shipment") or {}).get("as_log")
    if not isinstance(entries, list):
        entries = []
    for entry in entries:
        if not isinstance(entry, dict) or entry.get("deleted") is True:
            continue
        if str(entry.get("id") or "") == log_id:
            return True, log_id, None
    return False, None, "결합할 AS 기록을 찾을 수 없습니다."


def bind_as_log_id_for_upload(db, order, category, raw_as_log_id, user):
    """올린 첨부를 묶을 AS 기록을 정한다. 보낸 값이 있으면 확인하고, AS 첨부인데 비어 있으면 지금 회차에 묶는다.

    Args:
        db: 세션.
        order: 대상 주문.
        category: 정리된 첨부 종류.
        raw_as_log_id: 화면이 보낸 값 그대로.
        user: 올린 직원.

    Returns:
        ``(통과, 기록 번호 또는 None, 오류 글 또는 None)``.
    """
    ok, log_id, err = resolve_as_log_ref(order, category, raw_as_log_id)
    if not ok or log_id or category != "as":
        return ok, log_id, err

    try:
        return True, ensure_as_upload_anchor_on_order(db, order, user), None
    except ValueError as exc:
        return False, None, words_for_screen(exc, "AS 첨부 위치를 만들지 못했습니다. 잠시 뒤 다시 해 주세요.", "as-upload-anchor")


def resolve_as_sort_order(db, order_id, category, as_log_id, raw):
    """올린 첨부의 차례를 정한다. AS 첨부인데 차례를 보내지 않았으면 같은 기록의 맨 뒤에 놓고, 다른 종류는 비워 둔다.

    Args:
        db: 세션.
        order_id: 주문 번호.
        category: 정리된 첨부 종류.
        as_log_id: 묶인 AS 기록 번호. 없으면 None.
        raw: 화면이 보낸 값 그대로.

    Returns:
        ``(통과, 차례 또는 None, 오류 글 또는 None)``.
    """
    ok, sort_order, err = parse_attachment_sort_order(raw)
    if not ok:
        return False, None, err
    if sort_order is None and category == "as":
        sort_order = next_attachment_sort_order(db, order_id, as_log_id)
    return True, sort_order, None


def get_erp_media_max_size(filename):
    """파일 꼴마다 올릴 수 있는 가장 큰 크기(바이트)를 돌려준다."""
    if "." not in filename:
        return 10 * 1024 * 1024
    ext = filename.rsplit(".", 1)[1].lower()
    image_exts = ["jpg", "jpeg", "png", "gif", "webp", "heic", "heif"]
    video_exts = ["mp4", "mov", "avi", "mkv", "webm"]
    if ext in image_exts:
        return 20 * 1024 * 1024
    if ext in video_exts:
        return 500 * 1024 * 1024
    return 20 * 1024 * 1024


def serialize_attachment(
    att: OrderAttachment,
    *,
    order: Any | None = None,
    user: Any | None = None,
) -> dict:
    """첨부 한 줄을 보기 · 내려받기 · 작은 그림 주소까지 붙여 화면에 줄 모양으로 만든다."""
    data = att.to_dict()
    data["category"] = normalize_attachment_category(data.get("category")) or "measurement"
    storage_key = _att_key(att, "storage_key")
    thumbnail_key = _att_key(att, "thumbnail_key")
    data["view_url"] = build_file_view_url(storage_key) if storage_key else ""
    data["download_url"] = build_file_download_url(storage_key) if storage_key else ""
    data["thumbnail_view_url"] = build_file_view_url(thumbnail_key) if thumbnail_key else None
    # 작은 칸에 쓰는 320px 그림 주소. 그림이 아니면 None 이고, 화면은 위의 주소를 쓴다.
    data["small_url"] = list_thumb_url(storage_key)
    # 첨부 창의 카드처럼 중간 크기 칸에 쓰는 640px 그림 주소.
    data["mid_url"] = mid_thumb_url(storage_key)
    if order is not None and user is not None:
        # 지금 쓰는 최종 도면은 누구도 지울 수 없다. 눌러도 안 지워지는 휴지통 버튼이 나오지 않게 한다.
        data["can_delete"] = (
            storage_key not in _current_drawing_keys(order)
            and can_delete_order_attachment(user, order, att)
        )
    return data


def _current_drawing_keys(order: Any) -> set[str]:
    sd = getattr(order, "structured_data", None)
    files = sd.get("drawing_current_files") if isinstance(sd, dict) else None
    return {
        str(f.get("key") or "").strip()
        for f in (files or []) if isinstance(f, dict) and f.get("key")
    }
