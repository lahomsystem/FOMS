"""주문에 저장한 공장 완료 · 날짜 완료 표시를 읽고 지운다."""

from __future__ import annotations

from typing import Any, Iterable, Optional

from foms.areas.production_base.service.factory_constants import FACTORIES

#: ``production`` 안의 공장 완료 표 이름. ``drawing_factory.FACTORY_DONE_KEY`` 와 같아야 한다.
FACTORY_DONE_KEY = "factory_done"

#: ``production`` 안의 날짜 완료 표 이름.
DATE_DONE_KEY = "date_done"


def done_table(sd: Any) -> dict[str, Any]:
    """공장 완료 표의 사본. 없거나 모양이 다르면 빈 dict."""
    production = sd.get("production") if isinstance(sd, dict) and isinstance(sd.get("production"), dict) else {}
    table = production.get(FACTORY_DONE_KEY)
    return dict(table) if isinstance(table, dict) else {}


def clear_factory_marks(sd: dict[str, Any], factories: Optional[Iterable[int]] = None) -> list[int]:
    """공장 완료 표시를 지우고 지운 공장 번호를 돌려준다. ``factories`` 가 None 이면 모두 지운다."""
    table = done_table(sd)
    if not table:
        return []
    keys = [str(f) for f in (FACTORIES if factories is None else factories)]
    removed = [int(k) for k in keys if table.pop(k, None) is not None]
    if removed:
        production = dict(sd["production"])  # 부르는 쪽이 얕게 복사한 sd 여도 원래 값을 건드리지 않게 사본을 만든다
        if table:
            production[FACTORY_DONE_KEY] = table
        else:
            production.pop(FACTORY_DONE_KEY, None)
        sd["production"] = production
    return removed


def clear_date_done(sd: dict[str, Any], days: Optional[Iterable[str]] = None) -> list[str]:
    """날짜 완료 표시를 지우고 지운 날들을 날 순으로 돌려준다. ``days`` 를 안 주면 모두 지운다."""
    production = sd.get("production") if isinstance(sd.get("production"), dict) else None
    table = production.get(DATE_DONE_KEY) if production is not None else None
    if not isinstance(table, dict) or not table:
        return []
    wanted = set(table) if days is None else {str(d) for d in days}
    removed = sorted(d for d in table if d in wanted)
    if not removed:
        return []
    production = dict(production)  # 부르는 쪽이 얕게 복사한 sd 여도 원래 값을 건드리지 않게 사본을 만든다
    production[DATE_DONE_KEY] = {d: v for d, v in table.items() if d not in wanted}
    sd["production"] = production
    return removed
