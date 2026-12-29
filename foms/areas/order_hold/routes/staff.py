"""직원과 프리랜서가 쓰는 보류 주소. 프리랜서가 자기 주문만 여는지는 로그인 문지기가 본다."""

from __future__ import annotations

from foms.areas.order_hold.routes.answers import (
    Answer,
    change_command,
    hold_command,
    release_command,
    run,
    show_answer,
)
from foms.core.auth import current_user, login_required
from foms.services.erp_permissions import erp_edit_required
from foms.services.order_hold.commands import Actor


def _staff() -> Actor:
    return Actor(current_user(), is_partner=False)


@login_required
def show(order_id: int) -> Answer:
    """보류 창에 보일 까닭 · 담당 · 제품 · 시공일과 지금 보류."""
    return show_answer(order_id, _staff())


@login_required
@erp_edit_required
def hold(order_id: int) -> Answer:
    """주문이나 고른 제품을 보류한다."""
    return run(order_id, _staff(), hold_command)


@login_required
@erp_edit_required
def change(order_id: int) -> Answer:
    """더 기다린다. 멈출 제품도 바꿀 수 있다."""
    return run(order_id, _staff(), change_command)


@login_required
@erp_edit_required
def release(order_id: int) -> Answer:
    """보류를 모두 풀거나 고른 제품만 푼다."""
    return run(order_id, _staff(), release_command)
