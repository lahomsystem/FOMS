"""보는 사람에게 맞는 공지를 고르고 읽음 · 확인을 남긴다."""

from __future__ import annotations

import datetime
from typing import Any, Optional

from sqlalchemy import false, or_, type_coerce
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import defer

from foms.areas.notice_board.queries.notices import _acks_for, _org_names, live_notices_query, notice_ack_row
from foms.areas.notice_board.schemas.audience import is_live, user_matches
from foms.areas.notice_board.service.audience import viewer_audience_label
from foms.areas.notice_board.service.images import viewer_items
from foms.services.datetime_kst import format_datetime_kst, now_utc_naive
from foms.services.notifications.choice_catalog import item_key_for_type, read_off
from foms.services.orders.order_mutation_policy import normalize_team
from models import Notice, NoticeAck, NotificationUserState, PartnerOrg

#: 사내 공지 알림 줄 이름(choice_catalog) — 공지 폰 알림 종류(FOMS_NOTICE)가 든 줄.
NOTICE_CHOICE_KEY = item_key_for_type("FOMS_NOTICE")

#: 창 공지는 한 번에 최대 5건(오래된 것부터) — 기존 협력사 공지 창과 같다.
POPUP_LIMIT = 5
_ADMIN_ROLES = frozenset({"ADMIN", "MANAGER"})
_CREATED_FMT = "%Y-%m-%d %H:%M"


def _org_active(db, user: Any) -> bool:
    """협력사 직원이면 그 협력사가 켜져 있는가(본사 직원은 True)."""
    org_id = getattr(user, "partner_org_id", None)
    if org_id is None:
        return True
    org = db.get(PartnerOrg, int(org_id))
    return bool(org is not None and org.is_active)


def _jsonb(db) -> bool:
    """PostgreSQL 이면 받는 쪽 목록(JSONB)을 SQL 의 ``@>`` 로 거른다. SQLite 시험 레인은 넓게 거르고 파이썬이 마저 본다."""
    bind = db.get_bind()
    return getattr(getattr(bind, "dialect", None), "name", "") == "postgresql"


def _audience_clause(db, user: Any, org_active: bool):
    """받는 쪽 조건을 SQL 로 먼저 줄인다(본사 전체 · 팀 포함 / 협력사 전체 · 회사 포함).

    최종 판정은 :func:`user_matches` 가 파이썬에서 한 번 더 한다(꺼진 계정 · 정규화 · 숫자가 아닌 값). 여기서는
    :func:`user_matches` 가 받는다고 할 줄을 빼지 않는 것만 지킨다 — 팀 · 회사 목록은 저장할 때 정규화된 값이다
    (:func:`foms.services.notices.payload.parse_notice_payload`).
    """
    org_id = getattr(user, "partner_org_id", None)
    if org_id is None:
        team = normalize_team(getattr(user, "team", None))
        if not team:
            return Notice.audience_staff_all.is_(True)
        if _jsonb(db):
            hit = type_coerce(Notice.audience_staff_teams, JSONB).contains([team])
        else:
            hit = Notice.audience_staff_teams.isnot(None)
        return or_(Notice.audience_staff_all.is_(True), hit)
    if not org_active:
        return false()
    if _jsonb(db):
        hit = type_coerce(Notice.audience_partner_org_ids, JSONB).contains([int(org_id)])
    else:
        hit = Notice.audience_partner_org_ids.isnot(None)
    return or_(Notice.audience_partner_all.is_(True), hit)


def _my_notices(db, user: Any, now: Optional[datetime.datetime] = None, *, with_body: bool = True) -> list[Notice]:
    """이 사람이 지금 받는 게시 중 공지(고정 먼저 · 최근 순). ``with_body=False`` 면 본문 · 사진 목록을 읽지 않는다(창 · 배지용)."""
    if user is None or getattr(user, "id", None) is None:
        return []
    org_active = _org_active(db, user)
    query = live_notices_query(db, now).filter(_audience_clause(db, user, org_active))
    if not with_body:
        query = query.options(defer(Notice.body), defer(Notice.images))
    return [n for n in query.all() if user_matches(n, user, org_active)]


def _created_text(value: Optional[datetime.datetime]) -> str:
    return format_datetime_kst(value, _CREATED_FMT) or ""


