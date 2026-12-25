"""AS 도면 파일의 주소."""

from __future__ import annotations

from typing import Any

from flask import jsonify, request

from foms.areas.drawing_as.routes.drawing import DRAWING_POLICY_ID, fail_answer, guard_command, load_order, run_answered
from foms.areas.drawing_as.service.drawing import ASDrawingError, round_view
from foms.areas.drawing_as.service.drawing_files import (
    MAX_FILES_PER_UPLOAD,
    add_drafts,
    remove_draft,
    require_uploadable,
)
from foms.areas.drawing_as.service.drawing_files_steps import delete_unused, inspect_file, store_files
from foms.areas.drawing_as.service.drawing_steps import actor_of, now_text
from foms.core.db import get_db
from models import Order

_UPLOAD_FAILED = "파일을 올리지 못했습니다. 잠시 뒤 다시 올려 주세요."


def api_as_drawing_files_add(order_id: int):
    """그림 · PDF 를 열린 차수에 올려 둔다. 하나라도 문제가 있으면 아무것도 남기지 않는다."""
    user, err = guard_command(DRAWING_POLICY_ID)
    if err:
        return err
    db = get_db()
    order, err = load_order(db, order_id)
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
        infos = [inspect_file(f) for f in files]
    except ASDrawingError as exc:
        return fail_answer(str(exc), exc.status, exc.code)
    actor_id, actor_name = actor_of(user)
    db.rollback()  # 저장소에 올리는 동안 DB 연결을 붙들지 않는다
    keys = store_files(order_id, files, infos)
    if keys is None:
        return fail_answer(_UPLOAD_FAILED, 502, "UPLOAD_FAILED")

    def _apply(sess: Any, locked_order: Order, sd: dict) -> dict:
        out = add_drafts(sd, [{"key": k, "filename": i["name"]} for k, i in zip(keys, infos)],
                         actor_id=actor_id, actor_name=actor_name, now_iso=now_text())
        return {"round": round_view(sd, out["round"]), "added": len(out["added"])}

    body = {"note": ", ".join(i["name"] for i in infos), "files": infos}
    result, err = run_answered(order_id, user, "files-add", body, _apply)
    if err or not result.get("added"):
        # 저장하지 못했거나, 같은 요청을 다시 보낸 것이라 이미 저장돼 있다 — 이번에 올린 파일은 쓰이지 않으니 치운다.
        delete_unused(db, order_id, keys)
    if err:
        return err
    return jsonify({"success": True, "error": None, "data": result})


def api_as_drawing_file_remove(order_id: int, file_id: str):
    """아직 보내지 않은 파일을 뺀다. 저장소 파일은 다른 곳에서 쓰지 않을 때만 치운다."""
    user, err = guard_command(DRAWING_POLICY_ID)
    if err:
        return err
    db = get_db()
    _order, err = load_order(db, order_id)
    if err:
        return err
    removed: dict = {}
    # 감사 기록의 파일 이름은 잠근 뒤에야 안다. run_answered 은 저장 뒤에 body 를 읽으므로 그때 채운다(지문은 이미 냈다).
    body: dict = {"file_id": file_id}

    def _apply(sess: Any, locked_order: Order, sd: dict) -> dict:
        out = remove_draft(sd, file_id)
        removed.update(out["removed"])
        body["note"] = out["removed"].get("name") or ""
        return {"round": round_view(sd, out["round"]), "removed": file_id}

    result, err = run_answered(order_id, user, "file-remove", body, _apply)
    if err:
        return err
    if removed.get("key"):
        delete_unused(db, order_id, [removed["key"]])
    return jsonify({"success": True, "error": None, "data": result})
