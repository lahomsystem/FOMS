"""AS 도면 파일 올리기 · 빼기 API (설계서 ``docs/specs/2026-12-24-as-request-drawer-flow_SPEC.md`` §3).

- ``POST   /api/orders/<id>/drawing/as/files``            그림 · PDF 를 열린 차수에 올려 둔다(``file`` 여러 개)
- ``DELETE /api/orders/<id>/drawing/as/files/<file_id>``  아직 보내지 않은 파일을 뺀다

올린 파일은 [AS 도면 보내기](``/drawing/as/transfer``)를 눌러야 나간다. 권한 · 잠금 · 멱등 · 감사는 AS 도면 API
(:mod:`foms.api.drawing.as_drawing`)와 같은 함수를 쓴다.
"""
from __future__ import annotations

import hashlib
import logging
import os
from typing import Any, Iterable

from flask import Blueprint, jsonify, request
from werkzeug.datastructures import FileStorage

from db import get_db
from foms.api.drawing.as_drawing import DRAWING_POLICY_ID, _actor, _fail, _guard, _load_order, _now, _run
from foms.services.orders.as_drawing import ASDrawingError, round_view
from foms.services.orders.as_drawing_files import (
    MAX_FILES_PER_UPLOAD,
    add_drafts,
    check_file,
    display_name,
    remove_draft,
    require_uploadable,
)
from foms.services.orders.drawing_key_safety import split_deletable_keys
from foms.services.storage import get_storage
from models import Order

logger = logging.getLogger(__name__)

erp_orders_as_drawing_files_bp = Blueprint("erp_orders_as_drawing_files", __name__, url_prefix="/api/orders")

_UPLOAD_FAILED = "파일을 올리지 못했습니다. 잠시 뒤 다시 올려 주세요."


def _inspect(file: FileStorage) -> dict:
    """파일 하나를 검사하고 멱등 지문에 쓸 값(이름 · 크기 · 내용 sha256)과 실제 종류를 돌려준다."""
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
        except Exception as exc:  # noqa: BLE001 - 남은 파일은 화면에 나오지 않는다
            logger.warning("[AS_DRAWING] file cleanup failed key=%s: %s", key, exc)


def _delete_unused(db: Any, order_id: int, keys: list[str]) -> None:
    """주문이 쓰지 않는 파일만 저장소에서 치운다. 차수 · 이력 · 첨부가 쓰는 key 면 남긴다(저장이 됐는지 모를 때도 안전하다)."""
    try:
        db.expire_all()
        order = db.get(Order, order_id)
        sd = order.structured_data if order is not None else {}
        deletable, _kept = split_deletable_keys(db, order_id, sd, keys, scope="drawing")
    except Exception as exc:  # noqa: BLE001 - 정리만 못 했다. 화면에 답할 결과는 그대로다
        logger.warning("[AS_DRAWING] unused file check failed order=%s: %s", order_id, exc)
        return
    _delete_keys(deletable)


def _store(order_id: int, files: list[FileStorage], infos: list[dict]) -> list[str] | None:
    """전부 저장소에 올리고 key 목록을 돌려준다. 하나라도 실패하면 올린 것을 치우고 None."""
    storage = get_storage()
    keys: list[str] = []
    for file, info in zip(files, infos):
        try:
            # 이름은 실제 종류로 짓는다 — 한글 이름은 key 에서 확장자가 사라져 PDF · 그림을 가릴 수 없다.
            result = storage.upload_file(file, f"as-drawing.{info['kind']}",
                                         f"orders/{order_id}/drawing_gateway/as_drafts")
        except Exception as exc:  # noqa: BLE001 - 저장소 오류는 실패로 답한다
            logger.exception("[AS_DRAWING] upload failed order=%s: %s", order_id, exc)
            result = {}
        key = str((result or {}).get("key") or "").strip()
        if not (result or {}).get("success") or not key:
            _delete_keys(keys)
            return None
        keys.append(key)
    return keys


@erp_orders_as_drawing_files_bp.route("/<int:order_id>/drawing/as/files", methods=["POST"])
def api_as_drawing_files_add(order_id: int):
    """그림 · PDF 를 열린 차수에 올려 둔다. 하나라도 문제가 있으면 아무것도 남기지 않는다."""
    user, err = _guard(DRAWING_POLICY_ID)
    if err:
        return err
    db = get_db()
    order, err = _load_order(db, order_id)
    if err:
        return err
    files = [f for f in request.files.getlist("file") if f is not None and f.filename]
    try:
        # 저장소에 올리기 전에 먼저 거른다. 잠근 뒤 add_drafts 가 한 번 더 본다.
        require_uploadable(order.structured_data if isinstance(order.structured_data, dict) else {})
        if not files:
            raise ASDrawingError("NO_FILE", "올릴 파일을 골라 주세요.", 400)
        if len(files) > MAX_FILES_PER_UPLOAD:
            raise ASDrawingError("TOO_MANY_FILES", f"한 번에 {MAX_FILES_PER_UPLOAD}개까지 올릴 수 있습니다.", 400)
        infos = [_inspect(f) for f in files]
    except ASDrawingError as exc:
        return _fail(str(exc), exc.status, exc.code)
    actor_id, actor_name = _actor(user)
    db.rollback()  # 저장소에 올리는 동안 DB 연결을 붙들지 않는다
    keys = _store(order_id, files, infos)
    if keys is None:
        return _fail(_UPLOAD_FAILED, 502, "UPLOAD_FAILED")

    def _apply(sess: Any, locked_order: Order, sd: dict) -> dict:
        out = add_drafts(sd, [{"key": k, "filename": i["name"]} for k, i in zip(keys, infos)],
                         actor_id=actor_id, actor_name=actor_name, now_iso=_now())
        return {"round": round_view(sd, out["round"]), "added": len(out["added"])}

    body = {"note": ", ".join(i["name"] for i in infos), "files": infos}
    result, err = _run(order_id, user, "files-add", body, _apply)
    if err or not result.get("added"):
        # 저장하지 못했거나 같은 요청이 이미 저장됐다(멱등 재생) — 이번에 올린 파일은 쓰이지 않으니 치운다.
        _delete_unused(db, order_id, keys)
    if err:
        return err
    return jsonify({"success": True, "error": None, "data": result})


@erp_orders_as_drawing_files_bp.route("/<int:order_id>/drawing/as/files/<file_id>", methods=["DELETE"])
def api_as_drawing_file_remove(order_id: int, file_id: str):
    """아직 보내지 않은 파일을 뺀다. 저장소 파일은 다른 곳에서 쓰지 않을 때만 치운다."""
    user, err = _guard(DRAWING_POLICY_ID)
    if err:
        return err
    db = get_db()
    _order, err = _load_order(db, order_id)
    if err:
        return err
    removed: dict = {}
    # 감사 기록의 파일 이름은 잠근 뒤에야 안다. _run 은 저장 뒤에 body 를 읽으므로 그때 채운다(지문은 이미 냈다).
    body: dict = {"file_id": file_id}

    def _apply(sess: Any, locked_order: Order, sd: dict) -> dict:
        out = remove_draft(sd, file_id)
        removed.update(out["removed"])
        body["note"] = out["removed"].get("name") or ""
        return {"round": round_view(sd, out["round"]), "removed": file_id}

    result, err = _run(order_id, user, "file-remove", body, _apply)
    if err:
        return err
    if removed.get("key"):
        _delete_unused(db, order_id, [removed["key"]])
    return jsonify({"success": True, "error": None, "data": result})
