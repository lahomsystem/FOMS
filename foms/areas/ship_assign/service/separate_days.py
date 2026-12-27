"""날마다 우리 시공 건수와 별도 시공 건수를 센다."""

from __future__ import annotations

from typing import Any

from foms.areas.ship_assign.queries.separate_days import (
    construction_counts,
    construction_worker_rows,
    orders_by_id,
)
from foms.areas.ship_assign.service.main_installers import MAIN_INSTALLERS_KEY
from foms.areas.ship_assign.service.separate_install import judge_order, names_hit
from foms.services.partners.schedule_request import pending_request_ids_by_date


def _named_separate_by_day(base: Any, date_strs: list[str], sep_map: dict[str, str],
                           pending: dict[int, str]) -> dict[str, int]:
    """별도 상자 이름으로 건수에서 빠지는 (주문, 날) 수 — 날짜별.

    Args:
        base: 달력 모집단 쿼리(``db.query(Order).filter(...)``).
        date_strs: 'YYYY-MM-DD' 목록.
        sep_map: 별도 상자 지도(비어 있지 않다).
        pending: 확정 대기 희망일 주문 ``{주문 번호: 희망일}``(몇 건뿐 — 이름은 통째로 읽어 판정한다).

    Returns:
        ``{날짜: 빠지는 수}``.
    """
    rows = construction_worker_rows(base, date_strs, MAIN_INSTALLERS_KEY)
    # 시공 일정 줄은 시공 줄이다 — 본 시공자 칸이 있으면 그 이름으로 읽되, 칸을 적은 AS 접수 날 뒤 시공일(다시 시공)은
    # 지금 시공자 칸으로 읽으므로 두 칸 어느 쪽이든 별도 이름이 있으면 고르고, 그날 이름은 아래 판정(``as_row=False``)이 가른다.
    pairs = {(int(oid), str(day)) for oid, day, workers, main in rows
             if any(names_hit({"shipment": {"construction_workers": names}}, sep_map) for names in (main, workers) if names)}
    pairs.update((int(oid), str(day)) for oid, day in pending.items())
    if not pairs:
        return {}
    orders = orders_by_id(base, {oid for oid, _day in pairs})
    out: dict[str, int] = {}
    for oid, day in pairs:
        order = orders.get(oid)
        if order is not None and not judge_order(order, day, sep_map, as_row=False).counted:
            out[day] = out.get(day, 0) + 1
    return out


def construction_counts_ours(base: Any, date_strs: list[str], sep_map: dict[str, str]) -> dict[str, int]:
    """날짜별 시공 건수에서 별도 시공을 뺀 값(출고 화면 '출고' 숫자와 같은 판정).

    Args:
        base: 달력 모집단 쿼리 — 프리랜서 달력은 사람 거르기 없는 타워 base, 협력사 달력은 같은 꼴.
        date_strs: 'YYYY-MM-DD' 목록.
        sep_map: :func:`~foms.areas.ship_assign.service.separate_install.separate_map` 결과. 비면 지방 상차만 뺀다.

    Returns:
        ``{날짜: 건수}`` — 0 아래로 안 내려간다. 일정이 없는 날은 열쇠가 없을 수 있다.
    """
    if not date_strs:
        return {}
    counts = construction_counts(base, date_strs)
    pending = pending_request_ids_by_date(base, date_strs)
    for day in pending.values():
        counts[day] = counts.get(day, 0) + 1
    if sep_map:
        for day, n in _named_separate_by_day(base, date_strs, sep_map, pending).items():
            counts[day] = max(counts.get(day, 0) - n, 0)
    return counts


__all__ = ["construction_counts_ours"]
