"""현장에서 불량을 알리면 담당 영업에게 갈 알림을 만들고 커밋 뒤에 보낸다."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Iterable, Optional

from foms.areas.production_base.service.defect_board import notify_on, reporter_label
from foms.areas.production_base.service.part_mark_rules import subject_particle
from foms.services.auth.partner_scope import is_partner_order
from foms.services.notifications import push_sender, realtime_notifications
from foms.services.notifications.recipients import (
    fan_out_new_notification,
    linked_freelancers,
    matching_manager_names,
)
from foms.services.orders.manager_names import (
    MANAGER_NAMES_SEPARATOR,
    order_manager_names,
)
from foms.services.sales_commission.links import REL_CREATOR, REL_ORDERER
from models import Notification

#: 알림 종류. ``push_sender`` 와 종 목록이 이 이름을 본다. 이 파일이 ``push_sender`` 를 부르므로 그쪽은 가져오지 못하고 같은 글자를
#: 적으며, 두 글자가 같은지는 시험이 본다.
NOTIFICATION_TYPE = "PRODUCTION_DEFECT_ALERT"

#: 담당 칸에 이 글자가 있으면 영업이 받지 않는다. 도면 알림이 CS 로 보내는 주문과 같은 글자다.
_NO_SALES_WORDS = ("라홈", "하우드")  # noqa: FOMS1 — 담당 칸에 저장된 글자와 견주는 값이라 바꾸면 알림 받는 사람이 달라진다

#: 담당 칸에 이름이 없어도 알림을 받는 관계(발주사 · 직접 등록). 도면 알림과 같다.
LINKED_RELATIONS = (REL_ORDERER, REL_CREATOR)


@dataclass(frozen=True)
class Notice:
    """커밋 뒤에 보낼 알림 번호 · 글 · 받는 사람. 커밋 전에 읽어 두어 커밋 뒤에 다시 읽지 않는다."""

    notification_id: int
    order_id: int
    title: str
    message: str
    user_ids: tuple[int, ...]


def title_text(customer_name: str) -> str:
    """종에 보일 제목 "[생산] 불량 — (고객 이름)". 이름이 없으면 "[생산] 불량"."""
    name = (customer_name or "").strip()
    return f"[생산] 불량 — {name}" if name else "[생산] 불량"


def message_text(order_id: int, reason: str, label: str, name: str) -> str:
    """종에 보일 본문 "주문 #1 — 파손 · (알린 사람)이 알렸어요". 알린 사람을 모르면 사유까지만 적고, 메모는 싣지 않는다."""
    who = " ".join(part for part in ((label or "").strip(), (name or "").strip()) if part)
    head = f"주문 #{int(order_id)} — {reason}"
    return f"{head} · {subject_particle(who)} 알렸어요" if who else head


def _customer_name(order: Any) -> str:
    """고객 이름. ``parties.customer.name`` 을 먼저 보고 비면 주문 칸을 본다."""
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    name = ((sd.get("parties") or {}).get("customer") or {}).get("name") or ""
    return str(name or getattr(order, "customer_name", None) or "").strip()


def sales_names(db: Any, order: Any) -> Optional[str]:
    """알림을 받을 영업 쪽 이름들(``target_manager_name`` 값). 없으면 None.

    담당 명단에서 이름이 맞는 사람과, 발주사이거나 직접 등록한 켜진 프리랜서를 넣는다. 프리랜서는 계정 이름이 아니라 설정의 맞출 이름으로
    주문에 걸리므로 그 이름을 남긴다. 받을 사람이 없어도 영업팀 전체로 돌리지 않는다. 협력사 주문과
    :data:`_NO_SALES_WORDS` 주문은 None 이다.
    """
    names = order_manager_names(order.structured_data, getattr(order, "manager_name", None))
    if is_partner_order(order) or any(word in name for name in names for word in _NO_SALES_WORDS):
        return None
    kept = matching_manager_names(db, names)
    kept += [person.name for person in linked_freelancers(db, order.id, LINKED_RELATIONS, already=kept)]
    return MANAGER_NAMES_SEPARATOR.join(kept) if kept else None


def prepare(db: Any, order: Any, user: Any, reason: str) -> Optional[Notice]:
    """알림 줄과 받는 사람을 같은 트랜잭션 안에서 만든다. 커밋은 라우트가 한다. 기능이 꺼져 있으면 None.

    ``order`` 는 잠근 주문이고, ``reason`` 이 정해진 사유인지는 라우트가 먼저 본다.
    """
    if not notify_on():
        return None
    name = str(getattr(user, "name", None) or "").strip()
    notification = Notification(
        order_id=int(order.id), notification_type=NOTIFICATION_TYPE, target_manager_name=sales_names(db, order),
        title=title_text(_customer_name(order)),
        message=message_text(int(order.id), reason, reporter_label(user), name),
        created_by_user_id=getattr(user, "id", None), created_by_name=name or None,
    )
    db.add(notification)
    db.flush()
    # 관리자는 담당 이름이 맞아도 받지 않는다
    states = fan_out_new_notification(db, notification, actor_user_id=getattr(user, "id", None), skip_admins=True)
    return Notice(notification_id=int(notification.id), order_id=int(order.id), title=notification.title,
                  message=notification.message, user_ids=tuple(sorted({int(s.user_id) for s in states})))


def announce(db: Any, notice: Optional[Notice], forget_badges: Callable[[Iterable[int]], None]) -> None:
    """커밋 뒤에 배지를 비우고 폰 알림과 실시간 신호를 보낸다. None 이면 아무것도 하지 않는다.

    배지를 신호보다 먼저 비워야 신호를 받은 화면이 옛 숫자를 다시 읽지 않는다. ``forget_badges`` 는
    ``foms.api.notifications.invalidate_badge_cache_for_user_ids`` 다.
    """
    if notice is None:
        return
    forget_badges(notice.user_ids)
    push_sender.enqueue_push_for_notification(notice.notification_id, db=db)
    realtime_notifications.emit_erp_notification_to_users(notice.user_ids, {
        "notification_id": notice.notification_id, "order_id": notice.order_id, "notification_type": NOTIFICATION_TYPE,
        "title": notice.title, "message": notice.message,
    })
