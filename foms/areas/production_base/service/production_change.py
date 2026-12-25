"""생산 중인 주문의 시공일 · 도면 · 품목이 바뀌거나 취소되면 생산팀과 담당 영업에게 알림을 만든다."""

from __future__ import annotations

import datetime as _dt
import logging
import re
from typing import Callable, Any, List, Optional, Sequence, Tuple

from sqlalchemy.orm import Session

from foms.areas.production_base.queries.production_change import (
    _find_recent_notification,
    _title_prefix,
)
from foms.areas.production_base.schemas.production_change import NOTIFICATION_TYPE
from foms.areas.production_base.service import floor_alarm
from foms.areas.production_base.service.production_change_alerts import PROD_STAGES
from foms.services.auth.partner_scope import is_partner_sd
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.notifications.badge_cache import invalidate_badge_cache_for_user_ids
from foms.services.notifications.drawing_notice_target import drawing_notice_target
from foms.services.notifications.facts import make_facts
from foms.services.notifications.push_sender import enqueue_push_for_notification
from foms.services.notifications.realtime_notifications import (
    emit_erp_notification_to_users,
)
from foms.services.notifications.recipients import fan_out_new_notification
from foms.services.notifications.type_catalog import production_change_kind
from foms.services.orders.manager_names import order_manager_label
from models import Notification, NotificationUserState, Order

logger = logging.getLogger(__name__)

#: 알림을 받을 수 있는 팀(팀마다 알림 줄 하나).
TARGET_TEAMS: Tuple[str, ...] = ("CS", "SALES", "PRODUCTION")

_KIND_LABEL = {
    "construction_date": "시공일 변경",
    "drawing": "도면 변경",
    # 도면팀이 보낸 도면이 영업 확인 없이 바로 최종이 됐다
    "drawing_hotfix": "도면 바뀜",
    "cancelled": "주문 취소",
    # 이미 자른 판을 버리지 않게 생산도 알아야 한다. 합치지 않고(merge=False) 보낸다
    "item_cancel": "품목 취소",
}

#: 부르는 쪽이 새 이름으로 불러도 옛 이름으로 맞춰 라벨과 현장 알람 표를 그대로 쓴다.
_LEGACY_KIND = {"drawing_resent": "drawing", "drawing_revision_requested": "drawing",
                "order_cancelled": "cancelled", "item_cancelled": "item_cancel"}

#: 부르는 쪽의 종류를 알림 사실 칸의 종류(``facts.PRODUCTION_CHANGE_KINDS``)로 바꾼다. ``drawing`` 은 :func:`_fact_kind` 가 가른다.
_FACT_KIND = {"construction_date": "construction_date", "drawing_hotfix": "drawing_hotfix",
              "cancelled": "order_cancelled", "item_cancel": "item_cancelled"}

#: 생산팀만 받는 종류. 영업 · CS 는 도면 도착 알림을 따로 받는다.
DRAWING_FACT_KINDS = frozenset({"drawing_hotfix", "drawing_resent", "drawing_revision_requested"})
_MOVE_RE = re.compile(r"(\d{1,2})\s*/\s*(\d{1,2})\s*→\s*(\d{1,2})\s*/\s*(\d{1,2})")

#: 작업 중인 사람과 반장에게 가는 현장 알람의 사건 이름. 바로 반영(``drawing_hotfix``)은 옛 도면을 아는 전달 API 가 적는다.
_FLOOR_KIND = {"construction_date": "date_changed", "drawing": "drawing_revising", "cancelled": "cancelled",
               "item_cancel": "item_cancelled"}


def _customer_name(order: Order) -> str:
    """주문의 고객 이름. 없으면 '-'."""
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    name = ((sd.get("parties") or {}).get("customer") or {}).get("name")
    return (name or "").strip() or "-"


