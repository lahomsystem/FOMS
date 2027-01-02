"""설치 시공비 — 기사님별 지역 운임표(설계서 §5.1.4 '지역 운임표' · §5.2.2).

- 표가 있는 기사님은 그날 운임을 거리 대신 표로 센다. 주소가 그 지역이면 맞고, 여럿이면 가장 자세한 지역(주소 읽기는 test_installer_pay_region_places).
- 하루 운임은 맞은 현장 금액 가운데 가장 큰 것. 표에 없는 곳은 0원, 주소가 비면 보류(확인 필요 NO_REGION), 직접 고침이 덮는다.
- 표가 없는 기사님은 지금과 똑같이 거리 운임. 설정 저장: 공백 · 빈 줄 · 쉼표 금액 · 중복 지역 · 음수.
저장소가 공개라 금액은 모두 지어낸 값이다.
"""
from __future__ import annotations

import pytest

from tests.support.crew_pay_paths import settings as ips
from tests.support.crew_pay_paths import (
    DayOverride,
    KIND_FREIGHT,
    REASON_FREIGHT_HELD,
    REASON_NO_DISTANCE,
    REASON_NO_REGION,
    compute_days,
    person_totals,
)
from tests.support.crew_pay_paths import build_lines, code_for_reason
from tests.domains._installer_pay_support import AS_DAY, CONFIG, D, M, ROSTER, _as_order, it, od

TABLE = [{"region": "대구", "amount": 11_000}, {"region": "구미", "amount": 22_000},
         {"region": "대구 달성", "amount": 33_000}]
ADDR = {1: "대구광역시 수성구 가상로 1", 2: "경북 구미시 가상동 2", 3: "대구 달성군 가상리 3", 4: "충북 청주시 가상로 4"}


def _config(table=TABLE):
    workers = [dict(w) for w in CONFIG["workers"]]
    if table is not None:
        workers[0]["freight_regions"] = table   # 김일만 지역표
    return {**CONFIG, "workers": workers}


def _run(orders, *, table=TABLE, addresses=ADDR, distances=None, day_overrides=()):
    config = _config(table)
    lines = build_lines(M, orders, roster=ROSTER, config=config)
    distances = distances if distances is not None else {o.order_id: 80_000 for o in orders}
    days, checks = compute_days(lines, config=config, distances_m=distances, addresses=addresses,
                                day_overrides=day_overrides)
    people = person_totals(lines, days, workers=config["workers"])
    return days, checks, people


def _day(days, worker="김일"):
    return next(d for d in days if d.worker == worker and d.day == D)


def test_table_replaces_distance_freight():
    days, checks, _p = _run([od(1, it("a", 5))])
    day = _day(days)
    assert (day.freight, day.freight_auto, day.freight_region) == (11_000, 11_000, "대구")
    assert day.far_km is None and day.freight_held is None and not checks


def test_address_spaces_do_not_matter():
    days, _c, _p = _run([od(1, it("a", 5))], addresses={1: "대 구 가상로"}, table=[{"region": " 대구 ", "amount": 11_000}])
    assert _day(days).freight == 11_000


def test_broken_table_rows_are_skipped():
    """지역이 비었거나 금액을 읽을 수 없는 줄은 없는 것으로 보고 나머지 줄로 셈한다."""
    broken = [{"region": "", "amount": 1}, {"region": "대구", "amount": "모름"}, {"region": "수성구", "amount": True}, None]
    days, _c, _p = _run([od(1, it("a", 5))], table=[*broken, {"region": "대구", "amount": 11_000}])
    assert (_day(days).freight, _day(days).freight_region) == (11_000, "대구")


def test_longest_region_wins():
    days, _c, _p = _run([od(3, it("a", 5))])   # '대구' 도 '대구 달성' 도 들어 있다 → 긴 쪽
    assert (_day(days).freight, _day(days).freight_region) == (33_000, "대구 달성")


def test_several_sites_in_a_day_take_the_largest_amount():
    days, _c, _p = _run([od(1, it("a", 5)), od(2, it("b", 5))])
    assert (_day(days).freight, _day(days).freight_region) == (22_000, "구미")


def test_day_outside_every_region_is_free():
    """그날 간 곳이 모두 표에 없으면 운임은 0원이고 확인 필요에도 오르지 않는다."""
    days, checks, people = _run([od(4, it("a", 5))])
    day = _day(days)
    assert (day.freight, day.freight_auto, day.freight_held, day.freight_region) == (0, 0, None, "지정한 지역 밖")
    assert not checks and not next(p for p in people if p.worker == "김일").checks


def test_region_amount_wins_when_mixed_with_an_outside_site():
    """표에 있는 곳과 없는 곳을 같은 날 갔으면 표 금액이다. 표에 0원으로 적은 지역도 그 지역 이름을 쓴다."""
    for orders in ([od(1, it("a", 5)), od(4, it("b", 5))], [od(4, it("a", 5)), od(2, it("b", 5))]):
        days, checks, _p = _run(orders)
        assert _day(days).freight == (11_000 if orders[0].order_id == 1 else 22_000) and not checks
    days, _c, _p = _run([od(1, it("a", 5)), od(4, it("b", 5))], table=[{"region": "대구", "amount": 0}])
    assert (_day(days).freight, _day(days).freight_region) == (0, "대구")


