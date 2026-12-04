"""별도 시공 — 출고 화면 셈 · 표기(설계서 docs/specs/2026-12-03-separate-install-count_SPEC.md ② 단계 · §7 · §8.1 · §11).

견본(고른 날 = 내일, 이름 · 주소는 지어낸 것):
- 우리 둘(가짜우리A 9.0 · 가짜우리B 7.0) · 설정에 없는 이름 하나(처음보는가짜 5.0) · 같이 든 주문 하나(가짜우리A + 가짜행거외주,
  품목 둘 9.0 · 7.0 가운데 7.0 을 '별도 시공'으로 표시)
- 별도 셋 — 지방 상차(지방 주문 + 상차 예정일 오늘, 시공자 없음 6.0) · 협력사(가짜부산지사 10.0) · 외주(가짜행거외주 8.0)
- AS 하나(완료 + AS 방문, 시공자 가짜부산지사 — 답 "지금처럼 'AS n'", 배지만)

그래서 그날: 출고 4 · AS 1 · 별도 3 = 표 줄 8. 남은 자수 = 40 − (9 + 7 + 9 + 5) = 10(예전엔 40 − 61 → 0). 사람별 자수 =
우리 자수 ÷ 우리 이름 수(가짜우리A 9 + 9 = 18), 별도 이름은 건수만. 묶음 순서 = 우리 → 설정 밖 이름 → 맨 끝 '별도 시공'.
대조군: 별도 상자를 비우면(지방 상차만 남음) 협력사 · 외주 줄이 출고로 돌아온다 · 판정을 안 넘긴 집계는 지금과 같다.
"""
from __future__ import annotations

import datetime
import itertools
import json
import re

import pytest
from sqlalchemy import event
from werkzeug.security import generate_password_hash

from db import db_session, engine
from foms.services.common import dashboard_cache as dc
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY
from foms.services.shipment.separate_install import separate_map
from foms.services.shipment.tablet_day_sheet import build_tablet_day_sheet
from foms.services.shipment_read_model import compute_shipment_panel_aggregates
from models import Order, OrderScheduleDate, SystemSetting, User

URL = "/erp/shipment"
_seq = itertools.count(1)
UID_OUR = "00000000-0000-4000-8000-0000000000a1"
UID_SEP = "00000000-0000-4000-8000-0000000000b2"
SETTINGS = {
    "construction_workers": [{"name": "가짜우리A", "capacity": 20, "off_dates": []},
                             {"name": "가짜우리B", "capacity": 20, "off_dates": []}],
    "as_technicians": ["가짜AS기사"],
    "separate_installers": [{"name": "가짜부산지사", "kind": "partner"}, {"name": "가짜행거외주", "kind": "outsource"}],
}


@pytest.fixture(autouse=True)
def _reset_cache(monkeypatch):
    monkeypatch.delenv("REDIS_URL", raising=False)
    dc.reset_dashboard_cache_runtime_for_tests()
    yield
    dc.reset_dashboard_cache_runtime_for_tests()


def _d(n: int = 0) -> str:
    return (get_today_kst() + datetime.timedelta(days=n)).isoformat()


def _settings(value: dict | None = None) -> None:
    db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, setting_value=value or SETTINGS, version=1))
    db_session.commit()


def _item(width: str, uid: str | None = None) -> dict:
    it = {"product_name": "가짜장", "spec_width": width, "quantity": 1}
    if uid:
        it["uid"] = uid
    return it


