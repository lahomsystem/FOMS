"""설치 시공비 — 기사님별 지역 운임표(설계서 §5.1.4 '지역 운임표' · §5.2.2).

양산지사처럼 본사 기준 거리 운임이 맞지 않는 기사님은 시공비 설정에 ``freight_regions: [{"region", "amount"}]`` 를 넣는다.
표가 있는 기사님의 하루 운임은 거리 대신 표로 정한다.

- 현장 주소와 지역 이름에서 시 · 도, 시 · 군 · 구를 읽어 견준다(:mod:`region_places`). 도나 시를 빼거나 줄여 적어도 같은 곳이면 그 지역이다.
  글자만 보면 '해운대구' 안의 '대구'나 '대구대로'도 대구가 되므로 글자로는 견주지 않는다. 여럿이 맞으면 더 자세한 지역이 이긴다.
- 동네 이름처럼 시 · 군 · 구로 읽을 수 없는 지역만, 주소 글(공백 뺌)에 그 이름이 들어 있으면 맞다고 본다.
- 2027-01-02 전에 마감한 달은 그때 쓰던 글자 견주기로 다시 셈한다(:func:`closed_settings`). 이미 드린 돈과 어긋나 조정이 생기지 않게 하려는 것이다.
- 그날 운임은 맞은 현장 금액 가운데 가장 큰 것이고, 그 지역 이름이 ``freight_region`` 으로 화면에 간다.
- 표에 없는 곳은 0원이다(2027-01-01 사장님 "지정해놓은 지역외 운임 없음"). 표에 있는 곳과 같은 날 갔으면 표 금액을 쓴다.
- 주소가 비었거나, 이름이 같은 곳이 여럿이라 지정한 지역인지 가릴 수 없으면 0원으로 두지 않고 보류한다 — 확인 필요 '주소로 지역을 알 수 없어 운임을 못 정함'.

순수 함수만 둔다(DB · Flask 없음).
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping, Optional

from foms.services.installer_pay.names import norm_name
from foms.services.installer_pay.region_places import Spot, read_spot

__all__ = ["OUTSIDE_REGION", "REASON_NO_REGION", "closed_settings", "compact", "frozen_settings", "region_freight",
           "region_table"]

REASON_NO_REGION = "주소로 지역을 알 수 없어 운임을 못 정함"

#: 그날 간 곳이 모두 표에 없을 때 지역 이름 자리에 적는 글. 운임은 0원이다.
OUTSIDE_REGION = "지정한 지역 밖"

#: 지역을 견준 방법을 마감 사본의 설정에 적는 칸과 값.
_RULE, _BY_PLACE, _BY_TEXT = "freight_region_rule", "place", "text"

#: 동네 이름으로 맞은 지역의 자세한 정도. 시 · 군 · 구보다 늘 자세하다.
_TOWN_NAME = (9, True)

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


def frozen_settings(pay: Mapping[str, Any]) -> dict[str, Any]:
    """마감 사본에 굳힐 시공비 설정. 지역을 어떻게 견줬는지도 함께 적는다."""
    return {**pay, _RULE: _BY_PLACE}


def closed_settings(pay: Mapping[str, Any]) -> dict[str, Any]:
    """마감한 달을 다시 셈할 설정. 견준 방법이 적혀 있지 않은 옛 사본은 글자로 견준다."""
    return {_RULE: _BY_TEXT, **pay}


def _fit(key: str, region: Optional[Spot], address: str, site: Optional[Spot]) -> Optional[bool]:
    """현장이 그 지역인지 — 맞으면 True, 아니면 False, 가릴 수 없으면 None."""
    if region is None:   # 동네 이름만 적은 지역
        return True if key in address else (False if site else None)
    if site is None:
        return None
    if all(any(place[:len(r)] == r for r in region.places) for place in site.places):
        if region.rest in site.rest:
            return True
        # '경산시 하양읍' 표에 '경산시 진량읍' 주소면 밖이고, 읍을 적지 않은 경산시 주소면 모른다.
        kind = region.rest[-1]
        return False if kind in "읍면동" and any(town[-1] == kind for town in site.towns) else None
    near = any(place[:len(r)] == r or r[:len(place)] == place for place in site.places for r in region.places)
    return None if near else False


def _site_freight(value: Any, table: RegionTable, spots: list[Optional[Spot]]) -> tuple[Optional[tuple[str, int]], int]:
    """현장 하나 → ``(맞은 지역 이름과 금액, 가릴 수 없는 지역 가운데 가장 큰 금액)``. 가릴 수 없는 지역이 없으면 뒤 값은 -1."""
    address = _site_address(value)
    site = read_spot(value.get("address") if isinstance(value, Mapping) else value)
    fits = [_fit(row[0], spot, address, site) for row, spot in zip(table, spots)]
    matched = [((min(map(len, spot.places)), bool(spot.rest)) if spot else _TOWN_NAME, row[1:])
               for row, spot, fit in zip(table, spots, fits) if fit]
    if not matched:
        found = None
    else:
        detail, found = max(matched, key=lambda m: m[0])
        if detail == _TOWN_NAME:   # 동네 이름까지 맞았으면 더 볼 것이 없다
            return found, -1
    return found, max((row[2] for row, fit in zip(table, fits) if fit is None), default=-1)


def _text_freight(value: Any, table: RegionTable) -> Optional[tuple[str, int]]:
    """예전 방법 — 주소 글에 들어 있는 가장 긴 지역 이름."""
    address = _site_address(value)
    return next(((label, amount) for key, label, amount in table if key in address), None)


def region_freight(sites: Iterable[int], addresses: Optional[Mapping[int, Any]], table: RegionTable,
                   config: Optional[Mapping[str, Any]] = None) -> Optional[tuple[str, int]]:
    """그날 현장들의 표 운임 → ``(맞은 지역 이름, 금액)``(가장 큰 금액의 것).

    표에 없는 곳은 0원이다. 그날 간 곳이 모두 표에 없으면 ``(OUTSIDE_REGION, 0)``.
    주소가 비었거나, 가릴 수 없는 곳이 있어 금액이 더 커질 수 있으면 None.
    """
    by_text = (config or {}).get(_RULE) == _BY_TEXT
    best: Optional[tuple[str, int]] = None
    unsure = -1
    spots = [read_spot(label) for _key, label, _amount in table]
    for order_id in sites:
        value = (addresses or {}).get(order_id)
        if not _site_address(value):
            return None
        found, possible = _text_freight(value, table) if by_text else None, -1
        if found is None:   # 옛 사본도 글자가 맞지 않는 곳은 지금 방법으로 본다. 늦게 들어온 주문의 운임이 빠지지 않는다
            found, possible = _site_freight(value, table, spots)
        unsure = max(unsure, possible)
        if found is not None and (best is None or found[1] > best[1]):
            best = found
    if unsure > (best[1] if best else -1):
        return None
    return best or (OUTSIDE_REGION, 0)
