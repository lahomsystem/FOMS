"""시공 배정 · 휴무 신청 결과 · 시공 완료 알림(설계서 2026-12-17 §2 · §3).

- 배정: 출고 담당이 시공자 칸에 **새로 넣은** 이름의 시공팀 기사님에게 한 사람씩(사장님 답 "배정 알림만 푸시로").
- 휴무 결과: 출고 담당이 받아 주거나 안 된다고 하면 신청한 기사님에게.
- 시공 완료: 기사님이 [시공 완료]를 누르면 출고 · CS · 회계 팀 전원(팀마다 알림 줄 하나)과 그 주문의 영업 담당만
  (사장님 답 "영업은 그 주문 담당만"). 사무실에서 완료로 바꾸는 길(CS 완료 · 지방 완료 · AS 닫기)은 부르지 않는다.

시공팀은 알림 목록 · 배지가 보이지 않는다(``muted_teams``). 배정 · 휴무 결과 두 종류만 받는 사람 상태와 푸시를 만든다.

모두 **본 쓰기를 커밋한 뒤** 부른다. 자기 알림 줄을 커밋하고 나서 푸시를 줄 세운다. 알림이 실패해도 본 쓰기는 그대로 두고
여기서 예외를 삼켜 기록만 남긴다(만든 알림 수를 돌려준다 — 실패면 0).
"""
from __future__ import annotations

import logging
from typing import Any, Callable, Iterable, List, Optional

from sqlalchemy import or_

from foms.services.datetime_kst import get_today_kst, now_kst
from foms.services.geocode_helpers import get_order_display_address
from foms.services.notifications.installer_notice_text import (
    TITLE_ASSIGNED,
    TITLE_DAYOFF,
    TITLE_DAYOFF_CANCELED,
    TITLE_DONE,
    TITLE_UNDONE,
    TYPE_ASSIGNED,
    TYPE_DAYOFF_CANCELED,
    TYPE_DAYOFF_DECIDED,
    TYPE_DONE,
    TYPE_UNDONE,
    assigned_day,
    assigned_message,
    dayoff_canceled_message,
    dayoff_message,
    dayoff_removed_message,
    done_message,
    undone_message,
)
from foms.services.notifications import push_sender
from foms.services.notifications.muted_teams import muted_user_ids
from foms.services.notifications.production_defect_notice import sales_names
from foms.services.notifications.realtime_notifications import emit_erp_notification_to_users
from foms.services.notifications.recipients import (
    _recipients_by_name,
    broad_recipient_ids,
    fan_out_new_notification,
    resolve_recipients_for_notification,
    team_condition,
)
from foms.services.shipment.item_workers import clean_names, norm_name, order_names
from foms.services.orders.manager_names import MANAGER_NAMES_SEPARATOR, normalize_name_list
from models import Notification, User

logger = logging.getLogger(__name__)

#: 시공 완료 알림을 받는 팀(팀마다 알림 줄 하나 — 사장님 지시 "출고,cs,회계 담당에 알림").
DONE_TEAMS = ("SHIPMENT", "CS", "ACCOUNTING")
_CONSTRUCTION_TEAM = "CONSTRUCTION"
_APPROVED = "APPROVED"
_REJECTED = "REJECTED"
_CANCELED = "CANCELED"


def _customer(order: Any) -> str:
    """고객 이름 — ``parties.customer.name`` 이 정본, 비면 주문 칸."""
    sd = order.structured_data if isinstance(getattr(order, "structured_data", None), dict) else {}
    name = ((sd.get("parties") or {}).get("customer") or {}).get("name") or ""
    return str(name or getattr(order, "customer_name", None) or "").strip()


def added_names(before: Iterable[str], after: Iterable[str]) -> List[str]:
    """저장 뒤 시공자 이름 가운데 저장 전에 없던 이름(이름 견주기 규칙은 시공자 칸과 같다)."""
    old = {norm_name(n) for n in before or ()}
    return [n for n in clean_names(list(after or ())) if norm_name(n) not in old]


def done_installer_names(order: Any, user: Any = None) -> List[str]:
    """완료 알림에 적을 기사님 이름 — 주문 시공자 칸, 비면 [시공 완료]를 누른 사람."""
    names = order_names(getattr(order, "structured_data", None))
    if names:
        return names
    own = str(getattr(user, "name", "") or "").strip()
    return [own] if own else []


def _construction_user_ids(db: Any, names: List[str], order_id: Any) -> List[int]:
    """이름이 같은 켜진 시공팀 계정(이름 경로 규칙 ``_recipients_by_name`` 그대로 + 시공팀만)."""
    ids = set().union(*_recipients_by_name(db, names, order_id).values()) if names else set()
    if not ids:
        return []
    rows = db.query(User.id).filter(User.id.in_(sorted(ids)), team_condition(_CONSTRUCTION_TEAM)).all()
    return sorted(int(uid) for (uid,) in rows)


