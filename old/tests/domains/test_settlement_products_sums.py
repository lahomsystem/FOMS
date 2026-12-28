"""정산 "제품별 매출" 탭의 돈 · 개수 셈, 조회 기간, 이름 표, 주소.

답은 숫자와 글자로 적는다. 제품명은 셈을 보려고 지은 이름이다.
"""
from __future__ import annotations

import datetime
from zoneinfo import ZoneInfo

import pytest
import time_machine
from sqlalchemy import update

from db import db_session
from foms.areas.settlement.service import product_rules as company_rules
from foms.core import company
from models import Order, PartnerOrg
from tests.domains.test_auth_finance import _login, _make_user
from tests.domains.test_settlement_aggregation import _link_channel, _seed_order
from tests.support.settlement_paths import aggregate_products, allocate

API_URL = "/api/settlement/products"
ENTRY_KEYS = [
    "expected", "expected_raw", "expected_items", "expected_orders",
    "actual", "actual_raw", "actual_items", "actual_orders",
    "general", "lahom", "naver", "series",
]  # noqa: FOMS1 — "lahom" 은 화면이 읽는 열쇠


def _items(*pairs, **extra) -> dict:
    """(품명, 단가) 쌍으로 품목 문서를 만든다."""
    return {"items": [{"product_name": name, "price": price} for name, price in pairs], **extra}


def _run(date_from: str | None = "2026-05-01", date_to: str | None = "2026-05-31", **kwargs):
    return aggregate_products(db_session, date_from=date_from, date_to=date_to, **kwargs)


def _numbers(entry: dict) -> tuple:
    """(예상, 예상 품목 금액, 예상 품목 수, 예상 주문 수), 실제도 같은 차례."""
    return tuple(entry[key] for key in ENTRY_KEYS[:4]), tuple(entry[key] for key in ENTRY_KEYS[4:8])


@pytest.mark.parametrize("total,weights,shares", [
    (6, [5, 1, 1], [4, 1, 1]),  # 4.28 · 0.85 · 0.85 → 남은 2원은 많이 버린 뒤의 두 자리
    (1, [1, 2], [0, 1]),        # 0.33 · 0.66 → 남은 1원은 뒷자리
    (3, [1], [3]),              # 비율의 합이 1이어도 나눈다
    # 소수 나눗셈으로는 1원 아래가 뭉개지는 큰 금액
    (12_345_678_901_234_567, [7, 2, 2],
     [7_856_341_118_967_452, 2_244_668_891_133_558, 2_244_668_891_133_557]),
])
def test_leftover_won_goes_to_the_largest_remainder(total, weights, shares):
    assert allocate(total, weights) == shares


def test_orders_with_odd_item_lists(app):
    """품목이 없거나 모양이 이상해도 출고가와 품목 수를 빠뜨리지 않는다."""
    # 단가 합 11(5+6) 로 100 을 나누면 45 · 55. 앞의 두 품목은 단가가 없어 0.
    _seed_order(completion="2026-05-14", sd={
        "items": [None, "장", {"product_name": 77, "price": 5}, {"price": 6}],
        "totals": {"items_total": 100}})
    _seed_order(completion="2026-05-15", sd={"items": [], "totals": {"items_total": 4000}})
    _seed_order(completion="2026-05-16", sd={"items": "장", "totals": {"items_total": 5000}})

    data = _run()

    # 미입력 예상 9055 = 55 + 4000 + 5000. 품목 없는 두 주문은 품목 금액 · 품목 수가 0.
    assert _numbers(data["period"]["PLACEHOLDER"]) == ((9055, 6, 3, 3), (9055, 6, 3, 3))
    assert _numbers(data["period"]["OTHER"]) == ((45, 5, 1, 1), (45, 5, 1, 1))
    assert _numbers(data["period"]["SWING"]) == ((0, 0, 0, 0), (0, 0, 0, 0))
    assert data["top_names"]["PLACEHOLDER"] == [["", 3]]
    assert data["unmapped_top"] == [["77", 1, 5]]
    assert (data["coverage"]["items_total"], data["coverage"]["items_other"]) == (4, 1)
    assert data["allocation_check"] == {"orders": 3, "sum_shipping": 9100, "sum_raw_items": 11}


