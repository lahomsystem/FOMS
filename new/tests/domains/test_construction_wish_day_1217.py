"""시공 탭에 협력사 희망 시공일 보이기(사장님 2026-12-17) + 단계와 상관없이 출고팀이 잡은 일정 보이기.

협력사 주문은 우리 시공일 줄이 없고 ``partner_intake.requested_construction.date`` 만 있을 수 있다. 출고 탭은 그 날에
세는데 시공 탭은 일정 줄만 읽어 '이 날은 시공이 없습니다' 가 떴다. 폰 주간 수 · 카드 · 다음 일정과 태블릿 첫 화면이
같은 희망일 갈래를 읽고 줄에 '희망' 배지를 단다. 시공일이 생기면 시공일 날에만 나온다.
"""
from __future__ import annotations

import datetime
import itertools
from types import SimpleNamespace

import pytest

from db import db_session
from foms.services.construction import phone_home as ph
from foms.services.construction import tablet_first as tf
from models import Order, OrderScheduleDate, PartnerOrg
from tests.domains.test_auth_finance import _make_user

TODAY = datetime.date(2026, 12, 9)  # 수요일
_seq = itertools.count(1)
WORKERS = [{"name": "최우진", "capacity": 10, "off_dates": []}]


def _d(n: int) -> str:
    return (TODAY + datetime.timedelta(days=n)).isoformat()


@pytest.fixture()
def db(app):
    yield db_session


def _admin():
    u = _make_user("ADMIN", "CS")
    return SimpleNamespace(id=u.id, username=u.username, name=u.name, role="ADMIN", team="CS")


def _partner() -> int:
    org = PartnerOrg(name=f"희망협력사{next(_seq)}")
    db_session.add(org)
    db_session.commit()
    return org.id


def _wish_order(name: str, *, wish: str, time: str = "", stage: str = "PRODUCTION", build: str | None = None) -> int:
    """협력사 주문 — 희망일만 있고(``build`` 가 있으면 우리 시공일도 있다)."""
    sd = {
        "parties": {"customer": {"name": name, "phone": "010-1234-5678"}, "manager": {"name": "가짜영업"}},
        "workflow": {"stage": stage},
        "items": [{"product_name": "붙박이장", "spec_width": "3000", "quantity": 1}],
        "site": {"address_full": "경기도 성남시 분당구 정자동"},
        "schedule": {"construction": {"date": build, "time": ""}} if build else {},
        "partner_intake": {"requested_construction": {"date": wish, "time": time}},
        "shipment": {"construction_workers": []},
    }
    order = Order(received_date=_d(-5), customer_name=name, phone="010-0000-0000", address="경기도 성남시", product="장",
                  status=stage, manager_name="가짜영업", is_erp_order=True, structured_data=sd, erp_stage_code=stage,
                  partner_org_id=_partner(), erp_construction_date=build)
    db_session.add(order)
    db_session.flush()
    if build:
        db_session.add(OrderScheduleDate(order_id=order.id, kind="construction", date=build, source="beta_schedule"))
    db_session.commit()
    return order.id


def _plain_order(name: str, *, day: str, stage: str) -> int:
    sd = {
        "parties": {"customer": {"name": name, "phone": "010-1234-5678"}, "manager": {"name": "가짜영업"}},
        "workflow": {"stage": stage},
        "items": [{"product_name": "붙박이장", "spec_width": "3000", "quantity": 1}],
        "site": {"address_full": "경기도 성남시 분당구 정자동"},
        "schedule": {"construction": {"date": day, "time": ""}},
        "shipment": {"construction_workers": []},
    }
    order = Order(received_date=_d(-5), customer_name=name, phone="010-0000-0000", address="경기도 성남시", product="장",
                  status=stage, manager_name="가짜영업", is_erp_order=True, structured_data=sd, erp_stage_code=stage,
                  erp_construction_date=day)
    db_session.add(order)
    db_session.flush()
    db_session.add(OrderScheduleDate(order_id=order.id, kind="construction", date=day, source="beta_schedule"))
    db_session.commit()
    return order.id


def _home(user=None, **kw):
    return ph.build_phone_home(db_session, user=user or _admin(), mine_only=False, today=TODAY, **kw)


def _tablet(**kw):
    return tf.build_tablet_first(db_session, user=_admin(), mine_only=False, worker_settings=WORKERS, today=TODAY, **kw)


def _tablet_rows(result) -> dict[int, dict]:
    return {r["id"]: r for s in result["sections"] for g in s["groups"] for r in g["rows"]}


