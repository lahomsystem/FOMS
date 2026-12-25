"""생산 쓰기가 남긴 일을 모아 두었다가, 커밋한 뒤 현장 알람으로 만들어 보낸다."""

from __future__ import annotations

import logging
from typing import Any, Callable, Optional

from sqlalchemy import event
from sqlalchemy.orm import Session

from foms.areas.production_base.queries import floor_alarm_reads
from foms.areas.production_base.queries import floor_alarm_text as T
from foms.areas.production_base.queries.floor_alarm import _merge_target
from foms.areas.production_base.service import floor_alarm_reads as rules
from foms.areas.production_base.service import floor_alarm_rules
from foms.core.notify import invalidate_badge_cache_for_user_ids
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.feature_flags import env_bool
from foms.services.notifications.choice_catalog import item_key_for_type, read_off
from foms.services.notifications.push_sender import enqueue_push_for_notification
from foms.services.notifications.realtime_notifications import (
    emit_erp_notification_to_users,
)
from models import (
    Notification,
    NotificationEvent,
    NotificationEventType,
    NotificationRecipientSource,
    NotificationUserState,
)

logger = logging.getLogger(__name__)
SWITCH_ENV = "FOMS_PRODUCTION_FLOOR_ALARM"
POCKET = "floor_alarm"


def enabled() -> bool:
    """현장 알람 스위치(환경 변수 ``FOMS_PRODUCTION_FLOOR_ALARM``)가 켜졌는지. 없거나 ``off`` 면 꺼짐이다."""
    return env_bool(SWITCH_ENV, False)


def _clock() -> tuple[Any, Any]:
    """(지금 UTC naive, 한국 오늘). 시험이 이 함수를 바꿔 시각을 넣는다."""
    return now_utc_naive(), get_today_kst()


def _who(actor: Any) -> tuple[Optional[int], str]:
    """누른 사람의 (id, 이름). 사용자 객체 · ``{'id', 'name'}`` · None 을 받는다."""
    if isinstance(actor, dict):
        uid, name = actor.get("id", actor.get("user_id")), actor.get("name")
    else:
        uid, name = getattr(actor, "id", None), getattr(actor, "name", None) or getattr(actor, "username", None)
    return (uid if isinstance(uid, int) and not isinstance(uid, bool) else None), str(name or "").strip()


def _put(db: Any, kind: str, order_id: Any, actor: Any, material: dict[str, Any]) -> None:
    uid, name = _who(actor)
    entry = {"kind": kind, "order_id": int(order_id), "by": uid, "by_name": name, "m": material}
    if actor is not None and not isinstance(actor, dict) and hasattr(actor, "team"):  # 이미 읽은 사용자 행을 글과 공장 판정에 쓴다
        entry.update(by_team=getattr(actor, "team", None), by_factory=rules.actor_factory(actor))
    db.info.setdefault(POCKET, []).append(entry)


def _ids(people: Any, *, done: Optional[bool] = None) -> list[int]:
    """사람 목록(``[{user_id, name, done}]``)의 번호. ``done`` 을 주면 자기 몫이 그 상태인 사람만 고른다."""
    return [h["user_id"] for h in people or []
            if isinstance(h, dict) and isinstance(h.get("user_id"), int) and (done is None or bool(h.get("done")) == done)]


