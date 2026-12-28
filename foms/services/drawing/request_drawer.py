"""도면팀 받은 요청 서랍(설계서 2026-12-20-drawing-request-drawer §3 · §5) — 스위치 · 누가 보나 · 읽기(쿼리 2개).

* 스위치 ``FOMS_DRAWING_REQUEST_DRAWER``(기본 꺼짐) — 꺼지면 받아 오는 길이 404, 템플릿 값도 거짓.
* 보는 사람 = 도면팀 · 관리자(협력사 계정 · 쉬는 계정은 아님) — :mod:`~foms.services.drawing.tablet_pc_same` 과 같은 꼴.
* 읽기 = (1) 내 상태 줄 + 알림(종류 목록 · 최근 45일 · 새것부터 200건) (2) 그 주문들의 칸 몇 개와 JSONB 조각만.
  줄 만들기는 :mod:`~foms.services.drawing.request_drawer_rows` · AS 줄은 :mod:`~foms.services.drawing.request_drawer_as`(조회 없음).
* 확인 = :func:`dismiss` — '시공일 지남' 줄과 도면을 보낸 AS 줄의 [확인]. 누른 사람의 상태 줄만 보관한다(주문 · 요청 기록 · 남의 서랍은 그대로).
"""

from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy import or_

from foms.services.notifications.type_catalog import DRAWING_DATE_CHANGED as T_DATE
from foms.services.drawing.request_drawer_date import build_date_items
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.drawing import request_drawer_as as as_rows
from foms.services.drawing import request_drawer_rows as rows
from foms.services.feature_flags import env_bool
from foms.services.notifications.badge_cache import record_event
from foms.services.notifications.link_target import open_target
from foms.services.notifications.open_path import mark_alert_entry
from foms.services.orders.erp_policy_permissions import is_drawing_team_member
from models import (Notification, NotificationEventType, NotificationRecipientSource, NotificationUserState, Order,
                    User)

SWITCH_ENV = "FOMS_DRAWING_REQUEST_DRAWER"
LOOKBACK_DAYS = 45
MAX_NOTES = 500  # 시공일 변경 알림이 쌓여도 도면 요청이 밀려나지 않을 만큼


def enabled() -> bool:
    """서랍 스위치(기본 꺼짐)."""
    return env_bool(SWITCH_ENV, False)


def applies(user: Any) -> bool:
    """이 사람에게 서랍을 보이나 — 스위치 켜짐 + (관리자 또는 도면팀). 협력사 · 쉬는 계정은 아님. 조회 없음."""
    if not enabled() or not user:
        return False
    if getattr(user, "is_active", None) is False or getattr(user, "partner_org_id", None) is not None:
        return False
    if str(getattr(user, "role", None) or "").strip().upper() == "ADMIN":
        return True
    return is_drawing_team_member(user)


def _notes(db: Any, user_id: int) -> list[dict[str, Any]]:
    """쿼리 1 — 내 상태 줄 + 알림(보관한 줄도 받는다 — 안 끝난 요청은 남겨야 해서 줄 만들 때 거른다)."""
    since = now_utc_naive() - datetime.timedelta(days=LOOKBACK_DAYS)
    q = (db.query(Notification, NotificationUserState)
         .join(NotificationUserState, NotificationUserState.notification_id == Notification.id)
         .filter(NotificationUserState.user_id == user_id,
                 Notification.notification_type.in_(rows.TYPES),
                 or_(Notification.notification_type != T_DATE, NotificationUserState.archived_at.is_(None)),
                 Notification.created_at >= since)
         .order_by(Notification.created_at.desc(), Notification.id.desc())
         .limit(MAX_NOTES))
    out = []
    for n, state in q.all():
        out.append({"id": n.id, "type": n.notification_type, "title": n.title, "message": n.message,
                    "by": n.created_by_user_id, "by_name": n.created_by_name, "created_at": n.created_at,
                    "order_id": n.order_id, "read_at": state.read_at, "ack_at": state.ack_at,
                    "archived_at": state.archived_at, "_note": n})
    return out


def _drawing_team_ids(db: Any) -> list[int]:
    """관리자 보기용 쿼리 — 지금 도면팀 사람(활성 · 사내 · STAFF/MANAGER · 도면 능력 팀) id."""
    q = db.query(User).filter(User.is_active.is_(True), User.partner_org_id.is_(None),
                              User.role.in_(("STAFF", "MANAGER")))
    return [int(u.id) for u in q.all() if is_drawing_team_member(u)]


