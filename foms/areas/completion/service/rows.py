"""완료 목록에 보여 줄 줄을 만든다. 주문 한 건이 한 줄이고, 다녀온 날마다 한 줄씩 따로 보태기도 한다."""

from __future__ import annotations

import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy.orm import Session, scoped_session

from foms.areas.completion import queries
from foms.areas.completion.schemas import CompletionAsk, CompletionRow, PhotoRow, SignatureRow, UploaderSide
from foms.areas.completion.service import as_visits, feed, work_days
from foms.core.clock import format_datetime_kst
from foms.core.files import file_download_url, file_view_url
from foms.core.order_doc import read_doc
from foms.services.as_content_safety import combined_as_content_text
from foms.services.erp_permissions import is_order_related_to_user
from foms.services.construction.photo_products import Uploader, group_photos, in_group_order
from foms.services.files.list_thumb import list_thumb_url
from foms.services.orders.drawing_confirm_partial import active_items
from foms.services.orders.manager_names import manager_label_from_parties
from foms.services.shipment.main_installers import main_names

if TYPE_CHECKING:
    from models import Order, OrderAttachment, User

__all__ = ["as_visit_rows", "completion_rows", "photo_url", "work_day_rows"]

#: 완료할 때 받은 고객 서명 파일은 이름이 이렇게 시작한다.
SIGNATURE_PREFIX = "signature_"
#: 품목 이름을 이어 적을 때의 길이.
ITEMS_LENGTH = 80


def photo_url(storage_key: str | None) -> str:
    """사진을 보는 주소를 돌려준다. 저장된 파일이 없으면 빈 글자."""
    return file_view_url(storage_key) if storage_key else ""


def _is_signature(photo: OrderAttachment) -> bool:
    return (photo.filename or "").startswith(SIGNATURE_PREFIX)


def _uploader_ids(order: Order, photos: list[OrderAttachment]) -> dict[int, int | None]:
    """AS 사진마다 올린 사람의 번호를 찾는다. 사진에 없으면 함께 적은 AS 기록을 본다."""
    as_photos = [photo for photo in photos if photo.category == queries.AS_CATEGORY]
    if not as_photos:
        return {}
    entries = (read_doc(order.structured_data).get("shipment") or {}).get("as_log")
    writers = {
        str(entry.get("id") or ""): entry.get("by_id")
        for entry in (entries if isinstance(entries, list) else []) if isinstance(entry, dict)
    }
    return {photo.id: _user_id(photo.user_id or writers.get(str(photo.as_log_id or ""))) for photo in as_photos}


def _user_id(value: Any) -> int | None:
    try:
        return int(value) if value else None
    except (TypeError, ValueError):
        return None


def _uploader_sides(
    db: Session | scoped_session, orders: list[Order], photos: dict[int, list[OrderAttachment]],
) -> dict[int, UploaderSide]:
    """AS 사진마다 시공팀이 올렸는지 AS 담당이 올렸는지 가린다. 사람은 한 번에 모아 읽는다."""
    uploaders: dict[int, int | None] = {}
    for order in orders:
        uploaders.update(_uploader_ids(order, photos.get(order.id, [])))
    team = queries.construction_team_ids(db, {user_id for user_id in uploaders.values() if user_id})
    return {photo_id: "installer" if user_id in team else "as_staff" for photo_id, user_id in uploaders.items()}


def _joint_uploaders(
    db: Session | scoped_session, orders: list[Order], photos: dict[int, list[OrderAttachment]],
) -> dict[int, Uploader]:
    """둘 이상이 시공한 집의 시공 사진을 올린 사람. 그 집 사진은 사람마다 묶어 보인다."""
    return queries.photo_uploaders(db, {
        photo.user_id
        for order in orders if len(main_names(order.structured_data)) > 1
        for photo in photos.get(order.id, []) if photo.category == queries.CONSTRUCTION_CATEGORY and photo.user_id
    })


def _photo_row(photo: OrderAttachment, uploader_side: UploaderSide | None) -> PhotoRow:
    return {
        "id": photo.id,
        "filename": photo.filename,
        "file_type": photo.file_type or "image",
        "category": photo.category,
        "uploader_side": uploader_side,
        "storage_key": photo.storage_key,
        "view_url": photo_url(photo.storage_key),
        "small_url": list_thumb_url(photo.storage_key),
        "download_url": file_download_url(photo.storage_key) if photo.storage_key else "",
        "created_at": format_datetime_kst(photo.created_at, "%Y-%m-%d %H:%M") if photo.created_at else None,
    }


def _signature_row(photos: list[OrderAttachment], evidence: dict[str, Any]) -> SignatureRow | None:
    """주문에 걸린 서명을 찾는다. 다시 서명해 남은 옛 서명은 고르지 않는다."""
    signature: SignatureRow | None = None
    for photo in photos:
        if _is_signature(photo) and photo.id == evidence.get("signature_att_id"):
            signature = {
                "id": photo.id,
                "view_url": photo_url(photo.storage_key),
                "small_url": list_thumb_url(photo.storage_key),
                "signed_by_name": evidence.get("signed_by_name") or "",
            }
    return signature


