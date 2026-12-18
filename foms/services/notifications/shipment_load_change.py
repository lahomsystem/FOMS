"""상차지 변경 → 그 주문 시공 담당에게 종 알림 + (오늘 · 내일 시공이면) 폰 알림.

출고 담당이 출고 탭에서 제품의 상차지(1공장 · 2공장)를 바꾸면 그 주문을 시공하러 가는 사람이 모른 채 엉뚱한 공장에 들를 수 있다.
저장이 **커밋된 뒤** 이 모듈을 불러 시공 담당에게 알린다(저장이 알림 때문에 되감기지 않게 — 실패는 호출한 쪽이 로그만 남긴다).

* 받는 사람 — 그 주문 시공자 이름 전부(제품별 시공자 포함 = ``shipment.construction_workers`` 합친 목록) 가운데 실제로 받을 계정이 있는 이름
  (``recipients.receiving_manager_names``). 시공자가 없거나 받을 사람이 없으면 아무것도 안 한다.
* 종 글 — ``주문 #6297 이○○ — 아일랜드 상차지 1 → 2``. 같은 방향으로 바뀐 제품이 여럿이면 ``아일랜드 외 2개 상차지 1 → 2``,
  방향이 다르면 방향마다 ``, `` 로 이어 붙인다. 폰 배너 글은 ``push_sender`` 가 알림 글을 읽지 않고 따로 만든다("상차지가 바뀌었어요").
* 폰 — 시공일이 오늘 · 내일(KST)인 주문만 울린다. 그 밖은 종 알림만 남긴다.
* 합치기 — 60초 안에 같은 주문 알림이 있으면 새 줄을 만들지 않고 글만 "처음 → 마지막" 으로 고친다(폰은 처음 한 번만).
  합침은 **품목 참조(uid) 단위**다 — 글을 되읽지 않고 주문의 ``shipment.load_chain``(처음 상차지)과 지금 상차지를 견줘 글을 다시 만든다
  (이름이 같은 제품도 안 섞인다). 제품마다 처음과 마지막이 같아지면(원래대로 돌아옴) 글에서 빼고, 하나도 안 남으면 알림을 지운다.
  합치는 틀은 ``shipment_change`` (시공일 변경 알림)와 같다.

알림 종류 이름은 ``push_sender._DEFAULT_P1_TYPES`` · 폰 배너 글과 같은 문자열이다(빠지면 소리 없이 안 나간다 — 시험이 맞춰 본다).
종 배지 캐시는 API 층에 있어 서비스가 부를 수 없으므로(레이어 래칫) 호출한 쪽이 그 함수를 넘긴다.
"""

from __future__ import annotations

import datetime as _dt
import logging
from typing import Any, Callable, Iterable, Optional

from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.erp_display import _normalize_date_to_yyyymmdd
from foms.services.notifications import push_sender, realtime_notifications
from foms.services.notifications.recipients import fan_out_new_notification, receiving_manager_names
from foms.services.notifications.facts import safe_facts
from foms.services.orders.drawing_confirm_partial import active_items, is_item_cancelled, item_ref
from foms.services.orders.manager_names import MANAGER_NAMES_SEPARATOR
from foms.services.shipment.item_load import item_load_lines, load_chain_age_seconds, load_chain_moves
from foms.services.shipment.item_workers import order_names
from foms.services.shipment.load_text import is_both, load_label
from foms.services.shipment_change_alerts import _chip_customer_name
from models import Notification, NotificationEvent, NotificationUserState

logger = logging.getLogger(__name__)

#: 알림 종류(``push_sender`` 의 P1 목록 · 배너 글이 같은 문자열을 쓴다).
NOTIFICATION_TYPE = "SHIPMENT_LOAD_CHANGED"
#: 같은 주문의 연속 변경을 한 줄로 합치는 창(초).
DEBOUNCE_SECONDS = 60


def title_text(customer_name: str) -> str:
    """종 제목(``상차지 변경 — 이○○``)."""
    return f"상차지 변경 — {customer_name}"


