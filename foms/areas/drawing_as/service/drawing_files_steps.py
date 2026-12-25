"""AS 도면 파일의 규칙."""

from __future__ import annotations

import hashlib
import logging
import os
from typing import Any, Iterable

from werkzeug.datastructures import FileStorage

from foms.areas.drawing_as.queries.order import whole_order
from foms.areas.drawing_as.service.drawing_files import check_file, display_name
from foms.areas.drawing_base.service.key_safety import split_deletable_keys
from foms.core.files import get_storage

logger = logging.getLogger(__name__)


def inspect_file(file: FileStorage) -> dict:
    """파일 하나를 검사하고 같은 요청인지 가리는 데 쓸 값(이름 · 크기 · 내용 sha256)과 실제 종류를 돌려준다."""
    stream = file.stream
    stream.seek(0, os.SEEK_END)
    size = stream.tell()
    stream.seek(0)
    kind = check_file(file.filename, stream.read(16), size)
    stream.seek(0)
    digest = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(chunk)
    stream.seek(0)
    return {"name": display_name(file.filename), "size": size, "sha256": digest.hexdigest(), "kind": kind}


def _delete_keys(keys: Iterable[str]) -> None:
    """저장소 파일을 치운다. 못 치워도 응답은 바꾸지 않는다(기록만 남긴다)."""
    storage = get_storage()
    for key in keys:
        try:
            storage.delete_file(key)
        except Exception as exc:  # noqa: BLE001 — 남은 파일은 화면에 나오지 않는다
            logger.warning("[AS_DRAWING] file cleanup failed key=%s: %s", key, exc)


def delete_unused(db: Any, order_id: int, keys: list[str]) -> None:
    """주문이 쓰지 않는 파일만 저장소에서 치운다. 차수 · 이력 · 첨부가 쓰는 key 면 남긴다(저장이 됐는지 모를 때도 안전하다)."""
    try:
        db.expire_all()
        order = whole_order(db, order_id)
        sd = order.structured_data if order is not None else {}
        deletable, _kept = split_deletable_keys(db, order_id, sd, keys, scope="drawing")
    except Exception as exc:  # noqa: BLE001 — 정리만 못 했다. 화면에 답할 결과는 그대로다
        logger.warning("[AS_DRAWING] unused file check failed order=%s: %s", order_id, exc)
        return
    _delete_keys(deletable)


def store_files(order_id: int, files: list[FileStorage], infos: list[dict]) -> list[str] | None:
    """전부 저장소에 올리고 key 목록을 돌려준다. 하나라도 실패하면 올린 것을 치우고 None."""
    storage = get_storage()
    keys: list[str] = []
    for file, info in zip(files, infos):
        try:
            # 이름은 실제 종류로 짓는다 — 한글 이름은 key 에서 확장자가 사라져 PDF · 그림을 가릴 수 없다.
            result = storage.upload_file(file, f"as-drawing.{info['kind']}",
                                         f"orders/{order_id}/drawing_gateway/as_drafts")
        except Exception as exc:  # noqa: BLE001 — 저장소 오류는 실패로 답한다
            logger.exception("[AS_DRAWING] upload failed order=%s: %s", order_id, exc)
            result = {}
        key = str((result or {}).get("key") or "").strip()
        if not (result or {}).get("success") or not key:
            _delete_keys(keys)
            return None
        keys.append(key)
    return keys
