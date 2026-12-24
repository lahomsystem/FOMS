"""설치 시공비 연 보기 — ``GET /api/installer-pay/year?year=YYYY`` (설계서 §5.3.2, 2026-12-09 사장님 결정).

- 마감한 달은 사본에서, 안 한 달은 지금 셈으로 읽는다. 앞으로 올 달 · 설정이 없을 때는 빈 달.
- 사람마다 연 합계 · 달마다 합계 · 지급 방식, 달마다 돈 칸 다섯(그래프 막대 색 나누기).
- 권한은 달 읽기와 같고, 연도 꼴이 틀리면 400. 쿼리 수는 주문 수와 상관없이 같다.

저장소가 공개라 단가 숫자는 모두 지어낸 값이다. 준비 방식은 ``test_installer_pay_closing.py`` 를 따른다.
"""
from __future__ import annotations

import pytest

from db import db_session
from tests.domains.test_installer_pay_closing import (  # noqa: F401 — fakes · ctx 는 픽스처
    DENIED,
    MONTH,
    URL,
    _check_all,
    _client,
    _close,
    _order,
    _view,
    ctx,
    fakes,
    settings_payload,
)
from tests.support.query_count import count_queries

YEAR = MONTH[:4]
APRIL, MAY = f"{YEAR}-04", f"{YEAR}-05"
MONEY_KEYS = ("construction", "freight", "extras", "adjustment")


def _year(client, year=YEAR):
    resp = client.get(f"{URL}/year?year={year}")
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["data"]


def _months(data):
    return {m["month"]: m for m in data["months"]}


def _people(data):
    return {p["name"]: p for p in data["people"]}


def test_closed_and_open_months_mix(ctx):
    """3월은 마감(사본), 4월은 이번 달(지금 셈), 5월은 앞으로 올 달(빈 달)."""
    client = ctx.client
    _check_all(client)
    assert _close(client).status_code == 201
    _order("넷", day=f"{APRIL}-07", workers=("가가",))
    _order("다섯", day=f"{MAY}-07", workers=("가가",))
    # 마감 뒤 단가를 바꾸면 4월만 새 단가로 셈하고 3월은 사본 그대로
    assert client.put(f"{URL}/settings", json={"base_version": 1, "settings": settings_payload(3_000)}).status_code == 200
    march, april = _view(client, MONTH), _view(client, APRIL)
    assert march["closed"] is True and april["closed"] is False

    data = _year(client)
    months = _months(data)
    assert data["year"] == int(YEAR) and list(months) == [f"{YEAR}-{m:02d}" for m in range(1, 13)]
    for month, view in ((MONTH, march), (APRIL, april)):
        row, s = months[month], view["summary"]
        assert (row["closed"], row["total"], row["net"]) == (view["closed"], s["total"], s["pay"])
        assert all(row[k] == s[k] for k in MONEY_KEYS) and row["units_filled"] == s["units_filled"]
    assert months[APRIL]["total"] > 0
    for empty in (f"{YEAR}-01", MAY, f"{YEAR}-12"):   # 일이 없던 달 · 주문은 있어도 앞으로 올 달
        assert months[empty] == {"month": empty, "closed": False, "total": 0, "net": 0,
                                 **{k: 0 for k in MONEY_KEYS}, "units_filled": 0.0}

    people = _people(data)
    gaga = people["가가"]
    march_gaga = next(p for p in march["people"] if p["worker_key"] == "가가")
    april_gaga = next(p for p in april["people"] if p["worker_key"] == "가가")
    assert gaga["months"] == {MONTH: march_gaga["total"], APRIL: april_gaga["total"]}
    assert gaga["total"] == march_gaga["total"] + april_gaga["total"]
    assert gaga["net"] == march_gaga["pay"] + april_gaga["pay"]
    assert gaga["units_filled"] == pytest.approx(march_gaga["units_filled"] + april_gaga["units_filled"])
    assert (gaga["pay_type"], people["나나"]["pay_type"], people["라라"]["pay_type"]) == \
           ("NONE", "WITHHOLD_3_3", "VAT_10")
    assert list(people["나나"]["months"]) == [MONTH]

    summary = data["summary"]
    assert summary["total"] == sum(m["total"] for m in data["months"]) == sum(p["total"] for p in data["people"])
    assert summary["net"] == sum(p["net"] for p in data["people"])
    assert all(summary[k] == sum(m[k] for m in data["months"]) for k in MONEY_KEYS)
    assert summary["units_filled"] == pytest.approx(march["summary"]["units_filled"] + april["summary"]["units_filled"])


def test_year_without_settings_is_empty(app, fakes):
    client, _ = _client(app)
    _order("하나", workers=("가가",))
    data = _year(client)
    assert data["people"] == [] and len(data["months"]) == 12
    assert all(m["total"] == 0 and m["closed"] is False for m in data["months"])
    assert data["summary"] == {"total": 0, "net": 0, **{k: 0 for k in MONEY_KEYS}, "units_filled": 0.0}


@pytest.mark.parametrize("role, team", DENIED)
def test_others_are_refused(app, fakes, role, team):
    client, _ = _client(app, role, team)
    resp = client.get(f"{URL}/year?year={YEAR}")
    assert resp.status_code == 403 and resp.get_json()["success"] is False


@pytest.mark.parametrize("year", ["31", "abcd", f"{YEAR}-03", "20311", "0999"])
def test_bad_year_is_400(app, fakes, year):
    client, _ = _client(app)
    resp = client.get(f"{URL}/year?year={year}")
    assert resp.status_code == 400 and resp.get_json()["success"] is False


def test_query_count_does_not_grow_with_orders(ctx):
    _, small = count_queries(lambda: _year(ctx.client))
    for i in range(12):
        _order(f"더{i}", day=f"{MONTH}-{10 + i:02d}", workers=("가가" if i % 2 else "나나",))
        _order(f"뒤{i}", day=f"{APRIL}-{1 + i:02d}", workers=("라라",))
    db_session.expire_all()
    data, large = count_queries(lambda: _year(ctx.client))
    assert _months(data)[APRIL]["total"] > 0
    assert small == large, (small, large)