def _order(customer: str, *, workers: list[str], items: list[dict] | None = None, stage: str = "CONSTRUCTION",
           status: str | None = None, cons: str | None = None, as_visit: str | None = None, regional: bool = False,
           loading: str | None = None, marks: list[str] | None = None) -> int:
    """일정 줄은 구조 자료에서 동기화된다(없으면 직접 넣는다). 시공일 기본 = 내일."""
    cons = _d(1) if cons is None and not as_visit else cons
    schedule: dict = {}
    if cons:
        schedule["construction"] = {"date": cons, "time": "오전"}
    if as_visit:
        schedule["as_visit"] = {"date": as_visit, "type": "AS"}
    shipment: dict = {"construction_workers": workers}
    if marks is not None:
        shipment["separate_items"] = marks
    sd = {
        "parties": {"manager": {"name": "가짜영업"}, "customer": {"name": customer}, "orderer": {"name": "가짜대리점"}},
        "workflow": {"stage": stage},
        "items": items if items is not None else [_item("2700")],
        "site": {"address_full": "가짜시 가짜구 별도로 1"},
        "schedule": schedule,
        "shipment": shipment,
    }
    order = Order(received_date=_d(), customer_name=customer, phone="010-0000-0000", address="가짜시 가짜구 별도로 1",
                  product="가짜장", status=status or stage, manager_name="가짜영업", is_erp_order=True,
                  structured_data=sd, erp_stage_code=stage, is_regional=regional, shipping_scheduled_date=loading)
    db_session.add(order)
    db_session.flush()
    have = {(k, str(d)) for k, d in db_session.query(OrderScheduleDate.kind, OrderScheduleDate.date)
            .filter(OrderScheduleDate.order_id == order.id)}
    for kind, day in (("construction", cons), ("as_visit", as_visit)):
        if day and (kind, day) not in have:
            db_session.add(OrderScheduleDate(order_id=order.id, kind=kind, date=day, source="beta_schedule"))
    db_session.commit()
    return order.id


def _seed() -> dict[str, int]:
    _settings()
    return {
        "our_a": _order("가짜우리하나", workers=["가짜우리A"], items=[_item("2700")]),
        "our_b": _order("가짜우리둘", workers=["가짜우리B"], items=[_item("2100")]),
        "unknown": _order("가짜모름", workers=["처음보는가짜"], items=[_item("1500")]),
        "mixed": _order("가짜같이", workers=["가짜우리A", "가짜행거외주"],
                        items=[_item("2700", UID_OUR), _item("2100", UID_SEP)], marks=[UID_SEP]),
        "load": _order("가짜지방상차", workers=[], items=[_item("1800")], regional=True, loading=_d(0)),
        "partner": _order("가짜협력사", workers=["가짜부산지사"], items=[_item("3000")]),
        "outsource": _order("가짜외주", workers=["가짜행거외주"], items=[_item("2400")]),
        "as": _order("가짜AS", workers=["가짜부산지사"], stage="COMPLETED", status="AS_RECEIVED", as_visit=_d(1)),
    }


def _login(client, monkeypatch, *, tablet: bool = False, team: str = "CS") -> User:
    n = next(_seq)
    user = User(username=f"sepcount_{n}", password=generate_password_hash("x"), role="ADMIN", team=team,
                name=f"가짜관리{n}", is_active=True)
    db_session.add(user)
    db_session.commit()
    if tablet:
        monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
        monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user.id))
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    return user


def _cut(body: str, start: str, end: str) -> str:
    i = body.index(start)
    return body[i:body.index(end, i)]


def _pc_rows(html: str) -> list[tuple[int, int, str]]:
    """PC 출고 표 줄 (주문 번호, AS 줄인가, data-card) — 화면 순서."""
    return [(int(i), int(a), c) for i, c, a in re.findall(
        r'<tr id="shipment-row-(\d+)"[^>]*?data-card="([^"]*)"[^>]*?data-as="(\d)"', html, flags=re.S)]


def _numbers(html: str, day: str) -> dict:
    pc = _cut(html, f'<a id="date-{day}"', "</a>")
    out = {
        "pc": (int(re.search(r'erp-scheduler-count">(\d+)<', pc).group(1)),
               int(m.group(1)) if (m := re.search(r'erp-scheduler-count-as">AS (\d+)<', pc)) else 0,
               int(m.group(1)) if (m := re.search(r'erp-scheduler-count-separate">별도 (\d+)<', pc)) else 0),
        "tab": re.sub(r"<[^>]+>", "", re.search(r"<em>(.*?)</em>", _cut(html, f'data-ship-day="{day}"', "</a>")).group(1)),
    }
    if f'data-shipment-date-chip="{day}"' in html:
        chip = _cut(html, f'data-shipment-date-chip="{day}"', "</a>")
        out["phone"] = re.sub(r"<[^>]+>", "", re.search(r'erp-shipment-mobile-date-chip__count">(.*?)</span>\n', chip).group(1))
    return out