def mark_events(actor_id: Any, action: str, data: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """표시 쓰기 결과에서 알릴 일 ``[(kind, 재료)]`` 을 뽑는다. 누른 사람 본인은 뺀다.

    ``given`` 은 새로 맡은 사람, ``taken`` 은 원래 담당, ``start_cancelled`` · ``done_cancelled`` 는 남이 시작이나 완료를 취소한 사람에게
    간다.
    """
    out: list[tuple[str, dict[str, Any]]] = []
    gave = data.get("gave") if isinstance(data.get("gave"), dict) else None
    if gave:
        to, src = gave.get("to") or {}, gave.get("from") or {}
        if not gave.get("self") and isinstance(to.get("user_id"), int):
            out.append(("given", {"to": [to["user_id"]]}))
        if isinstance(src.get("user_id"), int):
            out.append(("taken", {"to": [src["user_id"]], "self": bool(gave.get("self")), "to_name": str(to.get("name") or "")}))
        return out
    before = data.get("holders_before")
    after = (data.get("mark") or {}).get("holders") if isinstance(data.get("mark"), dict) else None
    if action in ("remove", "release"):
        gone = [uid for uid in _ids(before, done=False) if uid not in _ids(after) and uid != actor_id]
        out += [("start_cancelled", {"to": gone})] if gone else []
    if action == "undo":
        undone = [uid for uid in _ids(before, done=True) if uid not in _ids(after, done=True) and uid != actor_id]
        out += [("done_cancelled", {"to": undone})] if undone else []
    return out


def note_mark(db: Any, actor: Any, req: Any, data: Any) -> None:
    """도면 표시를 쓴 결과에서 알릴 일을 세션에 적어 둔다. **커밋 전**에 부르고, 예외를 내지 않는다."""
    try:
        if not enabled() or not isinstance(data, dict) or not data.get("changed"):
            return
        gave = data.get("gave") if isinstance(data.get("gave"), dict) else {}
        where = {"drawing_key": gave.get("drawing_key") or getattr(req, "key", None), "part": gave.get("part") or getattr(req, "part", None)}
        order_id = gave.get("order_id") or getattr(req, "order_id", None)
        for kind, material in mark_events(_who(actor)[0], str(getattr(req, "action", "") or ""), data):
            _put(db, kind, order_id, gave.get("by") or actor, {**where, **material})
    except Exception:  # noqa: BLE001 — 알람을 적다 실패해도 표시 쓰기는 살린다
        logger.warning("[floor-alarm] note_mark failed", exc_info=True)


def note(db: Any, kind: str, order_id: Any, actor: Any, **material: Any) -> None:
    """그 밖의 쓰기에서 알릴 일을 세션에 적어 둔다. **커밋 전**에 부르고, 예외를 내지 않는다.

    ``kind`` 는 알람 종류(``hold`` · ``defect`` · ``rework`` · ``drawing_replaced`` …), ``material`` 은 종류마다 쓰는 재료다.
    """
    try:
        if enabled() and kind in floor_alarm_rules.KINDS:
            _put(db, kind, order_id, actor, material)
    except Exception:  # noqa: BLE001 — 알람을 적다 실패해도 본 쓰기는 살린다
        logger.warning("[floor-alarm] note failed kind=%s", kind, exc_info=True)


def replaced_material(old_files: Any, new_files: Any, fix_result: Any = None) -> dict[str, Any]:
    """도면을 바로 바꿨을 때의 재료 — 빠진 옛 도면 key 와 번호, 이번에 닫힌 수정 요청 번호."""
    kept = {str((f or {}).get("key") or "") for f in new_files or [] if isinstance(f, dict)}
    numbers = {str(f.get("key")): no for no, f in enumerate(old_files or [], 1)
               if isinstance(f, dict) and f.get("key") and str(f.get("key")) not in kept}
    closed = (fix_result or {}).get("closed_requests") if isinstance(fix_result, dict) else None
    return {"drawing_keys": list(numbers), "numbers": numbers, "request_ids": list(closed or [])}


def payload(notification: Any) -> dict[str, Any]:
    """알람 한 건을 화면으로 보낼 값. 전체 화면 알람은 긴급 알림과 같은 칸을 쓰고, 띠는 ``floor_notice`` 를 단다."""
    urgent = bool(notification.is_urgent)
    out = {"urgent": urgent, "notification_id": int(notification.id), "notification_type": notification.notification_type,
           "title": notification.title or "", "message": notification.message or "",
           "order_id": int(notification.order_id) if notification.order_id else None,
           "created_by_name": notification.created_by_name or ""}
    return out if urgent else {**out, "floor_notice": True}


class Outbox:
    """커밋 뒤에 보낼 알람과 닫은 알람 번호."""

    def __init__(self) -> None:
        self.sent: list[tuple[int, dict[str, Any], bool]] = []
        #: 폰 알림을 걸지 않는 알람 번호. 공장 전체로 넓혀서 받는 사람의 것이다.
        self.quiet: set[int] = set()
        self.closed: dict[int, list[int]] = {}


def save(db: Any, reads: rules.Reads, plan: floor_alarm_reads.Plan, out: Outbox, *, order_id: Any = None, actor_id: Any = None,
         actor_name: str = "") -> None:
    """알람 줄(알림 · 받는 사람 상태 · 이벤트)을 세션에 만든다. 커밋은 부르는 쪽이 한다.

    짧은 사이에 같은 알람이 또 나면 새로 만들지 않고 앞 줄의 글만 고친다. 알림 설정에서 그 종류를 꺼 둔 사람 몫은 만들지 않는다.
    """
    # 받는 사람을 거를 때 이미 읽어 둔 행을 쓴다
    people = reads.users({alarm.user_id for alarm in plan.alarms}) if plan.alarms else {}
    for alarm in plan.alarms:
        if item_key_for_type(alarm.ntype) in read_off(people.get(int(alarm.user_id))):
            continue
        merged = _merge_target(reads, order_id, actor_id, alarm)
        if merged is not None:
            numbers = tuple(sorted(set(T.numbers_in(merged.message)) | set(alarm.numbers)))
            merged.title, merged.message = alarm.render(numbers)
            out.sent.append((alarm.user_id, payload(merged), False))
            continue
        notif = Notification(
            order_id=order_id, notification_type=alarm.ntype, target_type="USER", target_user_id=alarm.user_id,
            is_urgent=T.is_urgent_type(alarm.ntype), title=alarm.title, message=alarm.message,
            created_by_user_id=actor_id, created_by_name=actor_name or None, is_read=False, created_at=reads.now)
        db.add(notif)
        db.flush()
        state = NotificationUserState(notification_id=notif.id, user_id=alarm.user_id,
                                      recipient_source=NotificationRecipientSource.TARGET_USER, created_at=reads.now)
        db.add(state)
        db.flush()
        db.add(NotificationEvent(notification_id=notif.id, user_state_id=state.id, actor_user_id=actor_id,
                                 recipient_user_id=alarm.user_id, event_type=NotificationEventType.CREATED))
        if order_id is not None:
            reads.remember(int(order_id), notif, state)
        out.sent.append((alarm.user_id, payload(notif), True))
        if alarm.quiet:
            out.quiet.add(int(notif.id))
    for notif, state in plan.close:
        if state.archived_at is None:
            state.archived_at = reads.now
            db.add(NotificationEvent(notification_id=notif.id, user_state_id=state.id, recipient_user_id=state.user_id,
                                     event_type=NotificationEventType.ARCHIVE, metadata_json={"floor_closed": True}))
            out.closed.setdefault(int(state.user_id), []).append(int(notif.id))


def deliver(db: Any, out: Outbox) -> None:
    """커밋한 뒤 종 숫자 캐시를 비우고, 실시간과 폰 알림을 보낸다. 한 건이 실패해도 나머지는 보낸다."""
    people = sorted({uid for uid, _body, _new in out.sent} | set(out.closed))
    steps: list[Callable[[], Any]] = []
    if people:
        steps.append(lambda: invalidate_badge_cache_for_user_ids(people))
    # 닫기를 먼저 보낸다. 멈춤 소리가 울리는 동안 온 띠는 화면(urgent-sound.js)이 소리를 건너뛰므로,
    # 보류 풀기처럼 멈춤을 닫으며 띠를 보낼 때 띠를 먼저 보내면 띠 소리가 나지 않는다.
    for uid, ids in out.closed.items():
        steps.append(lambda uid=uid, ids=ids: emit_erp_notification_to_users(
            [uid], {"urgent": False, "floor_closed": True, "notification_ids": ids}))
    for uid, body, new in out.sent:
        steps.append(lambda uid=uid, body=body: emit_erp_notification_to_users([uid], body))
        # 띠에는 폰 알림을 걸지 않는다. 공장 전체로 넓혀서 받는 사람도 태블릿 화면에서만 울린다.
        if new and body["urgent"] and body["notification_id"] not in out.quiet:
            steps.append(lambda body=body: enqueue_push_for_notification(body["notification_id"], db=db))
    for step in steps:
        try:
            step()
        except Exception:  # noqa: BLE001 — 한 건을 못 보내도 나머지는 보낸다. 줄은 남아 화면이 다시 받아 간다
            logger.warning("[floor-alarm] delivery step failed", exc_info=True)


def flush(db: Any) -> None:
    """적어 둔 일을 알람 줄로 만들어 보내고 비운다. **커밋 바로 뒤**에 부르고, 되감은 길에서는 부르지 않는다.

    알람은 따로 커밋하고, 예외를 내지 않는다.
    """
    try:
        notes = db.info.pop(POCKET, None)
        if not notes or not enabled():
            return
        now, today = _clock()
        reads, out = rules.Reads(db, now, today), Outbox()
        reads.users({uid for n in notes for uid in (n.get("m") or {}).get("to") or []})  # 받는 사람을 한 번에 읽는다
        for item in notes:
            save(db, reads, floor_alarm_rules.plan(reads, item), out, order_id=item["order_id"], actor_id=item.get("by"),
                 actor_name=item.get("by_name") or "")
        if not out.sent and not out.closed:
            return
        db.commit()
    except Exception:  # noqa: BLE001 — 본 쓰기는 이미 커밋됐으니 알람만 되감고 기록한다
        logger.exception("[floor-alarm] flush failed")
        try:
            db.rollback()
        except Exception:  # noqa: BLE001 — 되감기까지 실패해도 본 쓰기의 응답은 나가야 한다
            logger.warning("[floor-alarm] rollback after failed flush also failed", exc_info=True)
        return
    deliver(db, out)


@event.listens_for(Session, "after_rollback")
def _drop_pocket_on_rollback(session: Any) -> None:
    """되감기가 일어나면 적어 둔 것을 버린다. 되감긴 쓰기의 알람이 다음 ``flush`` 에 섞여 나가지 않게 한다."""
    session.info.pop(POCKET, None)
