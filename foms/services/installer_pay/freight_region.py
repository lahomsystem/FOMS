"""설치 시공비 — 기사님별 지역 운임표(설계서 §5.1.4 '지역 운임표' · §5.2.2).

양산지사처럼 본사 기준 거리 운임이 맞지 않는 기사님은 시공비 설정에 ``freight_regions: [{"region", "amount"}]`` 를 넣는다.
표가 있는 기사님의 하루 운임은 거리 대신 표로 정한다.

- 현장 주소에서 공백을 뺀 글에 지역 이름(공백 뺌)이 들어 있으면 그 지역이다. 여럿이 맞으면 가장 긴 지역 이름이 이긴다.
- 그날 운임은 맞은 현장 금액 가운데 가장 큰 것이고, 그 지역 이름이 ``freight_region`` 으로 화면에 간다.
- 표에 없는 곳은 0원이다(2027-01-01 사장님 "지정해놓은 지역외 운임 없음"). 표에 있는 곳과 같은 날 갔으면 표 금액을 쓴다.
- 주소가 빈 현장이 있으면 어느 지역인지 모르므로 운임을 보류한다 — 확인 필요 '주소가 없어 지역 운임을 못 정함'.

순수 함수만 둔다(DB · Flask 없음).
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping, Optional

from foms.services.installer_pay.names import norm_name

__all__ = ["OUTSIDE_REGION", "REASON_NO_REGION", "compact", "region_freight", "region_table"]

REASON_NO_REGION = "주소가 없어 지역 운임을 못 정함"

#: 그날 간 곳이 모두 표에 없을 때 지역 이름 자리에 적는 글. 운임은 0원이다.
OUTSIDE_REGION = "지정한 지역 밖"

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
    """공백을 뺀 현장 주소. ``addresses`` 값은 주소 글이거나 ``{"address": 글}`` 사전이다.

    새 주문은 주소를 모르면 '-' 로 채워 두므로, 글자가 하나도 없거나 '미정'이면 빈 주소로 본다.
    """
    address = compact(value.get("address") if isinstance(value, Mapping) else value)
    return address if address != "미정" and any(c.isalnum() for c in address) else ""


def region_freight(sites: Iterable[int], addresses: Optional[Mapping[int, Any]], table: RegionTable
                   ) -> Optional[tuple[str, int]]:
    """그날 현장들의 표 운임 → ``(맞은 지역 이름, 금액)``(가장 큰 금액의 것).

    표에 없는 곳은 0원이다. 그날 간 곳이 모두 표에 없으면 ``(OUTSIDE_REGION, 0)``, 주소가 빈 곳이 있으면 None.
    """
    best: Optional[tuple[str, int]] = None
    for order_id in sites:
        address = _site_address((addresses or {}).get(order_id))
        if not address:
            return None
        found = next(((label, amount) for key, label, amount in table if key in address), None)
        if found is not None and (best is None or found[1] > best[1]):
            best = found
    return best or (OUTSIDE_REGION, 0)