def _seed_channels() -> None:
    """네이버 완료 · AS 접수 · 실측 단계 주문 하나씩. 한 주문에 같은 제품군이 두 줄씩 있다."""
    # 품목 3000 에서 300 을 깎아 2700 → 900 · 1800.
    naver = _seed_order(completion="2026-05-10", sd=_items(
        ("루나 붙박이장", 1000), ("루나 붙박이장", 2000), payment={"discount": "300"}))
    _link_channel(naver, channel="NAVER", external_id="PROD-SUMS-1")
    _seed_order(completion="2026-05-20", status="AS_RECEIVED", stage="AS_RECEIVED",
                sd=_items(("루나 붙박이장", 500)))
    # 품목합 900 을 1:2 로 → 300 · 600. 시공 전이라 '실제'에는 없다.
    _seed_order(completion="2026-05-21", status="MEASURE", stage="MEASURE", sd=_items(
        ("알수없는물건", 100), ("알수없는물건", 200), totals={"items_total": 900}))


def test_expected_actual_and_channel_shares(app):
    _seed_channels()

    data = _run()

    swing = data["period"]["SWING"]
    # 3200 = 2700 + 500. 품목 금액 3500, 품목 3개, 주문 2건. AS 접수도 '실제'다.
    assert _numbers(swing) == ((3200, 3500, 3, 2), (3200, 3500, 3, 2))
    assert swing["naver"] == {"expected": 2700, "actual": 2700}
    assert swing["lahom"] == {"expected": 2700, "actual": 2700}  # noqa: FOMS1
    assert swing["general"] == {"expected": 500, "actual": 500}
    assert swing["series"]["LUNA"] == {
        "expected": 3200, "actual": 3200, "expected_items": 3, "actual_items": 3}
    other = data["period"]["OTHER"]
    assert _numbers(other) == ((900, 300, 2, 1), (0, 0, 0, 0))
    may = data["trend"]["by_month"]["2026-05"]
    assert may["SWING"] == {"expected": 3200, "actual": 3200}
    assert may["OTHER"] == {"expected": 900, "actual": 0}
    assert data["top_names"]["SWING"] == [["루나 붙박이장", 3]]
    assert data["unmapped_top"] == [["알수없는물건", 2, 300]]
    # 기타 비율 = 기타 예상 900 / 전체 예상 4100
    assert data["coverage"] == {"items_total": 5, "items_other": 2, "revenue_other_share": 0.21951}
    assert data["allocation_check"] == {"orders": 3, "sum_shipping": 4100, "sum_raw_items": 3800}


def _seed_days() -> None:
    """날마다 금액의 자릿수가 달라, 합을 보면 어느 날이 들었는지 안다."""
    days = ("2025-12-30", "2025-12-31", "2026-05-10", "2026-05-11",
            "2026-05-13", "2026-05-14", "2026-12-31", "2027-01-01")
    for index, day in enumerate(days):
        _seed_order(completion=day, sd=_items(("붙박이장", 10 ** index)))


@pytest.mark.parametrize("date_from,date_to,total,first_month,by_month,selected", [
    # 366일. 2025-12-31 은 추이 열두 달 밖이어도 기간 합계에는 든다.
    ("2025-12-31", "2026-12-31", 1_111_110, "2026-01",
     {"2026-05": 111_100, "2026-12": 1_000_000}, 13),
    # 첫날 · 끝날을 넣고 세며, 같은 달이어도 기간 밖은 뺀다. 추이는 달 전체다.
    ("2026-05-11", "2026-05-13", 11_000, "2025-06",
     {"2025-12": 11, "2026-05": 111_100}, 1),
    # 추이는 시작일이 아니라 끝날의 달까지다.
    ("2026-05-14", "2026-06-10", 100_000, "2025-07",
     {"2025-12": 11, "2026-05": 111_100, "2026-06": 0}, 2),
])
def test_range_edges_and_trend_months(
    app, date_from, date_to, total, first_month, by_month, selected
):
    _seed_days()

    data = _run(date_from, date_to)

    assert data["range"] == {"date_from": date_from, "date_to": date_to}
    assert data["period"]["SWING"]["expected"] == total
    months = data["trend"]["months"]
    assert (len(months), months[0], months[-1]) == (12, first_month, date_to[:7])
    for month, amount in by_month.items():
        assert data["trend"]["by_month"][month]["SWING"]["expected"] == amount
    assert len(data["selected_months"]) == selected
    assert data["selected_months"][-1] == date_to[:7]


