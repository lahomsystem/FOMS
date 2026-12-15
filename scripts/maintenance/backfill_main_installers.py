"""옛 AS 주문의 본 시공자 칸(``shipment.main_installers``) 채우기 (설계서 2026-12-15-as-main-installer-and-as-pay §2.7).

새 AS 접수는 시공자 칸을 비울 때 본 시공자를 ``main_installers`` 에 적는다. 그 전에 접수한 옛 주문은 칸이 없고,
비우기 전 값이 AS 건 원장(``as_lifecycle.cycles[].pre_register``)에만 남아 있다. 이 도구가 그 값을 칸으로 옮긴다.

- 대상: ``main_installers`` 가 비었고, AS 건을 차례대로 봐서 ``pre_register.construction_workers.before`` 가
  비지 않은 첫 건이 있는 주문. 두 번 비운 주문은 첫 건의 값(= 처음 시공한 사람)을 쓴다.
- 기본은 미리 보기(쓰기 0). ``--apply`` 를 줘야 쓴다. 시공자 칸(``construction_workers``)은 건드리지 않는다.
- 그 건의 접수 날(``cycles[].received_date``)도 ``main_installers_until`` 에 적는다. 이 날 뒤의 시공일(다시 시공)은 본 시공자
  칸 대신 지금 시공자 칸을 읽는다. 접수 날이 없는 건은 적지 않는다(그러면 모든 시공일에 본 시공자 칸을 쓴다).
- 쓸 때 ``remember_main`` 을 그대로 쓰므로 이미 칸이 있으면 덮지 않는다(여러 번 돌려도 같다).

사용법::

    python scripts/maintenance/backfill_main_installers.py
    python scripts/maintenance/backfill_main_installers.py --order-id 1234
    python scripts/maintenance/backfill_main_installers.py --apply
"""

from __future__ import annotations

import argparse
import copy
import os
import sys
from typing import Any, Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def find_first_before(sd: Any) -> tuple[Optional[list], Optional[dict], Optional[str]]:
    """AS 건을 차례대로 봐서 비우기 전 시공자 값이 비지 않은 첫 건의 (이름 칸, 품목 칸, 접수 날). 없으면 (None, None, None)."""
    from foms.services.shipment.item_workers import ITEM_WORKERS_KEY, clean_names

    lifecycle = sd.get("as_lifecycle") if isinstance(sd, dict) else None
    cycles = lifecycle.get("cycles") if isinstance(lifecycle, dict) else None
    for cycle in cycles if isinstance(cycles, list) else []:
        pre = cycle.get("pre_register") if isinstance(cycle, dict) else None
        if not isinstance(pre, dict):
            continue
        cw = pre.get("construction_workers")
        before = cw.get("before") if isinstance(cw, dict) else None
        if not clean_names(before):
            continue
        iw = pre.get(ITEM_WORKERS_KEY)
        items = iw.get("before") if isinstance(iw, dict) else None
        return before, (items if isinstance(items, dict) and items else None), _received_day(cycle)
    return None, None, None


def _received_day(cycle: dict) -> Optional[str]:
    """그 건의 접수 날('YYYY-MM-DD'). 날 모양이 아니면 None."""
    import datetime

    text = str(cycle.get("received_date") or "").strip()[:10]
    try:
        return datetime.date.fromisoformat(text).isoformat()
    except ValueError:
        return None


def plan_for(sd: Any) -> Optional[tuple[list[str], Optional[dict], Optional[str]]]:
    """이 주문에 채울 (본 시공자 이름, 품목 칸, 접수 날). 대상이 아니면 None."""
    from foms.services.shipment.item_workers import clean_names
    from foms.services.shipment.main_installers import has_main

    if has_main(sd):
        return None
    before, items, until = find_first_before(sd)
    if before is None:
        return None
    return clean_names(before), items, until


def _load_orders(session: Any, order_id: Optional[int]) -> Any:
    """훑을 주문들(id 순). 시험이 이 자리를 바꿔 끼운다."""
    from models import Order

    query = session.query(Order)
    if order_id is not None:
        query = query.filter(Order.id == order_id)
    return query.order_by(Order.id).yield_per(200)


def run(session: Any, *, apply: bool = False, order_id: Optional[int] = None, out: Any = None) -> dict[str, int]:
    """대상 주문을 찾아 한 줄씩 찍고(``--apply`` 면 채우고) 건수를 돌려준다."""
    from sqlalchemy.orm.attributes import flag_modified

    from foms.services.shipment.main_installers import remember_main
    from foms.services.shipment.item_workers import clean_names

    found = written = 0
    for order in _load_orders(session, order_id):
        sd = order.structured_data
        plan = plan_for(sd)
        if plan is None:
            continue
        names, items, until = plan
        found += 1
        shipment = sd.get("shipment") if isinstance(sd.get("shipment"), dict) else {}
        now_names = clean_names(shipment.get("construction_workers"))
        print(f"order_id={order.id} 고객={order.customer_name} 지금 시공자={now_names or '(빈 칸)'} "
              f"채울 본 시공자={names} 품목 칸={'있음' if items else '없음'} 접수 날={until or '(모름)'}", file=out)
        if not apply:
            continue
        new_sd = copy.deepcopy(sd)
        new_shipment = new_sd.setdefault("shipment", {})
        if remember_main(new_shipment, names, items, until):
            order.structured_data = new_sd
            flag_modified(order, "structured_data")
            # 편집 화면이 옛 값으로 덮어쓰지 않게 주문 수정 때와 같이 버전을 올린다(열린 편집 화면은 새로고침 안내).
            order.mutation_version = int(order.mutation_version or 1) + 1
            written += 1
    if apply:
        session.commit()
    else:
        session.rollback()
    return {"found": found, "written": written}


def main(argv: Optional[list[str]] = None) -> int:
    """CLI 진입점(종료 코드 0=성공)."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="옛 AS 주문의 본 시공자 칸 채우기(기본 미리 보기)")
    parser.add_argument("--apply", action="store_true", help="실제로 쓴다(없으면 미리 보기 — 쓰기 0)")
    parser.add_argument("--order-id", type=int, default=None, help="이 주문 한 건만")
    args = parser.parse_args(argv)

    from db import db_session

    try:
        stats = run(db_session, apply=args.apply, order_id=args.order_id)
    finally:
        db_session.remove()
    if args.apply:
        print(f"대상 {stats['found']}건 · 채움 {stats['written']}건")
    else:
        print(f"[미리 보기] 대상 {stats['found']}건 (쓰려면 --apply)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