def _remaining(html: str, day: str) -> str:
    """'날짜별 잔여 시공' 줄의 자수 딱지 글."""
    row = _cut(html, f'<span class="remaining-panel-date">{day}</span>', "</tr>")
    return re.search(r"자수 ([\d.]+)<", row).group(1)


# ── 날짜 숫자 · 맞춤 규칙 ─────────────────────────────────────────────────────────

def test_day_numbers_on_pc_tablet_and_phone_add_up_to_table_rows(app, client, monkeypatch) -> None:
    ids = _seed()
    _login(client, monkeypatch, tablet=True)  # 한 응답에 PC 표 · 태블릿 위 줄 · 폰 칩
    html = client.get(f"{URL}?date={_d(1)}").get_data(as_text=True)
    nums = _numbers(html, _d(1))
    assert nums["pc"] == (4, 1, 3)
    assert nums["tab"] == "4 · AS 1 · 별도 3" and nums["phone"] == "4 · AS 1 · 별도 3"
    rows = _pc_rows(html)
    assert len(rows) == sum(nums["pc"]) == 8  # 출고 + AS + 별도 = 그날 표 줄 수
    assert sum(1 for _i, _a, card in rows if "sep" in card.split()) == 3
    assert sum(a for _i, a, _c in rows) == 1
    assert 'class="foms-ship-days has-as has-sep"' in html
    assert '<span class="foms-ship-day__sep">별도 3</span>' in html
    assert '<span class="erp-shipment-mobile-date-chip__sep">별도 3</span>' in html
    # 대조군: 별도가 없는 날은 지금 모양 그대로(오늘 = 0건)
    other = _numbers(html, _d(0))
    assert other["tab"] == "0건" and other["phone"] == "0" and other["pc"] == (0, 0, 0)
    assert set(ids) >= {"load", "partner", "outsource"}


def test_remaining_units_subtract_only_our_units(app, client, monkeypatch) -> None:
    """남은 자수 = 40 − (우리 9 + 7 + 같이 든 주문 우리 품목 9 + 설정 밖 이름 5) = 10. 인원은 설정 시공자만(둘 다 배정 → 0)."""
    _seed()
    _login(client, monkeypatch)
    html = client.get(f"{URL}?date={_d(1)}").get_data(as_text=True)
    assert _remaining(html, _d(1)) == "10.0"
    row = _cut(html, f'<span class="remaining-panel-date">{_d(1)}</span>', "</tr>")
    assert "인원 0<" in row


def test_empty_separate_box_keeps_only_regional_loading(app, client, monkeypatch) -> None:
    """대조군: 별도 상자가 비면 협력사 · 외주 이름은 우리 이름(설정에 없는 이름) — 지방 상차만 별도(저절로)."""
    _seed()
    setting = db_session.query(SystemSetting).filter_by(setting_key=ERP_SHIPMENT_SETTINGS_KEY).one()
    setting.setting_value = {**SETTINGS, "separate_installers": []}
    db_session.commit()
    _login(client, monkeypatch)
    html = client.get(f"{URL}?date={_d(1)}").get_data(as_text=True)
    assert _numbers(html, _d(1))["pc"] == (6, 1, 1)
    assert len(_pc_rows(html)) == 8


# ── PC 표 묶음 · 표시 ────────────────────────────────────────────────────────────