def test_name_tables_are_ranked_and_cut(app):
    """건수가 많은 차례, 같으면 이름 차례. 제품군마다 여덟 개, 기타 표는 서른 개까지."""
    # "물건30" 만 두 번(500 + 7). 나머지 서른 개는 이름 차례와 거꾸로 적는다.
    _seed_order(completion="2026-05-11", sd=_items(
        ("물건30", 500), ("물건30 ", 7),
        *[(f"물건{n:02d}", 10 + n) for n in reversed(range(30))]))

    data = _run()

    assert data["top_names"]["OTHER"] == [["물건30", 2]] + [[f"물건{n:02d}", 1] for n in range(7)]
    assert data["unmapped_top"] == (
        [["물건30", 2, 507]] + [[f"물건{n:02d}", 1, 10 + n] for n in range(29)])
    assert data["coverage"] == {"items_total": 32, "items_other": 32, "revenue_other_share": 1.0}


def test_empty_range_and_answer_order(app):
    data = _run("2030-01-01", "2030-01-02")

    assert list(data) == [
        "range", "families", "series", "period", "trend", "selected_months",
        "top_names", "unmapped_top", "coverage", "allocation_check",
    ]
    assert list(data["period"]["SWING"]) == ENTRY_KEYS
    assert data["selected_months"] == ["2030-01"]
    # 매출이 없으면 비율은 정수 0 이 아니라 0.0
    assert repr(data["coverage"]["revenue_other_share"]) == "0.0"


@pytest.mark.parametrize("utc_hour,first,last", [
    (14, "2026-11-01", "2026-11-30"),  # 한국 11-30 밤 11시
    (15, "2026-12-01", "2026-12-31"),  # 한국 12-01 0시. 시계가 UTC 인 서버는 아직 11-30
])
def test_default_range_is_this_month_in_korea(app, utc_hour, first, last):
    moment = datetime.datetime(2026, 11, 30, utc_hour, tzinfo=ZoneInfo("UTC"))
    with time_machine.travel(moment, tick=False):
        data = _run(None, None)

    assert data["range"] == {"date_from": first, "date_to": last}


@pytest.mark.parametrize("date_from,date_to,field", [
    ("2026-05-01", None, "date_to"),
    (None, "2026-05-31", "date_from"),
])
def test_one_sided_range_is_refused(app, date_from, date_to, field):
    with pytest.raises(ValueError) as caught:
        _run(date_from, date_to)

    assert str(caught.value) == f"{field} 은(는) 'YYYY-MM-DD' 형식의 실제 날짜여야 합니다: None"


def _seed_partner() -> int:
    """협력사 · 지운 · ERP 아닌 · 보통 주문 하나씩(100 ~ 400). 협력사 번호를 돌려준다."""
    org = PartnerOrg(name="시험협력사")
    db_session.add(org)
    db_session.commit()
    seeded = [_seed_order(completion="2026-05-10", sd=_items(("붙박이장", price)))
              for price in (100, 200, 300, 400)]
    partner, deleted, not_erp, _plain = [db_session.get(Order, order.id) for order in seeded]
    partner.partner_org_id = org.id
    deleted.status = "DELETED"
    not_erp.is_erp_order = False
    db_session.commit()
    return org.id