def _save_and_push(db: Any, rows: List[Notification], actor_user_id: Any, *, realtime: bool = False) -> int:
    """알림 줄 저장 → 받는 사람 상태 → 커밋 → 푸시 줄 세우기(재시공 알림과 같은 차례)."""
    if not rows:
        return 0
    for row in rows:
        db.add(row)
    db.flush()
    for row in rows:
        fan_out_new_notification(db, row, actor_user_id=actor_user_id)
    db.commit()
    for row in rows:
        try:
            push_sender.enqueue_push_for_notification(row.id, db=db)
            if realtime:
                user_ids = {uid for uid, _src in resolve_recipients_for_notification(db, row)}
                user_ids -= muted_user_ids(db, user_ids)
                emit_erp_notification_to_users(user_ids, {
                    "notification_id": row.id, "order_id": row.order_id,
                    "notification_type": row.notification_type, "title": row.title, "message": row.message})
        except Exception:  # noqa: BLE001 - 푸시 · 실시간 실패는 저장된 알림과 무관
            logger.warning("[INSTALLER_NOTICE] push failed (notification %s)", getattr(row, "id", None), exc_info=True)
    return len(rows)


def _rollback(db: Any, what: str, ref: Any) -> None:
    try:
        db.rollback()
    except Exception:  # noqa: BLE001 - 되돌리기 실패도 업무를 막지 않고 남긴다
        logger.warning("[INSTALLER_NOTICE] rollback failed (%s)", ref, exc_info=True)


def notify_installer_assigned(db: Any, order: Any, new_names: Iterable[str], *, actor_user_id: Any = None) -> int:
    """새로 배정된 시공팀 기사님마다 알림 한 줄(푸시만 — 목록에는 안 보인다). 커밋 뒤에 부른다.

    Args:
        db: 커밋을 마친 세션.
        order: 배정이 바뀐 주문.
        new_names: 이번 저장으로 새로 들어간 시공자 이름(:func:`added_names`).
        actor_user_id: 배정한 사람.

    Returns:
        만든 알림 수(실패면 0).
    """
    names = clean_names(list(new_names or ()))
    if not names:
        return 0
    try:
        user_ids = _construction_user_ids(db, names, getattr(order, "id", None))
        if not user_ids:
            return 0
        day = assigned_day(getattr(order, "structured_data", None), get_today_kst())
        text = assigned_message(day, _customer(order), get_order_display_address(order))
        rows = [Notification(order_id=order.id, notification_type=TYPE_ASSIGNED, target_type="USER",
                             target_user_id=uid, title=TITLE_ASSIGNED, message=text,
                             created_by_user_id=actor_user_id, is_read=False) for uid in user_ids]
        return _save_and_push(db, rows, actor_user_id)
    except Exception:  # noqa: BLE001 - 알림 실패는 배정 저장과 무관
        logger.warning("[INSTALLER_NOTICE] %s failed (%s)", "assigned", getattr(order, "id", None), exc_info=True)
        _rollback(db, "assigned", getattr(order, "id", None))
        return 0


def notify_dayoff_decided(db: Any, req: Any, *, actor_user_id: Any = None) -> int:
    """휴무 신청을 받아 주거나 안 된다고 했을 때, 받은 휴무를 출고에서 뺐을 때 그 기사님에게 알림 한 줄(푸시만). 커밋 뒤에 부른다.

    Args:
        db: 커밋을 마친 세션.
        req: 휴무 신청(``id`` · ``user_id`` · ``dates`` · ``status`` · ``reject_reason`` 을 읽는다).
        actor_user_id: 결정한 사람.

    Returns:
        만든 알림 수(기다리는 신청이거나 실패면 0).
    """
    status = str(getattr(req, "status", "") or "").strip().upper()
    user_id = getattr(req, "user_id", None)
    if status not in (_APPROVED, _REJECTED, _CANCELED) or user_id is None:
        return 0
    try:
        dates = getattr(req, "dates", None) or ()
        text = (dayoff_removed_message(dates) if status == _CANCELED
                else dayoff_message(dates, status == _APPROVED, getattr(req, "reject_reason", None)))
        row = Notification(order_id=None, notification_type=TYPE_DAYOFF_DECIDED, target_type="USER",
                           target_user_id=int(user_id), message=text,
                           title=TITLE_DAYOFF_CANCELED if status == _CANCELED else TITLE_DAYOFF,
                           created_by_user_id=actor_user_id, is_read=False)
        return _save_and_push(db, [row], actor_user_id)
    except Exception:  # noqa: BLE001 - 알림 실패는 휴무 결정과 무관
        logger.warning("[INSTALLER_NOTICE] %s failed (%s)", "dayoff", getattr(req, "id", None), exc_info=True)
        _rollback(db, "dayoff", getattr(req, "id", None))
        return 0


