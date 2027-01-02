"""지역 운임표 — 도나 시를 빼거나 줄여 적은 주소도 지정한 지역으로 본다(수당-003).

가릴 수 있으면 그 지역 금액, 이름이 같은 곳이 여럿이거나 지역을 읽을 수 없으면 보류, 밖인 것이 분명하면 0원이다.
금액과 길 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import importlib

import pytest

from db import db_session
from foms.services.installer_pay.freight_region import OUTSIDE_REGION, region_freight, region_table
from models import InstallerPayStatement, Order
from tests.domains.test_installer_pay_closing import (  # noqa: F401 — ctx 와 fakes 는 시험 준비물이다
    MONTH, URL, _check_all, _close, _order, _person, _statements, _view, ctx, fakes, mv, settings_payload,
)

ROWS = [("대구", 11_000), ("경북 구미", 22_000), ("경남 고성", 33_000), ("경상북도 경산시 하양읍", 44_000), ("가온테크노", 5_000)]


def _freight(*addresses, rows=ROWS):
    config = {"workers": [{"name": "김일", "freight_regions": [{"region": r, "amount": a} for r, a in rows]}]}
    return region_freight(range(len(addresses)), dict(enumerate(addresses)), region_table(config, "김일"))


@pytest.mark.parametrize("address,amount", [
    ("경북 구미시 가상로 1", 22_000), ("구미시 가상로 1", 22_000), ("구미 가상로 1", 22_000),
    ("경상북도 구미시 가상로 1", 22_000), ("경북구미시가상로 1", 22_000), ("구미옥계동 1", 22_000), ("대구신서동 1", 11_000), ("(12345) 경상북도 구미시 가상로 1", 22_000),
    ("가상빌라 구미시 가상로 1", 22_000),
    ("대구광역시 수성구 가상로 1", 11_000), ("대구시 가상로 1", 11_000), ("수성구 가상로 1", 11_000), ("달성군 가상읍 1", 11_000),
    ("달서 가상로 1", 11_000), ("대 구 수성구 가상로 1", 11_000),
    ("경남 고성군 가상로 1", 33_000), ("경상남도 고성 가상로 1", 33_000),
    ("경산시 하양읍 가상로 1", 44_000), ("경북 어딘가 가온 테크노 1", 5_000),
])
def test_short_or_long_address_gets_its_region_amount(address, amount):
    assert _freight(address)[1] == amount


@pytest.mark.parametrize("address", [
    "고성군 가상로 1",          # 강원에도 있다
    "북구 가상로 1", "중구 가상로 1", "남구 가상로 1",   # 여러 광역시에 있다
    "경북 가상로 1",            # 시 · 군이 없다
    "가상아파트 101동", "가상로 5", "세종대로 1", "신안 가상아파트", "칠곡 가상로 1",   # 지역을 읽을 수 없다
    "경산시 가상로 1",          # 하양읍인지 모른다
    "경북 군위군 가상로 1",     # 대구로 옮긴 곳이다
])
def test_unclear_address_is_held(address):
    assert _freight(address) is None


@pytest.mark.parametrize("address", [
    "충북 청주시 가상로 1", "청주시 가상로 1", "청주 가상로 1", "서울 중구 가상로 1", "서울특별시 강남구 가상로 1", "강남구 가상로 1",
    "강원 고성군 가상로 1", "강원특별자치도 고성군 가상로 1", "경기 성남시 분당구 가상동 1", "분당 가상동 1", "일산 가상동 1", "수원 영통 가상로 1",
    "경북 포항시 북구 가상로 1", "포항 북구 가상로 1", "부산진구 가상로 1", "부산 강서구 가상로 1", "경산시 진량읍 가상로 1",
    "전남광주통합특별시 화순군 가상로 1", "경기 광주시 가상로 1", "광주시 가상로 1", "제주시 가상로 1", "울산 가상로 1",
])
def test_clearly_outside_address_is_free_and_not_held(address):
    assert _freight(address) == (OUTSIDE_REGION, 0)


def test_gwangju_written_without_a_province():
    """'광주'는 광역시일 수도, 경기 광주시일 수도 있다. 구가 적혀 있으면 가릴 수 있다."""
    rows = [("광주광역시", 7_000)]
    assert _freight("광주 북구 가상로 1", rows=rows)[1] == 7_000
    assert _freight("광주시 가상로 1", rows=rows) is None
    assert _freight("경기도 광주시 가상로 1", rows=rows) == (OUTSIDE_REGION, 0)
    assert _freight("전남광주통합특별시 북구 가상로 1", rows=rows)[1] == 7_000


def test_most_detailed_region_wins_when_read_from_the_address():
    rows = [("경상북도", 1_000), ("경북 포항시", 2_000), ("경북 포항시 남구", 3_000)]
    assert [_freight(a, rows=rows)[1] for a in ("경북 구미시 1", "포항 북구 1", "포항 남구 1")] == [1_000, 2_000, 3_000]


def test_region_name_inside_another_name_is_not_that_region():
    """'해운대구' 안의 '대구', '대구대로', '구미동'은 그 지역이 아니다."""
    rows = [("대구", 1_000), ("구미", 2_000), ("부산", 3_000)]
    assert _freight("부산광역시 해운대구 가상동 1", rows=rows) == ("부산", 3_000)
    for address in ("부산광역시 해운대구 가상동 1", "해운대구 가상동 1", "경북 경산시 대구대로 1", "경기 성남시 분당구 구미동 1"):
        assert _freight(address, rows=rows[:2]) == (OUTSIDE_REGION, 0), address
    assert _freight("대구대로 1", rows=rows) is None


def test_more_detailed_region_in_the_same_city():
    rows = [("부산", 1_000), ("부산 기장", 2_000)]
    assert [_freight(a, rows=rows) for a in ("부산광역시 기장군 정관읍 1", "기장군 1", "부산 남구 1")] == [
        ("부산 기장", 2_000), ("부산 기장", 2_000), ("부산", 1_000)]
    assert _freight("부산 가상로 1", rows=rows) is None   # 기장인지 모른다


def test_building_name_is_not_read_as_a_region():
    assert _freight("화성 가상파크 수성구 범어동 1")[1] == 11_000
    assert _freight("강남 아파트 달서구 1")[1] == 11_000
    assert _freight("화성 가상파크 101동") is None and _freight("보성 아파트 101동") is None and _freight("장수 마을 101동") is None
    assert _freight("화성 동탄 1") == _freight("화성 향남읍 1") == _freight("강남 역삼동 1") == (OUTSIDE_REGION, 0)


@pytest.mark.parametrize("region,address", [
    ("경산시 하양읍", "경산시 가상로 1 현대상가"), ("양산 물금", "양산시 범어리 1"), ("김해 장유", "김해시 무계동 1"),
    ("부산/울산", "부산 남구 대연동 1"), ("부산 전지역", "부산 남구 대연동 1"),
])
def test_region_that_cannot_be_compared_is_held(region, address):
    assert _freight(address, rows=[(region, 1_000)]) is None


def test_unclear_site_does_not_hold_when_it_cannot_change_the_day():
    """하루 운임은 가장 큰 금액이다. 모르는 곳이 어느 지역이든 더 커지지 않으면 기다리지 않는다."""
    assert _freight("경산시 하양읍 1", "북구 가상로 1") == ("경상북도 경산시 하양읍", 44_000)
    assert _freight("수성구 1", "고성군 1") is None
    assert _freight("경산시 하양읍 1", "") is None   # 주소가 비면 전처럼 보류


# --- 마감한 달 -------------------------------------------------------------
def _region_settings(ctx, version):
    payload = settings_payload(user_id=ctx.user.id)
    payload["workers"][0]["freight_regions"] = [{"region": "경북 구미", "amount": 22_000}]
    saved = ctx.client.put(f"{URL}/settings", json={"base_version": version, "settings": payload})
    assert saved.status_code == 200, saved.get_json()


def _move(order_id, address):
    db_session.get(Order, order_id).address = address
    db_session.commit()


def _pay_everyone(ctx):
    for row in _statements().values():
        assert ctx.client.post(f"{URL}/statements/{row.id}/paid").status_code == 200


def _money(view):
    return [(p["worker_key"], p["total"], p["pay"], [(d["day"], d["freight"], d["freight_region"]) for d in p["days"]]) for p in view["people"]]


def test_closed_month_keeps_the_freight_it_was_closed_with(ctx, monkeypatch):
    """전에 0원으로 마감한 달은 지금 셈으로 22,000원이 되는 주소여도 그대로다. 아직 마감하지 않은 달만 새로 셈한다."""
    _region_settings(ctx, 1)
    _move(ctx.orders[0], "구미시 가상로 1")
    days_module = importlib.import_module(mv.compute_days.__module__)
    with monkeypatch.context() as before:
        before.setattr(days_module, "region_freight", lambda *_args: (OUTSIDE_REGION, 0))
        _check_all(ctx.client)
        assert _close(ctx.client).status_code in (200, 201)
        closed = _money(_view(ctx.client))
    snapshots = {key: row.lines for key, row in _statements().items()}
    assert dict((m[0], m[3][0][1]) for m in closed)["가가"] == 0
    assert _money(_view(ctx.client)) == closed
    _pay_everyone(ctx)
    assert _money(_view(ctx.client)) == closed
    assert {key: row.lines for key, row in _statements().items()} == snapshots
    _order("다음 달", day="2031-04-05")
    _move(db_session.query(Order).filter_by(customer_name="다음 달").one().id, "구미시 가상로 1")
    assert _person(_view(ctx.client, "2031-04"), "가가")["days"][0]["freight"] == 22_000


@pytest.mark.parametrize("address,typed,freight", [
    ("경북 구미시 가상로 1", None, 22_000), ("구미시 가상로 1", 7_000, 7_000), ("북구 가상로 1", 7_000, 7_000),
    ("경북 경산시 경북구미로 1", None, 22_000),   # 예전에는 길 이름 때문에 받았다
])
def test_month_closed_by_the_old_rule_makes_no_adjustment(ctx, monkeypatch, address, typed, freight):
    """예전 셈으로 마감하고 돈을 드린 달은 그대로고, 다음 달에 조정도 생기지 않는다."""
    _region_settings(ctx, 1)
    _move(ctx.orders[0], address)
    if typed is not None:
        saved = ctx.client.post(f"{URL}/entries", json={"kind": "OVERRIDE", "override_target": "FREIGHT", "work_date": "2031-03-05",
                                                        "worker_name": "가가", "amount": typed, "reason": "직접 확인"})
        assert saved.status_code == 201, saved.get_json()
    days_module = importlib.import_module(mv.compute_days.__module__)
    now = days_module.region_freight
    with monkeypatch.context() as before:
        before.setattr(days_module, "region_freight", lambda sites, addresses, table, _config: now(
            sites, addresses, table, {"freight_region_rule": "text"}))
        _check_all(ctx.client)
        assert _close(ctx.client).status_code in (200, 201)
    for row in db_session.query(InstallerPayStatement).filter_by(month=MONTH).all():   # 옛 사본에는 견준 방법이 적혀 있지 않다
        pay = {k: v for k, v in row.lines["basis"]["pay"].items() if k != "freight_region_rule"}
        row.lines = {**row.lines, "basis": {**row.lines["basis"], "pay": pay}}
    db_session.commit()
    closed = _money(_view(ctx.client))
    assert dict((m[0], m[3][0][1]) for m in closed)["가가"] == freight
    _pay_everyone(ctx)
    _order("다음 달", day="2031-04-05")
    following = _view(ctx.client, "2031-04")
    assert not _person(following, "가가").get("adjustments") and not following["closing"]["notices"]
    assert _money(_view(ctx.client)) == closed


def test_month_closed_by_the_new_rule_is_recomputed_the_same(ctx):
    _region_settings(ctx, 1)
    _move(ctx.orders[0], "구미시 가상로 1")
    _check_all(ctx.client)
    assert _close(ctx.client).status_code in (200, 201)
    _pay_everyone(ctx)
    _order("다음 달", day="2031-04-05")
    assert _person(_view(ctx.client), "가가")["days"][0]["freight"] == 22_000
    assert not _person(_view(ctx.client, "2031-04"), "가가").get("adjustments")


def test_late_order_in_a_month_closed_by_the_old_rule_brings_its_freight(ctx):
    """옛 셈으로 마감한 달에 주문이 늦게 들어오면 시공비와 함께 운임도 조정에 나온다."""
    _region_settings(ctx, 1)
    _check_all(ctx.client)
    assert _close(ctx.client).status_code in (200, 201)
    for row in db_session.query(InstallerPayStatement).filter_by(month=MONTH).all():
        pay = {k: v for k, v in row.lines["basis"]["pay"].items() if k != "freight_region_rule"}
        row.lines = {**row.lines, "basis": {**row.lines["basis"], "pay": pay}}
    db_session.commit()
    _pay_everyone(ctx)
    _move(_order("늦음", day="2031-03-12"), "구미시 가상로 1")
    _order("다음 달", day="2031-04-05")
    found = _person(_view(ctx.client, "2031-04"), "가가")["adjustments"]
    freight = [a["amount"] for a in found if a["kind"] == "day" and a["day"] == "2031-03-12"]   # 그날 채움과 운임을 더한 값
    assert freight and freight[0] >= 22_000, found
