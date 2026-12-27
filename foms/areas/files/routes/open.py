"""저장된 파일을 보고 · 작은 그림으로 보고 · 내려받는 주소."""

from __future__ import annotations

import logging
import os
from collections.abc import Callable

from flask import Response, g, jsonify, redirect, request, send_file

from foms.areas.files.service.access import (
    ACTION_FILE_DOWNLOAD,
    ACTION_FILE_VIEW,
    FILE_NOT_FOUND_MSG,
    deny_file_access,
    record_file_access,
)
from foms.areas.files.service.list_thumb_schedule import schedule_list_thumb
from foms.core.auth import login_required
from foms.core.files import LIST_THUMB_LONG_EDGE, LIST_THUMB_SIZES, get_storage, is_list_thumb_source, list_thumb_key
from foms.services import audit_writer
from foms.services.files.list_thumb import LIST_THUMB_CACHE_CONTROL

logger = logging.getLogger("foms.api.files.routes")

#: 저장소가 내주는 서명 주소가 살아 있는 시간(초).
_LINK_SECONDS = 3600
_BROKEN_MSG = "파일을 처리하는 중 오류가 발생했습니다."


def _fail(status: int, message: str):
    return jsonify({"success": False, "message": message}), status


def _bad_path(storage_key: str) -> bool:
    return ".." in storage_key or storage_key.startswith("/")


def _refused(storage_key: str):
    """이 사람이 열 수 없는 파일이면 거절 답을, 열어도 되면 ``None`` 을 돌려준다."""
    denied = deny_file_access(getattr(g, "current_user", None), storage_key)
    if not denied:
        return None
    status, message = denied
    return _fail(status, message)


def _in_bucket(storage) -> bool:
    return storage.storage_type in ["r2", "s3"]


def _with_no_store(response):
    """금방 끝나는 서명 주소를 브라우저가 다시 쓰지 않게 한다."""
    response.headers["Cache-Control"] = "no-store, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


def _record(action: str, storage_key: str, *, dedupe_window_seconds: float | None = None) -> None:
    record_file_access(
        action,
        storage_key,
        user=getattr(g, "current_user", None),
        ip=request.remote_addr,
        user_agent=request.headers.get("User-Agent"),
        dedupe_window_seconds=dedupe_window_seconds,
    )


def _open_file(storage_key: str, from_bucket: Callable, *, as_attachment: bool):
    """경로와 권한을 본 뒤 저장소의 파일은 ``from_bucket`` 으로, 서버 폴더의 파일은 바로 보낸다."""
    if _bad_path(storage_key):
        return _fail(400, "비정상적인 경로입니다.")
    refused = _refused(storage_key)
    if refused:
        return refused
    storage = get_storage()
    if _in_bucket(storage):
        return from_bucket(storage, storage_key)
    # 서버 폴더에서 바로 보내는 길은 열람 기록을 남기지 않는다(개발용이다).
    file_path = os.path.join(storage.upload_folder, storage_key)
    if not os.path.exists(file_path):
        return _fail(404, FILE_NOT_FOUND_MSG)
    return send_file(file_path, as_attachment=as_attachment)


def _view_from_bucket(storage, storage_key: str):
    url = storage.get_download_url(storage_key, expires_in=_LINK_SECONDS)
    if not url:
        return _fail(404, FILE_NOT_FOUND_MSG)
    # 정말 열리는 때만 기록한다(거절과 없는 파일은 연 것이 아니다).
    _record(ACTION_FILE_VIEW, storage_key, dedupe_window_seconds=audit_writer.ACCESS_VIEW_DEDUPE_WINDOW_SECONDS)
    return _with_no_store(redirect(url))


def _download_from_bucket(storage, storage_key: str):
    """새 창에서 열어도 내려받아지도록 서명 주소에 파일 이름을 넣는다."""
    filename = (os.path.basename(storage_key) or "download").replace('"', "'")
    url = storage.get_download_url(
        storage_key,
        expires_in=_LINK_SECONDS,
        response_content_disposition=f'attachment; filename="{filename}"',
    )
    if not url:
        return _fail(404, FILE_NOT_FOUND_MSG)
    # 내려받기는 누를 때마다 남긴다.
    _record(ACTION_FILE_DOWNLOAD, storage_key)
    return _with_no_store(redirect(url))