def _week_count(result, day: str) -> int:
    return next(d["total"] for d in result["week"]["days"] if d["date"] == day)


def test_wish_day_shows_in_week_cards_and_tablet_with_wish_badge(db) -> None:
    """(a) 시공일 없는 협력사 주문 + 희망일 D → 그날 주간 수 1 · 카드 1 · 희망 표시, 태블릿 첫 화면도 같다."""
    oid = _wish_order("희망고객", wish=_d(1), time="오후")
    home = _home(selected=_d(1))
    assert _week_count(home, _d(1)) == 1
    assert [c["id"] for c in home["cards"]] == [oid]
    card = home["cards"][0]
    assert card["is_wish"] is True
    assert card["time_text"] == "오후"  # 희망 시간이 시간 글(예정)로 나온다
    assert card["stage"] == "생산중" and card["phase"] == "production" and card["start_blocked"] is True
    tab = _tablet(selected=_d(1))
    assert tab["selected_count"] == 1
    row = _tablet_rows(tab)[oid]
    assert row["is_wish"] is True and row["time_text"] == "오후" and row["time_plan"] is True


def test_wish_row_with_clock_time_sorts_by_wish_time(db) -> None:
    """희망 줄의 정렬 키도 희망 시간이다 — 시각 글이 있으면 그 시각 순."""
    late = _wish_order("늦은희망", wish=_d(1), time="15:00")
    early = _wish_order("이른희망", wish=_d(1), time="09:30")
    cards = _home(selected=_d(1))["cards"]
    assert [c["id"] for c in cards] == [early, late]


def test_wish_day_gives_way_when_our_construction_day_exists(db) -> None:
    """(b) 같은 주문에 시공일 줄이 생기면 희망일 날에서 빠지고 시공일 날에만 나온다(희망 표시도 없다)."""
    oid = _wish_order("확정고객", wish=_d(1))
    assert _week_count(_home(selected=_d(1)), _d(1)) == 1
    order = db.get(Order, oid)
    order.erp_construction_date = _d(3)
    db.add(OrderScheduleDate(order_id=oid, kind="construction", date=_d(3), source="beta_schedule"))
    db.commit()
    home = _home(selected=_d(1))
    assert _week_count(home, _d(1)) == 0 and home["cards"] == []
    assert _week_count(home, _d(3)) == 1
    card = _home(selected=_d(3))["cards"][0]
    assert card["id"] == oid and card["is_wish"] is False
    tab1 = _tablet(selected=_d(1))  # 빈 날은 다음 날 미리보기가 붙으므로 날짜 칸으로 본다
    assert tab1["selected_count"] == 0 and next(d for d in tab1["days"] if d["date"] == _d(1))["count"] == 0
    assert {s["date"] for s in tab1["sections"]} <= {_d(3)}
    tab3 = _tablet(selected=_d(3))
    assert tab3["selected_count"] == 1 and _tablet_rows(tab3)[oid]["is_wish"] is False


def test_wish_day_dropped_for_finished_stage(db) -> None:
    """(c) 시공을 마친 단계(완료)면 희망일 날에 안 뜬다. 대조군: 시공 단계(제작 완료, 아직 안 나감)는 뜬다."""
    _wish_order("완료고객", wish=_d(1), stage="COMPLETED")
    live = _wish_order("시공단계고객", wish=_d(1), stage="CONSTRUCTION")
    home = _home(selected=_d(1))
    assert _week_count(home, _d(1)) == 1
    assert [c["id"] for c in home["cards"]] == [live]


def test_find_next_day_catches_wish_day(db) -> None:
    """(d) 다음 일정 찾기가 희망일도 잡는다 — 일정 줄이 더 먼 날에 있어도 가까운 희망일이 이긴다. 쿼리는 한 번."""
    from tests.domains.test_construction_phone_home import _count_queries

    _plain_order("먼시공", day=_d(20), stage="CONSTRUCTION")
    wish = _wish_order("가까운희망", wish=_d(12))
    _wish_order("같은날희망", wish=_d(12))
    conds = tf.scope_conditions(user=_admin(), mine_only=False, partner_org="", worker="")
    (day, count), seen = _count_queries(lambda: ph.find_next_day(db_session, conds, _d(5)))
    assert (day, count) == (_d(12), 2) and len(seen) == 1, seen
    assert wish  # 대조군: 희망일 뒤 날은 먼 시공일이 잡는다
    assert ph.find_next_day(db_session, conds, _d(12)) == (_d(20), 1)
    assert _home(selected=_d(4))["next"]["date"] == _d(12)


