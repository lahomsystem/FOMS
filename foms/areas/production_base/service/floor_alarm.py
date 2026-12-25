"""floor_alarm.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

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
    """알람 스위치가 켜졌는지 — 읽는 곳은 여기 하나(환경 변수 ``FOMS_PRODUCTION_FLOOR_ALARM``, 없거나 ``off`` = 꺼짐).

    Returns:
        켜졌으면 True.
    """
    return env_bool(SWITCH_ENV, False)


def _clock() -> tuple[Any, Any]:
    """(지금 UTC naive, 오늘 KST) — 시험은 이 함수를 바꿔 시각을 넣는다."""
    return now_utc_naive(), get_today_kst()


def _who(actor: Any) -> tuple[Optional[int], str]:
    """누른 사람 → (id, 이름). 사용자 객체 · ``{'id', 'name'}`` · None 을 받는다."""
    if isinstance(actor, dict):
        uid, name = actor.get("id", actor.get("user_id")), actor.get("name")
    else:
        uid, name = getattr(actor, "id", None), getattr(actor, "name", None) or getattr(actor, "username", None)
    return (uid if isinstance(uid, int) and not isinstance(uid, bool) else None), str(name or "").strip()


def _put(db: Any, kind: str, order_id: Any, actor: Any, material: dict[str, Any]) -> None:
    uid, name = _who(actor)
    entry = {"kind": kind, "order_id": int(order_id), "by": uid, "by_name": name, "m": material}
    if actor is not None and not isinstance(actor, dict) and hasattr(actor, "team"):  # 이미 읽은 사용자 행 — 글 · 공장 판정에 쓴다(쿼리 0)
        entry.update(by_team=getattr(actor, "team", None), by_factory=rules.actor_factory(actor))
    db.info.setdefault(POCKET, []).append(entry)


def _ids(people: Any, *, done: Optional[bool] = None) -> list[int]:
    """사람 목록(``[{user_id, name, done}]``)의 번호 — ``done`` 을 주면 그 몫 상태인 사람만."""
    return [h["user_id"] for h in people or []
            if isinstance(h, dict) and isinstance(h.get("user_id"), int) and (done is None or bool(h.get("done")) == done)]


def mark_events(actor_id: Any, action: str, data: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """표시 쓰기 결과 → 사건들(순수 — 약속 1 ``gave`` · 약속 2 ``holders_before`` 를 읽는다).

    Returns:
        ``[(kind, 재료)]`` — ``given``(받은 사람) · ``taken``(원래 담당) · ``start_cancelled``(남이 뺀 사람) · ``done_cancelled``
        (남이 완료를 취소한 사람). 누른 사람 본인은 여기서 뺀다.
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
    """표시 쓰기 전용 — ``mark_one`` 결과를 받은 바로 뒤, **커밋 전**에 부른다.

    세션 주머니에 적기만 한다(쿼리 0 · 예외 없음). 약속 1(``gave``) · 2(``holders_before``)를 읽는다.

    Args:
        db: 그 요청의 DB 세션.
        actor: 누른 사람.
        req: 표시 쓰기 요청.
        data: ``mark_one`` 결과.
    """
    try:
        if not enabled() or not isinstance(data, dict) or not data.get("changed"):
            return
        gave = data.get("gave") if isinstance(data.get("gave"), dict) else {}
        where = {"drawing_key": gave.get("drawing_key") or getattr(req, "key", None), "part": gave.get("part") or getattr(req, "part", None)}
        order_id = gave.get("order_id") or getattr(req, "order_id", None)
        for kind, material in mark_events(_who(actor)[0], str(getattr(req, "action", "") or ""), data):
            _put(db, kind, order_id, gave.get("by") or actor, {**where, **material})
    except Exception:  # noqa: BLE001 - 알람 적기가 표시 쓰기를 깨면 안 된다(기록만)
        logger.warning("[floor-alarm] note_mark failed", exc_info=True)


def note(db: Any, kind: str, order_id: Any, actor: Any, **material: Any) -> None:
    """그 밖 쓰기 자리 — **커밋 전**에 부른다. 세션 주머니에 적기만 한다(쿼리 0 · 예외 없음).

    Args:
        db: 그 요청의 DB 세션.
        kind: 알람 종류(약속 4 — ``hold`` · ``defect`` · ``rework`` · ``drawing_replaced`` …).
        order_id: 주문 id.
        actor: 한 사람(사용자 객체 또는 ``{'id', 'name'}``).
        **material: 종류마다의 재료(약속 4 — ``reason`` · ``drawing_keys`` · ``detail`` …).
    """
    try:
        if enabled() and kind in floor_alarm_rules.KINDS:
            _put(db, kind, order_id, actor, material)
    except Exception:  # noqa: BLE001 - 알람 적기가 본 쓰기를 깨면 안 된다(기록만)
        logger.warning("[floor-alarm] note failed kind=%s", kind, exc_info=True)


def replaced_material(old_files: Any, new_files: Any, fix_result: Any = None) -> dict[str, Any]:
    """도면 바로 반영 재료 — 새 목록에서 빠진 옛 key 와 그 번호(옛 자리), 이번에 닫힌 공장 수정 요청 번호(순수)."""
    kept = {str((f or {}).get("key") or "") for f in new_files or [] if isinstance(f, dict)}
    numbers = {str(f.get("key")): no for no, f in enumerate(old_files or [], 1)
               if isinstance(f, dict) and f.get("key") and str(f.get("key")) not in kept}
    closed = (fix_result or {}).get("closed_requests") if isinstance(fix_result, dict) else None
    return {"drawing_keys": list(numbers), "numbers": numbers, "request_ids": list(closed or [])}


