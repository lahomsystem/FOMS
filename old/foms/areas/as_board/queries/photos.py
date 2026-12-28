"""목록에 보일 작은 사진과 견줄 사진의 주소를 찾는다."""

from __future__ import annotations

from typing import Any

from foms.core.files import file_view_url as build_file_view_url
from foms.services.datetime_kst import parse_iso_date
from foms.services.feature_flags import env_bool_or_mobile_v2
from foms.services.files.list_thumb import mid_thumb_url
from models import OrderAttachment

_IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp")


def as_thumb_enabled(*, mobile_v2_active: bool = False) -> bool:
    """모바일 AS 카드에 작은 사진을 보일지 정한다.

    Args:
        mobile_v2_active: 지금 사용자가 새 모바일 화면을 쓰는지.

    Returns:
        설정이 켜져 있거나, 설정이 없고 ``mobile_v2_active`` 이면 True.
    """
    return env_bool_or_mobile_v2(
        "FOMS_V3_AS_THUMB_ENABLED",
        mobile_v2_active=mobile_v2_active,
    )


def _is_image_filename(filename: str | None) -> bool:
    name = (filename or "").strip().lower()
    if not name:
        return False
    return name.endswith(_IMAGE_SUFFIXES)


def _attachment_image_url(attachment: OrderAttachment) -> str | None:
    thumb_key = (attachment.thumbnail_key or "").strip()
    if thumb_key:
        return build_file_view_url(thumb_key)
    storage_key = (attachment.storage_key or "").strip()
    if not storage_key:
        return None
    if (attachment.file_type or "").strip().lower() == "image" or _is_image_filename(
        attachment.filename
    ):
        return build_file_view_url(storage_key)
    return None


def _load_as_attachments(order_ids: list[int], db: Any) -> list[OrderAttachment]:
    """주문들의 AS 첨부를 주문 번호, 올린 차례로 한 번에 읽는다."""
    return (
        db.query(OrderAttachment)
        .filter(
            OrderAttachment.order_id.in_(order_ids),
            OrderAttachment.category == "as",
        )
        .order_by(OrderAttachment.order_id.asc(), OrderAttachment.created_at.asc())
        .all()
    )


def orders_with_as_photos(order_ids: list[int], db: Any) -> set[int]:
    """AS 첨부가 하나라도 있는 주문 번호를 한 번에 읽는다. 물을 주문이 없으면 DB 에 묻지 않는다."""
    if not order_ids:
        return set()
    found = (
        db.query(OrderAttachment.order_id)
        .filter(OrderAttachment.order_id.in_(order_ids), OrderAttachment.category == "as")
        .distinct()
        .all()
    )
    return {row[0] for row in found}


def batch_resolve_as_thumbnail_urls(order_ids: list[int], db: Any) -> dict[int, str | None]:
    """주문마다 첫 AS 사진의 작은 그림 주소를 찾는다.

    Args:
        order_ids: 지금 쪽의 주문 번호들.
        db: SQLAlchemy 세션.

    Returns:
        ``{주문 번호: 그림 주소}``. 보일 사진이 없는 주문은 넣지 않는다.
    """
    if not as_thumb_enabled() or not order_ids:
        return {}

    urls: dict[int, str | None] = {}
    for attachment in _load_as_attachments(order_ids, db):
        oid = int(attachment.order_id)
        if oid in urls:
            continue
        url = _attachment_image_url(attachment)
        if url:
            urls[oid] = url
    return urls


def _compare_photo_entry(attachment: OrderAttachment) -> dict[str, str] | None:
    """사진인 AS 첨부를 ``{thumb, full, name}`` 으로 만든다. 사진이 아니면 None.

    그리드 <img> 용 thumb 는 640 중간 크기 그림 길(그림이 아니면 썸네일 키 · 원본), 전체 이미지 view_url 은 full(뷰어)로 쓴다.
    이미지가 아니면(문서/영상) None → 대조 그리드에서 제외.

    Args:
        attachment: AS 카테고리 OrderAttachment 1건.

    Returns:
        {thumb, full, name} 매핑 또는 이미지가 아니면 None.
    """
    storage_key = (attachment.storage_key or "").strip()
    if not storage_key:
        return None
    is_image = (attachment.file_type or "").strip().lower() == "image" or _is_image_filename(
        attachment.filename
    )
    if not is_image:
        return None
    full_url = build_file_view_url(storage_key)
    thumb_key = (attachment.thumbnail_key or "").strip()
    # 격자 칸(약 120~240px · 태블릿 2배 화면) = 640 중간 크기 그림 길(브라우저가 30일 기억한다. 320 은 흐리다).
    # 만들 수 없는 key(HEIC · 확장자 없음)면 지금처럼 옛 썸네일 · 원본. 뷰어(full)는 늘 원본.
    thumb_url = mid_thumb_url(storage_key) or (build_file_view_url(thumb_key) if thumb_key else full_url)
    return {"thumb": thumb_url, "full": full_url, "name": (attachment.filename or "AS 사진")}


def batch_resolve_as_compare_photos(rows, db: Any) -> dict[int, dict[str, list]]:
    """주문별 AS 전/후(before/after) 사진 리스트를 배치 해석 (태블릿 대조 표면용).

    AS 사진에는 전/후 구분 스키마가 없다(``OrderAttachment.category == 'as'`` 만 존재).
    따라서 "가능한 데이터"로 매핑한다: AS 이미지 첨부를 ``created_at`` 기준으로
    ``Order.as_completed_date`` 이전이면 '접수 시'(before), 완료일 당일/이후면 '조치 후'(after)로
    나눈다. 완료일이 없으면(미완료 건) 전량 before, after 는 빈 리스트(→ placeholder). 단일
    ``in_()`` 쿼리로 페이지 전체를 해석해 N+1 을 만들지 않는다(batch_resolve_as_thumbnail_urls 정합).

    Args:
        rows: 현재 페이지 Order 리스트(각 ``as_completed_date`` 보유).
        db: SQLAlchemy 세션.

    Returns:
        ``{order_id: {'before': [ {thumb, full, name} ], 'after': [ ... ] }}``.
    """
    order_ids = [r.id for r in rows]
    result: dict[int, dict[str, list]] = {
        oid: {"before": [], "after": []} for oid in order_ids
    }
    if not order_ids:
        return result
    completed_map = {
        r.id: parse_iso_date(getattr(r, "as_completed_date", None)) for r in rows
    }
    for attachment in _load_as_attachments(order_ids, db):
        entry = _compare_photo_entry(attachment)
        if entry is None:
            continue
        bucket = result.get(int(attachment.order_id))
        if bucket is None:
            continue
        completed = completed_map.get(int(attachment.order_id))
        created = attachment.created_at.date() if attachment.created_at else None
        if completed is not None and created is not None and created >= completed:
            bucket["after"].append(entry)
        else:
            bucket["before"].append(entry)
    return result