@login_required
def view(storage_key: str):
    """파일을 화면에서 바로 연다."""
    try:
        return _open_file(storage_key, _view_from_bucket, as_attachment=False)
    except Exception:
        logger.exception("파일 미리보기 오류")
        return _fail(500, _BROKEN_MSG)


@login_required
def download(storage_key: str):
    """파일을 내려받는다."""
    try:
        return _open_file(storage_key, _download_from_bucket, as_attachment=True)
    except Exception:
        logger.exception("파일 다운로드 오류")
        return _fail(500, _BROKEN_MSG)


def _thumb_size_arg(raw: str | None) -> int | None:
    """``?w=`` 를 허용한 크기(320 · 640)로 바꾼다. 없으면 320, 그 밖은 ``None``.

    아무 크기나 받으면 저장소에 작은 그림이 끝없이 쌓인다.
    """
    if raw is None:
        return LIST_THUMB_LONG_EDGE
    # 글자 그대로만 맞춘다(``0640`` · 전각 숫자 · 앞뒤 빈칸은 안 된다). 같은 그림에 주소가 여럿 생기지 않게.
    return next((size for size in LIST_THUMB_SIZES if raw == str(size)), None)


def _small_image(response):
    response.headers["Cache-Control"] = LIST_THUMB_CACHE_CONTROL
    return response


def _thumb_from_bucket(storage, storage_key: str, size: int):
    """저장된 작은 그림을 보낸다. 없으면 만들기를 맡기고 이번에는 원본으로 보낸다."""
    small_key = list_thumb_key(storage_key, size)
    data = storage.read_file_bytes(small_key) if storage.object_exists(small_key) else None
    if data:
        return _small_image(Response(data, mimetype="image/jpeg"))
    schedule_list_thumb(storage_key, size)  # 못 맡겨도 원본은 나간다
    url = storage.get_download_url(storage_key, expires_in=_LINK_SECONDS)
    if not url:
        return _fail(404, FILE_NOT_FOUND_MSG)
    return _with_no_store(redirect(url))


def _thumb_from_folder(storage, storage_key: str, size: int):
    """서버 폴더(개발용)에는 작은 그림이 저절로 생기지 않는다. 있으면 그것을, 없으면 원본을 보낸다."""
    small_path = os.path.join(storage.upload_folder, list_thumb_key(storage_key, size))
    if os.path.isfile(small_path):
        return _small_image(send_file(small_path, mimetype="image/jpeg", conditional=False))
    file_path = os.path.join(storage.upload_folder, storage_key)
    if not os.path.exists(file_path):
        return _fail(404, FILE_NOT_FOUND_MSG)
    return _with_no_store(send_file(file_path, as_attachment=False))


@login_required
def thumb(storage_key: str):
    """목록에 쓰는 작은 그림(긴 변 320px, ``?w=640`` 이면 640px)을 보낸다.

    서버가 이 자리에서 그림을 줄이지 않는다. 열람 기록도 남기지 않는다. 목록 한 화면이 그림 수백 장을
    부르기 때문이다. 원본을 눌러 크게 보면 :func:`view` 가 남긴다.
    """
    try:
        if _bad_path(storage_key):
            return _fail(400, "비정상적인 경로입니다.")
        size = _thumb_size_arg(request.args.get("w"))
        if size is None:
            return _fail(400, "지원하지 않는 그림 크기입니다.")
        if not is_list_thumb_source(storage_key):
            return _fail(404, FILE_NOT_FOUND_MSG)
        refused = _refused(storage_key)
        if refused:
            return refused
        storage = get_storage()
        send = _thumb_from_bucket if _in_bucket(storage) else _thumb_from_folder
        return send(storage, storage_key, size)
    except Exception:
        logger.exception("작은 그림 오류")
        return _fail(500, _BROKEN_MSG)


NEW_VIEWS = {
    "files.view": view,
    "files.thumb": thumb,
    "files.download": download,
}
