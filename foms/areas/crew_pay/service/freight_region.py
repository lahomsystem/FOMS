"""지역으로 정해 둔 운임을 찾는다."""

from __future__ import annotations

from typing import Any, Iterable, Mapping, Optional

from foms.areas.crew_pay.schemas.worker_key import norm_name

__all__ = ["REASON_NO_REGION", "compact", "region_freight", "region_table"]
REASON_NO_REGION = "지역 운임표에 없는 곳"

#: ``(공백 뺀 지역 이름, 지역 이름, 금액)`` — 긴 이름이 먼저 맞도록 길이 내림차순으로 둔다.
RegionTable = list[tuple[str, str, int]]


def compact(text: Any) -> str:
    """공백을 모두 뺀 글(주소와 지역 이름을 견줄 때 쓴다)."""
    return "".join(str(text if text is not None else "").split())


def _is_worker(worker: Any, worker_key: str) -> bool:
    if not isinstance(worker, Mapping):
        return False
    return worker_key in {norm_name(x) for x in [worker.get("name"), *(worker.get("aliases") or [])] if norm_name(x)}


def _region_row(row: Any) -> Optional[tuple[str, str, int]]:
    """운임표 한 줄. 지역이 비었거나 금액을 못 읽으면 None."""
    if not isinstance(row, Mapping) or not compact(row.get("region")) or isinstance(row.get("amount"), bool):
        return None
    try:
        return compact(row["region"]), str(row["region"]).strip(), int(row["amount"])
    except (TypeError, ValueError):
        return None


def region_table(config: Optional[Mapping[str, Any]], worker_key: str) -> RegionTable:
    """그 기사님(이름 또는 옛 이름이 ``worker_key`` 와 같은 줄)의 지역 운임표. 없으면 빈 목록 — 거리 운임을 쓴다."""
    for worker in (config or {}).get("workers") or ():
        if _is_worker(worker, worker_key):
            rows = [row for row in map(_region_row, worker.get("freight_regions") or ()) if row is not None]
            return sorted(rows, key=lambda r: -len(r[0]))
    return []


def _site_address(value: Any) -> str:
    """``addresses`` 값은 주소 글이거나 ``{"address": 글}`` 사전이다."""
    return str(value.get("address") or "") if isinstance(value, Mapping) else str(value or "")


def region_freight(sites: Iterable[int], addresses: Optional[Mapping[int, Any]], table: RegionTable
                   ) -> Optional[tuple[str, int]]:
    """그날 현장들의 표 운임 → ``(맞은 지역 이름, 금액)``(가장 큰 금액의 것). 한 곳이라도 표에 없으면 None."""
    best: Optional[tuple[str, int]] = None
    for order_id in sites:
        address = compact(_site_address((addresses or {}).get(order_id)))
        found = next(((label, amount) for key, label, amount in table if key in address), None)
        if found is None:
            return None
        if best is None or found[1] > best[1]:
            best = found
    return best
