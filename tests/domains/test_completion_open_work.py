"""완료 탭 '못 끝낸 것'(남은 제품 · 열린 재시공)과 일부만 시공한 날의 '이날 남은 제품', 첫 방문 휴대폰 판정."""
from __future__ import annotations

import pytest
from werkzeug.test import EnvironBuilder
from werkzeug.wrappers import Request

from foms.areas.completion.service.remake_days import remake_days as new_remake_days
from foms.services.cs.completion_remake_days import remake_days as old_remake_days
from foms.services.feature_flags import is_first_visit_phone
from foms.services.orders import remake_state as rs
from foms.services.orders.remaining_work import open_work_summary, products_left_on
from foms.services.orders.structured_item_uid import ITEM_UID_KEY as ITEM

A, B, C = "a" * 36, "b" * 36, "c" * 36
IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 Safari/604.1"
GALAXY = "Mozilla/5.0 (Linux; Android 15; SM-S938N) AppleWebKit/537.36 Chrome/130.0 Mobile Safari/537.36"
TABLET = "Mozilla/5.0 (Linux; Android 14; iPlay60) AppleWebKit/537.36 Chrome/130.0 Safari/537.36"
WINDOWS = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130.0 Safari/537.36"


def _doc(done=(), cycle=None):
    doc = {"items": [{"product_name": n, ITEM: u} for n, u in (("거실장", A), ("서랍장", B), ("화장대", C))],
           "schedule": {"construction": {"date": "2026-12-15"}},
           "item_construction_done": {u: {"date": d} for u, d in done}}
    if cycle:
        doc["remake"] = {"current_cycle_id": cycle["cycle_id"], "cycles": [cycle]}
    return doc

def _cycle(**extra):
    return {"cycle_id": "c1", "no": 1, "status": "MADE", "opened_at": "2026-12-15T05:00:00+00:00", "rest_installed": True,
            "items": [{"uid": B, "index": 1, "name": "서랍장"}], "visit": {"date": "2026-12-22"},
            "first_installers": {"day": "2026-12-15", "workers": ["송기사"]}, **extra}


@pytest.fixture(autouse=True)
def _remake_on(monkeypatch):
    monkeypatch.setattr(rs, "enabled", lambda: True)


def test_열린_재시공은_못_끝낸_것에_나온다():
    assert open_work_summary(_doc()) == ""
    assert open_work_summary(_doc(cycle=_cycle())) == "12/22 서랍장 재시공"
    assert open_work_summary(_doc(cycle=_cycle(visit={}))) == "날짜 미정 서랍장 재시공"
    assert open_work_summary(_doc(cycle=_cycle(status=rs.CLOSED))) == ""


def test_나눠_시공하다_남은_제품과_재시공을_겹치지_않게_적는다():
    done = [(A, "2026-12-15")]
    assert open_work_summary(_doc(done)) == "12/15 서랍장 · 12/15 화장대"
    assert open_work_summary(_doc(done, _cycle())) == "12/15 화장대 · 12/22 서랍장 재시공"


def test_재시공_스위치가_꺼지면_재시공을_적지_않는다(monkeypatch):
    monkeypatch.setattr(rs, "enabled", lambda: False)
    assert open_work_summary(_doc(cycle=_cycle())) == ""


def test_그날_남아_있던_제품은_나중에_끝나도_그날_줄에_남는다():
    doc = _doc([(A, "2026-12-10"), (B, "2026-12-15"), (C, "2026-12-20")])
    assert products_left_on(doc, "2026-12-10", [A]) == ["서랍장", "화장대"]
    assert products_left_on(doc, "2026-12-15", [B]) == ["화장대"]
    assert products_left_on(doc, "2026-12-20", [C]) == []


@pytest.mark.parametrize("days", [old_remake_days, new_remake_days])
def test_재시공을_접수한_날에는_접수한_제품이_남은_제품이다(days):
    row = days(_doc(cycle=_cycle()))[0]
    assert (row["kind"], row["note"], row["remaining"]) == ("partial", "거실장, 화장대", "서랍장")
    assert "remaining" not in days(_doc(cycle=_cycle(rest_installed=False)))[0]


@pytest.mark.parametrize("agent, cookie, phone", [
    (IPHONE, "", True), (GALAXY, "", True), (TABLET, "", False), (WINDOWS, "", False), ("", "", False),
    (IPHONE, "foms_ptr=coarse; foms_vw=narrow", False), (GALAXY, "foms_vw=wide", False),
])
def test_쿠키가_없는_첫_방문만_기기_이름으로_휴대폰을_알아본다(agent, cookie, phone):
    headers = {"User-Agent": agent, **({"Cookie": cookie} if cookie else {})}
    assert is_first_visit_phone(Request(EnvironBuilder(headers=headers).get_environ())) is phone
