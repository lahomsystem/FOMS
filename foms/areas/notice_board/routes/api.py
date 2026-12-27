"""직원과 협력사가 공지를 읽고 확인하는 주소."""

from __future__ import annotations

import logging

from flask import request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.notice_board.routes.answers import (
    _NOT_FOUND,
    _SAVE_FAILED,
    _fail,
    _image_response,
    _ok,
    _signed_in,
)
from foms.areas.notice_board.service.notices import (
    ack_notice as svc_ack_notice,
)
from foms.areas.notice_board.service.notices import (
    mark_read,
    notice_alerts_off,
    notice_summary,
    pending_popups_from,
    unread_count,
    viewable_notice,
    visible_notices,
)
from foms.core.db import get_db

logger = logging.getLogger("foms.api.notices")


# --------------------------------------------------------------------------
# 받는 사람(본사 · 협력사)
# --------------------------------------------------------------------------
def list_notices():
    """내 공지 목록 · 안 읽음 수 · 확인 안 한 창 공지. ``?view=popup`` 이면 목록 없이 ``{pending, unread}`` 만."""
    user, denied = _signed_in()
    if denied:
        return denied
    if request.args.get("view") == "popup":
        return _ok(notice_summary(get_db(), user))
    items = visible_notices(get_db(), user)
    if notice_alerts_off(user):  # 사내 공지 알림을 끈 사람 — 목록은 주고 창 · 안 읽은 수는 비운다
        return _ok({"items": items, "unread": 0, "pending": []})
    return _ok({
        "items": items,
        "unread": sum(1 for item in items if not item["read"]),
        "pending": pending_popups_from(items),
    })


def notice_image(notice_id: int, idx: int):
    """공지 사진 한 장(``?thumb=1`` 썸네일). 내 공지가 아니거나 없는 차례면 404(관리자는 지운 · 예약 공지도 본다)."""
    user, denied = _signed_in()
    if denied:
        return denied
    db = get_db()
    notice = viewable_notice(db, user, notice_id)
    images = list(notice.images or []) if notice is not None else []
    db.rollback()  # 읽기만 — 저장소를 부르는 동안 트랜잭션을 열어 두지 않는다
    if idx >= len(images) or not isinstance(images[idx], dict):
        return _fail(404, "사진을 찾을 수 없습니다.")
    entry = images[idx]
    key = str(entry.get("thumb_key" if request.args.get("thumb") == "1" else "key") or "")
    return _image_response(key)


def ack_notice(notice_id: int):
    """공지 확인 — 남은 창 공지를 돌려준다(창이 다음 공지를 띄운다). 내 공지가 아니면 404."""
    user, denied = _signed_in()
    if denied:
        return denied
    db = get_db()
    try:
        if not svc_ack_notice(db, user, notice_id):
            db.rollback()
            return _fail(404, _NOT_FOUND)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.warning("[NOTICE] 공지 확인 저장 실패 id=%s", notice_id, exc_info=True)
        return _fail(500, _SAVE_FAILED)
    return _ok(notice_summary(db, user))


def read_notice(notice_id: int):
    """공지 읽음(목록에서 열어 봄). 내 공지가 아니면 404."""
    user, denied = _signed_in()
    if denied:
        return denied
    db = get_db()
    try:
        if not mark_read(db, user, notice_id):
            db.rollback()
            return _fail(404, _NOT_FOUND)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.warning("[NOTICE] 공지 읽음 저장 실패 id=%s", notice_id, exc_info=True)
        return _fail(500, _SAVE_FAILED)
    return _ok({"id": int(notice_id), "read": True, "unread": unread_count(db, user)})


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "notices_api.list_notices": list_notices,
    "notices_api.notice_image": notice_image,
    "notices_api.ack_notice": ack_notice,
    "notices_api.read_notice": read_notice,
}
