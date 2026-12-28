"""주문을 지울 때 함께 지울 저장소 파일을 모은다."""

from __future__ import annotations

from typing import Any

from foms.core.files import get_storage
from foms.services.error_logging import log_handled_exception
from models import DrawingWizardPending, Order, OrderAttachment, UploadDraft, UploadTicket

__all__ = ["storage_targets_for_orders", "delete_storage_targets"]
VIEW_URL_PREFIX = "/api/files/view/"


def _view_url_key(url: Any) -> str | None:
    text = (url or "").strip()
    if not text.startswith(VIEW_URL_PREFIX):
        return None
    key = text[len(VIEW_URL_PREFIX):].lstrip("/")
    return key if key and ".." not in key else None


def _keys_in_tables(db: Any, ids: list[int]) -> set[str]:
    """첨부 · 올리기 표 · 도면 마법사 · 임시 첨부 줄에 적힌 파일 열쇠."""
    keys: set[str] = set()
    for pair in db.query(OrderAttachment.storage_key, OrderAttachment.thumbnail_key).filter(OrderAttachment.order_id.in_(ids)):
        keys.update(key for key in pair if key)
    for table in (UploadTicket, DrawingWizardPending):
        keys.update(key for (key,) in db.query(table.object_key).filter(table.order_id.in_(ids)) if key)
    for (object_keys,) in db.query(UploadDraft.object_keys).filter(UploadDraft.order_id.in_(ids)):
        keys.update(key for key in (object_keys or []) if isinstance(key, str) and key)
    return keys


def _drawing_keys(structured_data: Any) -> set[str]:
    """주문에 적힌 지금 도면의 파일 열쇠."""
    files = (structured_data or {}).get("drawing_current_files") or []
    keys = {(item.get("key") or "").strip() for item in files if isinstance(item, dict)}
    return {key for key in keys if key and ".." not in key}


def _keys_in_orders(db: Any, ids: list[int]) -> set[str]:
    """주문 줄에 적힌 도면 그림과 지금 도면의 파일 열쇠."""
    keys: set[str] = set()
    for blueprint_url, structured_data in db.query(Order.blueprint_image_url, Order.structured_data).filter(Order.id.in_(ids)):
        blueprint = _view_url_key(blueprint_url)
        if blueprint:
            keys.add(blueprint)
        keys |= _drawing_keys(structured_data)
    return keys


def storage_targets_for_orders(db: Any, order_ids: list[int]) -> dict[str, list[str]]:
    """완전히 지울 주문들의 저장소 파일을 모은다. 주문 줄을 지우기 전에 부른다.

    주문 파일은 대부분 ``orders/<id>/`` 아래라 접두어로 지우고, 그 밖에 있을 수 있는 파일
    (작은 그림 등)은 표에 남은 열쇠로 지운다.

    Returns:
        ``{"keys": [...], "prefixes": [...]}``. 차례대로 있고 겹치지 않는다.
    """
    ids = sorted({int(x) for x in order_ids})
    if not ids:
        return {"keys": [], "prefixes": []}
    prefixes = [f"orders/{oid}/" for oid in ids]
    keys = _keys_in_tables(db, ids) | _keys_in_orders(db, ids)
    # 접두어로 지워질 열쇠는 따로 적지 않는다. 적으면 두 번 지우고 두 번 센다.
    outside = sorted(key for key in keys if not key.startswith(tuple(prefixes)))
    return {"keys": outside, "prefixes": prefixes}


def delete_storage_targets(targets: dict[str, list[str]]) -> tuple[int, int]:
    """모은 대상을 지운다. 실패는 기록하고 나머지를 계속 지운다.

    Returns:
        ``(지운 파일 수, 실패 수)``. 접두어는 지운 파일 수를 더하고, 실패하면 1로 센다.
    """
    storage = get_storage()
    deleted = failed = 0
    for prefix in targets.get("prefixes") or []:
        try:
            deleted += int(storage.delete_prefix(prefix) or 0)
        except Exception:  # noqa: BLE001 — 하나가 틀어져도 남은 파일은 계속 지운다. 까닭은 바로 아래에서 기록한다
            failed += 1
            log_handled_exception("storage cleanup delete prefix")
    for key in targets.get("keys") or []:
        try:
            if storage.delete_file(key):
                deleted += 1
            else:
                failed += 1
        except Exception:  # noqa: BLE001 — 하나가 틀어져도 남은 파일은 계속 지운다. 까닭은 바로 아래에서 기록한다
            failed += 1
            log_handled_exception("storage cleanup delete key")
    return deleted, failed