def _fact_kind(kind: str, detail: str) -> Optional[str]:
    """사실 칸의 종류를 정한다. 도면은 본문에 '수정요청' 이 있으면 수정 요청 중, 없으면 다시 온 것이다."""
    if kind == "drawing":
        return "drawing_revision_requested" if "수정요청" in detail.replace(" ", "") else "drawing_resent"
    return _FACT_KIND.get(kind)


def _year_near_today(month: int, day: int, today: _dt.date) -> Optional[str]:
    """연도 없는 ``M/D`` 를 오늘과 가장 가까운 해의 ``YYYY-MM-DD`` 로 맞춘다. 없는 날이면 None."""
    best: Optional[_dt.date] = None
    for year in (today.year - 1, today.year, today.year + 1):
        try:
            cand = _dt.date(year, month, day)
        except ValueError:
            continue
        if best is None or abs((cand - today).days) < abs((best - today).days):
            best = cand
    return best.isoformat() if best else None


#: 받는 곳 ``(팀, 담당 이름, 역할)``.
_Target = Tuple[Optional[str], Optional[str], Optional[str]]


def _parse_move(detail: str) -> Tuple[Optional[str], Optional[str]]:
    """본문 ``7/6 → 7/4`` 에서 (옛 날짜, 새 날짜)를 읽는다. '미정' 이거나 못 읽으면 None."""
    match = _MOVE_RE.search(detail or "")
    if not match:
        return None, None

    today = get_today_kst()
    a, b, c, d = (int(x) for x in match.groups())
    return _year_near_today(a, b, today), _year_near_today(c, d, today)


def _sheet_numbers(sheets: Optional[Sequence[Any]]) -> Optional[List[int]]:
    """도면 번호를 중복 없는 오름차순 양의 정수로 다듬는다. 비면 None."""
    out = set()
    for raw in sheets or []:
        try:
            num = int(raw)
        except (TypeError, ValueError):
            continue
        if num > 0:
            out.add(num)
    return sorted(out)[:20] or None


def _build_facts(fact_kind: Optional[str], detail: str, *, sheets: Optional[Sequence[Any]],
                 count: Optional[int], date_from: Optional[str], date_to: Optional[str],
                 date: Optional[str] = None) -> Optional[dict]:
    """알림 사실 칸을 만든다. 검사에 걸려도 알림은 나가야 하므로 예외 대신 None 을 준다."""
    if not fact_kind:
        return None
    try:
        if fact_kind == "construction_date":
            if date_from is None and date_to is None and date is None:
                date_from, date_to = _parse_move(detail)
            return make_facts(fact_kind, **{k: v for k, v in (("date_from", date_from), ("date_to", date_to),
                                                              ("date", date)) if v is not None})
        if fact_kind == "drawing_hotfix":
            return make_facts(fact_kind, sheets=_sheet_numbers(sheets))
        if fact_kind == "item_cancelled":
            return make_facts(fact_kind, count=count)
        return make_facts(fact_kind)
    except ValueError:
        logger.warning("production change facts failed kind=%s", fact_kind, exc_info=True)
        return None


def _targets(db: Session, order: Order, fact_kind: Optional[str]) -> List[_Target]:
    """받는 곳 ``(target_team, target_manager_name, target_role)`` 목록.

    도면 종류는 생산팀만, 그 밖에는 생산팀과 그 주문의 담당 영업 쪽(:func:`drawing_notice_target`)이다.
    """
    production = ("PRODUCTION", None, None)
    if fact_kind in DRAWING_FACT_KINDS:
        return [production]

    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    sales = drawing_notice_target(db, order_manager_label(sd), partner=is_partner_sd(sd), order_id=order.id)
    return [production, tuple(sales)]  # type: ignore[list-item]