def test_separate_group_is_last_with_header_and_badges(app, client, monkeypatch) -> None:
    ids = _seed()
    _login(client, monkeypatch)
    html = client.get(f"{URL}?date={_d(1)}").get_data(as_text=True)
    order = [i for i, _a, _c in _pc_rows(html)]
    # 우리 묶음(가짜우리A: 일반 → 같이 든 주문) → 가짜우리B → 설정 밖 이름 묶음(AS 줄 포함) → 맨 끝 별도 셋
    assert order[:3] == [ids["our_a"], ids["mixed"], ids["our_b"]]
    assert set(order[-3:]) == {ids["load"], ids["partner"], ids["outsource"]}
    assert ids["as"] in order[3:5] and ids["unknown"] in order[3:5]
    assert "별도 시공 3건 · 건수 제외 · 합계 24.0자" in html  # 6.0 + 10.0 + 8.0 — 틈 줄 글(화면)
    head = _cut(html, 'data-ship-sep-head', "</tr>")  # 이미지 저장이 읽는 묶음 머리(잔여 · 배정 필요 없음)
    assert "별도 시공 3건 · 건수 제외" in head and "합계 24.0자" in head and "잔여" not in head and "배정 필요" not in head
    load_row = _cut(html, f'id="shipment-row-{ids["load"]}"', "</tr>")
    assert '<span class="ship-sep-kb" data-sep-kind="load">지방 상차</span>' in load_row
    assert f'<span class="ship-sep-load">상차 {int(_d(0)[5:7])}/{int(_d(0)[8:10])}</span>' in load_row
    assert "＋ 시공자" not in load_row  # 지방 상차 줄은 시공자를 넣을 일이 없다
    assert 'data-sep-kind="partner">협력사 시공<' in _cut(html, f'id="shipment-row-{ids["partner"]}"', "</tr>")
    assert 'data-sep-kind="outsource">외주 시공<' in _cut(html, f'id="shipment-row-{ids["outsource"]}"', "</tr>")
    mixed = _cut(html, f'id="shipment-row-{ids["mixed"]}"', "</tr>")
    assert 'data-sep-kind="outsource">외주 시공<' in mixed and "품목 나누기 필요" not in mixed
    assert 'data-card="last' in mixed  # 같이 든 주문 = 첫 우리 이름(가짜우리A) 카드의 둘째 줄
    as_row = _cut(html, f'id="shipment-row-{ids["as"]}"', "</tr>")
    assert 'data-as="1"' in as_row and 'data-sep-kind="partner"' in as_row and "shipment-row--sep" not in as_row
    unknown = _cut(html, f'id="shipment-row-{ids["unknown"]}"', "</tr>")
    assert "설정에 없는 이름" in unknown and "is-unknown" in unknown
    # 화면에 기계 말(종류 열쇠)이 글로 나가지 않는다
    assert ">load<" not in html and ">partner<" not in html and ">outsource<" not in html


def test_unassigned_pill_skips_regional_loading_rows(app, client, monkeypatch) -> None:
    """'시공자 없음 n' — 지방 상차 줄은 시공자를 넣을 일이 없어 빠진다. 대조군: 시공자 없는 우리 줄은 그대로 센다."""
    _seed()
    _login(client, monkeypatch, tablet=True)
    html = client.get(f"{URL}?date={_d(1)}").get_data(as_text=True)
    assert "foms-ship-pcbar__miss" not in html
    _order("가짜빈시공자", workers=[])
    dc.reset_dashboard_cache_runtime_for_tests()
    html = client.get(f"{URL}?date={_d(1)}").get_data(as_text=True)
    assert '<span class="foms-ship-pcbar__miss">시공자 없음 1</span>' in html


def test_mixed_order_without_marks_shows_item_marks_needed(app, client, monkeypatch) -> None:
    """같이 든 주문인데 품목 표시가 없다 — 자수는 전부 우리 것으로 세고 줄에 '품목 나누기 필요'(답 §2.1-3 · 제품별 시공자 §2.3-13 글)."""
    _settings()
    oid = _order("가짜표시없음", workers=["가짜우리B", "가짜부산지사"], items=[_item("2700"), _item("2100")])
    _login(client, monkeypatch)
    html = client.get(f"{URL}?date={_d(1)}").get_data(as_text=True)
    row = _cut(html, f'id="shipment-row-{oid}"', "</tr>")
    assert '<span class="ship-sep-note ship-sep-note--marks" data-ship-img-skip>품목 나누기 필요</span>' in row  # 그림에선 뺀다(③)
    assert _remaining(html, _d(1)) == "24.0"  # 40 − 16(전부 우리 것)
    assert _numbers(html, _d(1))["pc"] == (1, 0, 0)