def _move_text(before: int, after: int) -> str:
    """``1 → 2``. 두 곳 나눠 싣기(12)가 끼면 ``1공장 → 1 · 2공장 나눠 싣기`` 로 풀어 쓴다."""
    if is_both(before) or is_both(after):
        return f"{load_label(before)} → {load_label(after)}"
    return f"{int(before)} → {int(after)}"


def message_text(order_id: int, customer_name: str, moves: Iterable[tuple[str, int, int]]) -> str:
    """종 본문 — ``주문 #6297 이○○ — 아일랜드 외 2개 상차지 1 → 2, 붙박이장 상차지 2 → 1``.

    같은 방향(처음 → 마지막)으로 바뀐 제품은 한 묶음으로 줄여 첫 제품 이름에 ``외 N개`` 를 붙인다.

    Args:
        order_id: 주문 번호.
        customer_name: 고객 이름.
        moves: ``(제품 이름, 처음, 마지막)`` 들(넣은 차례 그대로).

    Returns:
        알림 본문 한 줄.
    """
    groups: dict[tuple[int, int], list[str]] = {}
    for name, a, b in moves:
        groups.setdefault((int(a), int(b)), []).append(name)
    parts = [f"{names[0]}{f' 외 {len(names) - 1}개' if len(names) > 1 else ''} 상차지 {_move_text(a, b)}"
             for (a, b), names in groups.items()]
    return f"주문 #{int(order_id)} {customer_name} — {MANAGER_NAMES_SEPARATOR.join(parts)}"


def _moves_of(order: Any) -> list[tuple[str, int, int]]:
    """주문의 알림 사슬 → ``(제품 이름, 처음, 지금)`` 들(처음과 지금이 같은 제품은 이미 빠져 있다)."""
    labels = {line["ref"]: str(line.get("name") or "제품") for line in item_load_lines(order)}
    return [(labels.get(uid, "제품"), before, after) for uid, (before, after) in load_chain_moves(order).items()]


def _construction_dates(sd: Any) -> set[str]:
    """주문의 시공일 날짜들(``YYYY-MM-DD``) — 주문 칸 + 살아 있는 제품 칸(콤마로 이은 값도 낱개로)."""
    data = sd if isinstance(sd, dict) else {}
    schedule = data.get("schedule") if isinstance(data.get("schedule"), dict) else {}
    construction = schedule.get("construction") if isinstance(schedule.get("construction"), dict) else {}
    raws = [construction.get("date")] + [item.get("construction_date") for item in active_items(data)]
    found = {_normalize_date_to_yyyymmdd(tok.strip()) for raw in raws for tok in str(raw or "").split(",")}
    return {d for d in found if d}


def _dates_of(raw: Any) -> set[str]:
    """시공일 값(콤마로 이은 값도 낱개로) → ``YYYY-MM-DD`` 들."""
    found = {_normalize_date_to_yyyymmdd(tok.strip()) for tok in str(raw or "").split(",")}
    return {d for d in found if d}


def moved_install_date(order: Any) -> Optional[str]:
    """상차지가 바뀐 제품들의 시공일 가운데 오늘 이후 가장 이른 날(모두 지났으면 가장 이른 날) — 없으면 None.

    제품마다 시공일이 다를 수 있어, 알림을 누르면 **바뀐 제품이 실린** 출고판을 열려고 쓴다.
    """
    sd = order.structured_data if isinstance(getattr(order, "structured_data", None), dict) else {}
    schedule = sd.get("schedule") if isinstance(sd.get("schedule"), dict) else {}
    construction = schedule.get("construction") if isinstance(schedule.get("construction"), dict) else {}
    items = sd.get("items") if isinstance(sd.get("items"), list) else []
    moved = set(load_chain_moves(order))
    dates: set[str] = set()
    for pos, item in enumerate(items):
        if isinstance(item, dict) and not is_item_cancelled(item) and item_ref(items, pos) in moved:
            dates |= _dates_of(item.get("construction_date") or construction.get("date"))
    today = get_today_kst().isoformat()
    return min((d for d in dates if d >= today), default=min(dates, default=None))


