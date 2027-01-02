"""지역 운임 찾기가 옛 코드와 새 코드에서 같은지 본다."""
from __future__ import annotations

from foms.areas.crew_pay.service import freight_region as new
from foms.areas.crew_pay.service.region_places import read_spot as new_spot
from foms.services.installer_pay import freight_region as old
from foms.services.installer_pay.region_places import read_spot as old_spot

ADDRESSES = ["구미시 가상로 1", "경상북도 구미 1", "수성구 1", "북구 1", "고성군 1", "강원 고성군 1", "경산시 1", "경산시 하양읍 1", "경산시 진량읍 1",
             "충북 청주시 1", "가상아파트 101동", "광주시 1", "수원영통구 1", "가상빌라 구미시 1", "", "-", None]


def test_same_region_freight():
    rows = [("대구", 1_000), ("경북 구미", 2_000), ("경남 고성", 3_000), ("경산시 하양읍", 4_000), ("광주광역시", 5_000), ("수원", 0)]
    config = {"workers": [{"name": "김일", "freight_regions": [{"region": r, "amount": a} for r, a in rows]}]}
    for one in ADDRESSES:
        for two in ADDRESSES:
            sites = {1: one, 2: {"address": two}}
            answers = [code.region_freight(sites, sites, code.region_table(config, "김일")) for code in (old, new)]
            assert answers[0] == answers[1], (one, two)
        assert old_spot(one) == new_spot(one)