def test_tablet_day_sheet_people_units_and_group_order(app, client, monkeypatch) -> None:
    """이름판 자료(data-ship-people) — 사람별 자수 = 우리 자수 ÷ 우리 이름 수, 별도 이름은 건수만. 태블릿 표도 맨 끝 별도 카드."""
    _seed()
    _login(client, monkeypatch, tablet=True)
    html = client.get(f"{URL}?date={_d(1)}").get_data(as_text=True)
    people = {p["name"]: p for p in json.loads(re.search(r"data-ship-people='([^']*)'", html).group(1))}
    assert (people["가짜우리A"]["count"], people["가짜우리A"]["units"]) == (2, 18.0)
    assert (people["가짜우리B"]["count"], people["가짜우리B"]["units"]) == (1, 7.0)
    assert (people["가짜행거외주"]["count"], people["가짜행거외주"]["units"]) == (2, 0.0)
    assert (people["가짜부산지사"]["count"], people["가짜부산지사"]["units"]) == (2, 0.0)
    assert people["처음보는가짜"]["units"] == 5.0
    grid = _cut(html, 'id="foms-tablet-ship-grid"', 'class="foms-tablet-shipgrid__addas"')
    labels = re.findall(r'class="foms-tablet-shipgrid__lbl[^"]*">([^<]*)<', grid)
    assert labels[-1] == "별도 시공 3건 · 건수 제외 · 합계 24.0자"
    assert grid.rindex("foms-tablet-shipgrid__card--sep") > grid.rindex("foms-tablet-shipgrid__card\"")


def test_phone_cards_show_teal_border_badges_and_split_units(app, client, monkeypatch) -> None:
    ids = _seed()
    _login(client, monkeypatch, tablet=True)  # 모바일 셸 켬 · 창 쿠키 없음 = 폰 카드 표면도 그린다(안전 폴백)
    html = client.get(f"{URL}?date={_d(1)}").get_data(as_text=True)
    cards = html.split('class="erp-shipment-mobile-card erp-shipment-mobile-card--with-detail')[1:]
    by_id = {int(re.search(r'data-order-id="(\d+)"', c).group(1)): c for c in cards}
    assert by_id[ids["outsource"]].startswith(" erp-shipment-mobile-card--sep")
    assert 'data-sep-kind="outsource">외주 시공<' in by_id[ids["outsource"]]
    assert "erp-shipment-mobile-card--sep" not in by_id[ids["our_a"]][:120]
    assert "(우리 9.0 · 별도 7.0)" in by_id[ids["mixed"]]


def test_range_view_uses_span_judgement(app, client, monkeypatch) -> None:
    """기간 보기(하루가 아닌 표) — 이름 판정은 같고, 지방 상차는 보이는 날 가운데 상차일에 놓인 시공일이 있으면 별도(§4.2 끝 제안)."""
    _settings()
    load = _order("가짜기간지방", workers=["가짜우리A"], items=[_item("1800")], regional=True, loading=_d(0), cons=_d(2))
    ours = _order("가짜기간우리", workers=["가짜우리B"], items=[_item("2100")], cons=_d(1))
    _login(client, monkeypatch)
    html = client.get(f"{URL}?date_from={_d(1)}&date_to={_d(3)}").get_data(as_text=True)
    assert "shipment-row--sep" in _cut(html, f'id="shipment-row-{load}"', ">")
    assert "shipment-row--sep" not in _cut(html, f'id="shipment-row-{ours}"', ">")
    assert "별도 시공 1건 · 건수 제외 · 합계 6.0자" in html
    # 대조군: 상차일만 보이고 시공일은 안 보이는 기간이면(그 주문은 줄에 안 뜬다) 별도 묶음이 없다
    html = client.get(f"{URL}?date_from={_d(0)}&date_to={_d(1)}").get_data(as_text=True)
    assert "별도 시공 1건" not in html


