"""요청 서랍의 규칙."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from foms.areas.drawing_workbench.queries.request_drawer import (
    MAX_NOTES,
    drawing_team_ids,
    load_notes,
    load_orders,
    team_note_rows,
)
from foms.areas.drawing_workbench.service import request_drawer_as as as_rows
from foms.areas.drawing_workbench.service import request_drawer_rows as rows
from foms.areas.drawing_workbench.service.drawing_people import is_drawing_desk_user
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.drawing.request_drawer_date import build_date_items
from foms.services.feature_flags import env_bool
from foms.services.notifications.badge_cache import record_event
from foms.services.notifications.link_target import open_target
from foms.services.notifications.open_path import mark_alert_entry
from foms.services.notifications.type_catalog import DRAWING_DATE_CHANGED as T_DATE
from foms.services.orders.erp_policy_permissions import is_drawing_team_member
from models import Notification, NotificationEventType, NotificationRecipientSource, NotificationUserState

SWITCH_ENV = "FOMS_DRAWING_REQUEST_DRAWER"


def enabled() -> bool:
    """서랍 스위치(기본 꺼짐)."""
    return env_bool(SWITCH_ENV, False)


def applies(user: Any) -> bool:
    """이 사람에게 서랍을 보이나 — 스위치 켜짐 + (관리자 또는 도면팀). 협력사 · 쉬는 계정은 아님. 조회 없음."""
    return enabled() and is_drawing_desk_user(user)


def _twin_key(note: Any) -> tuple[Any, ...]:
    """사람마다 따로 만든 같은 알림(마감 알림 등)을 알아보는 열쇠 — 같은 종류 · 주문 · 제목 · 2분 안."""
    minutes = int(note.created_at.timestamp() // 120) if note.created_at else None
    own = note.id if note.notification_type == T_DATE else None  # 시공일 변경은 한 번에 한 건이라 합치지 않는다
    return note.notification_type, note.order_id, note.title, minutes, own


def _add_state(line: dict[str, Any], state: Any) -> None:
    """도면팀 한 사람의 읽음 · 확인 · 보관을 줄에 더한다."""
    line["read_at"] = line["read_at"] or state.read_at
    line["ack_at"] = line["ack_at"] or state.ack_at
    if not state.archived_at:
        line["archived_at"] = None
    elif line["archived_at"]:
        line["archived_at"] = min(line["archived_at"], state.archived_at)  # 가장 먼저 보관한 때 — 그 뒤에 보낸 AS 도면은 다시 보인다


def merge_team_notes(pairs: Iterable[Any]) -> tuple[dict[int, dict[str, Any]], dict[int, int]]:
    """도면팀 사람들의 ``(알림, 상태 줄)`` 을 알림마다 한 줄로 합친다.

    Returns:
        (줄 번호 → 줄, 알림 번호 → 그 알림이 합쳐진 줄 번호). 줄은 :data:`MAX_NOTES` 개까지만 만든다.
    """
    by_id: dict[int, dict[str, Any]] = {}
    twin: dict[tuple[Any, ...], int] = {}
    shown_as: dict[int, int] = {}
    for n, state in pairs:
        key = _twin_key(n)
        cur = by_id.get(n.id if n.id in by_id else twin.get(key, n.id))
        if cur is None:
            if len(by_id) >= MAX_NOTES:
                continue
            twin[key] = n.id
            cur = by_id[n.id] = {"id": n.id, "type": n.notification_type, "title": n.title, "message": n.message,
                                 "by": n.created_by_user_id, "by_name": n.created_by_name, "created_at": n.created_at,
                                 "order_id": n.order_id, "read_at": None, "ack_at": None, "archived_at": state.archived_at,
                                 "_note": n}
        shown_as[n.id] = cur["id"]
        _add_state(cur, state)
    return by_id, shown_as


def _team_notes(db: Any, team_ids: list[int], me_id: int) -> list[dict[str, Any]]:
    """관리자 보기 — 도면팀이 받은 알림을 한 번씩만("도면팀이 받은 알림을 모두 보기").

    도면팀 누가 읽었으면 읽은 것, 도면팀 모두가 보관했을 때만 보관한 것으로 친다. 관리자 쪽 읽음은 적지 않는다.
    관리자가 [확인]을 누른 알림(관리자 자기 상태 줄이 보관됨)은 ``dismissed_at`` 으로 싣는다 — 시공일 지난 줄만 이 값으로 빠진다.
    """
    if not team_ids:
        return []
    pairs = team_note_rows(db, team_ids, me_id, rows.TYPES)
    by_id, shown_as = merge_team_notes((n, state) for n, state in pairs if state.user_id != me_id)
    for n, state in pairs:
        if state.user_id == me_id and state.archived_at and n.id in shown_as:
            by_id[shown_as[n.id]]["dismissed_at"] = state.archived_at
    return list(by_id.values())


def drawer_data(db: Any, user: Any) -> dict[str, Any]:
    """``{today, items, watch}`` — 응답 ``data`` 그대로. 쿼리 2개(관리자 보기는 3개).

    도면팀이 아닌 관리자는 받은 도면 알림이 없어 서랍이 늘 비었다 — 도면팀이 받은 알림을 대신 보인다(watch=True).
    """
    watch = not is_drawing_team_member(user)
    notes = _team_notes(db, drawing_team_ids(db), int(user.id)) if watch else load_notes(db, int(user.id), rows.TYPES)
    orders = load_orders(db, {int(n["order_id"]) for n in notes if n["order_id"] is not None}, rows.SD_PIECES)

    def _open_url(note: dict[str, Any]) -> str:
        return mark_alert_entry(open_target(note["_note"], {}, user, phone=False).url)  # 바깥 주소는 같은 사이트 주소로 바꾼다

    today = get_today_kst()
    items = rows.build_items(notes, orders, me_id=user.id, today=today, open_url_of=_open_url)
    items += as_rows.build_as_items(notes, orders, me_id=user.id, today=today, now=now_utc_naive(), open_url_of=_open_url)
    items += build_date_items(notes, orders, rows.request_row, me_id=user.id, today=today, open_url_of=_open_url)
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
            NotificationUserState.user_id.in_(drawing_team_ids(db)),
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
