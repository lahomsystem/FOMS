"""설치 시공비 — 기사님별 지역 운임표(설계서 §5.1.4 '지역 운임표' · §5.2.2).

양산지사처럼 본사 기준 거리 운임이 맞지 않는 기사님은 시공비 설정에 ``freight_regions: [{"region", "amount"}]`` 를 넣는다.
표가 있는 기사님의 하루 운임은 거리 대신 표로 정한다.

- 현장 주소에서 공백을 뺀 글에 지역 이름(공백 뺌)이 들어 있으면 그 지역이다. 여럿이 맞으면 가장 긴 지역 이름이 이긴다.
- 그날 운임은 맞은 현장 금액 가운데 가장 큰 것이고, 그 지역 이름이 ``freight_region`` 으로 화면에 간다.
- 한 현장이라도 표에 없으면(주소가 비었을 때도) 운임을 보류한다 — 확인 필요 '지역 운임표에 없는 곳'.

순수 함수만 둔다(DB · Flask 없음).
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping, Optional

from foms.services.installer_pay.names import norm_name

__all__ = ["REASON_NO_REGION", "compact", "region_freight", "region_table"]

REASON_NO_REGION = "지역 운임표에 없는 곳"

#: ``(공백 뺀 지역 이름, 지역 이름, 금액)`` — 긴 이름이 먼저 맞도록 길이 내림차순으로 둔다.
RegionTable = list[tuple[str, str, int]]


def compact(text: Any) -> str:
    """공백을 모두 뺀 글(주소와 지역 이름을 견줄 때 쓴다)."""
    return "".join(str(text if text is not None else "").split())


def region_table(config: Optional[Mapping[str, Any]], worker_key: str) -> RegionTable:
    """그 기사님(이름 또는 옛 이름이 ``worker_key`` 와 같은 줄)의 지역 운임표. 없으면 빈 목록 — 거리 운임을 쓴다."""
    for worker in (config or {}).get("workers") or ():
        if not isinstance(worker, Mapping):
            continue
        if worker_key not in {norm_name(x) for x in [worker.get("name"), *(worker.get("aliases") or [])] if norm_name(x)}:
            continue
        out: RegionTable = []
        for row in worker.get("freight_regions") or ():
            if isinstance(row, Mapping) and compact(row.get("region")) and not isinstance(row.get("amount"), bool):
                try:
                    out.append((compact(row["region"]), str(row["region"]).strip(), int(row["amount"])))
                except (TypeError, ValueError):
                    continue
        return sorted(out, key=lambda r: -len(r[0]))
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
