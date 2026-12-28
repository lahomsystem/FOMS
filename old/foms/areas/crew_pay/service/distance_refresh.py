"""고른 주문의 주소를 다시 잴 것으로 표시한다. 재는 일은 `distance` 가 한다."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from models import InstallerPayDistance, Order, SecurityLog


@dataclass(frozen=True)
class Marked:
    """다시 재기로 표시한 결과.

    Attributes:
        refreshed: 표시한 주소가 몇 곳인지.
        waiting: 아직 한 번도 재지 않아 표시할 것이 없는 주문.
        skipped: 주소가 없거나, 사람이 거리를 직접 넣어 건너뛴 주문.
        to_measure: 지금 바로 잴 주문.
    """

    refreshed: int
    waiting: list[int]
    skipped: list[int]
    to_measure: list[int]


def mark_for_refresh(db: Any, ids: list[int], *, origin_key: str, actor_user_id: int) -> Marked:
    """주문들의 거리 줄을 다시 잴 것으로 바꾸고 보안 기록을 남긴다. 커밋은 부르는 쪽이 한다."""
    by_hash = _orders_by_address(db, ids)
    rows = db.query(InstallerPayDistance).filter(
        InstallerPayDistance.origin_key == origin_key,
        InstallerPayDistance.address_hash.in_(list(by_hash)),
    ).all() if by_hash else []
    # 사람이 직접 넣은 거리는 밤 재기가 덮지 않는다 — 건너뛴 것으로 알린다.
    manual = {oid for row in rows if row.status == "MANUAL" for oid in by_hash.get(row.address_hash, [])}
    to_mark = [row for row in rows if row.status != "MANUAL"]
    for row in to_mark:
        _mark(row)
    seen = {row.address_hash for row in rows}
    with_address = {oid for oids in by_hash.values() for oid in oids}
    marked = Marked(
        refreshed=len(to_mark),
        waiting=sorted(oid for h, oids in by_hash.items() if h not in seen for oid in oids),
        skipped=sorted((set(ids) - with_address) | manual),
        to_measure=sorted(with_address - manual),
    )
    db.add(SecurityLog(
        user_id=actor_user_id, action="INSTALLER_PAY_DISTANCE_REFRESH", target_type="installer_pay_distance",
        target_id=None, message=f"설치 시공비 거리 다시 재기 표시: 주소 {marked.refreshed}곳",
        detail={"order_ids": ids, "refreshed": marked.refreshed, "not_measured_yet": marked.waiting,
                "skipped": marked.skipped},
    ))
    return marked


def _orders_by_address(db: Any, ids: list[int]) -> dict[str, list[int]]:
    """주소가 있는 주문을 주소마다 묶는다."""
    by_hash: dict[str, list[int]] = {}
    for oid, address_hash in db.query(Order.id, Order.address_hash).filter(Order.id.in_(ids), Order.active_filter()).all():
        if address_hash:
            by_hash.setdefault(address_hash, []).append(int(oid))
    return by_hash


def _mark(row: InstallerPayDistance) -> None:
    if row.status == "REFRESH":
        return
    if row.distance_m is not None:
        row.prev_distance_m = row.distance_m
    row.status = "REFRESH"
    row.attempts = 0
    row.last_error = None
