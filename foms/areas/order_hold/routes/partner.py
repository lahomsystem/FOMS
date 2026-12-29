"""협력사가 쓰는 보류 주소. 자기 회사 주문만 열리고, 확인 담당이 자기 회사인 보류만 바꾼다."""

from __future__ import annotations

from foms.areas.order_hold.routes.answers import (
    Answer,
    change_command,
    hold_command,
    release_command,
    run,
    show_answer,
)
from foms.core.auth import current_user
from foms.services.auth.partner_scope import partner_required
from foms.services.order_hold.commands import Actor


def _partner() -> Actor:
    return Actor(current_user(), is_partner=True)


@partner_required
def partner_show(order_id: int) -> Answer:
    """보류 창에 보일 값. 직원 메모는 싣지 않는다."""
    return show_answer(order_id, _partner())


@partner_required
def partner_hold(order_id: int) -> Answer:
    """자기 회사 주문이나 고른 제품을 보류한다."""
    return run(order_id, _partner(), hold_command)


@partner_required
def partner_change(order_id: int) -> Answer:
    """확인 담당이 자기 회사인 보류를 더 기다린다."""
    return run(order_id, _partner(), change_command)


@partner_required
def partner_release(order_id: int) -> Answer:
    """확인 담당이 자기 회사인 보류를 푼다. 희망 시공일은 기록에만 남는다."""
    return run(order_id, _partner(), release_command)
