"""생산 길이 보류를 풀며 진행할 때 정본 보류 축과 옛 상태 칸도 같이 푸는 한 곳(2026-11-29 사장님 답 76 "지금 고치기").

보류는 세 군데에 적힌다 — ``production.hold``(생산 배지) · ``workflow.hold``(정본 보류 축, 전이 엔진만 씀) · ``order.status``
(엔진이 전이마다 축에서 다시 계산하는 옛 칸, ``ON_HOLD``). 정식 [보류] / [보류 해제] API 는 엔진 전이로 셋을 맞춘다. 그런데
보류를 풀며 진행하는 생산 길 넷(제작 시작 · 제작 완료 · 수정 제작 · 제작 시작 취소)은 ``production.hold`` 만 지워서
``workflow.hold`` 가 켜진 채 남았다 → 다음 전이에서 ``ON_HOLD`` 가 되살아나고 CS 완료가 "보류 중인 주문은 완료할 수
없습니다"로 막혔다. 네 길은 생산 쪽 도우미 ``order_write_helpers._release_hold_in_sd`` 한 곳을 거쳐 여기를 부른다.

값을 손으로 다시 짓지 않는다:

* ``workflow.hold`` 끄기 = 전이 엔진의 보류 축 쓰개 ``_apply_hold(..., "NONE")`` 그대로 — 정식 [보류 해제](``RELEASE_HOLD``)가
  남기는 모양 ``{"active": False, "released_at": …}`` 과 같다. 엔진 파일은 500줄 래칫에 한 줄 남아 공개 이름을 더하지 않고
  여기서 부른다(그래서 ``workflow["hold"]`` 쓰기는 엔진 파일 안에 그대로 있다).
* ``order.status`` = 엔진 ``transition_order`` 와 같은 식 ``legacy_status_projection(read_state_axes(order))``.

전이 · 버전 · 영수증 · 사건을 따로 만들지 않는다(전이를 한 번 더 부르면 버전 +2 · 영수증 둘이라 다시 보내기가 꼬인다) —
부르는 길의 쓰기(엔진 전이 뒤 같은 tx, 또는 ``execute_order_mutation`` 안) 에 같이 실린다. 하네스 ``state_writer_scan`` 의
CANONICAL 등재는 이 파일 하나(``order.status`` 다시 계산 한 줄)뿐이다.
"""
from __future__ import annotations

import datetime
from types import SimpleNamespace
from typing import Any, Dict, Optional

from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.order_transition_service import _apply_hold
from foms.services.orders.state_axes import legacy_status_projection, read_hold, read_state_axes


def release_hold_axis_in_sd(sd: Dict[str, Any], order: Any, *, actor_user_id: Any,
                            now: Optional[datetime.datetime] = None) -> bool:
    """``sd``(부르는 쪽 작업 사본)의 정본 보류 축이 걸려 있으면 엔진 쓰개로 푼다.

    걸림 판정은 엔진과 같은 :func:`read_hold` — ``workflow.hold`` 가 있으면 그 ``active``, 없으면 옛 ``order.status == ON_HOLD``.
    보류 축이 이미 풀려 있으면(생산 배지만 있던 옛 보류 포함) 아무것도 쓰지 않는다.

    Returns:
        이번에 풀었으면 True — 부르는 쪽은 ``sd`` 를 주문에 다시 넣은 뒤 :func:`reproject_legacy_status` 를 부른다.
    """
    if read_hold(SimpleNamespace(structured_data=sd, status=getattr(order, "status", None))) != "HELD":
        return False
    _apply_hold(sd, order, "NONE", actor_user_id=actor_user_id, now=now or now_utc_naive(), reason=None)
    return True


def reproject_legacy_status(order: Any) -> None:
    """주문에 다시 넣은 ``structured_data`` 의 축에서 옛 ``order.status`` 를 다시 계산한다(엔진 ``transition_order`` 와 같은 식)."""
    projection = legacy_status_projection(read_state_axes(order))
    if projection:
        order.status = projection


__all__ = ["release_hold_axis_in_sd", "reproject_legacy_status"]
