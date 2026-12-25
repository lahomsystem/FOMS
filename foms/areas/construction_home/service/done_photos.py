"""시공을 끝낸 집의 올린 사진과 서명을 보여 줄 값으로 만든다."""

from __future__ import annotations

from typing import Any

from sqlalchemy import and_, or_, select

from foms.services.files.list_thumb import list_thumb_url
from foms.services.orders.as_cycle_service import current_cycle
from foms.services.orders.as_installer_done import installer_done_entry
from models import OrderAttachment, OrderConstructionAttempt

__all__ = ["build_done_photos", "mark_signatures"]


def _ids(evidence: Any, key: str) -> set[int]:
    values = evidence.get(key) if isinstance(evidence, dict) else None
    return {v for v in values if isinstance(v, int)} if isinstance(values, list) else set()


def _view(att: Any) -> dict:
    key = str(att.storage_key or "")
    is_video = str(att.file_type or "") == "video"
    return {"id": att.id, "url": f"/api/files/view/{key}", "is_video": is_video,
            "thumb_url": "" if is_video else (list_thumb_url(key) or "")}


def _evidences(db: Any, order: Any) -> list[dict]:
    """지금 증빙 + 지난 방문에 봉인된 증빙(나눠 시공 · 재방문). 쿼리 1번."""
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    sealed = db.execute(select(OrderConstructionAttempt.evidence)
                        .where(OrderConstructionAttempt.order_id == order.id)).scalars()
    construction = sd.get("construction")
    live = construction.get("evidence") if isinstance(construction, dict) else None
    return [ev for ev in (live, *sealed) if isinstance(ev, dict)]


def mark_signatures(db: Any, order: Any, items: list[dict]) -> None:
    """시공 첨부 목록 줄마다 고객 서명인지(``is_signature``) 적는다 — [사진 다시 올리기]가 서명은 지우지 않게(12-22)."""
    signatures = {ev.get("signature_att_id") for ev in _evidences(db, order)} if items else set()
    for item in items:
        item["is_signature"] = item.get("id") in signatures


def build_done_photos(db: Any, order: Any) -> list[dict]:
    """'시공완료' 상세의 사진 묶음 ``[{label, photos}]`` — 빈 묶음은 뺀다. 쿼리 2번.

    Args:
        db: 세션.
        order: 현장 주문(읽기만 한다).
    """
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    evidences = _evidences(db, order)
    before = set().union(*(_ids(ev, "before") for ev in evidences))
    signatures = {ev.get("signature_att_id") for ev in evidences}

    as_log_id = str((installer_done_entry(sd, current_cycle(sd)) or {}).get("id") or "")
    wanted = OrderAttachment.category == "construction"
    if as_log_id:
        wanted = or_(wanted, and_(OrderAttachment.category == "as", OrderAttachment.as_log_id == as_log_id))
    rows = db.execute(
        select(OrderAttachment).where(OrderAttachment.order_id == order.id, wanted)
        .order_by(OrderAttachment.sort_order.asc().nulls_last(), OrderAttachment.id.asc())).scalars()

    groups: dict[str, list[dict]] = {"시공 전 사진": [], "시공 후 사진": [], "고객 서명": [], "AS 완결 사진": []}
    for att in rows:
        if att.deleted_at is not None or not att.storage_key:
            continue
        if att.category == "as":
            label = "AS 완결 사진"
        elif att.id in signatures:
            label = "고객 서명"
        else:
            label = "시공 전 사진" if att.id in before else "시공 후 사진"
        groups[label].append(_view(att))
    return [{"label": label, "photos": photos} for label, photos in groups.items() if photos]