def payload(notification: Any) -> dict[str, Any]:
    """실시간 값 · 다시 받기 한 줄(약속 6 · 7) — 긴급은 지금 긴급 값과 같은 칸, 띠는 ``floor_notice``."""
    urgent = bool(notification.is_urgent)
    out = {"urgent": urgent, "notification_id": int(notification.id), "notification_type": notification.notification_type,
           "title": notification.title or "", "message": notification.message or "",
           "order_id": int(notification.order_id) if notification.order_id else None,
           "created_by_name": notification.created_by_name or ""}
    return out if urgent else {**out, "floor_notice": True}


class Outbox:
    """커밋 뒤 보낼 것 — 알람 값(새 줄인지) · 닫은 알람 번호."""

    def __init__(self) -> None:
        self.sent: list[tuple[int, dict[str, Any], bool]] = []
        #: 폰 알림을 걸지 않는 알람 번호(공장 전체로 넓혀서 받는 사람 — 설계서 2026-12-10).
        self.quiet: set[int] = set()
        self.closed: dict[int, list[int]] = {}


def save(db: Any, reads: rules.Reads, plan: floor_alarm_reads.Plan, out: Outbox, *, order_id: Any = None, actor_id: Any = None,
         actor_name: str = "") -> None:
    """알람 줄(알림 · 받는 사람 상태 · 이벤트)을 세션에 만든다 — 커밋은 부르는 쪽. 합칠 수 있으면 앞 줄의 글만 고친다.

    관리자가 '공장 작업 멈춤 알람' · '공장 작업 안내 띠' 줄을 꺼 둔 사람 몫은 만들지 않는다(choice_catalog — 설계서 2026-12-18 §6-2).
    """
    # 받는 사람 행은 받는 사람 문을 볼 때 이미 읽어 둔 것을 쓴다(읽기 0번 더).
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
    """커밋 뒤 — 종 숫자 캐시 비우기 · 개인 방 실시간 · 긴급 새 줄의 폰 알림. 한 건이 실패해도 나머지는 보낸다."""
    people = sorted({uid for uid, _body, _new in out.sent} | set(out.closed))
    steps: list[Callable[[], Any]] = []
    if people:
        steps.append(lambda: invalidate_badge_cache_for_user_ids(people))
    # 닫기 먼저 — 보류 풀기처럼 멈춤 창을 닫으며 띠를 보낼 때, 화면이 멈춤 소리를 먼저 그쳐야 띠 소리가 난다(띠 소리는 다른 소리가
    # 울리는 중이면 건너뛴다 — urgent-sound.js play). 11-28 실측: 띠 먼저 보내면 안 누른 멈춤 창 뒤 띠 소리 0회.
    for uid, ids in out.closed.items():
        steps.append(lambda uid=uid, ids=ids: emit_erp_notification_to_users(
            [uid], {"urgent": False, "floor_closed": True, "notification_ids": ids}))
    for uid, body, new in out.sent:
        steps.append(lambda uid=uid, body=body: emit_erp_notification_to_users([uid], body))
        # 띠는 폰 알림을 걸지 않는다(§4-1). 공장 전체로 넓혀서 받는 사람도 태블릿 화면에서만 울린다(2026-12-10).
        if new and body["urgent"] and body["notification_id"] not in out.quiet:
            steps.append(lambda body=body: enqueue_push_for_notification(body["notification_id"], db=db))
    for step in steps:
        try:
            step()
        except Exception:  # noqa: BLE001 — 배달 실패는 기록만(줄은 남아 다시 받기가 살린다)
            logger.warning("[floor-alarm] delivery step failed", exc_info=True)


def flush(db: Any) -> None:
    """**커밋 바로 뒤**에 부른다 — 적어 둔 것을 알람 줄로 만들어 보내고 주머니를 비운다(자기 커밋 · 예외 없음).

    되감은 길에서는 부르지 않는다.

    Args:
        db: 그 요청의 DB 세션.
    """
    try:
        notes = db.info.pop(POCKET, None)
        if not notes or not enabled():
            return
        now, today = _clock()
        reads, out = rules.Reads(db, now, today), Outbox()
        reads.users({uid for n in notes for uid in (n.get("m") or {}).get("to") or []})  # 사람 지정 받는 사람을 한 번에
        for item in notes:
            save(db, reads, floor_alarm_rules.plan(reads, item), out, order_id=item["order_id"], actor_id=item.get("by"),
                 actor_name=item.get("by_name") or "")
        if not out.sent and not out.closed:
            return
        db.commit()
    except Exception:  # noqa: BLE001 - 본 쓰기는 이미 커밋됐다. 알람 실패는 되감고 기록만
        logger.exception("[floor-alarm] flush failed")
        try:
            db.rollback()
        except Exception:  # noqa: BLE001
            logger.warning("[floor-alarm] rollback after failed flush also failed", exc_info=True)
        return
    deliver(db, out)


@event.listens_for(Session, "after_rollback")
def _drop_pocket_on_rollback(session: Any) -> None:
    """진짜 되감기가 일어나면 적어 둔 것을 버린다(되감긴 쓰기의 알람이 다음 ``flush`` 에 실려 나가지 않게)."""
    session.info.pop(POCKET, None)
