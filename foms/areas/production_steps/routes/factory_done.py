"""공장 하나의 제작을 마치는 주소."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.service.factory_constants import normalize_factory
from foms.areas.production_steps.routes.done_request import (
    answer_done_request,
    production_writer_required,
)
from foms.areas.production_steps.service.factory_complete import finish_factory

__all__ = ["NEW_VIEWS"]


@production_writer_required
def api_production_factory_done(order_id: int):
    """``{factory, done, idempotency_key?}`` 를 받아 그 공장을 완료하거나 완료 취소한다. 두 공장이 다 끝나면 시공 대기로 넘어간다."""
    return answer_done_request(order_id, _read, finish_factory)


def _read(body: dict[str, Any]) -> dict[str, Any]:
    factory = normalize_factory(body.get("factory"))
    done = body.get("done")
    if factory is None or not isinstance(done, bool):
        raise ValueError("공장 값이 올바르지 않아요.")
    return {"factory": factory, "done": done}


#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {"erp_orders_factory_done.api_production_factory_done": api_production_factory_done}
