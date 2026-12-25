"""저장된 파일을 보고 · 작은 그림으로 보고 · 내려받는 주소."""

from __future__ import annotations

import logging
import os

from flask import Response, jsonify, redirect, request, send_file

from foms.areas.files.service.access import (
    ACTION_FILE_DOWNLOAD,
    ACTION_FILE_VIEW,
    _FILE_NOT_FOUND_MSG,
    _deny_file_access,
    _record_file_access,
)
from foms.areas.files.service.list_thumb_schedule import schedule_list_thumb
from foms.core.auth import login_required
from foms.core.files import LIST_THUMB_LONG_EDGE, LIST_THUMB_SIZES, get_storage, is_list_thumb_source, list_thumb_key
from foms.services import audit_writer
from foms.services.files.list_thumb import LIST_THUMB_CACHE_CONTROL

logger = logging.getLogger("foms.api.files.routes")


def _with_no_store(response):
    """Prevent browser/SW reuse of short-lived storage redirects."""
    response.headers["Cache-Control"] = "no-store, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


@login_required
def view(storage_key: str):
    """공용 파일 미리보기(인라인)"""
    try:
        if ".." in storage_key or storage_key.startswith("/"):
            return jsonify({"success": False, "message": "비정상적인 경로입니다."}), 400

        denied = _deny_file_access(storage_key)
        if denied:
            status, message = denied
            return jsonify({"success": False, "message": message}), status

        storage = get_storage()
        if storage.storage_type in ["r2", "s3"]:
            url = storage.get_download_url(storage_key, expires_in=3600)
            if not url:
                return jsonify({"success": False, "message": "파일을 찾을 수 없습니다."}), 404
            # 302 를 실제로 발급할 때만 기록한다(권한 거부·404 는 접근이 아니다).
            _record_file_access(
                ACTION_FILE_VIEW, storage_key,
                dedupe_window_seconds=audit_writer.ACCESS_VIEW_DEDUPE_WINDOW_SECONDS,
            )
            return _with_no_store(redirect(url))

        # 로컬 스토리지 send_file 경로는 미계측 — 운영은 R2 전용이라 스펙 §4 T6 이 한계로 수용.
        file_path = os.path.join(storage.upload_folder, storage_key)
        if not os.path.exists(file_path):
            return jsonify({"success": False, "message": "파일을 찾을 수 없습니다."}), 404
        return send_file(file_path, as_attachment=False)
    except Exception:
        logger.exception("파일 미리보기 오류")
        return (
            jsonify(
                {
                    "success": False,
                    "message": "파일을 처리하는 중 오류가 발생했습니다.",
                }
            ),
            500,
        )


def _thumb_size_arg(raw: str | None) -> int | None:
    """``?w=`` → 허용 크기(320 · 640). 없으면 320(기본), 그 밖(숫자 아님 · 빈 값 포함)은 None → 400.

    아무 크기나 받으면 저장소에 파생 파일이 끝없이 쌓인다(SPEC 2026-11-20-mid-size-image §3-1 ①).
    """
    if raw is None:
        return LIST_THUMB_LONG_EDGE
    # 글자 그대로만 맞춘다(``0640`` · 전각 숫자 · 앞뒤 빈칸 = 400) — 같은 그림에 주소가 여럿 생기지 않게.
    return next((size for size in LIST_THUMB_SIZES if raw == str(size)), None)