def visible_notices(db, user: Any) -> list[dict[str, Any]]:
    """내 공지 목록(게시 중 · 받는 사람인 것) — 고정 먼저 · 최근 순. 본문까지 싣는다 — 목록 화면 · 목록 API 만 쓴다.

    ``audience_label`` 은 보는 사람에게 맞춘다 — 협력사 직원에게는 다른 회사 이름 · 본사 팀을 보이지 않는다
    (:func:`foms.services.notices.audience.viewer_audience_label`).

    Returns:
        ``[{id, title, body, pinned, display_mode, created_at(KST 글), created_by_name, read, acked, audience_label,
        images: [{url, thumb_url, name, width, height}]}]``
    """
    notices = _my_notices(db, user)
    acks = _acks_for(db, user.id, [int(n.id) for n in notices]) if notices else {}
    staff_viewer = user is not None and getattr(user, "partner_org_id", None) is None
    names = _org_names(db, notices) if staff_viewer else {}
    items: list[dict[str, Any]] = []
    for n in notices:
        ack = acks.get(int(n.id))
        acked = bool(ack is not None and ack.ack_at is not None)
        items.append({
            "id": int(n.id),
            "title": n.title or "",
            "body": n.body or "",
            "pinned": bool(n.pinned),
            "display_mode": n.display_mode,
            "created_at": _created_text(n.created_at),
            "created_by_name": n.created_by_name or "",
            "read": bool(ack is not None and (ack.read_at is not None or acked)),
            "acked": acked,
            "audience_label": viewer_audience_label(n, user, names),
            "images": viewer_items(int(n.id), n.images),
        })
    return items