# ── 집계 함수 · 다른 부르는 곳 ─────────────────────────────────────────────────────

def _loaded(*ids: int) -> list[Order]:
    by_id = {o.id: o for o in db_session.query(Order).filter(Order.id.in_(ids))}
    return [by_id[i] for i in ids]


def test_aggregates_with_and_without_separate_map(app) -> None:
    ids = _seed()
    today = get_today_kst()
    orders = _loaded(*ids.values())
    workers = {"가짜우리a": SETTINGS["construction_workers"][0], "가짜우리b": SETTINGS["construction_workers"][1]}
    end = today + datetime.timedelta(days=14)
    agg = compute_shipment_panel_aggregates(orders, today, end, workers, separate_map=separate_map(SETTINGS))
    assert (agg["construction_counts"], agg["separate_counts"]) == ({_d(1): 4}, {_d(1): 3})
    assert agg["spec_units_by_date"] == {_d(1): pytest.approx(30.0)}
    assert agg["assigned_workers_by_date"] == {_d(1): ["가짜우리a", "가짜우리b"]}
    # 판정 지도를 안 넘기면(프리랜서 달력 등) 지금과 같은 결과
    old = compute_shipment_panel_aggregates(orders, today, end, workers)
    assert (old["construction_counts"], old["separate_counts"]) == ({_d(1): 7}, {})
    assert old["spec_units_by_date"] == {_d(1): pytest.approx(61.0)}


def test_day_sheet_without_separate_flag_is_unchanged(app) -> None:
    """시공 탭 · 협력사 출고 탭은 새 인자를 안 넘긴다 — 줄에 판정이 붙어 있어도 지금과 같은 묶음 · 자수."""
    ids = _seed()
    orders = _loaded(ids["mixed"], ids["outsource"], ids["load"])
    for o in orders:
        o.shipment_separate = None
    sheet = build_tablet_day_sheet(orders, SETTINGS["construction_workers"], _d(1))
    assert [g["key"] for g in sheet["groups"]] == ["", "가짜우리A", "가짜행거외주"]
    assert all("separate" not in g for g in sheet["groups"]) and sheet["unassigned"] == 1
    people = {p["name"]: p["units"] for p in sheet["people"]}
    assert people["가짜우리A"] == pytest.approx(8.0) and people["가짜행거외주"] == pytest.approx(16.0)


# ── 쿼리 · 캐시 ────────────────────────────────────────────────────────────────

def test_row_columns_carry_regional_fields() -> None:
    from foms.web.shipment.dashboard import _SHIPMENT_ROW_COLUMNS

    keys = {c.key for c in _SHIPMENT_ROW_COLUMNS}
    assert {"is_regional", "shipping_scheduled_date"} <= keys


def test_route_query_count_does_not_grow_with_separate_rows(app, client, monkeypatch) -> None:
    """별도 줄 · 지방 주문이 늘어도 쿼리 수 그대로 — 판정은 이미 읽은 칸만 쓴다(지연 칸 읽기 0)."""
    _seed()
    _login(client, monkeypatch)
    client.get(f"{URL}?date={_d(1)}")

    def _count() -> int:
        dc.reset_dashboard_cache_runtime_for_tests()
        db_session.expire_all()
        seen: list[str] = []

        def _on(_c, _cur, statement, *_a) -> None:
            seen.append(statement)

        event.listen(engine, "before_cursor_execute", _on)
        try:
            assert client.get(f"{URL}?date={_d(1)}").status_code == 200
        finally:
            event.remove(engine, "before_cursor_execute", _on)
        return len(seen)

    small = _count()
    for i in range(4):
        _order(f"가짜더지방{i}", workers=["가짜우리A"], regional=True, loading=_d(0))
        _order(f"가짜더외주{i}", workers=["가짜행거외주"])
        _order(f"가짜더같이{i}", workers=["가짜우리B", "가짜부산지사"])
    assert _count() == small


