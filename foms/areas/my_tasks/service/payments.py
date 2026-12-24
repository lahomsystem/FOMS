"""받지 못한 잔금. 곧 시공인 주문과 시공이 끝난 주문을 나눠 모은다."""

from __future__ import annotations

from collections.abc import Mapping

from foms.areas.my_tasks.schemas import Payment
from foms.areas.my_tasks.service.days import last_day, next_day
from foms.areas.my_tasks.service.gather import Gathered
from foms.areas.my_tasks.service.row_text import items_text
from foms.areas.my_tasks.service.stages import is_built
from foms.services.orders.balance_due import balance_due
from foms.services.orders.glance_rules import man_label

__all__ = ["payments", "unpaid", "unpaid_after"]


def unpaid(got: Gathered) -> dict[int, int]:
    """시공일이 있는 주문에 남은 잔금(원). [잔금 확인]을 누른 주문은 받을 잔금이 0 이라 빠진다."""
    left = {
        order_id: balance_due(order.structured_data)
        for order_id, order in got.orders.items()
        if got.days[order_id].construction or got.days[order_id].installed
    }
    return {order_id: won for order_id, won in left.items() if won > 0}


def payments(got: Gathered, left: Mapping[int, int]) -> list[Payment]:
    """곧 시공인데 잔금이 남은 주문. 시공일이 가까운 것부터 선다.

    Args:
        left: 주문마다 남은 잔금. `unpaid` 가 돌려준 것이다.
    """
    found = []
    for one in got.mine:
        due = next((day for day in got.days[one.id].construction if day in got.pay_days), "")
        if due and one.id in left:
            found.append(_row(got, one.id, due, left[one.id]))
    return sorted(found, key=lambda row: (row["due"], row["id"]))


def unpaid_after(got: Gathered, left: Mapping[int, int]) -> list[Payment]:
    """시공은 끝났는데 잔금이 남은 주문. 최근에 시공한 것부터 선다. 시공하러 갈 날이 또 있으면 일정에 나오므로 뺀다."""
    found, today = [], got.today.isoformat()
    for one in got.mine:
        days = got.days[one.id]
        done = last_day(days.installed, today)
        if one.id not in left or not is_built(one) or next_day(days.construction, today):
            continue
        if done >= got.month_ago:
            found.append(_row(got, one.id, done, left[one.id]))
    return sorted(found, key=lambda row: (row["due"], row["id"]), reverse=True)


def _row(got: Gathered, order_id: int, due: str, won: int) -> Payment:
    words = got.words[order_id]
    return Payment(
        id=order_id,
        name=words.name,
        phone=words.phone,
        amount=man_label(won),
        due=due,
        item=items_text(got, order_id),
    )
