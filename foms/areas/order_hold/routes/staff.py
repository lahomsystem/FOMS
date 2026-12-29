"""직원과 프리랜서, 공장의 반장이 쓰는 보류 주소. 프리랜서가 자기 주문만 여는지는 로그인 문지기가 본다."""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps

from foms.areas.order_hold.routes.answers import (
    Answer,
    change_command,
    hold_command,
    release_command,
    run,
    show_answer,
)
from foms.core.answers import refused
from foms.core.auth import current_user, login_required
from foms.services.order_hold.access import can_change_hold
from foms.services.order_hold.settle import Actor


def _staff() -> Actor:
    return Actor(current_user(), is_partner=False)


def _hold_right_required(view: Callable[[int], Answer]) -> Callable[[int], Answer]:
    """보류를 걸고 풀 수 없는 사람은 돌려보낸다."""

    @wraps(view)
    def guarded(order_id: int) -> Answer:
        return view(order_id) if can_change_hold(current_user()) else refused("보류를 바꿀 권한이 없습니다.", 403)

    return guarded


@login_required
def show(order_id: int) -> Answer:
    """보류 창에 보일 까닭 · 담당 · 제품 · 시공일과 지금 보류."""
    return show_answer(order_id, _staff())


@login_required
@_hold_right_required
def hold(order_id: int) -> Answer:
    """주문이나 고른 제품을 보류한다."""
    return run(order_id, _staff(), hold_command)


@login_required
@_hold_right_required
def change(order_id: int) -> Answer:
    """더 기다린다. 멈출 제품도 바꿀 수 있다."""
    return run(order_id, _staff(), change_command)


@login_required
@_hold_right_required
def release(order_id: int) -> Answer:
    """보류를 모두 풀거나 고른 제품만 푼다."""
    return run(order_id, _staff(), release_command)
