"""저장한 견적을 찾는다."""
from __future__ import annotations

import re
from typing import Any, Collection

from sqlalchemy import String, or_

from foms.core.db import get_estimate_db
from wdcalculator_models import Estimate

_MOST = 50
# 금액은 네 자리부터 찾는다. '280' 이 1,417,280원에 걸리면 엉뚱한 견적이 쏟아진다.
_SHORTEST_AMOUNT = 4


def find_estimate(estimate_id: Any) -> Estimate | None:
    """견적 하나. 없으면 None 이다."""
    return get_estimate_db().query(Estimate).filter(Estimate.id == estimate_id).first()


def search_estimates(text: str, only: Collection[int] | None = None) -> list[Estimate]:
    """새로 만든 것부터 50건까지 찾는다. `only` 를 주면 그 번호 안에서만 찾는다."""
    query = get_estimate_db().query(Estimate)
    if only is not None:
        query = query.filter(Estimate.id.in_(sorted(only)))
    if text:
        query = query.filter(or_(*_conditions(text)))
    return query.order_by(Estimate.created_at.desc()).limit(_MOST).all()


def _conditions(text: str) -> list[Any]:
    """목록에 보이는 고객명 · 번호 · 제품 · 금액 가운데 하나라도 맞으면 찾는다."""
    data, pattern = Estimate.estimate_data, f"%{text}%"
    lines = [data["estimates"].as_string(), data["items"].as_string()]
    conditions = [Estimate.customer_name.ilike(pattern), Estimate.id.cast(String).ilike(pattern),
                  *(line.ilike(pattern) for line in lines)]
    digits = re.sub(r"[^\d]", "", text)
    if len(digits) >= _SHORTEST_AMOUNT:
        amounts = [data["totalPrice"].as_string(), data["finalPrice"].as_string(), *lines]
        conditions += [amount.ilike(f"%{digits}%") for amount in amounts]
    if text.isdecimal():
        conditions.append(Estimate.id == int(text))  # '007' 로 적어도 7번을 찾는다.
    return conditions