def _team_notes(db: Any, team_ids: list[int], me_id: int) -> list[dict[str, Any]]:
    """관리자 보기 — 도면팀이 받은 알림을 한 번씩만(사장님 12-21 "도면팀이 받은 알림을 모두 보기").

    도면팀 누가 읽었으면 읽은 것, 도면팀 모두가 보관했을 때만 보관한 것으로 친다. 관리자 쪽 읽음은 적지 않는다.
    관리자가 [확인]을 누른 알림(관리자 자기 상태 줄이 보관됨)은 ``dismissed_at`` 으로 싣는다 — 시공일 지난 줄만 이 값으로 빠진다.
    """
    if not team_ids:
        return []
    since = now_utc_naive() - datetime.timedelta(days=LOOKBACK_DAYS)
    q = (db.query(Notification, NotificationUserState)
         .join(NotificationUserState, NotificationUserState.notification_id == Notification.id)
         .filter(NotificationUserState.user_id.in_([*team_ids, me_id]),
                 Notification.notification_type.in_(rows.TYPES),
                 Notification.created_at >= since)
         .order_by(Notification.created_at.desc(), Notification.id.desc())
         .limit(MAX_NOTES * (len(team_ids) + 1)))
    by_id: dict[int, dict[str, Any]] = {}
    twin: dict[tuple[Any, ...], int] = {}  # 사람마다 따로 만든 같은 알림(마감 알림 등) — 같은 종류 · 주문 · 제목 · 2분 안
    shown_as: dict[int, int] = {}  # 알림 → 그 알림이 합쳐진 줄
    dismissed: dict[int, Any] = {}  # 관리자가 확인한 알림
    for n, state in q.all():
        if state.user_id == me_id:
            if state.archived_at:
                dismissed[n.id] = state.archived_at
            continue
        key = (n.notification_type, n.order_id, n.title, int(n.created_at.timestamp() // 120) if n.created_at else None,
               n.id if n.notification_type == T_DATE else None)  # 시공일 변경은 한 번에 한 건이라 합치지 않는다
        nid = n.id if n.id in by_id else twin.get(key, n.id)
        cur = by_id.get(nid)
        if cur is None:
            if len(by_id) >= MAX_NOTES:
                continue
            twin[key] = n.id
            cur = by_id[n.id] = {"id": n.id, "type": n.notification_type, "title": n.title, "message": n.message,
                                 "by": n.created_by_user_id, "by_name": n.created_by_name, "created_at": n.created_at,
                                 "order_id": n.order_id, "read_at": None, "ack_at": None, "archived_at": state.archived_at,
                                 "_note": n}
        shown_as[n.id] = cur["id"]
        cur["read_at"] = cur["read_at"] or state.read_at
        cur["ack_at"] = cur["ack_at"] or state.ack_at
        if not state.archived_at:
            cur["archived_at"] = None
        elif cur["archived_at"]:
            cur["archived_at"] = min(cur["archived_at"], state.archived_at)  # 가장 먼저 보관한 때 — 그 뒤에 보낸 AS 도면은 다시 보인다
    for nid, at in dismissed.items():
        if nid in shown_as:
            by_id[shown_as[nid]]["dismissed_at"] = at
    return list(by_id.values())


def _orders(db: Any, order_ids: set[int]) -> dict[int, dict[str, Any]]:
    """쿼리 2 — 그 주문들의 칸 몇 개와 JSONB 조각만(주문 기록 통째는 읽지 않는다). 지워진 주문은 뺀다."""
    if not order_ids:
        return {}
    pieces = [Order.structured_data[k] for k in rows.SD_PIECES]
    q = (db.query(Order.id, Order.erp_construction_date, Order.erp_stage_code, Order.customer_name,
                  Order.partner_org_id, Order.status, Order.deleted_at, *pieces)
         .filter(Order.id.in_(sorted(order_ids))))
    out: dict[int, dict[str, Any]] = {}
    for row in q.all():
        (oid, due, stage, customer, partner_org_id, status, deleted_at, history, fix, assignments, assignees, as_block, remake,
         as_visit, as_log, as_lifecycle) = row
        if deleted_at is not None or status == "DELETED":
            continue
        out[int(oid)] = {"customer": customer, "due": due, "stage": stage, "partner_org_id": partner_org_id,
                         "history": history if isinstance(history, list) else [],
                         "fix": fix if isinstance(fix, dict) else {},
                         "assignments": assignments if isinstance(assignments, dict) else {},
                         "drawing_assignees": assignees if isinstance(assignees, list) else [],
                         "as_drawing": as_block if isinstance(as_block, dict) else {},
                         "remake": remake if isinstance(remake, dict) else {},
                         "as_visit": as_visit if isinstance(as_visit, dict) else {},
                         "as_log": as_log if isinstance(as_log, list) else [],
                         "as_lifecycle": as_lifecycle if isinstance(as_lifecycle, dict) else {}}
    return out


def drawer_data(db: Any, user: Any) -> dict[str, Any]:
    """``{today, items, watch}`` — 응답 ``data`` 그대로. 쿼리 2개(관리자 보기는 3개).

    도면팀이 아닌 관리자는 받은 도면 알림이 없어 서랍이 늘 비었다 — 도면팀이 받은 알림을 대신 보인다(watch=True).
    """
    watch = not is_drawing_team_member(user)
    notes = _team_notes(db, _drawing_team_ids(db), int(user.id)) if watch else _notes(db, int(user.id))
    orders = _orders(db, {int(n["order_id"]) for n in notes if n["order_id"] is not None})

    def _open_url(note: dict[str, Any]) -> str:
        return mark_alert_entry(open_target(note["_note"], {}, user, phone=False).url)  # 바깥 주소는 같은 사이트 주소로 바꾼다

    today = get_today_kst()
    items = rows.build_items(notes, orders, me_id=user.id, today=today, open_url_of=_open_url)
    items += as_rows.build_as_items(notes, orders, me_id=user.id, today=today, now=now_utc_naive(), open_url_of=_open_url)
    items += build_date_items(notes, orders, rows._item, me_id=user.id, today=today, open_url_of=_open_url)
    items.sort(key=lambda it: (it["at"], it["id"]), reverse=True)
    return {"today": today.isoformat(), "watch": watch, "items": items}


class UnfinishedASRequest(ValueError):
    """도면을 아직 안 보낸 AS 줄에 [확인]을 눌렀다 — 부르는 쪽이 409 로 답한다."""


def _sent_as_note_ids(db: Any, user: Any, note_ids: set[int]) -> set[int]:
    """``note_ids`` 가운데 AS 칸에 남아 있는 완료 줄의 알림. 안 끝난 AS 줄이 섞여 있으면 :class:`UnfinishedASRequest`."""
    sent: set[int] = set()
    for item in drawer_data(db, user)["items"]:
        if item["src"] != "as" or not note_ids.intersection(item["note_ids"]):
            continue
        if item["status"] == "open":  # 차수가 없는 옛 알림(확인 전 · 확인함)은 [확인]으로 치울 수 있다
            raise UnfinishedASRequest("아직 끝나지 않은 AS 요청입니다. 도면을 보낸 뒤에 확인해 주세요.")
        if item["as_box"]:
            sent.update(note_ids.intersection(item["note_ids"]))
    return sent


def dismiss(db: Any, user: Any, note_ids: set[int]) -> int:
    """'시공일 지남' 줄 · 도면을 보낸 AS 줄의 [확인] — 그 줄에 합쳐진 알림을 누른 사람 몫만 보관한다. 처리한 알림 수를 돌려준다(commit 은 부르는 쪽).

    도면팀은 자기가 받은 알림만. 관리자는 받은 줄이 없으므로 도면팀이 받은 알림에 한해 자기 상태 줄을 보관된 채로 만든다
    (읽음 · 보관이 함께 적혀 종 숫자에 잡히지 않는다). 도면팀 사람의 상태는 어느 쪽도 바꾸지 않는다.
    AS 줄은 도면을 보낸 뒤에만 받는다(아니면 :class:`UnfinishedASRequest`). 확인한 뒤 도면을 다시 보냈으면 확인 시각을 새로 적는다.
    """
    sent_as = _sent_as_note_ids(db, user, note_ids)
    uid, now = int(user.id), now_utc_naive()
    states = {s.notification_id: s for s in db.query(NotificationUserState).filter(
        NotificationUserState.user_id == uid, NotificationUserState.notification_id.in_(note_ids))}
    allowed = set(states)
    if not is_drawing_team_member(user):
        allowed = {nid for (nid,) in db.query(NotificationUserState.notification_id).join(
            Notification, Notification.id == NotificationUserState.notification_id).filter(
            NotificationUserState.notification_id.in_(note_ids),
            NotificationUserState.user_id.in_(_drawing_team_ids(db)),
            Notification.notification_type.in_(rows.TYPES)).distinct()}
    for nid in sorted(allowed):
        state = states.get(nid)
        if state is None:
            state = NotificationUserState(notification_id=nid, user_id=uid,
                                          recipient_source=NotificationRecipientSource.TARGET_ROLE)
            db.add(state)
        if state.archived_at is not None and nid not in sent_as:
            continue
        state.read_at = state.read_at or now
        state.archived_at = now
        db.flush()
        record_event(db, nid, NotificationEventType.ARCHIVE, user_state_id=state.id, actor_user_id=uid,
                     recipient_user_id=uid)
    return len(allowed)