def _load_facts(order: Any) -> Optional[dict]:
    """알림 사실 칸 — 바뀐 제품의 시공일(누를 곳이 그 날 출고판을 연다)."""
    return safe_facts("shipment_load_changed", date=moved_install_date(order))


def near_install_date(sd: Any) -> Optional[str]:
    """시공일 가운데 오늘 · 내일(KST)인 가장 이른 날(``YYYY-MM-DD``) — 없으면 None.

    폰은 이 날 때문에 울리니, 알림을 누르면 이 날 출고판을 연다(주문 칸 날짜와 제품 날짜가 다를 수 있다).
    """
    today = get_today_kst()
    near = {today.isoformat(), (today + _dt.timedelta(days=1)).isoformat()}
    return min(_construction_dates(sd) & near, default=None)


def is_near_install_day(sd: Any) -> bool:
    """시공일이 오늘 또는 내일(KST)인가 — 폰을 울릴 주문인지."""
    return near_install_date(sd) is not None


def _recent_notification(db: Any, order_id: int, now: _dt.datetime, chain_age: Optional[float]) -> Optional[Notification]:
    """같은 주문 · 종류의 60초 안 가장 최근 알림 — **같은 사슬 것일 때만**(없으면 None).

    사슬이 알림보다 나중에 새로 시작했으면(사슬 나이 < 알림 나이) 알림 글에 그 사슬의 처음 값이 없으니 합치지 않고 새로 만든다.
    """
    prev = (
        db.query(Notification)
        .filter(Notification.order_id == order_id, Notification.notification_type == NOTIFICATION_TYPE)
        .order_by(Notification.id.desc())
        .first()
    )
    if prev is None or prev.created_at is None:
        return None
    age = (now - prev.created_at).total_seconds()
    if age > DEBOUNCE_SECONDS or (chain_age is not None and chain_age < age):
        return None
    return prev


def _user_ids(db: Any, notification_id: int) -> tuple[int, ...]:
    """그 알림을 받은 사람 번호(오름차순)."""
    rows = db.query(NotificationUserState.user_id).filter(NotificationUserState.notification_id == notification_id).all()
    return tuple(sorted({int(uid) for (uid,) in rows}))


def _delete_notification(db: Any, notification: Notification) -> None:
    """알림과 받는 사람 줄 · 이력을 지운다(DB 연쇄 삭제가 없는 SQLite 시험에서도 같게 — 자식 먼저)."""
    nid = int(notification.id)
    # 받는 사람 몇 줄뿐이라 ORM 으로 하나씩 지운다(대량 delete 는 표 버전 신호를 건너뛴다 — test_table_version_counter).
    for model in (NotificationEvent, NotificationUserState):
        for row in db.query(model).filter(model.notification_id == nid).all():
            db.delete(row)
    db.flush()
    db.delete(notification)


def _payload(notification: Notification) -> dict[str, Any]:
    """종 숫자 실시간에 실을 값 — 커밋 **전에** 읽어 둔다(커밋 뒤엔 속성을 읽을 때마다 다시 조회가 나간다)."""
    return {"notification_id": int(notification.id), "order_id": notification.order_id,
            "notification_type": NOTIFICATION_TYPE, "title": notification.title, "message": notification.message}


def _announce(payload: dict[str, Any], user_ids: tuple[int, ...], forget_badges: Callable[[Iterable[int]], None]) -> None:
    """커밋 뒤 — 받는 사람 종 배지 비우기 + 종 숫자 실시간(폰은 따로)."""
    forget_badges(user_ids)
    realtime_notifications.emit_erp_notification_to_users(user_ids, payload)