def _item_names(doc: dict[str, Any]) -> list[str]:
    """취소하지 않은 품목의 이름만 모은다. 이름을 적지 않은 품목은 뺀다."""
    names = [(item.get("product_name") or "").strip() for item in active_items(doc) if isinstance(item, dict)]
    return [name for name in names if name]


def _order_row(
    order: Order, photos: list[OrderAttachment], sides: dict[int, UploaderSide], uploaders: dict[int, Uploader],
    attempt: dict[str, str] | None, today: datetime.date,
) -> CompletionRow:
    doc = read_doc(order.structured_data)
    construction = (doc.get("schedule") or {}).get("construction") or {}
    construction_date = construction.get("date")
    parties = doc.get("parties") or {}
    customer_name = (parties.get("customer") or {}).get("name") or order.customer_name or "-"
    manager_name = manager_label_from_parties(parties) or order.manager_name or "-"
    item_names = _item_names(doc)
    as_content = (doc.get("shipment") or {}).get("as_content") or ""
    as_content_text = combined_as_content_text(doc, notes_fallback=order.notes or "")
    evidence = (doc.get("construction") or {}).get("evidence") or {}
    signature = _signature_row(photos, evidence)
    groups = group_photos(doc, [(photo.id, photo.user_id) for photo in photos
                                if photo.category == queries.CONSTRUCTION_CATEGORY and not _is_signature(photo)], uploaders)
    photo_rows = in_group_order(
        [_photo_row(photo, sides.get(photo.id)) for photo in photos if not _is_signature(photo)], groups)
    return {
        "id": order.id,
        "status": order.status,
        "is_self_measurement": order.is_self_measurement,
        "construction_date": construction_date,
        "customer_name": customer_name,
        "manager_name": manager_name,
        "product_summary": ", ".join(item_names)[:ITEMS_LENGTH] or "-",
        "items_label": " · ".join(item_names)[:ITEMS_LENGTH] or "-",
        "as_content": as_content,
        "as_content_text": as_content_text,
        "construction_fail_history": doc.get("construction_fail_history") or [],
        "construction_photos": photo_rows,
        "photo_groups": groups,
        "signature": signature,
        "photo_count": sum(row["category"] == queries.CONSTRUCTION_CATEGORY for row in photo_rows),
        "as_photo_count": sum(row["category"] == queries.AS_CATEGORY for row in photo_rows),
        **feed.row_extras(order, doc, attempt, today),
    }


def completion_rows(db: Session | scoped_session, orders: list[Order], today: datetime.date) -> list[CompletionRow]:
    """주문을 목록의 줄로 바꾼다. 차례는 `orders` 를 그대로 따른다."""
    order_ids = [order.id for order in orders]
    if not order_ids:
        return []
    attempts = feed.latest_attempts(db, order_ids)
    photos = queries.photos_by_order(db, order_ids)
    sides = _uploader_sides(db, orders, photos)
    uploaders = _joint_uploaders(db, orders, photos)
    return [_order_row(order, photos.get(order.id, []), sides, uploaders, attempts.get(order.id), today)
            for order in orders]


def _of_people(rows: list[dict[str, Any]], ask: CompletionAsk) -> list[dict[str, Any]]:
    """관리자가 고른 시공 기사와 영업 담당의 줄만 남긴다."""
    if ask.worker:
        rows = [row for row in rows if ask.worker in row["installer"].split(as_visits.NAME_JOIN)]
    if ask.manager:
        rows = [row for row in rows if row["manager_name"] == ask.manager]
    return rows


def as_visit_rows(db: Session | scoped_session, user: User, ask: CompletionAsk) -> list[dict[str, Any]]:
    """AS 를 다녀온 날마다 한 줄씩 만든다. 볼 수 있는 줄인지는 `load_as_visits` 가 가린다."""
    rows = as_visits.load_as_visits(
        db, user, today=ask.today, period=ask.period,
        scope_filter=(lambda query: queries.in_partner(query, ask.partner_org)) if ask.partner_org else None,
        focus_order_id=ask.focus_order_id, query_text=ask.words, view_url=photo_url,
    )
    return _of_people(rows, ask)


def work_day_rows(db: Session | scoped_session, user: User, ask: CompletionAsk) -> list[dict[str, Any]]:
    """시공을 다 끝내지 못하고 돌아온 날마다 한 줄씩 만든다.

    시공 기사에게는 지금은 다른 기사가 맡은 주문이라도 자기가 다녀온 날을 보여 준다.
    """
    own_names = (user.name or "", user.username or "") if ask.mine_only and ask.view == feed.VIEW_FIELD else ()
    rows = work_days.load_work_days(
        db, queries.orders_of_people(db, user, mine_only=ask.mine_only, partner_org=ask.partner_org),
        today=ask.today, period=ask.period, focus_order_id=ask.focus_order_id, query_text=ask.words,
        view_url=photo_url, keep=(lambda order: is_order_related_to_user(order, user)) if ask.mine_only else None,
        wide_query=queries.orders_of_people(db, user, mine_only=False, partner_org=ask.partner_org),
        own_names=own_names,
    )
    return _of_people(rows, ask)
