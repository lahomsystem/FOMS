"""생산 날짜 탭 화면을 실제로 그려 출고 탭 집계 · 사유 · 도면과 맞대기(사장님 2026-12-21 · 12-22).

* "생산 출고 탭 건수가 차이가 나" · "다른날도 다 알아 봐" — 보통 주문 · 재시공 · AS 를 섞어 날짜 띠 전부를 심고, 날마다 장 머리 숫자가 출고 탭 집계와 같은지.
* "사유를 다 넣어 줘야지 재시공, As 는 별도 섹션으로" · "각 각 재시공, as 도면이 따로" — 태블릿 · PC 화면의 묶음 제목 · 사유 글 · 도면 주소.
이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import copy
import datetime
import re
from pathlib import Path

import pytest
from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.production_home_days import PRODUCTION_HOME_STRIP_DAYS
from foms.services.shipment_read_model import compute_shipment_panel_aggregates
from models import Order, OrderAttachment, OrderScheduleDate
from tests.support.production_factory_seed import PC, TABLET, factory_user, set_cookies
from tests.support.production_open_home import HOME
from tests.support.production_part_claim_seed import login, make_order

DAYS = PRODUCTION_HOME_STRIP_DAYS  # 날짜 띠가 날마다 한 장씩 세우는 만큼(내일부터) — 그 뒤는 '그 뒤' 한 장으로 모인다


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", "1")


def _day(n: int) -> str:
    return (get_today_kst() + datetime.timedelta(days=n)).isoformat()


def _dates(oid: int, *pairs) -> int:
    """저장 때 일정 줄을 다시 짓는다 — 날짜 줄은 그 뒤에 바꿔 넣는다."""
    db_session.query(OrderScheduleDate).filter_by(order_id=oid).delete()
    for kind, n in pairs:
        db_session.add(OrderScheduleDate(order_id=oid, kind=kind, date=_day(n), source="beta_schedule"))
    db_session.commit()
    return oid


def _plain(*days: int) -> int:
    seed = make_order(1)
    order = db_session.get(Order, seed.id)
    sd = copy.deepcopy(order.structured_data)
    sd["schedule"] = {"construction": {"date": ",".join(_day(n) for n in days)}}
    order.structured_data = sd
    db_session.commit()
    return _dates(seed.id, *(("construction", n) for n in days))


def _extra(status: str, sd: dict, *pairs) -> int:
    order = Order(received_date=get_today_kst().isoformat(), customer_name="가상 손님", phone="010-0000-0000", address="Seoul",
                  product="식탁", status=status, is_erp_order=True, erp_stage_code="COMPLETED", structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return _dates(order.id, *pairs)


def _remake(*pairs, route="factory", files=()) -> int:
    cycle = {"cycle_id": "c1", "status": "TO_FACTORY", "route": route, "reason": "make", "note": "다리가 흔들려요", "items": [{"name": "식탁"}]}
    return _extra("ORDER_RECEIVED", {"remake": {"current_cycle_id": "c1", "cycles": [cycle]},
                                     "drawing_current_files": [{"key": k, "filename": "d.png"} for k in files]}, *pairs)


def _as(*pairs, ship=True) -> int:
    return _extra("AS_RECEIVED", {"shipment": {"as_content": "소파 다리 파손", **({"main_installers": ["고동일"]} if ship else {})}}, *pairs)


def _html(client, cookies, day: str) -> str:
    set_cookies(client, cookies)
    res = client.get(f"{HOME}?day={day}")
    assert res.status_code == 200
    return res.get_data(as_text=True)


def _pane(html: str, day: str) -> str:
    found = re.search(rf'<section[^>]*data-foms-home-daypane="{day}"[^>]*>', html)
    assert found, f"{day} 장이 없다"
    return html[found.end():].split("</section>", 1)[0]


def _count(pane: str, word: str) -> int:
    head = re.sub(r"<[^>]+>", "", pane[:pane.find("</h2>")])
    found = re.search(rf"(?<!\S){word} (\d+)", head)
    return int(found.group(1)) if found else 0


@pytest.mark.parametrize("cookies", [TABLET, PC], ids=["tablet", "pc"])
def test_every_day_head_equal_shipment_tab(client, cookies):
    for n in (1, 1, 1, 2, 4, 4, 5, 7, 8, 8, 10, 11):
        _plain(n)
    _remake(("remake_visit", 1), ("remake_visit", 6))
    _remake(("remake_visit", 9))
    _as(("construction", 1), ("construction", 5))
    _as(("construction", 11))
    _as(("as_visit", 2), ("as_visit", 3), ship=False)
    _as(("as_visit", 8), ship=False)
    start = get_today_kst() + datetime.timedelta(days=1)
    agg = compute_shipment_panel_aggregates(db_session.query(Order).all(), start, start + datetime.timedelta(days=DAYS - 1), {}, separate_map={})
    want = {_day(n): (agg["construction_counts"].get(_day(n), 0), agg["as_visit_counts"].get(_day(n), 0)) for n in range(1, DAYS + 1)}
    assert want[_day(1)] == (5, 0) and want[_day(2)] == (1, 1) and want[_day(6)] == (1, 0), want  # 시험 준비물이 맞는지
    login(client, factory_user("박반장", lead=True))
    got = {}
    for day in want:
        pane = _pane(_html(client, cookies, day), day)
        got[day] = (_count(pane, "출고"), _count(pane, "AS"))
    assert got == want


@pytest.mark.parametrize("cookies", [TABLET, PC], ids=["tablet", "pc"])
@pytest.mark.parametrize("key, days", [("recent", (-7, -3, -1, 0)), ("later", (DAYS + 1, DAYS + 3, 30))])
def test_past_week_and_later_panes_equal_shipment_tab(client, cookies, key, days):
    """날짜 띠 밖(지난 7일 · 그 뒤)도 같은 건수 — 재시공이 이 두 장에서 빠져 출고 탭보다 적었다(12-22 판정)."""
    remakes = [_remake(("remake_visit", n)) for n in days]
    for n in days:
        _plain(n)  # 보통 주문도 이 두 장에서 빠지면 안 된다
        _as(("construction", n))
        _as(("as_visit", n), ship=False)
    first, last = (datetime.date.fromisoformat(_day(n)) for n in (days[0], days[-1]))
    agg = compute_shipment_panel_aggregates(db_session.query(Order).all(), first, last, {}, separate_map={})
    want = tuple(sum(agg[k].values()) for k in ("construction_counts", "as_visit_counts"))
    assert want == (3 * len(days), len(days)), want  # 시험 준비물이 맞는지
    if key == "recent":  # 사장님 2026-12-23 "지난 7일 장에서 빼기" — AS 난 주문의 이미 지난 시공 줄만큼만 출고 탭보다 적다
        want = (want[0] - len(days), want[1])
    login(client, factory_user("박반장", lead=True))
    pane = _pane(_html(client, cookies, key), key)
    assert (_count(pane, "출고"), _count(pane, "AS")) == want
    assert all(f'data-foms-home-revisit="{oid}"' in pane for oid in remakes) and pane.count("다리가 흔들려요") >= len(days)


@pytest.mark.parametrize("cookies", [TABLET, PC], ids=["tablet", "pc"])
def test_orders_built_on_many_days_count_like_the_shipment_tab(client, cookies):
    """시공일이 여러 날인 주문 — 사장님 2026-12-22 "출고 탭과 똑같이 세기". 모아 보는 두 장도 시공하는 날마다 1건."""
    spans = [(-3, -1), (-1, 3), (0, 2, DAYS + 5), (DAYS + 9, DAYS + 11), (-7, DAYS + 1), (-9, -2)]
    for days in spans:
        _plain(*days)
    today = get_today_kst()
    login(client, factory_user("박반장", lead=True))
    for key, low, high in (("recent", -7, 0), ("later", DAYS + 1, 40), *((_day(n), n, n) for n in (2, 3))):
        agg = compute_shipment_panel_aggregates(db_session.query(Order).all(), today + datetime.timedelta(days=low),
                                                today + datetime.timedelta(days=high), {}, separate_map={})
        want = sum(agg["construction_counts"].values())
        assert want == sum(low <= n <= high for days in spans for n in days), key  # 시험 준비물이 맞는지
        assert _count(_pane(_html(client, cookies, key), key), "출고") == want, key


def test_more_slots_adds_only_the_days_the_first_panes_left_out():
    """모아 보는 두 장에서 빠진 날만 더하고, 첫 장(바로 가기 자리)은 그대로다."""
    from foms.services.production.ship_dates import more_slots, pane_slots

    today = get_today_kst()
    day = {n: today + datetime.timedelta(days=n) for n in (-3, -1, 4)}
    assert more_slots({"ship_days": [day[-3], day[-1]]}, today) == [("recent", day[-3], True)]
    row = {"ship_days": [day[-3], day[-1], day[4]]}
    assert more_slots(row, today) == [("recent", day[-3], False), ("recent", day[-1], True)]
    assert pane_slots(row, today) == [(day[4].isoformat(), day[4])]  # 바로 가기 · 카드 자리(첫 장)는 그대로


@pytest.mark.parametrize("cookies", [TABLET, PC], ids=["tablet", "pc"])
def test_remake_and_as_sections_show_reason_and_own_drawing(client, cookies):
    _plain(1)
    keep = _remake(("remake_visit", 1), files=("dw/keep.png",))
    fix = _remake(("remake_visit", 1), route="fix", files=("dw/fixed.png",))
    with_dw = _as(("construction", 1))
    without = _as(("construction", 1))
    db_session.add(OrderAttachment(order_id=with_dw, filename="as.png", file_type="image", category="as", as_kind="drawing",
                                   storage_key="as/office.png"))
    db_session.commit()
    login(client, factory_user("박반장", lead=True))
    pane = _pane(_html(client, cookies, _day(1)), _day(1))
    assert re.search(r'is-remake">재시공 2</h3>', pane) and re.search(r'is-asvisit">AS 2</h3>', pane)
    assert pane.index('is-remake">재시공') < pane.index('is-asvisit">AS')

    def row(oid: int) -> str:
        part = pane.split(f'data-foms-home-revisit="{oid}"', 1)[1]
        return part.split("data-foms-home-revisit=", 1)[0]

    for oid, label, key in ((keep, "도면 수정 없음", "dw/keep.png"), (fix, "고친 도면", "dw/fixed.png")):
        assert "제작 잘못" in row(oid) and "다리가 흔들려요" in row(oid)
        assert label in row(oid) and f'href="/api/files/view/{key}"' in row(oid) and "AS 도면" not in row(oid)
    assert "소파 다리 파손" in row(with_dw) and 'href="/api/files/view/as/office.png"' in row(with_dw)
    assert "소파 다리 파손" in row(without) and "AS 도면 없음" in row(without) and "/api/files/view/" not in row(without)


@pytest.mark.parametrize("cookies", [TABLET, PC], ids=["tablet", "pc"])
def test_reason_lines_stay_apart_and_money_never_shows(client, cookies):
    """사장님 2026-12-22 "as내역글이 다 붙어서 가독성이 떨어져" — 적은 줄마다 제 칸, 사이에 ' · ' 로 이어 붙이지 않는다. 돈 글은 접수 · 재시공 글에서도 빠진다."""
    asv = _extra("AS_RECEIVED", {"shipment": {"as_content": "서랍 레일 교체, 유상 AS비용 50,000원 입금 완료<br>도어 간격 편차<br>문짝 처짐 유상 5만원"}}, ("as_visit", 1))
    cycle = {"cycle_id": "c1", "status": "TO_FACTORY", "route": "factory", "reason": "make", "note": "상판 교체, 유상 70,000원 입금", "items": [{"name": "식탁"}]}
    remake = _extra("ORDER_RECEIVED", {"remake": {"current_cycle_id": "c1", "cycles": [cycle]}}, ("remake_visit", 1))
    login(client, factory_user("박반장", lead=True))
    pane = _pane(_html(client, cookies, _day(1)), _day(1))
    rows = {oid: pane.split(f'data-foms-home-revisit="{oid}"', 1)[1].split("data-foms-home-revisit=", 1)[0] for oid in (asv, remake)}
    for text in ("서랍 레일 교체", "도어 간격 편차", "문짝 처짐"):
        assert re.search(rf"<span[^>]*>{text}</span>", rows[asv]), text
    assert re.search(r"<span[^>]*>상판 교체</span>", rows[remake])
    assert not re.search(r"</span> · <span", rows[asv] + rows[remake])
    assert not re.search(r"입금|비용|유상|만원|0원", rows[asv] + rows[remake])


def test_reason_line_css_puts_each_line_on_its_own_row():
    css = (Path(__file__).resolve().parents[2] / "static/css/contexts/production/home.css").read_text(encoding="utf-8")
    assert re.search(r"\.fph-dr__why > span \{ display: block; \}", css)