def _create(db: Any, order: Any, names: list[str], customer: str, moves: list[tuple[str, int, int]],
            actor_user_id: Optional[int], actor_name: str, now: _dt.datetime) -> Notification:
    """새 알림 줄 + 받는 사람 줄(같은 트랜잭션). 커밋은 부른 쪽."""
    notification = Notification(
        order_id=int(order.id), notification_type=NOTIFICATION_TYPE,
        target_manager_name=MANAGER_NAMES_SEPARATOR.join(names),
        title=title_text(customer), message=message_text(int(order.id), customer, moves),
        created_by_user_id=actor_user_id, created_by_name=actor_name or None, created_at=now,
        facts=_load_facts(order),
    )
    db.add(notification)
    db.flush()
    fan_out_new_notification(db, notification, actor_user_id=actor_user_id)
    return notification


def notify_load_change(
    db: Any,
    order: Any,
    changes: dict[str, tuple[int, int]],
    *,
    actor_user_id: Optional[int],
    actor_name: str,
    forget_badges: Callable[[Iterable[int]], None],
) -> list[str]:
    """상차지가 바뀐 뒤(커밋 **뒤**) 시공 담당에게 알린다. 이 함수가 알림 줄을 커밋한다.

    Args:
        db: 저장을 커밋한 세션.
        order: 저장한 주문.
        changes: ``apply_item_load`` 가 돌려준 ``{품목 참조(uid): (앞, 뒤)}`` — 풀어낸 값이 실제로 바뀐 품목만. 비었는지만 본다
            (알림 글은 주문의 ``shipment.load_chain`` 에서 다시 만든다 — 같은 저장이 사슬도 같이 남겼다).
        actor_user_id: 바꾼 사람 번호.
        actor_name: 바꾼 사람 이름.
        forget_badges: 종 배지 캐시를 비우는 함수(``foms.api.notifications.invalidate_badge_cache_for_user_ids``).

    Returns:
        알림을 실제로 받은 이름 목록. 바뀐 것이 없거나 시공자가 없거나 받을 계정이 없거나 원래대로 돌아와 알림을 지웠으면 빈 목록.
    """
    if not changes:
        return []
    order_id = int(order.id)
    names = receiving_manager_names(db, order_names(order.structured_data), order_id)
    if not names:
        return []
    customer = _chip_customer_name(order) or "-"
    now = now_utc_naive()
    prev = _recent_notification(db, order_id, now, load_chain_age_seconds(order))
    moves = _moves_of(order)
    if prev is not None:
        prev.facts = _load_facts(order)
        return _merge_into(db, prev, moves, customer, names, forget_badges)
    if not moves:  # 새 알림인데 사슬이 이미 처음으로 돌아와 있다 — 알릴 것이 없다.
        return []
    notification = _create(db, order, names, customer, moves, actor_user_id, actor_name, now)
    user_ids = _user_ids(db, int(notification.id))
    near = is_near_install_day(order.structured_data)
    payload = _payload(notification)
    db.commit()
    _announce(payload, user_ids, forget_badges)
    if near:
        push_sender.enqueue_push_for_notification(payload["notification_id"], db=db)
    return names


def _merge_into(db: Any, prev: Notification, moves: list[tuple[str, int, int]], customer: str, names: list[str],
                forget_badges: Callable[[Iterable[int]], None]) -> list[str]:
    """60초 안 알림에 합친다 — 글만 "처음 → 마지막" 으로 고치고 폰은 다시 울리지 않는다. 합친 결과가 비면 알림을 지운다."""
    user_ids = _user_ids(db, int(prev.id))
    if not moves:
        _delete_notification(db, prev)
        db.commit()
        forget_badges(user_ids)
        return []
    prev.title = title_text(customer)
    prev.message = message_text(int(prev.order_id), customer, moves)
    payload = _payload(prev)
    db.commit()
    _announce(payload, user_ids, forget_badges)
    return names


__all__ = ["DEBOUNCE_SECONDS", "NOTIFICATION_TYPE", "is_near_install_day", "message_text", "notify_load_change", "title_text"]
