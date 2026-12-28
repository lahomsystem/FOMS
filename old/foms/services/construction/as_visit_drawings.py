"""폰 시공 탭 AS 방문 카드 · 현장 상세의 AS 도면(사장님 2026-12-21 "시공 탭에도 AS 도면 있으면 표기 해 줘").

AS 방문 집의 도면 단추가 본 주문 최종 도면만 보고 '도면 없음'을 띄웠다. 기사님 폰 AS 탭 상세
(``as_installer_detail``)와 같은 규칙으로 AS 도면을 센다.

* 사무실이 올린 AS 도면 = 첨부 ``category='as'`` · ``as_kind='drawing'`` 이고 동영상이 아닌 것.
* 도면팀 AS 도면 = ``as_drawing.rounds(sd)`` 가운데 그만두지 않은 차수의 ``files``.

첨부는 카드 목록의 AS 방문 집만 모아 쿼리 한 번으로 읽는다. AS 방문 집이 없으면 쿼리를 내지 않는다.
"""
from __future__ import annotations

from typing import Any, Iterable

from foms.services.attachment_sort import attachment_sort_key
from foms.services.files.list_thumb import PDF_TILE_URL, is_pdf_key, mid_thumb_url
from foms.services.orders import as_drawing
from models import OrderAttachment

OFFICE_TITLE = "사무실이 올린 AS 도면"


def _view_url(key: str) -> str:
    return f"/api/files/view/{key}"


def drawing_pic(key: str, thumbnail_key: str | None = None) -> str:
    """도면 칸에 넣을 그림 주소 — 작은 그림, 없으면 원본. PDF 는 'PDF' 글자 그림(그대로 넣으면 깨진 그림이 된다)."""
    if is_pdf_key(key):
        return PDF_TILE_URL
    return mid_thumb_url(key) or _view_url(thumbnail_key or key)


def office_as_drawings(db: Any, order_ids: Iterable[Any]) -> dict[int, list]:
    """주문 번호별 사무실이 올린 AS 도면 첨부(정렬된 것). 번호가 없으면 쿼리 없이 빈 묶음."""
    ids = sorted({int(i) for i in order_ids if i})
    if not ids:
        return {}
    atts = (db.query(OrderAttachment)
            .filter(OrderAttachment.order_id.in_(ids))
            .filter(OrderAttachment.category == "as")
            .filter(OrderAttachment.as_kind == "drawing").all())
    atts.sort(key=attachment_sort_key)
    out: dict[int, list] = {}
    for att in atts:
        if not att.storage_key or str(att.file_type or "image") == "video":
            continue
        out.setdefault(int(att.order_id), []).append(att)
    return out


def as_drawing_items(sd: Any, office_atts: list | None = None) -> list[dict]:
    """AS 도면 미리보기 목록 ``[{url, thumb, title, is_pdf}]`` — 사무실이 올린 것이 먼저, 그다음 차수 순서."""
    items = []
    for att in office_atts or []:
        key = str(att.storage_key)
        items.append({"url": _view_url(key), "thumb": drawing_pic(key, att.thumbnail_key), "title": OFFICE_TITLE,
                      "is_pdf": is_pdf_key(key)})
    sd = sd if isinstance(sd, dict) else {}
    for rnd in as_drawing.rounds(sd):
        if rnd.get("status") == as_drawing.STATUS_CANCELLED:
            continue
        title = f"{as_drawing.round_no(sd, rnd)}차 AS 도면"
        for f in rnd.get("files") or []:
            key = str((f or {}).get("key") or "").strip() if isinstance(f, dict) else ""
            if key:
                items.append({"url": _view_url(key), "thumb": drawing_pic(key), "title": title, "is_pdf": is_pdf_key(key)})
    return items


def attach_as_drawings(db: Any, cards: list[dict], rows: list[Any]) -> None:
    """AS 방문 카드에 ``as_drawings``(미리보기 목록) · ``as_drawing_count`` 를 단다. 쿼리 많아야 1번.

    ``rows`` 는 카드를 만든 그날 줄(``structured_data`` 를 든다) — 카드는 단계를 정하면서 구조 자료를 지운다.
    """
    as_ids = [c.get("id") for c in cards if c.get("as_visit")]
    office = office_as_drawings(db, as_ids)
    sd_by_id = {getattr(r, "id", None): getattr(r, "structured_data", None) for r in rows} if as_ids else {}
    for card in cards:
        items = as_drawing_items(sd_by_id.get(card.get("id")), office.get(card.get("id"))) if card.get("as_visit") else []
        card["as_drawings"] = items
        card["as_drawing_count"] = len(items)
