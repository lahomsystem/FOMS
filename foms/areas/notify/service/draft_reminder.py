"""보내 놓고 등록하지 않은 주문과 쓰다 만 주문을 담당에게 되새긴다."""

from __future__ import annotations

import datetime as _dt
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from foms.areas.notify.queries.draft_reminder import (
    _admin_user_ids,
    _phone_digits,
    _same_phone_order_exists,
)
from foms.areas.notify.schemas.draft_reminder import (
    _KIND_LABELS,
    ADMIN_AFTER_MINUTES,
    IDLE_AFTER_MINUTES,
    IDLE_LOOKBACK_HOURS,
    IDLE_NOTIFICATION_TYPE,
    IDLE_REMINDER_KEY,
    NOTIFICATION_TYPE,
    OWNER_AFTER_MINUTES,
    REMINDER_KEY,
)
from foms.areas.notify.schemas.facts import safe_facts
from foms.areas.notify.service.recipients import fan_out_new_notification
from foms.services.datetime_kst import now_utc_naive
from foms.services.order_draft_service import (
    has_send_history_clause,
    write_draft_send_history_meta,
)
from models import Notification, OrderDraft, User


def _parse_sent_at(raw: Any) -> Optional[_dt.datetime]:
    """이력의 ``sent_at`` ISO 문자열을 naive UTC 로 읽는다(못 읽으면 None)."""
    if not raw:
        return None
    try:
        value = _dt.datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return None
    if value.tzinfo is not None:
        value = value.astimezone(_dt.timezone.utc).replace(tzinfo=None)
    return value


def last_successful_send(history: Any) -> Optional[tuple[str, _dt.datetime]]:
    """초안 발송 이력에서 마지막 **성공** 발송의 ``(종류 문구, 시각)`` 을 준다.

    실패 기록(``error`` 만 있고 ``sent``/``pushed`` 가 아닌 것)은 고객에게 나간 것이 없으므로
    세지 않는다.

    Args:
        history: ``OrderDraft.send_history``.

    Returns:
        성공 발송이 없으면 None.
    """
    if not isinstance(history, dict):
        return None
    latest: Optional[tuple[str, _dt.datetime]] = None
    for kind, label in _KIND_LABELS.items():
        entry = history.get(kind)
        if not isinstance(entry, dict):
            continue
        if not (entry.get("pushed") or entry.get("message_id")) or entry.get("error"):
            continue
        sent_at = _parse_sent_at(entry.get("sent_at"))
        if sent_at is None:
            continue
        if latest is None or sent_at > latest[1]:
            latest = (label, sent_at)
    return latest


def _customer_name(row: OrderDraft) -> str:
    """알림 문구용 고객명(초안이라 비어 있을 수 있다)."""
    payload = row.payload if isinstance(row.payload, dict) else {}
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    # 등록 변환(``_draft_payload_to_structured``)과 같은 칸을 읽는다.
    name = str(data.get("customer_name") or "").strip()
    return name or "이름 없는"


def _create(
    db: Any,
    *,
    recipient_user_id: int,
    message: str,
    now: _dt.datetime,
    notification_type: str = NOTIFICATION_TYPE,
    customer: str = "",
    draft: Optional[OrderDraft] = None,
) -> Notification:
    """한 사람에게 알림 1건(배달은 커밋 뒤 finalize). 종 목록 제목은 ``주문 등록 안 됨 — 고객 이름``.

    ``draft`` 를 넘기면(작성자에게 가는 알림) 사실 칸에 초안 열쇠 · 단계를 싣는다 — 누르면 그 초안을
    이어 쓰는 마법사가 열린다(``link_target``). 관리자 알림은 넘기지 않는다(남의 초안은 못 연다).
    """
    facts = None
    if draft is not None and draft.draft_key:
        step = draft.step if isinstance(draft.step, int) and 1 <= draft.step <= 4 else None
        facts = safe_facts("draft_not_registered", draft_key=str(draft.draft_key).strip(), step=step)
    notif = Notification(
        order_id=None,
        notification_type=notification_type,
        target_type="USER",
        target_user_id=int(recipient_user_id),
        is_urgent=False,
        title=f"주문 등록 안 됨 — {customer}" if customer and customer != "이름 없는" else "주문 등록 안 됨",
        message=message,
        is_read=False,
        created_at=now,
        facts=facts,
    )
    db.add(notif)
    db.flush()
    fan_out_new_notification(db, notif, actor_user_id=None)
    return notif


