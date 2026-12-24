"""그날 안 가는 시공자 걸러 내기 — 이틀 시공 주문(사장님 2026-12-11 '그날 사람만').

시공 화면의 '내 일정'과 시공자 칸은 주문 시공자 칸(``shipment.construction_workers``)으로 SQL 에서 고른다. 그러면 이틀에
나눠 가는 집이 안 가는 날에도 뜬다(최장규 기사 14일에 한정훈 집 — 출고 목록엔 안 뜸). 읽은 줄을 출고 목록 ``not_my_day``
와 같은 판정으로 한 번 더 거른다. 쿼리 없음.
"""
from __future__ import annotations

from typing import Any, Callable, Iterable

from foms.services.erp_shipment_settings import current_separate_map
from foms.services.shipment.phone_rows import day_worker_names, not_my_day
from foms.services.shipment_dashboard_helpers import _normalize_worker_name

__all__ = ["absent_pairs", "drop_absent_days"]


def absent_pairs(rows: Iterable[Any], *, user: Any = None, mine_only: bool = False,
                 worker: str = "") -> set[tuple[int, str]]:
    """그날 안 가는 (주문 번호, 날짜) 짝.

    Args:
        rows: ``fetch_day_orders`` 줄(``order`` · ``day`` · ``shipment_visible_items``).
        user: 로그인 사용자. mine_only: '내 일정'이면 True — 그 사람이 그날 품목 시공자에 없으면 뺀다(담당 · 영업 · 도면은 남김).
        worker: 고른 시공자 칸('' = 전체) — 그 이름이 그날 시공자에 없으면 뺀다.
    """
    rows = list(rows)
    mine = bool(mine_only and user is not None)
    want = _normalize_worker_name(worker) if str(worker or "").strip() else ""
    if not rows or not (mine or want):
        return set()
    sep_map = current_separate_map()
    out: set[tuple[int, str]] = set()
    for r in rows:
        key = (r.order.id, r.day)
        if mine and not_my_day(r.order, r.day, user, sep_map):
            out.add(key)
        # 이름은 그날 줄(r — 줄 종류가 붙어 있다)로 읽는다: AS 를 받은 주문의 시공 줄 = 본 시공자, AS 줄 = 지금 시공자 칸
        # (설계서 2026-12-15-as-main-installer-and-as-pay §2.3). 주문(r.order)을 넘기면 줄 종류를 몰라 AS 줄도 본 시공자로 읽는다.
        elif want and want not in {_normalize_worker_name(n)
                                   for n in day_worker_names(r, r.shipment_visible_items, sep_map)}:
            out.add(key)
    return out


def drop_absent_days(fetch: Callable[[list[str]], list[Any]], cap: int, dates: list[str], counts: dict[str, int], *,
                     user: Any, mine_only: bool, worker: str) -> set[tuple[int, str]]:
    """'내 일정' · 시공자 칸에서 그날 안 가는 집을 빼고 날짜 수(``counts``)에서도 덜어 낸다 — 태블릿 · PC 첫 화면.

    거를 것이 있을 때만 ``fetch(dates)``(``fetch_day_orders`` — 상한 ``cap``)로 줄을 한 번 읽는다(쿼리 1번).
    줄이 상한에 닿으면 수는 그대로 두고 줄만 거른다.
    """
    if not ((mine_only and user is not None) or str(worker or "").strip()) or not any(counts.get(d) for d in dates):
        return set()
    rows = fetch(dates)
    drop = absent_pairs(rows, user=user, mine_only=mine_only, worker=worker)
    if len(rows) < cap:
        for _oid, day in drop:
            counts[day] = max(0, counts.get(day, 0) - 1)
    return drop
