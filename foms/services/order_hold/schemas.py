"""보류 창이 보내는 값을 검사한다."""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any, Optional

from foms.core.clock import get_today_kst

HELD_EVENT = "ORDER_HELD"
RELEASED_EVENT = "ORDER_HOLD_RELEASED"
CHANGED_EVENT = "ORDER_HOLD_CHANGED"
ITEMS_RELEASED_EVENT = "ORDER_HOLD_ITEMS_RELEASED"
KEPT_EVENT = "ORDER_HOLD_KEPT"
REASON_LIMIT, MEMO_LIMIT = 60, 100


class HoldInputError(ValueError):
    """보낸 값이 틀렸다. 글은 화면에 그대로 보인다."""


class HoldRefused(Exception):
    """이 사람이나 이 주문은 할 수 없다. 글은 화면에 그대로 보인다."""


class HoldChanged(Exception):
    """창을 연 뒤에 주문이 바뀌었다. 최신 내용을 다시 보여 준다."""


@dataclass(frozen=True)
class HoldAsk:
    """보류하기. ``items`` 가 None 이면 주문 전체다."""

    version: int
    reason: str
    owner: dict[str, Any]
    check_date: str
    items: Optional[list[str]]
    memo: str
    clears_date: bool


@dataclass(frozen=True)
class WaitAsk:
    """더 기다리기. ``items`` 와 ``memo`` 가 None 이면 지금 값을 그대로 둔다."""

    version: int
    check_date: str
    items: Optional[list[str]]
    memo: Optional[str]


@dataclass(frozen=True)
class ReleaseAsk:
    """보류 풀기. ``items`` 가 None 이면 멈춘 것을 모두 풀고, ``date`` 가 None 이면 시공일을 그대로 두고 빈 글이면 미정으로 바꾼다."""

    version: int
    items: Optional[list[str]]
    date: Optional[str]


def _version(body: dict[str, Any]) -> int:
    version = body.get("version")
    if not isinstance(version, int) or isinstance(version, bool):
        raise HoldInputError("화면을 새로 고친 뒤 다시 해 주세요.")
    return version


def _text(body: dict[str, Any], key: str, limit: int, name: str) -> str:
    value = body.get(key)
    if value is not None and not isinstance(value, str):
        raise HoldInputError(f"{name} 다시 적어 주세요.")
    text = " ".join((value or "").split())
    if len(text) > limit:
        raise HoldInputError(f"{name} {limit}자까지 적을 수 있습니다.")
    return text


def _items(body: dict[str, Any]) -> Optional[list[str]]:
    items = body.get("items")
    if items is None:
        return None
    if not isinstance(items, list) or not items or not all(isinstance(item, str) for item in items):
        raise HoldInputError("제품을 하나 이상 골라 주세요.")
    return items


def _day(value: Any, message: str) -> str:
    try:
        return datetime.datetime.strptime(value, "%Y-%m-%d").date().isoformat()
    except (TypeError, ValueError):
        raise HoldInputError(message) from None


def _check_date(body: dict[str, Any]) -> str:
    day = _day(body.get("check_date"), "다시 확인할 날을 골라 주세요.")
    if day <= get_today_kst().isoformat():
        raise HoldInputError("다시 확인할 날은 내일부터 고를 수 있습니다.")
    return day


def read_hold_ask(body: dict[str, Any], is_partner: bool) -> HoldAsk:
    """보류하기 창이 보낸 값.

    Raises:
        HoldInputError: 까닭 · 담당 · 날짜 가운데 틀린 것이 있거나, 협력사가 시공일을 바꾸려 했다.
    """
    version, reason, owner = _version(body), _text(body, "reason", REASON_LIMIT, "까닭은"), body.get("owner")
    if not reason:
        raise HoldInputError("보류하는 까닭을 골라 주세요.")
    if not isinstance(owner, dict):
        raise HoldInputError("확인 담당을 골라 주세요.")
    construction = body.get("construction", "keep")
    if construction not in ("keep", "clear"):
        raise HoldInputError("시공일을 어떻게 할지 골라 주세요.")
    if is_partner and construction == "clear":
        raise HoldInputError("시공일은 본사에서 바꿉니다.")
    return HoldAsk(version, reason, owner, _check_date(body), _items(body), _text(body, "memo", MEMO_LIMIT, "메모는"),
                   construction == "clear")


def read_wait_ask(body: dict[str, Any]) -> WaitAsk:
    """더 기다리기 창이 보낸 값.

    Raises:
        HoldInputError: 틀린 값이 있다.
    """
    memo = _text(body, "memo", MEMO_LIMIT, "메모는") if "memo" in body else None
    return WaitAsk(_version(body), _check_date(body), _items(body), memo)


def read_release_ask(body: dict[str, Any], is_partner: bool) -> ReleaseAsk:
    """보류 풀기 창이 보낸 값. 직원은 시공일(``construction_date``), 협력사는 희망 시공일(``wish_date``)을 보낸다.

    Raises:
        HoldInputError: 틀린 값이 있거나, 협력사가 시공일을 바꾸려 했다.
    """
    if is_partner and "construction_date" in body:
        raise HoldInputError("시공일은 본사에서 바꿉니다. 희망 시공일을 적어 주세요.")
    date = body.get("wish_date" if is_partner else "construction_date")
    if date:
        date = _day(date, "시공일을 다시 골라 주세요.")
        if is_partner and date < get_today_kst().isoformat():
            raise HoldInputError("희망 시공일은 오늘부터 고를 수 있습니다.")
    return ReleaseAsk(_version(body), _items(body), None if date is None else date or "")
