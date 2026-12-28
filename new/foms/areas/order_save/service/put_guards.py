"""저장을 막아야 하는 경우를 가린다."""

from __future__ import annotations

import copy
import logging
from typing import Any, Optional

from foms.areas.order_save.queries.put_guards import can_read_ref_order
from foms.areas.order_save.service.form_projection import lock_payment_confirmation
from foms.services.orders.as_schedule_link import LINK_PATH, read_link

logger = logging.getLogger("foms.services.orders.structured_put_guards")  # 운영 기록에 남는 이름을 옛것과 같게 둔다


def can_confirm_payment(user: Any) -> bool:
    """결제 확인 API 를 부를 수 있는 사람인가 — 로그인한 직원이면 된다(프리랜서도 자기 주문은 회사 직원과 같다)."""
    return user is not None


def guard_payment_confirmation(old_sd: dict, structured_data: dict, *, draft: bool, user: Any,
                               actor_name: str, now_iso: str) -> list[str]:
    """결제 확인 칸을 서버 소유로 다룬다(in-place) — 규칙은 ``lock_payment_confirmation``.

    Args:
        old_sd: 저장 전 서버 structured_data.
        structured_data: 저장할 projection 대상 dict.
        draft: 이 저장이 초안의 첫 등록인가.
        user: 지금 사용자.
        actor_name: 첫 등록 때 ``*_confirmed_by`` 에 찍을 이름.
        now_iso: 첫 등록 때 ``*_confirmed_at`` 에 찍을 시각(naive UTC ISO).

    Returns:
        폼 값이 무시된 ``payment.*`` 경로 목록.
    """
    actor: Optional[tuple] = None
    if draft and can_confirm_payment(user):
        actor = (getattr(user, "id", None), actor_name, now_iso)
    return lock_payment_confirmation(old_sd, structured_data, draft=draft, actor=actor)


def _ref_order_id(link: Any) -> Optional[int]:
    ref = link.get("ref_order_id") if isinstance(link, dict) else None
    return ref if isinstance(ref, int) and not isinstance(ref, bool) else None


def guard_schedule_link_ref(db: Any, old_sd: dict, structured_data: dict, user: Any) -> bool:
    """폼이 바꾼 AS 기준 일정 링크가 읽을 수 없는 주문을 가리키면 옛 링크로 되돌린다.

    링크를 그대로 두거나 지우는 저장은 건드리지 않는다. 링크는 원래 전용 주소(``api_as_schedule_link``)로 바꾼다.

    Returns:
        되돌렸으면 True.
    """
    new_link = read_link(structured_data) if isinstance(structured_data, dict) else None
    old_link = read_link(old_sd) if isinstance(old_sd, dict) else None
    if new_link is None or new_link == old_link:
        return False
    ref_id = _ref_order_id(new_link)
    if can_read_ref_order(db, user, ref_id):
        return False
    as_visit = structured_data["schedule"]["as_visit"]
    if old_link is not None:
        as_visit[LINK_PATH[-1]] = copy.deepcopy(old_link)
    else:
        as_visit.pop(LINK_PATH[-1], None)
    logger.warning("[T18-R1] ignored schedule_link to unreadable order ref=%s user=%s",
                   new_link.get("ref_order_id"), getattr(user, "id", None))
    return True