def notify_dayoff_canceled(db: Any, req: Any, *, actor_user_id: Any = None) -> int:
    """기사님이 받은 휴무를 취소했다고 출고팀에 알린다(목록 · 폰). 커밋 뒤에 부르고, 만든 알림 수를 돌려준다."""
    try:
        row = Notification(order_id=None, notification_type=TYPE_DAYOFF_CANCELED, target_type="TEAM",
                           target_team="SHIPMENT", title=TITLE_DAYOFF_CANCELED,
                           message=dayoff_canceled_message(req.worker_name, req.dates),
                           created_by_user_id=actor_user_id, is_read=False)
        return _save_and_push(db, [row], actor_user_id, realtime=True)
    except Exception:  # noqa: BLE001 - 알림 실패는 휴무 취소와 무관
        logger.warning("[INSTALLER_NOTICE] %s failed (%s)", "dayoff_canceled", getattr(req, "id", None), exc_info=True)
        _rollback(db, "dayoff_canceled", getattr(req, "id", None))
        return 0


def _sales_outside_done_teams(db: Any, order: Any, sales: Optional[str]) -> Optional[str]:
    """영업 담당 이름 가운데 출고 · CS · 회계 팀 줄로 이미 받는 사람만 닿는 이름을 뺀다(한 사람에게 두 번 가지 않게).

    출고 팀원이 그 주문 영업 담당이기도 하면 팀 줄과 담당 줄 두 장을 받았다(2026-12-17 스테이징 종 목록에 같은 완료 알림 두 장).
    이름마다 담당 이름 경로로 닿는 사람(:func:`_recipients_by_name`)을 보고, 그 가운데 세 팀 밖 사람이 한 명이라도 있으면 이름을 남긴다.

    Args:
        db: 알리기 세션.
        order: 완료된 주문.
        sales: :func:`sales_names` 값(``"서하나, 서두리"`` 꼴 또는 None).

    Returns:
        남길 이름을 이어 쓴 값, 없으면 None.
    """
    names = normalize_name_list(sales)
    if not names:
        return None
    by_name = _recipients_by_name(db, names, order.id)
    reached = set().union(*by_name.values())
    if not reached:
        return MANAGER_NAMES_SEPARATOR.join(names)
    in_teams = broad_recipient_ids(db, or_(*[team_condition(team) for team in DONE_TEAMS]), User.id.in_(sorted(reached)))
    kept = [name for name in names if not by_name.get(name) or by_name[name] - in_teams]
    return MANAGER_NAMES_SEPARATOR.join(kept) if kept else None


def notify_construction_done(db: Any, order: Any, installer_names: Iterable[str], *,
                             actor_user_id: Any = None) -> int:
    """기사님이 [시공 완료]를 누른 뒤 출고 · CS · 회계 팀과 그 주문 영업 담당에게 알림. 커밋 뒤에 부른다.

    영업 담당은 ``production_defect_notice.sales_names`` 규칙 그대로다 — 협력사 · 라홈 · 하우드 주문처럼 영업 몫이
    없으면(None) 영업 줄을 만들지 않는다.

    Args:
        db: 커밋을 마친 세션.
        order: 완료된 주문.
        installer_names: 알림 글에 적을 기사님 이름(:func:`done_installer_names`).
        actor_user_id: [시공 완료]를 누른 사람.

    Returns:
        만든 알림 수(실패면 0).
    """
    return _tell_done_people(db, order, TYPE_DONE, TITLE_DONE, lambda: done_message(
        _customer(order), list(installer_names or ()), now_kst()), actor_user_id)


def notify_construction_undone(db: Any, order: Any, who: str, *, actor_user_id: Any = None) -> int:
    """[시공 완료 취소] 뒤 — 시공 완료 알림을 받았던 곳에 그대로 알린다(사장님 2026-12-22 "취소했다고 알리기")."""
    return _tell_done_people(db, order, TYPE_UNDONE, TITLE_UNDONE, lambda: undone_message(
        _customer(order), who, now_kst()), actor_user_id)


def _tell_done_people(db: Any, order: Any, kind: str, title: str, text: Callable[[], str], actor_user_id: Any) -> int:
    """시공 완료 알림을 받는 곳(출고 · CS · 회계 · 그 주문 영업 담당)에 한 줄씩."""
    try:
        common = dict(order_id=order.id, notification_type=kind, target_type="ORDER", title=title,
                      message=text(), created_by_user_id=actor_user_id, is_read=False)
        rows = [Notification(target_team=team, **common) for team in DONE_TEAMS]
        sales: Optional[str] = _sales_outside_done_teams(db, order, sales_names(db, order))
        if sales:
            rows.append(Notification(target_manager_name=sales, **common))
        return _save_and_push(db, rows, actor_user_id, realtime=True)
    except Exception:  # noqa: BLE001 - 알림 실패는 시공 완료와 무관
        logger.warning("[INSTALLER_NOTICE] %s failed (%s)", kind, getattr(order, "id", None), exc_info=True)
        _rollback(db, kind, getattr(order, "id", None))
        return 0
