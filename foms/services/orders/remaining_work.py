"""완료 화면에 적는 '남은 일' — 아직 못 끝낸 것 한 줄과, 일부만 시공한 날에 남아 있던 제품.

두 완료 화면(옛 코드 · 새 코드)이 같은 말을 내도록 여기서 한 번만 만든다. 자료만 읽는다.
"""
from __future__ import annotations

from typing import Any, Iterable

from foms.services.orders import remake_state as rs
from foms.services.orders.construction_dates import short_date_label
from foms.services.orders.item_construction_done import is_partial_open, item_lines, remaining_lines

__all__ = ["open_work_summary", "products_left_on"]


def _labelled(day: str | None, words: str, no_day: str = "") -> str:
    """앞에 날짜를 붙인 말 — "11/17 부엌가구"."""
    return f"{short_date_label(day) if day else no_day} {words}".strip()


def open_work_summary(sd: Any) -> str:
    """지금 못 끝낸 것 한 줄 — "11/17 부엌가구 · 12/22 서랍장 재시공". 없으면 빈 글.

    한 번에 끝낸 집은 제품마다 '시공 끝' 표시가 없다. 그래서 나눠 시공하다 남은 집의 제품과 열린 재시공만 적는다.
    재시공하는 제품은 재시공으로 한 번만 적는다.
    """
    cycle = (rs.open_cycle(sd) if rs.enabled() else None) or {}
    again = [item for item in cycle.get("items") or [] if isinstance(item, dict) and str(item.get("name") or "").strip()]
    keys = {item.get("uid") or item.get("index") for item in again} - {None}
    left = remaining_lines(sd) if is_partial_open(sd) else []
    parts = [_labelled(line.last_date, line.name) for line in left if not {line.uid, line.index} & keys]
    day = rs.visit_date(cycle)
    return " · ".join(parts + [_labelled(day, f"{str(item['name']).strip()} 재시공", "날짜 미정") for item in again])


def products_left_on(sd: Any, day: str, finished: Iterable[str]) -> list[str]:
    """그날 다녀온 뒤에도 남아 있던 제품 이름. ``finished`` 는 그날 끝낸 제품 번호, 그전에 끝낸 제품도 뺀다."""
    done = {str(uid) for uid in finished}
    return [line.name for line in item_lines(sd)
            if line.uid not in done and not (line.done and str(line.done.get("date") or "")[:10] <= day)]