def _alert_text(order: Order, kind: str, detail: str, explicit: Optional[str], *, sheets: Optional[Sequence[Any]],
                count: Optional[int], date_from: Optional[str], date_to: Optional[str], date: Optional[str] = None):
    """알림 글 한 벌 ``(라벨, 제목, 본문, 사실 종류, 사실 칸)``. 사실 칸을 못 적었으면 사실 종류도 None 이다."""
    label = _KIND_LABEL.get(kind, "주문 변경")
    title = f"{_title_prefix(label)}{_customer_name(order)}"
    message = f"주문 #{order.id} — {label}" + (f" ({detail})" if detail else "")
    fact_kind = explicit if explicit in DRAWING_FACT_KINDS else _fact_kind(kind, detail)
    facts = _build_facts(fact_kind, detail, sheets=sheets, count=count, date_from=date_from, date_to=date_to, date=date)
    if facts is None:
        fact_kind = None  # 사실 칸이 없으면 제목 앞머리로 합칠 알림을 가른다
    return label, title, message, fact_kind, facts


def _new_row(db: Session, order: Order, target: _Target,
             text: Tuple[str, str, Optional[dict]], actor_user_id: Optional[int], actor_name: str) -> Tuple[Notification, int]:
    """받는 곳 하나에 알림 줄을 만들고 받는 사람에게 퍼뜨린다. ``(알림, 새로 받는 사람 수)``."""

    team, manager, role = target
    title, message, facts = text
    notif = Notification(
        order_id=int(order.id),
        notification_type=NOTIFICATION_TYPE,
        target_type="TEAM" if team and not manager and not role else "ORDER",
        target_team=team,
        target_manager_name=manager,
        target_role=role,
        title=title,
        message=message,
        facts=facts,
        created_by_user_id=actor_user_id,
        created_by_name=actor_name or None,
    )
    db.add(notif)
    db.flush()
    # 관리자는 받지 않는다. 시공팀은 recipients 가 뺀다
    states = fan_out_new_notification(db, notif, actor_user_id=actor_user_id, skip_admins=True)
    return notif, len(states or [])


def _recent_finder(db: Session, order: Order, fact_kind: Optional[str],
                   label: str) -> Callable[[_Target], Optional[Notification]]:
    """받는 곳마다 합칠 만한 최근 알림을 찾는 함수. 받는 곳이 여럿이어도 같은 시각을 기준으로 본다."""
    now = now_utc_naive()
    return lambda target: _find_recent_notification(db, int(order.id), target, now=now, fact_kind=fact_kind, label=label)


def _send_to_targets(db: Session, order: Order, targets: List[_Target], text: Tuple[str, str, Optional[dict]],
                     find: Optional[Callable[[_Target], Optional[Notification]]],
                     actor: Tuple[Optional[int], str]) -> Tuple[List[Notification], bool]:
    """받는 곳마다 최근 알림에 합치거나 새로 만든다. ``(알림 목록, 새로 만든 것이 있는가)``."""
    notifications: List[Notification] = []
    created = merged = recipients = 0
    for target in targets:
        prev = find(target) if find else None
        if prev is not None:
            prev.title, prev.message, prev.facts = text
            merged += 1
        else:
            prev, reached = _new_row(db, order, target, text, *actor)
            created += 1
            recipients += reached
        notifications.append(prev)
    if created and not merged and recipients == 0:
        # 받을 사람이 한 명도 없으면 아무도 모르게 되므로 영업 · CS 팀 모두에게 보낸다
        notifications += [_new_row(db, order, (team, None, None), text, *actor)[0] for team in ("SALES", "CS")]
    return notifications, created > 0