def _author_name(db: Any, user_id: Optional[int]) -> str:
    """초안 작성자 표시명."""
    if user_id is None:
        return "알 수 없음"
    user = db.get(User, int(user_id))
    return (getattr(user, "name", None) or f"#{user_id}") if user else f"#{user_id}"


@dataclass
class _Round:
    """한 바퀴 돌며 만든 알림의 번호와 받는 사람을 모은다."""

    db: Any
    now: _dt.datetime
    created: List[int] = field(default_factory=list)
    recipients: List[int] = field(default_factory=list)
    #: 관리자에게 알릴 초안이 처음 나올 때 한 번만 읽는다.
    admin_ids: Optional[List[int]] = None

    def tell(self, user_id: int, message: str, **options: Any) -> None:
        """한 사람에게 알림을 만들고 적어 둔다. ``options`` 는 :func:`_create` 에 그대로 넘긴다."""
        notif = _create(self.db, recipient_user_id=user_id, message=message, now=self.now, **options)
        self.created.append(int(notif.id))
        self.recipients.append(user_id)

    def tell_admins(self, row: OrderDraft, name: str, label: str) -> None:
        """보내 놓고 등록하지 않은 초안을 관리자 모두에게 알린다."""
        if self.admin_ids is None:
            self.admin_ids = _admin_user_ids(self.db)
        author = _author_name(self.db, row.user_id)
        for admin_id in self.admin_ids:
            self.tell(
                admin_id,
                f"{author} 님이 {name} 고객 {label}을 보냈는데 2시간째 주문 등록이 "
                "안 됐어요. 관리자 화면 '발송 후 미등록 초안'에서 확인해 주세요.",
                customer=name,
            )

    def result(self) -> Dict[str, Any]:
        """부르는 쪽이 커밋 뒤 배달에 쓸 알림 번호와 받는 사람."""
        return {
            "created_notification_ids": self.created,
            "recipient_user_ids": sorted(set(self.recipients)),
        }


def _marks_for(row: OrderDraft, sent_at: _dt.datetime) -> Dict[str, Any]:
    """이 발송을 두고 이미 알렸다는 표시. 알린 뒤에 다시 보냈으면 그 발송 기준으로 또 알리도록 빈 dict 를 준다."""
    meta = (row.send_history or {}).get(REMINDER_KEY)
    meta = dict(meta) if isinstance(meta, dict) else {}
    reminded_for = _parse_sent_at(meta.get("for_sent_at"))
    return {} if reminded_for is None or reminded_for < sent_at else meta


def _remind_sent_draft(todo: _Round, row: OrderDraft, label: str, sent_at: _dt.datetime) -> List[str]:
    """보내 놓고 등록하지 않은 초안 하나를 때가 된 사람에게 알린다.

    Returns:
        이번에 새로 남긴 표시(``owner_at`` · ``admin_at``).
    """
    now = todo.now
    meta = _marks_for(row, sent_at)
    name = _customer_name(row)
    told: List[str] = []
    if not meta.get("owner_at") and sent_at <= now - _dt.timedelta(minutes=OWNER_AFTER_MINUTES) and row.user_id is not None:
        todo.tell(
            int(row.user_id),
            f"{name} 고객 {label}은 나갔는데 주문 등록이 안 됐어요. "
            "홈 화면 '작성 중' 줄에서 이어서 등록해 주세요.",
            customer=name,
            draft=row,
        )
        told.append("owner_at")
    if not meta.get("admin_at") and sent_at <= now - _dt.timedelta(minutes=ADMIN_AFTER_MINUTES):
        todo.tell_admins(row, name, label)
        told.append("admin_at")
    if told:
        meta.update(dict.fromkeys(told, now.isoformat()), for_sent_at=sent_at.isoformat())
        write_draft_send_history_meta(todo.db, row, key=REMINDER_KEY, value=meta)
    return told


def remind_unregistered_sent_drafts(
    db: Any, *, now: Optional[_dt.datetime] = None
) -> Dict[str, Any]:
    """발송 후 미등록 초안을 찾아 알림을 만든다(커밋은 호출자).

    Args:
        db: 세션.
        now: 기준 시각(naive UTC). 생략하면 현재.

    Returns:
        ``{checked, owner_reminded, admin_reminded, created_notification_ids,
        recipient_user_ids}``.
    """
    todo = _Round(db, now if now is not None else now_utc_naive())
    rows = (
        db.query(OrderDraft)
        .filter(OrderDraft.order_id.is_(None), has_send_history_clause())
        .order_by(OrderDraft.id.asc())
        .all()
    )
    told: List[str] = []
    for row in rows:
        last = last_successful_send(row.send_history)
        if last is not None:
            told += _remind_sent_draft(todo, row, *last)
    return {
        "checked": len(rows),
        "owner_reminded": told.count("owner_at"),
        "admin_reminded": told.count("admin_at"),
        **todo.result(),
    }