@login_required
def thumb(storage_key: str):
    """목록 작은 그림(긴 변 320px JPEG, ``?w=640`` 이면 640px) — SPEC 2026-11-19-list-drawing-small-image §3-1.

    ``?w=`` 는 320(기본) · 640 둘만 받는다(그 밖은 400, SPEC 2026-11-20-mid-size-image). 저장 이름 · 워커 작업 ·
    자물쇠가 크기마다 따로이고, 문지기 · 캐시 머리글 · 감사 기록 없음 · 원본 302 는 크기와 상관없이 같다.

    문지기는 원본 보기와 같은 :func:`_deny_file_access`(원본 key). 저장된 작은 그림이 있으면 그 바이트를
    ``immutable`` 로, 없으면 워커에 만들기를 한 번 예약하고 이번만 원본으로 보낸다(``no-store`` 302 —
    보기 길과 같은 서명 주소). **web 은 그림을 줄이지 않는다.**

    감사 기록(``FILE_VIEW``)은 남기지 않는다 — 목록 미리보기는 화면 그리기 부산물이고 한 화면이 서로 다른
    key 수백 개를 부른다(``audit_writer.ACCESS_VIEW_SKIP_BASENAME_PREFIXES`` 의 ``thumb_`` 예외와 같은 취지).
    원본을 눌러 크게 보면 보기 길이 지금처럼 남긴다.
    """
    try:
        if ".." in storage_key or storage_key.startswith("/"):
            return jsonify({"success": False, "message": "비정상적인 경로입니다."}), 400
        size = _thumb_size_arg(request.args.get("w"))
        if size is None:
            return jsonify({"success": False, "message": "지원하지 않는 그림 크기입니다."}), 400
        if not is_list_thumb_source(storage_key):
            return jsonify({"success": False, "message": _FILE_NOT_FOUND_MSG}), 404

        denied = _deny_file_access(storage_key)
        if denied:
            status, message = denied
            return jsonify({"success": False, "message": message}), status

        storage = get_storage()
        small_key = list_thumb_key(storage_key, size)
        if storage.storage_type in ["r2", "s3"]:
            data = storage.read_file_bytes(small_key) if storage.object_exists(small_key) else None
            if data:
                response = Response(data, mimetype="image/jpeg")
                response.headers["Cache-Control"] = LIST_THUMB_CACHE_CONTROL
                return response
            schedule_list_thumb(storage_key, size)  # 큐가 없거나 막히면 조용히 건너뜀(원본이 계속 나간다)
            url = storage.get_download_url(storage_key, expires_in=3600)
            if not url:
                return jsonify({"success": False, "message": _FILE_NOT_FOUND_MSG}), 404
            return _with_no_store(redirect(url))

        # 로컬 저장소: 비공개 저장(put_private_bytes)을 받지 않아 작은 그림이 저절로 생기지 않는다(개발용).
        # 저장본이 있으면 그것, 없으면 원본을 그대로 — 개발 화면이 깨지지 않게.
        small_path = os.path.join(storage.upload_folder, small_key)
        if os.path.isfile(small_path):
            response = send_file(small_path, mimetype="image/jpeg", conditional=False)
            response.headers["Cache-Control"] = LIST_THUMB_CACHE_CONTROL
            return response
        file_path = os.path.join(storage.upload_folder, storage_key)
        if not os.path.exists(file_path):
            return jsonify({"success": False, "message": _FILE_NOT_FOUND_MSG}), 404
        return _with_no_store(send_file(file_path, as_attachment=False))
    except Exception:
        logger.exception("작은 그림 오류")
        return jsonify({"success": False, "message": "파일을 처리하는 중 오류가 발생했습니다."}), 500


@login_required
def download(storage_key: str):
    """공용 파일 다운로드. R2/S3에서는 presigned URL에 ResponseContentDisposition(attachment)을 넣어 새 창에서도 다운로드되게 함."""
    try:
        if ".." in storage_key or storage_key.startswith("/"):
            return jsonify({"success": False, "message": "비정상적인 경로입니다."}), 400

        denied = _deny_file_access(storage_key)
        if denied:
            status, message = denied
            return jsonify({"success": False, "message": message}), status

        storage = get_storage()
        if storage.storage_type in ["r2", "s3"]:
            filename = os.path.basename(storage_key)
            if not filename:
                filename = "download"
            filename_safe = filename.replace('"', "'")
            disposition = f'attachment; filename="{filename_safe}"'
            url = storage.get_download_url(
                storage_key,
                expires_in=3600,
                response_content_disposition=disposition,
            )
            if not url:
                return jsonify({"success": False, "message": "파일을 찾을 수 없습니다."}), 404
            # 다운로드는 의도적 1회 행위 — dedupe 하지 않는다(반복 = 반복 반출).
            _record_file_access(ACTION_FILE_DOWNLOAD, storage_key)
            return _with_no_store(redirect(url))

        # 로컬 스토리지 send_file 경로는 미계측(스펙 §4 T6 한계 — 운영은 R2).
        file_path = os.path.join(storage.upload_folder, storage_key)
        if not os.path.exists(file_path):
            return jsonify({"success": False, "message": "파일을 찾을 수 없습니다."}), 404
        return send_file(file_path, as_attachment=True)
    except Exception:
        logger.exception("파일 다운로드 오류")
        return (
            jsonify(
                {
                    "success": False,
                    "message": "파일을 처리하는 중 오류가 발생했습니다.",
                }
            ),
            500,
        )


NEW_VIEWS = {
    "files.view": view,
    "files.thumb": thumb,
    "files.download": download,
}
