"""관리자가 공지를 쓰고 고치고 지우는 주소."""

from __future__ import annotations

import logging

from flask import request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.notice_board.routes.answers import (
    _NOT_FOUND,
    _SAVE_FAILED,
    _admin,
    _body,
    _fail,
    _image_response,
    _ok,
)
from foms.areas.notice_board.service.admin import (
    ack_status,
    admin_notice_rows,
    audit_image_upload,
    create_notice,
    delete_notice,
    notice_detail,
    update_notice,
)
from foms.areas.notice_board.service.admin import (
    audience_options as svc_audience_options,
)
from foms.areas.notice_board.service.images import (
    MAX_BYTES as IMAGE_MAX_BYTES,
)
from foms.areas.notice_board.service.images import (
    NoticeImageError,
    admin_file_url,
    store_image,
)
from foms.areas.notice_board.service.payload import NoticeInputError
from foms.areas.notice_board.service.push import push_notice_if_due
from foms.core.db import get_db

logger = logging.getLogger("foms.api.notices")


def _push_after_commit(db, notice_id: int) -> None:
    """커밋한 공지가 지금 게시 중이고 아직 안 보냈으면 폰으로 보낸다. 실패해도 응답은 그대로 —
    보내지 못한 공지는 SIDEFX 예약 스캔이 다시 본다."""
    try:
        push_notice_if_due(db, notice_id, enqueue=True)
    except Exception:  # noqa: BLE001 — 공지는 이미 저장됐다
        db.rollback()
        logger.warning("[NOTICE] 공지 폰 알림 준비 실패 id=%s", notice_id, exc_info=True)


# --------------------------------------------------------------------------
# 관리자
# --------------------------------------------------------------------------
def admin_list_notices():
    """관리자 공지 목록(지운 것 빼고)."""
    _actor, denied = _admin()
    if denied:
        return denied
    db = get_db()
    return _ok({"items": admin_notice_rows(db)})


def audience_options():
    """받는 사람 고르기 칩 · 사람 수."""
    _actor, denied = _admin()
    if denied:
        return denied
    return _ok(svc_audience_options(get_db()))


def upload_image():
    """사진 한 장 올리기(multipart ``image``) — 다시 그려 저장소에 올리고 공지 항목 + 미리보기 주소를 돌려준다.

    공지에 붙이는 것은 만들기 · 고치기 페이로드의 ``images`` 다(여기서는 공지 줄을 건드리지 않는다). 감사 원장에 한 줄.
    """
    actor, denied = _admin()
    if denied:
        return denied
    upload = request.files.get("image")
    if upload is None:
        return _fail(400, "사진을 골라 주세요.")
    data = upload.stream.read(IMAGE_MAX_BYTES + 1)  # 상한 + 1 바이트까지만 — 넘으면 크기로 거절
    try:
        entry = store_image(data, upload.filename or "")
    except NoticeImageError as err:
        return _fail(400, str(err))
    db = get_db()
    try:
        audit_image_upload(db, actor, entry)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.warning("[NOTICE] 공지 사진 감사 기록 실패", exc_info=True)
    return _ok({**entry, "preview_url": admin_file_url(entry["key"]),
                "thumb_url": admin_file_url(entry["thumb_key"])}, 201)


def admin_image_file():
    """관리자 사진 보기(``?key=`` — ``notices/images/...`` 꼴만)."""
    _actor, denied = _admin()
    if denied:
        return denied
    return _image_response(str(request.args.get("key") or ""))


def api_create_notice():
    """공지 만들기 — 틀리면 400(쉬운 한글 한 줄)."""
    actor, denied = _admin()
    if denied:
        return denied
    db = get_db()
    try:
        notice = create_notice(db, actor, _body())
        notice_id = int(notice.id)
        db.commit()
    except NoticeInputError as err:
        db.rollback()
        return _fail(400, str(err))
    except SQLAlchemyError:
        db.rollback()
        logger.warning("[NOTICE] 공지 만들기 저장 실패", exc_info=True)
        return _fail(500, _SAVE_FAILED)
    _push_after_commit(db, notice_id)
    return _ok(notice_detail(db, notice_id), 201)


def get_notice(notice_id: int):
    """공지 한 건(고치기 화면) — 없거나 지웠으면 404."""
    _actor, denied = _admin()
    if denied:
        return denied
    detail = notice_detail(get_db(), notice_id)
    if detail is None:
        return _fail(404, _NOT_FOUND)
    return _ok(detail)


def api_update_notice(notice_id: int):
    """공지 고치기 — 없거나 지웠으면 404, 틀리면 400."""
    actor, denied = _admin()
    if denied:
        return denied
    db = get_db()
    try:
        notice = update_notice(db, actor, notice_id, _body())
        if notice is None:
            db.rollback()
            return _fail(404, _NOT_FOUND)
        db.commit()
    except NoticeInputError as err:
        db.rollback()
        return _fail(400, str(err))
    except SQLAlchemyError:
        db.rollback()
        logger.warning("[NOTICE] 공지 고치기 저장 실패 id=%s", notice_id, exc_info=True)
        return _fail(500, _SAVE_FAILED)
    # 예약이었던 공지를 지금 게시로 바꿨으면 여기서 보낸다(이미 보낸 공지는 다시 보내지 않는다).
    _push_after_commit(db, notice_id)
    return _ok(notice_detail(db, notice_id))


def api_delete_notice(notice_id: int):
    """공지 지우기(soft) — 없거나 이미 지웠으면 404."""
    actor, denied = _admin()
    if denied:
        return denied
    db = get_db()
    try:
        if not delete_notice(db, actor, notice_id):
            db.rollback()
            return _fail(404, _NOT_FOUND)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.warning("[NOTICE] 공지 지우기 저장 실패 id=%s", notice_id, exc_info=True)
        return _fail(500, _SAVE_FAILED)
    return _ok({"id": int(notice_id), "deleted": True})


def notice_status(notice_id: int):
    """확인 현황 — 없거나 지웠으면 404."""
    _actor, denied = _admin()
    if denied:
        return denied
    status = ack_status(get_db(), notice_id)
    if status is None:
        return _fail(404, _NOT_FOUND)
    return _ok(status)


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "notices_admin_api.list_notices": admin_list_notices,
    "notices_admin_api.audience_options": audience_options,
    "notices_admin_api.upload_image": upload_image,
    "notices_admin_api.image_file": admin_image_file,
    "notices_admin_api.create_notice": api_create_notice,
    "notices_admin_api.get_notice": get_notice,
    "notices_admin_api.update_notice": api_update_notice,
    "notices_admin_api.delete_notice": api_delete_notice,
    "notices_admin_api.notice_status": notice_status,
}
