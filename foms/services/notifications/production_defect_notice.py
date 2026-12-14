"""생산 불량 알림 — 그 주문 영업 담당에게 종 + 폰(설계서 ``docs/specs/2026-12-01-production-defect-board_SPEC.md`` §5,
사장님 답 133 "영업 담당과 관리자까지" → 2026-12-14 사장님 지시로 관리자는 뺐다 "관리자는 생산 관련 알람 안 받게").

알리기 길(``foms/api/production/orders.py`` ``api_production_defect``)이 두 번 부른다. 선례 = 공장 [도면 수정 요청]
(``foms/api/production/drawing_request.py`` ``_record`` 커밋 전 · ``_announce`` 커밋 뒤).

* :func:`prepare` — 커밋 **전**. 알림 줄 하나(``target_manager_name`` = 맞는 담당 이름들 — 관리자 몫 ``target_role`` 은 2026-12-14 에 뺐다)와 받는 사람 상태를
  알리기 tx 안에서 만든다(``recipients.fan_out_new_notification``). 스위치(``defect_board.notify_on``)가 꺼져 있으면 아무것도 안 하고
  None(쿼리 0). 같은 ``Idempotency-Key`` 로 다시 온 요청은 라우트가 이 앞에서 돌려보내므로 알림이 또 생기지 않는다.
* :func:`announce` — 커밋 **뒤**. 받는 사람 종 배지 비우기 · 폰 알림 enqueue · 종 숫자 실시간(확인 창은 띄우지 않는다). None 이면 아무것도
  안 한다. 종 배지 캐시는 API 층(``foms.api.notifications``)에 있어 서비스가 부를 수 없으므로(레이어 래칫) 라우트가 그 함수를 넘긴다.

받는 사람(§5-2): 담당 명단(``order_manager_names``) 가운데 켜진 계정 이름 · 켜진 프리랜서 맞출 이름과 맞는 사람 모두(이름
맞추기 한 번 — ``recipients.matching_manager_names``) + 발주사 칸으로 걸린 켜진 프리랜서(사장님 답 185 — 도면 알림과 같은 함수
``recipients.linked_freelancers``). 관리자는 받지 않는다(2026-12-14). 켜진 프리랜서는 그 주문에 연결 줄이 있을 때만
받는다(받는 사람 펼치기의 지금 규칙). 협력사 주문 · 라홈 · 하우드 주문 · 영업 몫 이름이 하나도 없는 주문은 도면 알림처럼 영업팀 전체로
되돌리지 않는다 — 관리자 몫을 뺀 2026-12-14 부터는 받는 사람이 없다(불량 탭에서 본다). 알린 사람을 빼지 않는다(§0).
반장 띠(현장 알람)는 이 파일과 상관없다.

글(§5-5 '가'): 종 제목 "[생산] 불량 — 정하늘", 종 본문 "주문 #1 — 파손 · 엣지 박엣지가 알렸어요". 메모는 싣지 않는다(§2-2 의 8 — 탭에서
본다). 폰 배너 글은 ``push_sender`` 가 알림 글을 읽지 않고 따로 만든다(사유도 안 실림 — §5-3).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Iterable, Optional

from foms.services.auth.partner_scope import is_partner_order
from foms.services.notifications import push_sender, realtime_notifications
from foms.services.notifications.recipients import fan_out_new_notification, linked_freelancers, matching_manager_names
from foms.services.orders.manager_names import MANAGER_NAMES_SEPARATOR, order_manager_names
from foms.services.production.defect_board import notify_on, reporter_label
from foms.services.production.part_mark_rules import subject_particle
from foms.services.sales_commission.links import REL_CREATOR, REL_ORDERER
from models import Notification

#: 알림 종류 — 폰 알림 P1 · high 목록과 누르면 여는 곳(``push_sender`` · 종 목록 링크)이 이 이름을 본다. ``push_sender`` 는 이 파일을
#: import 하지 않고 같은 글을 적는다(이 파일이 ``push_sender`` 를 부르므로 — 생산 변경 알림과 같은 꼴, 시험이 두 글을 맞춰 본다).
NOTIFICATION_TYPE = "PRODUCTION_DEFECT_ALERT"
#: 이 글자가 든 담당 칸은 영업 몫이 없다(§5-2 의 2 — 도면 알림이 CS 로 돌리는 주문과 같은 글자).
_NO_SALES_WORDS = ("라홈", "하우드")
#: 담당 칸에 이름이 없어도 불량 알림을 받는 연결 관계 — 발주사(개인영업, 사장님 답 185) · 직접 등록(답 188). 도면 알림과 같다.
LINKED_RELATIONS = (REL_ORDERER, REL_CREATOR)


@dataclass(frozen=True)
class Notice:
    """커밋 뒤에 보낼 것 — 알림 번호 · 실시간에 실을 글 · 받는 사람 번호(커밋 전에 읽어 둔 값이라 커밋 뒤 쿼리 0)."""

    notification_id: int
    order_id: int
    title: str
    message: str
    user_ids: tuple[int, ...]


def title_text(customer_name: str) -> str:
    """종 제목 — "[생산] 불량 — 정하늘"(손님 이름이 없으면 "[생산] 불량"). 생산 변경 알림 제목과 같은 꼴(§5-5)."""
    name = (customer_name or "").strip()
    return f"[생산] 불량 — {name}" if name else "[생산] 불량"


def message_text(order_id: int, reason: str, label: str, name: str) -> str:
    """종 본문 — "주문 #1 — 파손 · 엣지 박엣지가 알렸어요"(알린 사람을 모르면 "주문 #1 — 파손"). 메모는 싣지 않는다."""
    who = " ".join(part for part in ((label or "").strip(), (name or "").strip()) if part)
    head = f"주문 #{int(order_id)} — {reason}"
    return f"{head} · {subject_particle(who)} 알렸어요" if who else head


def _customer_name(order: Any) -> str:
    """손님 이름 — ``parties.customer.name`` 이 정본, 비면 주문 칸(공장 [도면 수정 요청] 알림과 같은 차례)."""
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    name = ((sd.get("parties") or {}).get("customer") or {}).get("name") or ""
    return str(name or getattr(order, "customer_name", None) or "").strip()


def sales_names(db: Any, order: Any) -> Optional[str]:
    """영업 몫 받는 이름(``target_manager_name`` 값) — 담당 명단 가운데 맞는 이름 + 발주사 칸으로 걸린 켜진 프리랜서(없으면 None).

    이름 맞추기는 ``recipients.matching_manager_names``(쿼리 한 번)다 — 도면 알림은 받을 사람이 없는 이름을 빼고 영업팀 전체로 되돌리지만
    (사장님 답 203 ``recipients.receiving_manager_names``) 불량 알림은 관리자가 늘 받으므로 이 이름 맞추기 그대로다. 켜진 프리랜서는
    계정 이름이 아니라 설정의 맞출 이름으로 주문에 걸리므로(FCOMM-01 J8) 맞출 이름도 남긴다 — 실제로 받는지는 펼치기가 연결 줄로 다시 본다.
    발주사 칸으로만 걸린 켜진 프리랜서(개인영업)도 받는다(2026-12-02 사장님 답 185) — 도면 알림과 같은 함수
    (``recipients.linked_freelancers``)로 그 주문의 :data:`LINKED_RELATIONS` 줄을 본다(켜진 프리랜서가 있으면 쿼리 하나 더). 직접 등록한
    켜진 프리랜서도 받는다(사장님 답 188). 협력사 주문 · 라홈 · 하우드 주문은 None(§5-2 의 2).

    Args:
        db: 알리기 tx 세션.
        order: 잠근 주문(쿼리 0 으로 담당 명단 · 협력사 표지를 읽는다).

    Returns:
        ``"서하나, 서두리"`` 꼴 또는 None.
    """
    names = order_manager_names(order.structured_data, getattr(order, "manager_name", None))
    if is_partner_order(order) or any(word in name for name in names for word in _NO_SALES_WORDS):
        return None
    kept = matching_manager_names(db, names)
    kept += [person.name for person in linked_freelancers(db, order.id, LINKED_RELATIONS, already=kept)]
    return MANAGER_NAMES_SEPARATOR.join(kept) if kept else None


def prepare(db: Any, order: Any, user: Any, reason: str) -> Optional[Notice]:
    """알림 줄 하나 + 받는 사람 상태를 알리기 tx 안에서 만든다(커밋은 라우트). 스위치가 꺼져 있으면 None(쿼리 0).

    Args:
        db: 알리기 tx 세션(주문 줄을 잠근 세션).
        order: 잠근 주문.
        user: 알린 사람(역할 글 · 이름 · 번호).
        reason: 사유(사유 넷 가운데 하나 — 라우트가 먼저 거른다).

    Returns:
        :func:`announce` 에 넘길 :class:`Notice` 또는 None.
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
    states = fan_out_new_notification(db, notification, actor_user_id=getattr(user, "id", None), skip_admins=True)  # 관리자는 담당 이름이 맞아도 안 받는다(2026-12-14)
    return Notice(notification_id=int(notification.id), order_id=int(order.id), title=notification.title,
                  message=notification.message, user_ids=tuple(sorted({int(s.user_id) for s in states})))


