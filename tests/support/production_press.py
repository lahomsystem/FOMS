"""생산 화면에서 하는 누르기(맡기 · 시작 취소 · 완료 · 주기(담당 바꾸기) · 제작 시작)를 실제 요청으로 보낸다.

``who`` 를 주면 그 사람으로 로그인하고 누르고, ``None`` 이면 지금 로그인한 채로 누른다. 응답은 손대지 않고 돌려준다.
"""
from __future__ import annotations

from typing import Any

from tests.support.production_part_claim_seed import Person, Seed, login, mark
from tests.support.production_roles import ANY_WORK


def _as(client, who: Person | None) -> None:
    """``who`` 가 있으면 그 사람으로 로그인한다."""
    if who is not None:
        login(client, who)


def claim(client, who: Person | None, order: Seed, sheet: int = 0, part: str = ANY_WORK, *, seen: str = "none",
          **extra: Any):
    """아무도 안 맡은 장을 맡는다(``extra`` 는 요청 몸에 덧붙일 값)."""
    _as(client, who)
    return mark(client, order, sheet, part, "take", seen, **extra)


def done(client, who: Person | None, order: Seed, sheet: int = 0, part: str = ANY_WORK, *, seen: str = "need",
         **extra: Any):
    """맡아 둔 장을 완료한다."""
    _as(client, who)
    return mark(client, order, sheet, part, "done", seen, **extra)


def unclaim(client, who: Person | None, order: Seed, sheet: int = 0, part: str = ANY_WORK, *,
            holder: Person | None = None, seen: str = "need", **extra: Any):
    """맡아 둔 장의 시작을 취소한다(시작 취소). 남이 맡은 장은 ``holder`` 에 맡은 사람을 주고 반장 · 관리자가 누른다.

    Args:
        holder: 지금 그 장을 맡고 있는 사람. 안 주면 누르는 사람 자신의 몫을 취소한다.
        seen: 누를 때 화면에 보이던 상태.
        extra: 요청 몸에 덧붙이거나 바꿀 값.
    """
    _as(client, who)
    body: dict[str, Any] = {"seen_me": "held"}
    if holder is not None and (who is None or who.id != holder.id):
        body = {"seen_me": "none", "target_user_id": holder.id}
    return mark(client, order, sheet, part, "release", seen, **{**body, **extra})


def give(client, who: Person | None, order: Seed, sheet: int = 0, part: str = ANY_WORK, *, to: Person,
         holder: Person | None = None, seen: str | None = None, **extra: Any):
    """일을 ``to`` 에게 준다. 이미 누가 맡은 장의 담당을 바꿀 때도 이것이다(다른 사람에게 주기는 반장 · 관리자만 된다).

    Args:
        to: 받는 사람.
        holder: 지금 그 장을 맡고 있는 사람. 안 주면 아무도 안 맡은 장을 ``to`` 몫으로 시작해 준다.
        seen: 누를 때 화면에 보이던 상태. 안 주면 ``holder`` 가 있으면 ``need``, 없으면 ``none``.
        extra: 요청 몸에 덧붙이거나 바꿀 값.
    """
    _as(client, who)
    mine = who is not None and holder is not None and who.id == holder.id
    body: dict[str, Any] = {"seen_by": holder.id if holder else None, "seen_me": "held" if mine else "none",
                            "to_user_id": to.id}
    if holder is not None:
        body["target_user_id"] = holder.id
    return mark(client, order, sheet, part, "takeover", seen or ("need" if holder else "none"), **{**body, **extra})


def start(client, who: Person | None, order: Seed, **body: Any):
    """제작 대기 주문의 제작을 시작한다(반장 · 관리자만 된다. 보류 중이면 ``release_hold=True``)."""
    _as(client, who)
    return client.post(f"/api/orders/{order.id}/production/start", json=body)
