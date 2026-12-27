"""나눠 시공하는 주문의 하루치 제작을 마치는 주소."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.production_base.service.date_complete import finish_date
from foms.areas.production_steps.routes.done_request import (
    answer_done_request,
    production_writer_required,
)

__all__ = ["NEW_VIEWS"]

_WRONG_DATE = "날짜 값이 올바르지 않아요."


@production_writer_required
def api_production_date_done(order_id: int):
    """``{date, done, idempotency_key?}`` 를 받아 그날 제품을 완료하거나 완료 취소한다. 마지막 날이면 시공 대기로 넘어간다."""
    return answer_done_request(order_id, _read, finish_date)


def _read(body: dict[str, Any]) -> dict[str, Any]:
    day = str(body.get("date") or "").strip()
    done = body.get("done")
    try:
        datetime.date.fromisoformat(day)
    except ValueError:
        raise ValueError(_WRONG_DATE) from None
    if len(day) != 10 or not isinstance(done, bool):
        raise ValueError(_WRONG_DATE)
    return {"day": day, "done": done}


#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {"erp_orders_date_done.api_production_date_done": api_production_date_done}