def pending_popups_from(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """:func:`visible_notices` 결과에서 확인 안 한 창 공지(오래된 것부터 최대 5) — 다시 읽지 않는다."""
    popups = [i for i in items if i["display_mode"] == "POPUP" and not i["acked"]]
    popups.sort(key=lambda i: (i["created_at"], i["id"]))
    return [
        {k: i[k] for k in ("id", "title", "body", "created_by_name", "created_at", "images")}
        for i in popups[:POPUP_LIMIT]
    ]


def notice_alerts_off(user: Any) -> bool:
    """관리자가 이 사람의 '사내 공지' 알림 줄을 껐는가 — 끄면 공지 창 · 안 읽은 수가 나가지 않는다(설계서 2026-12-18 §6-5).

    공지 목록 화면에서 공지를 찾아 읽는 것은 그대로 된다(받는 알림만 막는다).
    """
    return NOTICE_CHOICE_KEY in read_off(user)


def _tally(db, user: Any) -> tuple[int, list[Notice]]:
    """(안 읽은 수, 확인 안 한 창 공지 오래된 것부터 최대 5) — 본문 없이 공지 1번 · 확인 기록 1번만 읽는다."""
    if notice_alerts_off(user):
        return 0, []
    notices = _my_notices(db, user, with_body=False)
    if not notices:
        return 0, []
    acks = _acks_for(db, user.id, [int(n.id) for n in notices])
    unread = 0
    popups: list[Notice] = []
    for n in notices:
        ack = acks.get(int(n.id))
        acked = ack is not None and ack.ack_at is not None
        if not (acked or (ack is not None and ack.read_at is not None)):
            unread += 1
        if n.display_mode == "POPUP" and not acked:
            popups.append(n)
    popups.sort(key=lambda n: (n.created_at or datetime.datetime.min, int(n.id)))
    return unread, popups[:POPUP_LIMIT]


def notice_summary(db, user: Any) -> dict[str, Any]:
    """창 · 배지용 요약 ``{pending, unread}`` — 공지 목록 본문은 읽지 않는다(창에 띄울 최대 5건 본문 · 사진만 한 번 더).

    질의 수는 공지 수와 무관하게 일정하다(협력사 회사 1 · 공지 1 · 확인 기록 1 · 창 본문 · 사진 1).
    ``pending`` 항목: ``{id, title, body, created_by_name, created_at, images: [{url, thumb_url, name, width, height}]}``.
    """
    unread, popups = _tally(db, user)
    if not popups:
        return {"pending": [], "unread": unread}
    ids = [int(n.id) for n in popups]
    rows = {int(i): (b, imgs) for i, b, imgs in
            db.query(Notice.id, Notice.body, Notice.images).filter(Notice.id.in_(ids)).all()}
    pending = [{
        "id": int(n.id),
        "title": n.title or "",
        "body": rows.get(int(n.id), ("", []))[0] or "",
        "created_by_name": n.created_by_name or "",
        "created_at": _created_text(n.created_at),
        "images": viewer_items(int(n.id), rows.get(int(n.id), ("", []))[1]),
    } for n in popups]
    return {"pending": pending, "unread": unread}


def pending_popups(db, user: Any) -> list[dict[str, Any]]:
    """확인 안 한 창(POPUP) 공지 — 오래된 것부터 최대 5. ``{id, title, body, created_by_name, created_at, images}``."""
    return notice_summary(db, user)["pending"]


def unread_count(db, user: Any) -> int:
    """안 읽은 공지 수(목록 배지) — 본문을 읽지 않는다."""
    return _tally(db, user)[0]


def _target(db, user: Any, notice_id: Any) -> Optional[Notice]:
    """게시 중이고 이 사람이 받는 공지 — 아니면 None(남의 공지 · 없는 공지 · 지난 공지)."""
    if user is None or getattr(user, "id", None) is None:
        return None
    try:
        nid = int(notice_id)
    except (TypeError, ValueError):
        return None
    notice = db.get(Notice, nid)
    if notice is None or not is_live(notice):
        return None
    if not user_matches(notice, user, _org_active(db, user)):
        return None
    return notice


def _is_admin(user: Any) -> bool:
    role = str(getattr(user, "role", "") or "").strip().upper()
    return role in _ADMIN_ROLES and getattr(user, "partner_org_id", None) is None


def viewable_notice(db, user: Any, notice_id: Any) -> Optional[Notice]:
    """사진을 볼 수 있는 공지 — 관리자(본사 ADMIN · MANAGER)는 지운 · 예약 · 끝난 공지까지, 나머지는 게시 중이고 받는 사람인
    공지만(:func:`_target`). 아니면 None(남의 공지 · 다른 협력사 공지는 있는지도 알리지 않는다)."""
    if user is None or getattr(user, "id", None) is None or getattr(user, "is_active", None) is False:
        return None
    if _is_admin(user):
        try:
            return db.get(Notice, int(notice_id))
        except (TypeError, ValueError):
            return None
    return _target(db, user, notice_id)


def _sync_bell_state(db, row: NoticeAck, now: datetime.datetime, *, ack: bool) -> None:
    """이 사람에게 보낸 공지 폰 알림(``FOMS_NOTICE``) 상태도 읽음(· 확인)으로 — 앱 · 종 배지 숫자가 준다(설계서 §7).

    알림을 아직 안 보냈으면(``notification_id`` 없음) 아무것도 하지 않는다. 이미 채운 때는 그대로 둔다.
    """
    if row.notification_id is None:
        return
    state = (
        db.query(NotificationUserState)
        .filter(
            NotificationUserState.notification_id == int(row.notification_id),
            NotificationUserState.user_id == int(row.user_id),
        )
        .first()
    )
    if state is None:
        return
    if state.read_at is None:
        state.read_at = now
    if ack and state.ack_at is None:
        state.ack_at = now


def ack_notice(db, user: Any, notice_id: Any) -> bool:
    """공지 확인(창의 "확인") — 확인 · 읽음 때를 채운다(없으면 줄을 만든다). 받는 사람이 아니거나 없으면 False.

    이미 확인했으면 처음 때를 그대로 두고 True. commit 은 부르는 쪽.
    """
    notice = _target(db, user, notice_id)
    if notice is None:
        return False
    row = notice_ack_row(db, int(notice.id), int(user.id))
    now = now_utc_naive()
    if row.ack_at is None:
        row.ack_at = now
    if row.read_at is None:
        row.read_at = now
    _sync_bell_state(db, row, now, ack=True)
    return True


def mark_read(db, user: Any, notice_id: Any) -> bool:
    """공지 읽음(목록에서 열어 봄) — 읽은 때만 채운다. 받는 사람이 아니거나 없으면 False. commit 은 부르는 쪽."""
    notice = _target(db, user, notice_id)
    if notice is None:
        return False
    row = notice_ack_row(db, int(notice.id), int(user.id))
    now = now_utc_naive()
    if row.read_at is None:
        row.read_at = now
    _sync_bell_state(db, row, now, ack=False)
    return True