@pytest.mark.parametrize("addresses", [{1: "", 4: ADDR[4]}, {1: "  ", 4: ADDR[4]}, {1: "-", 4: ADDR[4]}, {1: {"address": " 미정 "}, 4: ADDR[4]}, {4: ADDR[4]}, None])
def test_empty_address_holds_freight(addresses):
    """주소가 비면 어느 지역인지 모르므로 0원으로 넘기지 않고 보류한다."""
    days, checks, people = _run([od(1, it("a", 5)), od(4, it("b", 5))], addresses=addresses)
    day = _day(days)
    assert day.freight is None and day.freight_held == REASON_NO_REGION and day.freight_region is None
    assert any(ch.reason == REASON_NO_REGION for ch in checks)
    assert REASON_NO_REGION in next(p for p in people if p.worker == "김일").checks
    assert code_for_reason(REASON_NO_REGION) == "NO_REGION"


def test_only_the_address_of_a_site_is_matched():
    """주소 사전에 든 다른 칸의 글에 지역 이름이 있어도 그 지역으로 보지 않는다."""
    days, _c, _p = _run([od(1, it("a", 5))], addresses={1: {"address": "충북 청주시 가상로 4", "note": "대구 창고"}})
    assert _day(days).freight == 0


def test_no_distance_hold_is_not_raised_for_table_workers():
    days, _c, _p = _run([od(1, it("a", 5))], distances={})   # 거리를 하나도 못 잼
    assert (_day(days).freight, _day(days).freight_held) == (11_000, None)


def test_manual_override_covers_the_day():
    override = DayOverride(day=D, worker="김일", kind=KIND_FREIGHT, amount=44_000, entry_id=7)
    days, checks, _p = _run([od(4, it("a", 5))], day_overrides=[override])
    day = _day(days)
    assert (day.freight, day.freight_overridden, day.freight_held, day.freight_entry_id) == (44_000, True, None, 7)
    assert not any(ch.reason == REASON_NO_REGION for ch in checks)


def test_worker_without_table_keeps_distance_freight():
    days, _c, _p = _run([od(1, it("a", 5, workers=("이이",)))])
    day = _day(days, "이이")
    assert day.freight_region is None and day.far_km == 80 and day.freight_held is None
    days, _c, _p = _run([od(1, it("a", 5, workers=("이이",)))], distances={})
    assert _day(days, "이이").freight_held == REASON_NO_DISTANCE
    # 표를 통째로 비우면 김일도 거리 운임으로 돌아간다.
    days, _c, _p = _run([od(1, it("a", 5))], table=[])
    assert (_day(days).far_km, _day(days).freight_region) == (80, None)


def test_table_still_waits_for_worker_confirmation():
    days, _c, _p = _run([_as_order()], addresses={9: ADDR[1]})   # AS 방문은 누가 갔는지 확인 전
    day = next(d for d in days if d.worker == "김일" and d.day == AS_DAY)
    assert (day.freight, day.freight_auto, day.freight_region) == (None, 11_000, "대구")
    assert day.freight_held == REASON_FREIGHT_HELD


def test_outside_every_region_does_not_wait_for_worker_confirmation():
    """모두 지정한 지역 밖이면 누가 갔든 0원이다. 보류로 뜨지 않는다."""
    days, checks, _p = _run([_as_order()], addresses={9: ADDR[4]})
    day = next(d for d in days if d.worker == "김일" and d.day == AS_DAY)
    assert (day.freight, day.freight_held) == (0, None)
    assert not any(ch.reason == REASON_FREIGHT_HELD and ch.worker == "김일" for ch in checks)


# --- 설정 검증 -------------------------------------------------------------
def _clean(table):
    return ips._clean_workers(None, [{"name": "김일", "aliases": [], "tax_type": None, "user_id": None,
                                      "freight_regions": table}])[0]


def test_settings_trim_drop_blank_rows_and_read_comma_amounts():
    worker = _clean([{"region": "  대구 ", "amount": "50,000"}, {"region": "   ", "amount": 7}, {"region": "구미", "amount": 0}])
    assert worker["freight_regions"] == [{"region": "대구", "amount": 50_000}, {"region": "구미", "amount": 0}]


def test_settings_without_table_do_not_add_the_field():
    for raw in (None, [], [{"region": "", "amount": ""}]):
        assert "freight_regions" not in _clean(raw)


@pytest.mark.parametrize("table", [
    [{"region": "대구", "amount": 1}, {"region": "대 구", "amount": 2}],   # 같은 지역(공백만 다름)
    [{"region": "대구", "amount": -1}], [{"region": "대구", "amount": "abc"}], [{"region": "대구", "amount": 1.5}],
    [{"region": "대구", "amount": None}], "대구=1", [["대구", 1]], [{"region": "가" * 41, "amount": 1}],
])
def test_settings_reject_bad_tables(table):
    with pytest.raises(ips.InstallerPaySettingsError):
        _clean(table)