def announce(db: Any, notice: Optional[Notice], forget_badges: Callable[[Iterable[int]], None]) -> None:
    """커밋 뒤 — 받는 사람 종 배지 비우기 · 폰 알림 enqueue · 종 숫자 실시간. None 이면 아무것도 안 한다(쿼리 0).

    배지를 실시간보다 먼저 비운다(숫자를 받은 화면이 배지를 다시 읽을 때 옛 숫자를 받지 않게). 폰 알림은 구독한 사람에게만 워커가 보낸다
    (배너 글은 ``push_sender`` 가 만든다). 실시간은 확인 창 표지(``interrupt``) 없이 종 숫자만.

    Args:
        db: 커밋을 마친 세션.
        notice: :func:`prepare` 의 결과.
        forget_badges: 받는 사람 종 배지 캐시를 비우는 함수(``foms.api.notifications.invalidate_badge_cache_for_user_ids``).
    """
    if notice is None:
        return
    forget_badges(notice.user_ids)
    push_sender.enqueue_push_for_notification(notice.notification_id, db=db)
    realtime_notifications.emit_erp_notification_to_users(notice.user_ids, {
        "notification_id": notice.notification_id, "order_id": notice.order_id, "notification_type": NOTIFICATION_TYPE,
        "title": notice.title, "message": notice.message,
    })


__all__ = ["LINKED_RELATIONS", "NOTIFICATION_TYPE", "Notice", "announce", "message_text", "prepare", "sales_names",
           "title_text"]