def test_only_live_erp_orders_of_the_chosen_partner(app):
    partner_id = _seed_partner()

    # 500 = 협력사 100 + 보통 400
    assert _run()["allocation_check"]["sum_shipping"] == 500
    assert _run(partner_org=str(partner_id))["allocation_check"]["sum_shipping"] == 100


def test_series_rules_do_not_leak_between_companies(monkeypatch):
    """다른 회사의 시리즈 · 슬라이딩 모델 표는 그 회사일 때만 쓴다. 회사 구분은 새 코드에만 있다."""
    other = company.Company(
        id=2, brand_keyword="가상", brand_label="가상", other_label="일반",
        series_rules=(("ALPHA", "알파", ("알파",)),), sliding_model_names=("알파",))
    monkeypatch.setitem(company._COMPANIES, 2, other)

    def read() -> tuple:
        names = ("알파1000", "로라 장", "스와니1200")
        return ([(company_rules.family(n), company_rules.series(n)) for n in names],
                company_rules.SERIES_CODES[0])

    token = company.company_id.set(2)
    try:
        inside = read()
    finally:
        company.company_id.reset(token)

    assert inside == ([("SLIDING", "ALPHA"), ("SWING", "BASIC"), ("OTHER", "BASIC")], "ALPHA")
    assert read() == ([("OTHER", "BASIC"), ("SWING", "LORA"), ("SLIDING", "SWANY")], "LORA")


def test_address_needs_the_settlement_team(client, app):
    response = client.get(API_URL)
    assert response.status_code == 302 and "/login" in response.headers["Location"]

    _login(client, _make_user(role="STAFF", team="CS"))
    response = client.get(API_URL)

    assert response.status_code == 403
    assert response.get_json()["error"] == "정산 대시보드 열람 권한이 없습니다."


@pytest.mark.parametrize("query,date_from,date_to", [
    ("date_from=&date_to=", "2026-05-01", "2026-05-31"),
    ("date_from=", "2026-05-01", "2026-05-31"),
    ("date_to=", "2026-05-01", "2026-05-31"),
    ("date_from=%202026-04-01%20&date_to=%202026-04-30%20", "2026-04-01", "2026-04-30"),
])
def test_address_reads_the_dates(client, app, query, date_from, date_to):
    # 로그인 쿠키도 붙든 시각에 만들어야 '앞날 쿠키'로 버려지지 않는다.
    with time_machine.travel(datetime.datetime(2026, 5, 15, 3, tzinfo=ZoneInfo("UTC")), tick=False):
        _login(client, _make_user(role="ADMIN", team=None))
        response = client.get(f"{API_URL}?{query}")

    assert response.status_code == 200
    assert response.get_json()["data"]["range"] == {"date_from": date_from, "date_to": date_to}


def test_address_filters_by_partner_and_explains_a_bad_range(client, app):
    partner_id = _seed_partner()
    _login(client, _make_user(role="ADMIN", team=None))
    month = f"{API_URL}?date_from=2026-05-01&date_to=2026-05-31"

    body = client.get(f"{month}&partner_org={partner_id}").get_json()
    assert body["data"]["allocation_check"]["sum_shipping"] == 100

    response = client.get(f"{API_URL}?date_from=2026-05-01&date_to=")
    assert response.status_code == 400
    assert response.get_json()["error"] == (
        "date_to 은(는) 'YYYY-MM-DD' 형식의 실제 날짜여야 합니다: None")


def test_address_fails_on_a_broken_schedule(client, app, monkeypatch):
    """일정 자리에 글자가 든 주문이 있으면 500 이다. 옛 동작 그대로다."""
    order_id = _seed_order().id
    # 저장할 때 일정을 읽는 리스너를 거치지 않고 표에 바로 넣는다.
    db_session.execute(
        update(Order).where(Order.id == order_id).values(structured_data={"schedule": "장"}))
    db_session.commit()
    _login(client, _make_user(role="ADMIN", team=None))
    monkeypatch.setitem(app.config, "PROPAGATE_EXCEPTIONS", False)

    assert client.get(API_URL).status_code == 500
