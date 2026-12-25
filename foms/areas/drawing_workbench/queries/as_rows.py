"""작업판의 AS 줄에 쓸 자료를 DB 에서 읽는다."""

from __future__ import annotations

from typing import Any, Mapping

from foms.areas.drawing_as.service.drawing import current_round
from foms.services.attachment_sort import attachment_sort_key
from foms.services.files.list_thumb import list_thumb_url
from foms.services.orders.as_log import current_reception_entry
from models import OrderAttachment


def build_as_media(db: Any, order_id: int, sd: Mapping[str, Any]) -> dict[str, Any]:
    """실행판 AS 카드의 사진 · 동영상(설계서 §4.4 2판) — 조회 1번.

    AS 첨부(``category='as'``) 중 지금 차수 부탁 기록(``request_log_id``)과 지금 AS 접수 기록에 묶인 것만.
    흐름 1(접수 창 사진) · 흐름 2(시작 창 사진) · AS 화면 부탁(작은 창 사진)이 모두 여기에 모인다.
    다른 AS 기록의 사진은 주문 화면 AS 기록에서 본다.

    Returns:
        ``{"groups": [{"label", "items"}], "total"}`` — 사진은 실행판 이미지 보기(``as_media``)의 차례를 든다.
    """
    sd = dict(sd) if isinstance(sd, Mapping) else {}
    cur = current_round(sd) or {}
    reception = current_reception_entry(sd) or {}
    request_id = str(cur.get("request_log_id") or "")
    reception_id = str(reception.get("id") or "")
    ids = [i for i in (request_id, reception_id) if i]
    if not ids:
        return {"groups": [], "total": 0}
    rows = (db.query(OrderAttachment)
            .filter(OrderAttachment.order_id == order_id, OrderAttachment.category == "as",
                    OrderAttachment.as_log_id.in_(ids))
            .all())
    rows.sort(key=attachment_sort_key)
    viewer_index = 0
    groups = []
    for label, log_id in (("도면 부탁 때", request_id), ("AS 접수 때", reception_id)):
        items = []
        for att in rows:
            if not log_id or str(att.as_log_id or "") != log_id or not att.storage_key:
                continue
            is_video = str(att.file_type or "") == "video"
            item = {
                "filename": att.filename or "file",
                "is_video": is_video,
                "key": att.storage_key,
                "view_url": "/api/files/view/" + att.storage_key,
                "download_url": "/api/files/download/" + att.storage_key,
                # 88px 칸 — 320px 작은 그림 길 먼저(30일 캐시), 만들 수 없으면 옛 썸네일 · 원본. 크게 보기는 data-view-url.
                "thumb_url": (list_thumb_url(att.storage_key)
                              or "/api/files/view/" + (att.thumbnail_key or att.storage_key)),
                "viewer_index": None,
            }
            if not is_video:
                item["viewer_index"] = viewer_index
                viewer_index += 1
            items.append(item)
        if items:
            groups.append({"label": label, "items": items})
    return {"groups": groups, "total": sum(len(g["items"]) for g in groups)}