def _draft_data(row: OrderDraft) -> Dict[str, Any]:
    """초안 입력값 dict(없으면 빈 dict)."""
    payload = row.payload if isinstance(row.payload, dict) else {}
    data = payload.get("data")
    return data if isinstance(data, dict) else {}


def _idle_drafts(db: Any, now: _dt.datetime) -> List[OrderDraft]:
    """등록하지 않은 채 한동안 손대지 않은 초안. 너무 오래된 것은 빼서 읽는 수를 묶는다."""
    return (
        db.query(OrderDraft)
        .filter(
            OrderDraft.order_id.is_(None),
            OrderDraft.user_id.isnot(None),
            OrderDraft.updated_at <= now - _dt.timedelta(minutes=IDLE_AFTER_MINUTES),
            OrderDraft.updated_at >= now - _dt.timedelta(hours=IDLE_LOOKBACK_HOURS),
        )
        .order_by(OrderDraft.id.asc())
        .all()  # perf-ok: 24시간 안에 손대고 60분 넘게 둔 미등록 초안만 — 하루 수십 건 상한
    )


def _idle_customer(db: Any, row: OrderDraft) -> Optional[str]:
    """알려야 할 초안이면 고객 이름을, 아니면 None 을 준다."""
    history = row.send_history if isinstance(row.send_history, dict) else {}
    if any(kind in history for kind in _KIND_LABELS):
        return None  # 발송한 초안은 remind_unregistered_sent_drafts 몫
    meta = history.get(IDLE_REMINDER_KEY)
    reminded_for = _parse_sent_at(meta.get("for_updated_at")) if isinstance(meta, dict) else None
    if reminded_for is not None and row.updated_at is not None and row.updated_at <= reminded_for:
        return None
    data = _draft_data(row)
    name = str(data.get("customer_name") or "").strip()
    digits = _phone_digits(data.get("phone"))
    if not name or not digits or _same_phone_order_exists(db, digits, row.created_at):
        return None
    return name


def remind_idle_unsent_drafts(
    db: Any, *, now: Optional[_dt.datetime] = None
) -> Dict[str, Any]:
    """고객명·연락처까지 적고 등록 없이 떠난(발송 없는) 초안 작성자에게 1회 알린다(커밋은 호출자).

    * 대상: ``order_id`` 없음 · 발송 종류 기록 없음 · 고객명과 연락처가 둘 다 있음.
    * 마지막 저장(``updated_at``) 뒤 :data:`IDLE_AFTER_MINUTES` 가 지나면 작성자에게 1회.
      알린 뒤 다시 고쳐 저장하면 그 저장 기준으로 한 번 더 알릴 수 있다.
    * 같은 연락처 주문이 이미 있으면 알리지 않는다.

    알렸다는 표시는 ``send_history`` 의 :data:`IDLE_REMINDER_KEY` 에 남긴다. 발송 종류 키가 아니라
    "발송함" 판정(``has_send_history_clause``)·만료 보호·등록 승계에 섞이지 않는다.

    Args:
        db: 세션.
        now: 기준 시각(naive UTC). 생략하면 현재.

    Returns:
        ``{checked, owner_reminded, created_notification_ids, recipient_user_ids}``.
    """
    todo = _Round(db, now if now is not None else now_utc_naive())
    rows = _idle_drafts(db, todo.now)
    for row in rows:
        name = _idle_customer(db, row)
        if name is None:
            continue
        todo.tell(
            int(row.user_id),
            f"{name} 고객 주문을 적다가 등록하지 않고 나갔어요. "
            "홈 화면 '작성 중' 줄에서 이어서 등록하거나 지워 주세요.",
            notification_type=IDLE_NOTIFICATION_TYPE,
            customer=name,
            draft=row,
        )
        write_draft_send_history_meta(
            db,
            row,
            key=IDLE_REMINDER_KEY,
            value={
                "owner_at": todo.now.isoformat(),
                "for_updated_at": row.updated_at.isoformat() if row.updated_at else None,
            },
        )
    return {"checked": len(rows), "owner_reminded": len(todo.created), **todo.result()}