class _FakeRedis:
    """출고 캐시 묶음이 실제로 남는지 보려는 사전 Redis(get · set · setex · 묶음 지우기만)."""

    def __init__(self) -> None:
        self.store: dict[str, str] = {}

    def ping(self) -> bool:
        return True

    def get(self, key):
        return self.store.get(key)

    def set(self, key, value, nx=False, ex=None):
        if nx and key in self.store:
            return False
        self.store[key] = value
        return True

    def setex(self, key, _ttl, value):
        self.store[key] = value

    def delete(self, *keys):
        return sum(1 for k in keys if self.store.pop(k, None) is not None)

    unlink = delete

    def scan_iter(self, match: str, count: int = 500):
        import fnmatch

        yield from [k for k in list(self.store) if fnmatch.fnmatch(k, match)]


def _cache_on(monkeypatch) -> _FakeRedis:
    fake = _FakeRedis()
    monkeypatch.setenv("REDIS_URL", "redis://fake:6379/0")
    monkeypatch.setenv("FOMS_DASHBOARD_MICRO_CACHE_ENABLED", "yes")
    monkeypatch.setattr(dc, "get_dashboard_redis", lambda: fake)
    return fake


def test_worker_save_clears_shipment_cache_so_numbers_update_at_once(app, client, monkeypatch) -> None:
    """시공자 저장 API 가 출고 캐시 묶음을 비운다 — 별도 이름을 넣으면 날짜 숫자가 바로 "n · 별도 1"(설계서 §6 끝).

    캐시를 켠 채(사전 Redis) 본다. 대조군: 비우는 도우미를 막으면 저장 뒤에도 옛 숫자가 남는다(캐시가 실제로 걸려 있다는 증거).
    """
    ids = _seed()
    _login(client, monkeypatch)
    fake = _cache_on(monkeypatch)
    before = _numbers(client.get(f"{URL}?date={_d(1)}").get_data(as_text=True), _d(1))["pc"]
    assert before == (4, 1, 3) and any(":shipment:" in k for k in fake.store)
    res = client.post(f"/api/erp/shipment/update/{ids['our_b']}", json={"construction_workers": ["가짜행거외주"]},
                      headers={"X-Requested-With": "XMLHttpRequest"})
    assert res.status_code == 200 and res.get_json()["success"] is True
    after = _numbers(client.get(f"{URL}?date={_d(1)}").get_data(as_text=True), _d(1))["pc"]
    assert after == (3, 1, 4)
    # 대조군: 출고 묶음 비우기를 막으면 다음 저장 뒤에도 캐시의 옛 숫자(3 · 1 · 4)가 그대로다
    import foms.api.shipment.settings as shipment_settings_api

    monkeypatch.setattr(shipment_settings_api, "_invalidate_shipment_after_workers", lambda _order: None)
    res = client.post(f"/api/erp/shipment/update/{ids['our_a']}", json={"construction_workers": ["가짜부산지사"]},
                      headers={"X-Requested-With": "XMLHttpRequest"})
    assert res.status_code == 200
    assert _numbers(client.get(f"{URL}?date={_d(1)}").get_data(as_text=True), _d(1))["pc"] == (3, 1, 4)


def test_time_only_save_does_not_clear_shipment_cache(app, client, monkeypatch) -> None:
    """시공시간만 바꾸면 출고 묶음을 비우지 않는다(칸 저장 길과 같은 범위 — 시공자 · 품목 별도 표시만)."""
    ids = _seed()
    _login(client, monkeypatch)
    calls: list[tuple] = []
    monkeypatch.setattr(dc, "invalidate_order_dashboard_families", lambda *a, **k: calls.append(a) or 0)
    res = client.post(f"/api/erp/shipment/update/{ids['our_a']}", json={"construction_time": "오후 1시"},
                      headers={"X-Requested-With": "XMLHttpRequest"})
    assert res.status_code == 200 and calls == []
    res = client.post(f"/api/erp/shipment/update/{ids['our_a']}", json={"construction_workers": ["가짜우리B"]},
                      headers={"X-Requested-With": "XMLHttpRequest"})
    assert res.status_code == 200 and len(calls) == 1
