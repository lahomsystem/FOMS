"""보류 알림에 쓰는 글. 직원과 협력사가 적은 메모는 어느 알림에도 싣지 않는다."""

from __future__ import annotations

import datetime
from typing import Any, NamedTuple

from foms.core.order_doc import read_doc
from foms.services.order_hold.reasons import STAGE_NAMES
from foms.services.order_hold.schemas import HELD_EVENT

HOLD_ON, HOLD_OFF, HOLD_CHECK = "ORDER_HOLD_ON", "ORDER_HOLD_OFF", "ORDER_HOLD_CHECK"


class Words(NamedTuple):
    """알림 한 건의 종류와 글."""

    kind: str
    title: str
    message: str


def _day(iso: str) -> str:
    day = datetime.date.fromisoformat(iso)
    return f"{day.month}월 {day.day}일"


def customer_of(order: Any) -> str:
    """고객 이름. 주문 문서에 없으면 주문 칸의 이름을 쓴다."""
    customer = read_doc(read_doc(read_doc(order.structured_data).get("parties")).get("customer"))
    return str(customer.get("name") or order.customer_name or "").strip()


def _title(head: str, order: Any) -> str:
    name = customer_of(order)
    return f"{head} — {name}" if name else head


def _order(order: Any) -> str:
    name = customer_of(order)
    return f"{name} 고객 주문(#{order.id})" if name else f"주문(#{order.id})"


def _why(reason: Any) -> str:
    text = str(reason or "").strip().rstrip(".")
    return f" 까닭: {text}." if text else ""


def changed_words(order: Any, event: Any, who: str) -> Words:
    """보류했거나 풀었다는 글. ``who`` 는 "가상가구에서"나 "홍길동 님이"처럼 누가 했는지다."""
    facts, items = event.payload, ", ".join(event.payload.get("items") or [])
    if event.event_type == HELD_EVENT:
        what = f"{_order(order)}에서 {items}만 보류했습니다." if items else f"{_order(order)}을 보류했습니다."
        owner = read_doc(facts.get("owner")).get("name") or ""
        check = f" {_day(facts['check_date'])}에 다시 확인합니다(담당: {owner})." if facts.get("check_date") else ""
        return Words(HOLD_ON, _title("주문 보류", order), f"{who} {what}{_why(facts.get('reason'))}{check}")
    left = ", ".join(facts.get("items_left") or [])
    if left:
        return Words(HOLD_OFF, _title("보류 풀림", order),
                     f"{who} {_order(order)}에서 {items}만 보류를 풀었습니다. 아직 보류 중인 제품: {left}.")
    return Words(HOLD_OFF, _title("보류 풀림", order), f"{who} {_order(order)}의 보류를 {_how_ended(facts.get('next_stage'))}")


def _how_ended(next_stage: Any) -> str:
    """보류만 풀었는지, 풀면서 다음 단계로 넘겼는지."""
    if next_stage == "COMPLETED":
        return "풀고 주문을 완료했습니다."
    return f"풀고 {STAGE_NAMES[next_stage]} 단계로 넘겼습니다." if next_stage in STAGE_NAMES else "풀었습니다."


def wish_words(order: Any, wish: str, now: str, who: str) -> Words:
    """협력사가 보류를 풀면서 적은 희망 시공일을 출고팀에 알리는 글. ``now`` 는 이미 정한 시공일이고 없으면 빈 글이다."""
    ask = (f"지금 시공일은 {_day(now)} 그대로입니다. 협력사와 이야기한 뒤 바꿔 주세요." if now
           else "협력사와 이야기한 뒤 시공일을 정해 주세요.")
    return Words("PARTNER_CONSTRUCTION_REQUESTED", _title("협력사 희망 시공일", order),
                 f"{who} {_order(order)}의 보류를 풀면서 희망 시공일을 {_day(wish)}로 적었습니다. {ask}")


def check_words(order: Any, reason: Any, items: list[str]) -> Words:
    """다시 확인할 날 아침에 확인 담당에게 가는 글."""
    what = f"{_order(order)}에서 보류한 제품({', '.join(items)})을" if items else f"보류한 {_order(order)}을"
    return Words(HOLD_CHECK, _title("보류 확인하는 날", order), f"{what} 오늘 다시 확인해 주세요.{_why(reason)}")