def apply_production_change_alert(
    db: Session,
    order: Order,
    kind: str,
    message_detail: str,
    *,
    actor_user_id: Optional[int],
    actor_name: str,
    merge: bool = True,
    floor_material: Optional[dict] = None,
    sheets: Optional[Sequence[Any]] = None,
    count: Optional[int] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    date: Optional[str] = None,
) -> Tuple[List[Notification], bool]:
    """생산 단계 주문의 변경 알림을 받는 곳마다 하나씩 만들거나 최근 것에 합친다. 커밋 전에 부른다.

    Args:
        order: 대상 주문.
        kind: 'construction_date' | 'drawing' | 'drawing_hotfix' | 'cancelled' | 'item_cancel', 또는 사실 칸의 이름.
        message_detail: 본문에 붙일 내용(예 '7/6 → 7/4').
        actor_user_id · actor_name: 바꾼 사람.
        merge: False 면 60초 안의 같은 알림과 합치지 않는다. 도면 바로 반영은 1분 안에 두 번 고쳐도 폰 알림이 매번 가야 한다.
        floor_material: 현장 알람에 더 넘길 것(품목 취소는 빠지는 도면 ``drawing_keys`` 와 작업이 멈춘 사람 ``stopped``).
        sheets: 바뀐 도면 번호. count: 취소된 제품 수.
        date_from · date_to: 시공일의 옛 날과 새 날. 안 주면 본문에서 읽는다.
        date: 날을 늘리기만 했으면 생긴 날, 줄이기만 했으면 남은 날.

    Returns:
        ``(notifications, created_any)``. 생산 단계가 아니면 ``([], False)``. 합쳐진 줄도 배지와 실시간 신호를 받아야 하므로 함께
        담는다. ``created_any`` 는 하나라도 새로 만들었으면 True 다. 폰 알림은 겹치는 것보다 안 가는 것이 더 나쁘기 때문이다.
    """
    if not getattr(order, "is_erp_order", False):
        return [], False
    if (getattr(order, "erp_stage_code", None) or "") not in PROD_STAGES:
        return [], False

    explicit = kind if kind in _LEGACY_KIND else None  # 사실 칸 이름으로 불렀으면 그 이름을 쓴다
    kind = _LEGACY_KIND.get(kind, kind)
    detail = (message_detail or "").strip()
    if kind in _FLOOR_KIND:  # 세션에 적어 두기만 하고 커밋 뒤 flush 가 보낸다
        floor_alarm.note(db, _FLOOR_KIND[kind], order.id, {"id": actor_user_id, "name": actor_name}, detail=message_detail,
                         **(floor_material or {}))
    label, title, message, fact_kind, facts = _alert_text(
        order, kind, detail, explicit, sheets=sheets, count=count, date_from=date_from, date_to=date_to, date=date)
    text = (title, message, facts)
    targets = _targets(db, order, fact_kind or production_change_kind(title, None))
    find = _recent_finder(db, order, fact_kind, label) if merge else None
    return _send_to_targets(db, order, targets, text, find, (actor_user_id, actor_name))


def finalize_production_change_alert(
    db: Session,
    notifications: Optional[List[Notification]],
    *,
    created_new: bool,
) -> None:
    """커밋 뒤에 부른다. 새로 만든 알림이 있으면 폰 알림을 보내고, 배지와 실시간 신호는 합쳐진 것에도 늘 보낸다.

    ``notifications`` 가 비었거나 None 이면 팀 알림은 하지 않는다.
    """
    floor_alarm.flush(db)  # 팀 알림이 없어도 적어 둔 현장 알람은 보내야 하므로 먼저 한다
    if not notifications:
        return
    if isinstance(notifications, Notification):  # 알림 하나만 넘기는 부르는 쪽도 받는다
        notifications = [notifications]

    if created_new:
        for notif in notifications:
            enqueue_push_for_notification(notif.id, db=db)

    for notif in notifications:
        # 실제로 받는 사람 줄만 읽는다. 관리자에게는 배지도 신호도 가지 않는다
        recipient_user_ids = {int(uid) for (uid,) in db.query(NotificationUserState.user_id)
                              .filter(NotificationUserState.notification_id == notif.id)}
        invalidate_badge_cache_for_user_ids(recipient_user_ids)
        emit_erp_notification_to_users(
            recipient_user_ids,
            {
                "notification_id": notif.id,
                "order_id": notif.order_id,
                "notification_type": NOTIFICATION_TYPE,
                "title": notif.title,
                "message": notif.message,
            },
        )
