"""시공일 변경 알림 — 저장 전 제품마다의 시공일을 기억해, 날짜가 바뀐 제품의 새 시공일을 고른다.

날짜 묶음(``12/19, 12/21, 12/23 → 12/19, 12/21``)만으로는 어느 제품이 어느 날로 갔는지 알 수 없다.
화장대를 이미 있던 12/21 로 옮기면 새로 생긴 날이 없어, 알림을 누르면 화장대가 없는 첫 시공일 판이 열렸다.
그래서 트랜잭션에서 처음 flush 할 때 제품마다의 시공일을 적어 두고, 커밋 직전에 지금 값과 견준다.
"""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import inspect as sa_inspect
from sqlalchemy import select

from foms.services.datetime_kst import get_today_kst
from foms.services.erp_display import _normalize_date_to_yyyymmdd
from foms.services.order_date_sync import pending_construction_date_changes
from foms.services.orders.drawing_confirm_partial import is_item_cancelled, item_ref
from models import Order

SNAPSHOT_KEY = "shipment_change_item_dates_before"


def _dates_of(raw: Any) -> list[str]:
    found = {_normalize_date_to_yyyymmdd(tok.strip()) for tok in str(raw or "").split(",")}
    return sorted(str(d) for d in found if d)


def item_dates(sd: Any) -> dict[str, str]:
    """살아 있는 제품마다 시공일(제품 칸, 없으면 주문 칸) — ``{제품 참조: "YYYY-MM-DD,..."}``."""
    data = sd if isinstance(sd, dict) else {}
    schedule = data.get("schedule") if isinstance(data.get("schedule"), dict) else {}
    construction = schedule.get("construction") if isinstance(schedule.get("construction"), dict) else {}
    items = data.get("items") if isinstance(data.get("items"), list) else []
    return {
        item_ref(items, pos): ",".join(_dates_of(item.get("construction_date") or construction.get("date")))
        for pos, item in enumerate(items)
        if isinstance(item, dict) and not is_item_cancelled(item)
    }


def remember_item_dates(session: Any) -> None:
    """``before_flush``: 이번 트랜잭션에서 처음 바뀌는 주문의 저장 전 제품 시공일을 적어 둔다."""
    snapshot = session.info.setdefault(SNAPSHOT_KEY, {})
    pending: Optional[dict] = None
    for obj in session.dirty:
        if not isinstance(obj, Order) or obj.id is None or obj.id in snapshot:
            continue
        history = sa_inspect(obj).attrs.structured_data.history
        if not history.has_changes():
            continue
        if not history.deleted:
            # history 에 옛 값이 없는 저장이 있다 — 시공일이 실제로 바뀐 주문만 DB 에서 한 번 읽는다
            # (한꺼번에 저장하는 길의 쿼리 수를 늘리지 않으려고). 이 리스너는 시공일 변경을 적는
            # order_date_sync 의 before_flush 뒤에 돈다. 첫 변경 flush 라 DB 에는 아직 저장 전 값이 있다.
            pending = pending_construction_date_changes(session) if pending is None else pending
            if obj.id not in pending:
                continue
        before = history.deleted[0] if history.deleted else session.connection().execute(
            select(Order.structured_data).where(Order.id == obj.id)
        ).scalar()
        snapshot[obj.id] = item_dates(before)


def forget_item_dates(session: Any) -> None:
    session.info.pop(SNAPSHOT_KEY, None)


def _pick_day(days: set[str]) -> Optional[str]:
    today = get_today_kst().isoformat()
    return min((d for d in days if d >= today), default=min(days, default=None))


def moved_item_days(session: Any, order: Any) -> Optional[tuple[Optional[str], Optional[str]]]:
    """시공일이 바뀐 제품들의 ``(빠진 날, 생긴 날)`` — 각각 오늘 이후 가장 이른 날(모두 지났으면 가장 이른 날). 모르면 None.

    제품마다 견준다 — 이틀 시공(12/19, 12/20 → 12/19, 12/22)에서 그대로인 12/19 를 고르지 않고,
    하루 늘림(12/19 → 12/19, 12/20)은 빠진 날 없이 생긴 날만 남는다.
    """
    before = (session.info.get(SNAPSHOT_KEY) or {}).get(getattr(order, "id", None))
    if before is None:
        return None
    gone: set[str] = set()
    new: set[str] = set()
    now = item_dates(order.structured_data)
    for ref in set(now) | set(before):
        was, is_ = set((before.get(ref) or "").split(",")) - {""}, set((now.get(ref) or "").split(",")) - {""}
        if was and is_:  # 새로 생기거나 없어진 제품은 날을 옮긴 것이 아니다
            gone |= was - is_
            new |= is_ - was
    return _pick_day(gone), _pick_day(new)