def test_dated_house_before_production_shows_as_drawing_wait_on_phone_and_tablet(db) -> None:
    """D: 도면(DRAWING) 단계 주문 + 시공일 7일 뒤 → 폰 주간 수 · 카드, 태블릿 첫 화면에 '도면 대기'로 나온다.
    '도면 대기' 는 시공 시작이 막힌다(production 단계 표시)."""
    oid = _plain_order("도면단계고객", day=_d(7), stage="DRAWING")
    home = _home(selected=_d(7))
    assert _week_count(home, _d(7)) == 1
    card = next(c for c in home["cards"] if c["id"] == oid)
    assert card["stage"] == "도면 대기" and card["phase"] == "production" and card["start_blocked"] is True
    assert card["is_wish"] is False
    tab = _tablet(selected=_d(7))
    row = _tablet_rows(tab)[oid]
    assert row["stage"] == "도면 대기" and row["drawing_wait"] is True


def test_phone_site_detail_shows_wish_pill_and_time(db) -> None:
    """희망일 카드를 눌러 들어간 현장 상세에도 '협력사 희망' 알약과 희망 시간이 나온다. 대조군: 시공일 줄이 있는 집은 없다."""
    from foms.web.construction.dashboard import _phone_site

    wish = db.get(Order, _wish_order("희망상세", wish=_d(1), time="오후"))
    site = _phone_site(db, wish, _d(1))
    assert site and site["is_wish"] is True and site["time_text"] == "오후"
    other_day = _phone_site(db, wish, _d(2))  # 희망일이 아닌 날로 열면 희망 줄이 아니다
    assert other_day is None or other_day["is_wish"] is False
    plain = db.get(Order, _plain_order("시공상세", day=_d(1), stage="PRODUCTION"))
    assert _phone_site(db, plain, _d(1))["is_wish"] is False


def test_wish_pill_text_is_partner_wish() -> None:
    """알약 글은 '협력사 희망'이다(폰 카드 · 태블릿 첫 화면 줄 모두)."""
    import pathlib

    for rel in ("templates/construction/partials/mobile_site_card.html", "templates/construction/partials/tablet_first_body.html"):
        text = pathlib.Path(rel).read_text(encoding="utf-8")
        assert "data-cons-wish>협력사 희망</" in text, rel


def test_measure_wait_vs_drawing_wait_labels(db) -> None:
    """접수 · 실측 단계 집은 '실측 대기', 도면 · 고객컨펌 단계 집은 '도면 대기'. 둘 다 시작이 막히고 색 갈래(drawwait)가 같다."""
    ids = {st: _plain_order(f"단계{st}", day=_d(2), stage=st) for st in ("RECEIVED", "MEASURE", "DRAWING", "CONFIRM")}
    cards = {c["id"]: c for c in _home(selected=_d(2))["cards"]}
    rows = _tablet_rows(_tablet(selected=_d(2)))
    for st, label in (("RECEIVED", "실측 대기"), ("MEASURE", "실측 대기"), ("DRAWING", "도면 대기"), ("CONFIRM", "도면 대기")):
        card = cards[ids[st]]
        assert card["stage"] == label and card["phase_label"] == label and card["start_blocked"] is True, st
        assert rows[ids[st]]["stage"] == label and rows[ids[st]]["packing_state"] == "drawwait", st


def test_phone_site_detail_template_renders_wish_pill(app, db) -> None:
    """현장 상세 틀을 실제로 그리면 희망 줄에만 '협력사 희망' 알약이 붙고 '(예정)' 은 빠진다. 대조군: 시공일 줄 집."""
    from flask import render_template

    from foms.web.construction.dashboard import _phone_site

    wish = db.get(Order, _wish_order("희망그림", wish=_d(1), time="오후"))
    plain = db.get(Order, _plain_order("시공그림", day=_d(1), stage="PRODUCTION"))
    with app.test_request_context("/erp/construction/dashboard"):
        html_wish = render_template("construction/partials/mobile_site_detail.html", site=_phone_site(db, wish, _d(1)))
        html_plain = render_template("construction/partials/mobile_site_detail.html", site=_phone_site(db, plain, _d(1)))
    assert html_wish.count("data-cons-wish>협력사 희망</span>") == 1 and "(예정)" not in html_wish and "(협력사 희망)" in html_wish
    assert "data-cons-wish" not in html_plain
