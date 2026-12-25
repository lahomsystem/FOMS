"""지금 보여 줄 공지와 확인한 기록을 DB 에서 읽는다."""

from __future__ import annotations

import datetime
from typing import Optional

from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError

from foms.services.datetime_kst import now_utc_naive
from models import Notice, NoticeAck, PartnerOrg


def live_notices_query(db, now: Optional[datetime.datetime] = None):
    """게시 중 공지 질의(지우지 않음 · 시작 지남 · 끝 안 지남) — 고정 먼저 · 최근 순."""
    now = now or now_utc_naive()
    return (
        db.query(Notice)
        .filter(
            Notice.deleted_at.is_(None),
            or_(Notice.starts_at.is_(None), Notice.starts_at <= now),
            or_(Notice.ends_at.is_(None), Notice.ends_at > now),
        )
        .order_by(Notice.pinned.desc(), Notice.created_at.desc(), Notice.id.desc())
    )


def _acks_for(db, user_id: int, notice_ids: list[int]) -> dict[int, NoticeAck]:
    if not notice_ids:
        return {}
    rows = (
        db.query(NoticeAck)
        .filter(NoticeAck.user_id == int(user_id), NoticeAck.notice_id.in_(notice_ids))
        .all()
    )
    return {int(r.notice_id): r for r in rows}


def _org_names(db, notices: list[Notice]) -> dict[int, str]:
    """받는 쪽 이름에 쓸 협력사 이름(본사 직원 화면만 부른다)."""
    ids: set[int] = set()
    for n in notices:
        for raw in n.audience_partner_org_ids or []:
            try:
                ids.add(int(raw))
            except (TypeError, ValueError):
                continue
    if not ids:
        return {}
    return {int(o.id): o.name for o in db.query(PartnerOrg).filter(PartnerOrg.id.in_(ids)).all()}


def notice_ack_row(db, notice_id: int, user_id: int) -> NoticeAck:
    """(공지, 사람) 기록 줄 — 없으면 만든다. 두 번 눌러 같이 만들면 먼저 만든 줄을 쓴다."""
    row = db.query(NoticeAck).filter(NoticeAck.notice_id == notice_id, NoticeAck.user_id == user_id).first()
    if row is not None:
        return row
    savepoint = db.begin_nested()
    try:
        row = NoticeAck(notice_id=notice_id, user_id=user_id)
        db.add(row)
        db.flush()
        savepoint.commit()
        return row
    except IntegrityError:
        savepoint.rollback()
        return db.query(NoticeAck).filter(NoticeAck.notice_id == notice_id, NoticeAck.user_id == user_id).one()
